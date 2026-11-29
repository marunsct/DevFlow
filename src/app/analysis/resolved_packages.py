"""The packages an install resolved, with the runtime each says it needs where the project's files say it (HK.2).

One reader per kind of lock file, named by the language table (`LanguageSupport.resolved`): the stack specifics of
reading a lock file live here and in that table, nowhere else. Each reads what the install wrote - the lock file, the
restore's assets, the installed packages' own metadata - and, where the install failed before writing one, the exact
versions the manifest pins, so a pin no release of this toolchain can run is seen too (measured: a C# project pinned a
package release that targets net10.0 only under .NET 8, and every restore failed NU1202).

A package's need is read locally where the files carry it (npm's lock keeps `engines`, Composer's keeps
`require.php`, a crate's unpacked `Cargo.toml` its `rust-version`, a Go module's cached `go.mod` its `go` directive, an
installed Python distribution its `Requires-Python`, a NuGet restore the frameworks each package ships, a library a
Java build packed its class files' version). Where they do
not, `needs` is None and the registry is asked for that release (`app.tools.release_fit.needs_of`).
"""

from __future__ import annotations

import io
import json
import os
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

#: The sandbox's HOME, under the workspace: where cargo and Go keep what they fetched (`sandbox._child_environment`).
SANDBOX_HOME = ".agent-home"
#: The most entries read from one lock file.
MOST_ENTRIES = 600


@dataclass(frozen=True)
class Resolved:
    ecosystem: str
    name: str
    version: str
    #: The runtime it needs as its files state it; "" when they state none; None when they do not say (ask its registry).
    needs: str | None
    #: The file it was read from, relative to the folder read.
    source: str
    #: Declared by the project itself, not brought by another package.
    direct: bool


def _text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _json(path: Path) -> object:
    try:
        return json.loads(_text(path))
    except ValueError:
        return None


def _toml(path: Path) -> dict:
    try:
        import tomllib

        return tomllib.loads(_text(path))
    except Exception:  # noqa: BLE001 - an unreadable file says nothing
        return {}


_EXACT = re.compile(r"^=?=?\s*v?(\d+\.\d+\.\d+(?:[-+.][0-9A-Za-z.-]+)?)$")


def _home(directory: Path, workspace: Path | None) -> Path:
    return (workspace or directory) / SANDBOX_HOME


# --- npm --------------------------------------------------------------------------------------------------------

def _npm(directory: Path, workspace: Path | None) -> list[Resolved]:
    manifest = _json(directory / "package.json")
    manifest = manifest if isinstance(manifest, dict) else {}
    declared: dict[str, str] = {}
    for key in ("dependencies", "devDependencies", "optionalDependencies"):
        section = manifest.get(key)
        declared.update({str(k): str(v) for k, v in (section.items() if isinstance(section, dict) else ())})
    lock = _json(directory / "package-lock.json")
    found: list[Resolved] = []
    if isinstance(lock, dict) and isinstance(lock.get("packages"), dict):
        for key, entry in lock["packages"].items():
            if not key or not isinstance(entry, dict) or entry.get("link") or not entry.get("version"):
                continue
            name = str(entry.get("name") or key.rsplit("node_modules/", 1)[-1])
            engines = entry.get("engines")
            needs = str(engines.get("node") or "") if isinstance(engines, dict) else ""
            found.append(Resolved("npm", name, str(entry["version"]), needs, "package-lock.json",
                                  key == f"node_modules/{name}" and name in declared))
    elif isinstance(lock, dict) and isinstance(lock.get("dependencies"), dict):
        for name, entry in lock["dependencies"].items():
            if isinstance(entry, dict) and entry.get("version"):
                found.append(Resolved("npm", str(name), str(entry["version"]), None, "package-lock.json",
                                      name in declared))
    if not found:
        for name, spec in declared.items():
            exact = _EXACT.match(spec.strip())
            if exact:
                found.append(Resolved("npm", name, exact.group(1), None, "package.json", True))
    return found


# --- Python -----------------------------------------------------------------------------------------------------

def _distribution(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _python(directory: Path, workspace: Path | None) -> list[Resolved]:
    declared: dict[str, str] = {}
    for manifest in sorted(directory.glob("requirements*.txt")):
        for line in _text(manifest).splitlines():
            line = line.split("#", 1)[0].strip()
            pinned = re.match(r"^([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]*\])?\s*==\s*([0-9][0-9A-Za-z.+-]*)\s*(?:;.*)?$", line)
            named = re.match(r"^([A-Za-z0-9][A-Za-z0-9._-]*)", line)
            if named and not line.startswith("-"):
                declared[_distribution(named.group(1))] = pinned.group(2) if pinned else ""
    project = _toml(directory / "pyproject.toml").get("project") or {}
    for item in project.get("dependencies") or []:
        named = re.match(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)", str(item))
        if named:
            declared.setdefault(_distribution(named.group(1)), "")
    found: dict[str, Resolved] = {}
    for lock in (directory / "poetry.lock", directory / "uv.lock"):
        for package in _toml(lock).get("package") or []:
            if isinstance(package, dict) and package.get("name") and package.get("version"):
                name = _distribution(str(package["name"]))
                needs = package.get("python-versions") or package.get("requires-python")
                found[name] = Resolved("pypi", name, str(package["version"]), str(needs) if needs and needs != "*" else "",
                                       lock.name, name in declared)
    for venv in (directory / ".venv", directory / "venv"):
        for metadata in sorted(venv.glob("lib/python*/site-packages/*.dist-info/METADATA"))[:MOST_ENTRIES]:
            head = _text(metadata).split("\n\n", 1)[0]
            name = re.search(r"^Name:\s*(\S+)", head, re.M)
            version = re.search(r"^Version:\s*(\S+)", head, re.M)
            if not name or not version:
                continue
            needs = re.search(r"^Requires-Python:\s*(.+)$", head, re.M)
            key = _distribution(name.group(1))
            found.setdefault(key, Resolved("pypi", key, version.group(1), needs.group(1).strip() if needs else "",
                                           f"{venv.name}/.../{metadata.parent.name}", key in declared))
    for name, version in declared.items():
        if version and name not in found:
            found[name] = Resolved("pypi", name, version, None, "requirements.txt", True)
    return list(found.values())


# --- Rust -------------------------------------------------------------------------------------------------------

def _rust(directory: Path, workspace: Path | None) -> list[Resolved]:
    manifest = _toml(directory / "Cargo.toml")
    declared = set()
    for key in ("dependencies", "dev-dependencies", "build-dependencies"):
        table = manifest.get(key)
        for name, spec in (table.items() if isinstance(table, dict) else ()):
            declared.add(str(spec.get("package") or name) if isinstance(spec, dict) else str(name))
    unpacked = _home(directory, workspace) / ".cargo" / "registry" / "src"
    found = []
    for package in (_toml(directory / "Cargo.lock").get("package") or [])[:MOST_ENTRIES]:
        if not isinstance(package, dict) or not str(package.get("source") or "").startswith(("registry+", "sparse+")):
            continue
        name, version = str(package.get("name") or ""), str(package.get("version") or "")
        needs = None
        for crate in unpacked.glob(f"*/{name}-{version}/Cargo.toml"):
            stated = (_toml(crate).get("package") or {}).get("rust-version")
            needs = str(stated) if isinstance(stated, (str, int, float)) else ""
            break
        found.append(Resolved("crates", name, version, needs, "Cargo.lock", name in declared))
    return found


# --- Go ---------------------------------------------------------------------------------------------------------

def _go(directory: Path, workspace: Path | None) -> list[Resolved]:
    text = _text(directory / "go.mod")
    if not text:
        return []
    requires: list[tuple[str, str, bool]] = []
    for block in re.findall(r"^require\s*\((.*?)^\)", text, re.M | re.S):
        requires.extend((m, v, "// indirect" not in rest)
                        for m, v, rest in re.findall(r"^\s*(\S+)\s+(v\S+)(.*)$", block, re.M))
    requires.extend((m, v, "// indirect" not in rest) for m, v, rest in re.findall(r"^require\s+(\S+)\s+(v\S+)(.*)$", text, re.M))
    cache = _home(directory, workspace) / "go" / "pkg" / "mod" / "cache" / "download"
    found = []
    for module, version, direct in requires[:MOST_ENTRIES]:
        escaped = re.sub(r"[A-Z]", lambda m: "!" + m.group(0).lower(), module)
        mod = _text(cache / escaped / "@v" / f"{version}.mod")
        directive = re.search(r"^go\s+(\d+(?:\.\d+)*)", mod, re.M) if mod else None
        found.append(Resolved("go", module, version, (directive.group(1) if directive else "") if mod else None,
                              "go.mod", direct))
    return found


# --- Ruby -------------------------------------------------------------------------------------------------------

def _ruby(directory: Path, workspace: Path | None) -> list[Resolved]:
    lock = _text(directory / "Gemfile.lock")
    found = []
    if lock:
        dependencies = re.search(r"^DEPENDENCIES\n((?:  .*\n?)*)", lock, re.M)
        declared = set(re.findall(r"^  ([A-Za-z0-9_.-]+)", dependencies.group(1), re.M)) if dependencies else set()
        for gem in re.finditer(r"^GEM\n(?:.*\n)*?  specs:\n((?:    .*\n?)*)", lock, re.M):
            for name, version in re.findall(r"^    ([A-Za-z0-9_.-]+) \(([^)\s]+)\)", gem.group(1), re.M)[:MOST_ENTRIES]:
                version = re.sub(r"-(?:x86|arm|aarch|universal|java|x64)[\w-]*$", "", version)
                found.append(Resolved("rubygems", name, version, None, "Gemfile.lock", name in declared))
        return found
    for name, version in re.findall(r"""^\s*gem\s+["']([^"']+)["']\s*,\s*["']=?\s*(\d+\.\d+\.\d+)["']""",
                                    _text(directory / "Gemfile"), re.M):
        found.append(Resolved("rubygems", name, version, None, "Gemfile", True))
    return found


# --- PHP --------------------------------------------------------------------------------------------------------

def _php(directory: Path, workspace: Path | None) -> list[Resolved]:
    manifest = _json(directory / "composer.json")
    manifest = manifest if isinstance(manifest, dict) else {}
    declared = {str(n) for key in ("require", "require-dev") for n in (manifest.get(key) or {}) if "/" in str(n)}
    lock = _json(directory / "composer.lock")
    found = []
    if isinstance(lock, dict):
        for key in ("packages", "packages-dev"):
            for package in (lock.get(key) or [])[:MOST_ENTRIES]:
                if not isinstance(package, dict) or not package.get("name") or not package.get("version"):
                    continue
                requires = package.get("require") if isinstance(package.get("require"), dict) else {}
                found.append(Resolved("packagist", str(package["name"]), str(package["version"]).lstrip("v"),
                                      str(requires.get("php") or ""), "composer.lock", package["name"] in declared))
    return found


# --- .NET -------------------------------------------------------------------------------------------------------

_A_REFERENCE = re.compile(r"""<PackageReference\s+([^>]*)/?>""", re.I)


def _framework_folders(files: list[str]) -> str:
    """The target frameworks a NuGet package ships assemblies for, from its `lib/<tfm>/` and `ref/<tfm>/` files."""
    folders = [m.group(1) for f in files for m in [re.match(r"^(?:lib|ref)/([^/]+)/", str(f))] if m]
    return ";".join(dict.fromkeys(folders))


def _dotnet(directory: Path, workspace: Path | None) -> list[Resolved]:
    found: dict[tuple[str, str], Resolved] = {}
    declared: dict[str, str] = {}
    for project in sorted(directory.glob("*.csproj")) + sorted(directory.glob("*.fsproj")):
        for attributes in _A_REFERENCE.findall(_text(project)):
            name = re.search(r"""Include\s*=\s*["']([^"']+)["']""", attributes)
            version = re.search(r"""Version\s*=\s*["']\[?([0-9][^"',\]]*)""", attributes)
            if name:
                declared[name.group(1).lower()] = version.group(1) if version else ""
        assets = _json(project.parent / "obj" / "project.assets.json")
        libraries = assets.get("libraries") if isinstance(assets, dict) else None
        for key, library in (libraries.items() if isinstance(libraries, dict) else ()):
            if not isinstance(library, dict) or library.get("type") != "package" or "/" not in key:
                continue
            name, version = key.split("/", 1)
            found[(name.lower(), version)] = Resolved("nuget", name, version, _framework_folders(library.get("files") or []),
                                                      "obj/project.assets.json", name.lower() in declared)
    names = {name for name, _ in found}
    for project in sorted(directory.glob("*.csproj")) + sorted(directory.glob("*.fsproj")):
        for attributes in _A_REFERENCE.findall(_text(project)):
            name = re.search(r"""Include\s*=\s*["']([^"']+)["']""", attributes)
            version = re.search(r"""Version\s*=\s*["']\[?([0-9][^"',\]]*)""", attributes)
            if name and version and name.group(1).lower() not in names:
                found[(name.group(1).lower(), version.group(1))] = Resolved(
                    "nuget", name.group(1), version.group(1), None, project.name, True)
    return list(found.values())


# --- Maven and Gradle (LF.1736) -----------------------------------------------------------------------------------
#
# Maven and Gradle keep no lock file by default; they resolve while they build. What they resolved for the product is
# what the build packed: a Spring Boot jar or war carries every runtime library under `BOOT-INF/lib/` (`WEB-INF/lib/`
# in a war), and test-scoped ones are never there. Each library is named by its own `META-INF/maven/.../pom.properties`
# or, for a library built without one (Spring Framework, Micrometer and Tomcat are built by Gradle or Ant), by where
# the run's Maven cache (`.agent-home/.m2/repository`) keeps that same file. Read offline from what the build wrote; a
# library neither names is left out rather than guessed. An archive older than its build file is from an earlier
# build and is not read. Without one, a Gradle lock file's runtime entries, else the exact versions the build file
# pins, are what is known.

#: Where a build writes what it packs, relative to the project: Maven's `target/`, Gradle's `build/libs/`.
BUILT_ARCHIVES = ("target/*.jar", "target/*.war", "build/libs/*.jar", "build/libs/*.war")
#: Archives a build writes beside the one it ships: sources, docs, Gradle's plain jar.
_NOT_SHIPPED = re.compile(r"-(?:sources|javadoc|tests|test-sources|plain)\.[jw]ar$")
#: Where a packed archive keeps its libraries.
_LIBRARIES = ("BOOT-INF/lib/", "WEB-INF/lib/")
#: The class files read for the Java a library is compiled for.
_CLASSES_READ = 6
#: The most files of the Maven cache looked at when naming a library by its path there.
_MOST_CACHED = 20_000
_BUILD_FILES = ("pom.xml", "build.gradle", "build.gradle.kts")


def _xml_text(element: object, tag: str) -> str:
    found = element.find(tag) if element is not None else None  # type: ignore[union-attr]
    return (found.text or "").strip() if found is not None and found.text else ""


def _pom(directory: Path) -> dict:
    """The parts of `pom.xml` read here: its own coordinates, its parent, properties, and dependencies."""
    import xml.etree.ElementTree as ElementTree

    text = _text(directory / "pom.xml")
    if not text:
        return {}
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError:
        return {}
    for element in root.iter():
        if isinstance(element.tag, str):
            element.tag = element.tag.rpartition("}")[2]
    section = root.find("properties")
    properties = {child.tag: (child.text or "").strip() for child in (list(section) if section is not None else [])}
    parent = root.find("parent")
    dependencies = []
    for dependency in root.findall("./dependencies/dependency"):
        dependencies.append((_xml_text(dependency, "groupId"), _xml_text(dependency, "artifactId"),
                             _xml_text(dependency, "version"), _xml_text(dependency, "scope")))
    return {"artifact": _xml_text(root, "artifactId"),
            "parent": (_xml_text(parent, "groupId"), _xml_text(parent, "version")) if parent is not None else ("", ""),
            "properties": properties, "dependencies": dependencies}


_GRADLE_DECLARED = re.compile(
    r"""\b(?:implementation|api|runtimeOnly|compileOnly|testImplementation|testRuntimeOnly)\s*\(?\s*["']"""
    r"""([\w.-]+):([\w.-]+)(?::([^"':@]+))?["']""")


def _declared_jvm(directory: Path) -> dict[str, str]:
    """{"group:artifact": the scope or configuration it is declared in} from `pom.xml` or a Gradle build file."""
    declared = {f"{g}:{a}": scope for g, a, _v, scope in _pom(directory).get("dependencies") or [] if g and a}
    for name in ("build.gradle", "build.gradle.kts"):
        for found in _GRADLE_DECLARED.finditer(_text(directory / name)):
            declared.setdefault(f"{found.group(1)}:{found.group(2)}",
                                "test" if found.group(0).lstrip().startswith("test") else "")
    return declared


def _class_needs(archive: zipfile.ZipFile) -> str | None:
    """The Java a library's classes are compiled for (`>=17`), from their class files' major version; None unread."""
    majors = []
    for info in archive.infolist():
        name = info.filename
        if not name.endswith(".class") or name.startswith("META-INF/") or name.endswith("module-info.class"):
            continue
        with archive.open(info) as handle:
            head = handle.read(8)
        if len(head) == 8 and head[:4] == b"\xca\xfe\xba\xbe":
            majors.append(int.from_bytes(head[6:8], "big"))
        if len(majors) >= _CLASSES_READ:
            break
    return f">={max(majors) - 44}" if majors and max(majors) > 44 else None


def _pom_properties(archive: zipfile.ZipFile) -> list[tuple[str, str, str]]:
    """(group, artifact, version) of each `META-INF/maven/*/*/pom.properties` an archive carries."""
    found = []
    for name in archive.namelist():
        if not (name.startswith("META-INF/maven/") and name.endswith("/pom.properties")):
            continue
        values = dict(line.split("=", 1) for line in archive.read(name).decode("utf-8", "replace").splitlines()
                      if "=" in line and not line.lstrip().startswith("#"))
        coordinates = tuple(values.get(key, "").strip() for key in ("groupId", "artifactId", "version"))
        if all(coordinates):
            found.append(coordinates)
    return found


def _cached_names(home: Path) -> dict[str, tuple[str, str, str]]:
    """{a jar's file name: (group, artifact, version)} from where the Maven cache keeps it:
    `<group as folders>/<artifact>/<version>/<artifact>-<version>[-classifier].jar`."""
    repository = home / ".m2" / "repository"
    names: dict[str, tuple[str, str, str]] = {}
    seen = 0
    for folder, _subfolders, files in os.walk(repository):
        for file in files:
            seen += 1
            if not file.endswith(".jar"):
                continue
            parts = Path(folder).relative_to(repository).parts
            if len(parts) >= 3 and file.startswith(f"{parts[-2]}-{parts[-1]}"):
                names.setdefault(file, (".".join(parts[:-2]), parts[-2], parts[-1]))
        if seen > _MOST_CACHED:
            break
    return names


def _archive(directory: Path) -> Path | None:
    """The archive the latest build wrote for the product; None when none is newer than its build file."""
    built = [p for pattern in BUILT_ARCHIVES for p in directory.glob(pattern) if not _NOT_SHIPPED.search(p.name)]
    if not built:
        return None
    newest = max(built, key=lambda p: p.stat().st_mtime_ns)
    build_files = [directory / name for name in _BUILD_FILES if (directory / name).is_file()]
    if build_files and newest.stat().st_mtime_ns < max(p.stat().st_mtime_ns for p in build_files):
        return None
    return newest


def _packed(directory: Path, workspace: Path | None, archive_path: Path) -> list[Resolved]:
    pom = _pom(directory)
    parent_group, parent_version = pom.get("parent") or ("", "")
    declared = _declared_jvm(directory)
    source = str(archive_path.relative_to(directory))
    cached: dict[str, tuple[str, str, str]] | None = None
    found: dict[str, Resolved] = {}

    def add(group: str, artifact: str, version: str, needs: str | None, where: str) -> None:
        name = f"{group}:{artifact}"
        # The parent pins the release of every artifact of its own group it manages (a Spring Boot parent, its
        # starters' libraries): the project chose that release, as surely as one it declares.
        direct = name in declared or bool(parent_group and group == parent_group and version == parent_version)
        found.setdefault(f"{name}@{version}", Resolved("maven", name, version, needs, where, direct))

    with zipfile.ZipFile(archive_path) as outer:
        libraries = [i for i in outer.infolist() if i.filename.startswith(_LIBRARIES) and i.filename.endswith(".jar")]
        for info in libraries[:MOST_ENTRIES]:
            file = info.filename.rsplit("/", 1)[-1]
            handle = outer.open(info) if info.compress_type == zipfile.ZIP_STORED else io.BytesIO(outer.read(info))
            try:
                with zipfile.ZipFile(handle) as library:
                    named = [c for c in _pom_properties(library) if file.startswith(f"{c[1]}-{c[2]}")]
                    needs = _class_needs(library)
            except (zipfile.BadZipFile, OSError, ValueError):
                continue
            finally:
                handle.close()
            if not named:
                if cached is None:
                    cached = _cached_names(_home(directory, workspace))
                named = [cached[file]] if file in cached else []
            for group, artifact, version in named[:1]:
                add(group, artifact, version, needs, f"{source}!{info.filename}")
        if not libraries:
            # A shaded jar: its libraries' classes merged in, each one's `pom.properties` kept; the project's own left.
            for group, artifact, version in _pom_properties(outer)[:MOST_ENTRIES]:
                if artifact not in (pom.get("artifact"), directory.name):
                    add(group, artifact, version, None, source)
    return list(found.values())


def _gradle_locked(directory: Path) -> list[Resolved]:
    """Each release a Gradle lock file names for the runtime classpath: what ships, not what only tests use."""
    declared = _declared_jvm(directory)
    found = []
    for line in _text(directory / "gradle.lockfile").splitlines()[:MOST_ENTRIES]:
        entry = re.match(r"^([\w.-]+):([\w.-]+):([^=\s]+)=(.*)$", line.strip())
        if entry and "runtimeClasspath" in entry.group(4).split(","):
            name = f"{entry.group(1)}:{entry.group(2)}"
            found.append(Resolved("maven", name, entry.group(3), None, "gradle.lockfile", name in declared))
    return found


def _pinned_in_the_pom(directory: Path) -> list[Resolved]:
    """The exact versions `pom.xml` pins on what ships (not test-scoped), a `${property}` followed once."""
    pom = _pom(directory)
    properties = pom.get("properties") or {}
    found = []
    for group, artifact, version, scope in pom.get("dependencies") or []:
        followed = re.fullmatch(r"\$\{([\w.-]+)\}", version)
        version = properties.get(followed.group(1), "") if followed else version
        if group and artifact and scope not in ("test", "provided", "system") and re.match(r"^\d[\w.+-]*$", version):
            found.append(Resolved("maven", f"{group}:{artifact}", version, None, "pom.xml", True))
    return found


def _jvm(directory: Path, workspace: Path | None) -> list[Resolved]:
    archive = _archive(directory)
    if archive is not None:
        packed = _packed(directory, workspace, archive)
        if packed:
            return packed
    return _gradle_locked(directory) or _pinned_in_the_pom(directory)


#: Each reader by the name the language table gives it (`LanguageSupport.resolved`).
READERS: dict[str, Callable[[Path, Path | None], list[Resolved]]] = {
    "npm": _npm, "python": _python, "cargo": _rust, "go": _go, "bundler": _ruby, "composer": _php, "nuget": _dotnet,
    "maven": _jvm,
}

#: The files whose change means an install resolved again, beyond the language table's lock files.
RESOLUTION_FILES = ("obj/project.assets.json",)


def resolved_in(directory: str | Path, workspace: str | Path | None = None) -> list[Resolved]:
    """Every package resolved for the projects in `directory`, by each language whose manifest is there. Never raises."""
    import fnmatch

    from app.stacks.languages import LANGUAGES, Gap

    directory = Path(directory)
    try:
        names = [p.name for p in directory.iterdir() if p.is_file()]
    except OSError:
        return []
    out: list[Resolved] = []
    seen_readers: set[str] = set()
    for row in LANGUAGES:
        reader = row.resolved
        if isinstance(reader, Gap) or reader in seen_readers or reader not in READERS:
            continue
        if not any(fnmatch.fnmatchcase(name, glob) for name in names for glob in (*row.manifests, *row.lockfiles)):
            continue
        seen_readers.add(reader)
        try:
            out.extend(READERS[reader](directory, Path(workspace) if workspace else None))
        except Exception:  # noqa: BLE001 - one unreadable lock leaves the rest
            continue
    return out


__all__ = ["BUILT_ARCHIVES", "READERS", "RESOLUTION_FILES", "Resolved", "SANDBOX_HOME", "resolved_in"]
