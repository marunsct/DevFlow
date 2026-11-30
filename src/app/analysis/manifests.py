"""The packages a project's manifests declare, in every ecosystem the harness knows.

One reader for each manifest - `package.json`, `pyproject.toml` and the
requirements files, `go.mod`, `Cargo.toml`, `pom.xml`, `composer.json`,
`Gemfile`, `.csproj` - shared by the loop's pack-freshness check and by the
search for a library's official MCP server (`app.tools.mcp_registry`), so a
language one of them reads the other reads too.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ElementTree
from pathlib import Path
from typing import Any

#: Manifest file names, and the suffix a .NET project file ends in.
MANIFEST_NAMES = frozenset({
    "package.json", "pyproject.toml", "requirements.txt", "requirements-dev.txt", "go.mod", "Cargo.toml",
    "pom.xml", "composer.json", "Gemfile",
})


def pins(files: dict[str, str]) -> list[tuple[str, str, str, str]]:
    """(file, ecosystem, package, pinned version) for every version the files pin."""
    found: list[tuple[str, str, str, str]] = []
    for name, text in files.items():
        base = name.rsplit("/", 1)[-1]
        try:
            if base == "package.json":
                data = json.loads(text)
                for section in ("dependencies", "devDependencies"):
                    for package, version in (data.get(section) or {}).items():
                        if re.match(r"^[\^~]?\d", str(version)):
                            found.append((name, "npm", package, version))
            elif base in {"pyproject.toml", "requirements.txt", "requirements-dev.txt"}:
                for package, version in re.findall(r'"?([A-Za-z0-9_.\-\[\]]+?)(?:\[[^\]]*\])?\s*(?:>=|==|~=)\s*([0-9][0-9.]*)', text):
                    found.append((name, "pypi", package.split("[")[0], version))
            elif base == "go.mod":
                for package, version in re.findall(r"^\s*(?:require\s+)?([a-z0-9.\-]+\.[a-z]+/[^\s]+)\s+(v[0-9][^\s]*)", text, re.M):
                    found.append((name, "go", package, version))
            elif base == "Cargo.toml":
                # Only the dependency tables: `[package]` has a `version` of its own.
                text = "\n".join(re.findall(r"(?ms)^\[(?:dev-|build-)?dependencies\]\n(.*?)(?=^\[|\Z)", text))
                for package, plain, table in re.findall(r'^([a-z0-9_\-]+)\s*=\s*(?:"([0-9][^"]*)"|\{[^}]*version\s*=\s*"([0-9][^"]*)")', text, re.M):
                    found.append((name, "crates", package, plain or table))
            elif base == "pom.xml":
                root = ElementTree.fromstring(re.sub(r'\sxmlns="[^"]+"', "", text, count=1))
                for element in [root.find("parent"), *root.iter("dependency")]:
                    if element is None:
                        continue
                    group, artifact, version = (element.findtext(k) or "" for k in ("groupId", "artifactId", "version"))
                    if group and artifact and re.match(r"^\d", version):
                        found.append((name, "maven", f"{group}:{artifact}", version))
            elif base == "composer.json":
                for package, version in (json.loads(text).get("require") or {}).items():
                    if "/" in package and re.search(r"\d", version):
                        found.append((name, "packagist", package, version))
            elif base == "Gemfile":
                for package, version in re.findall(r'^\s*gem\s+"([^"]+)",\s*"[~><=\s]*([0-9][^"]*)"', text, re.M):
                    found.append((name, "rubygems", package, version))
            elif base.endswith(".csproj"):
                for package, version in re.findall(r'PackageReference Include="([^"]+)" Version="([^"]+)"', text):
                    found.append((name, "nuget", package, version))
        except (ValueError, ElementTree.ParseError):
            continue
    return [(f, e, p, v) for f, e, p, v in found if v]


#: Where one package's version is written in each manifest, by its name (a .NET project file by its suffix): a pattern
#: whose `{name}` is the package's name as that manifest writes it and whose `spec` group is its version as written
#: (`^5.1.0`, `>=0.115`, `~> 4.1`, `v1.10.0`). A Maven package (`group:artifact`) is found by its artifact.
_A_PYTHON_SPEC = r"(?:===?|~=|!=|[<>]=?)\s*\d[^\s;#,\"']*"
_ENTRY_OF = {
    "package.json": r'"{name}"\s*:\s*"(?P<spec>[^"]*)"',
    "composer.json": r'"{name}"\s*:\s*"(?P<spec>[^"]*)"',
    "pyproject.toml": rf"(?im)(?<![\w.-]){{name}}(?:\[[^\]]*\])?\s*(?P<spec>{_A_PYTHON_SPEC}(?:\s*,\s*{_A_PYTHON_SPEC})*)",
    "go.mod": r"(?m)^\s*(?:require\s+)?{name}\s+(?P<spec>v\d\S*)",
    "Cargo.toml": r'(?m)^\s*{name}\s*=\s*(?:\{[^}\n]*?\bversion\s*=\s*)?"(?P<spec>[^"]+)"',
    "pom.xml": r"(?s)<artifactId>\s*{name}\s*</artifactId>(?:(?!</(?:parent|dependency|plugin)>).)*?"
               r"<version>\s*(?P<spec>[^<\s]+)\s*</version>",
    "Gemfile": r"""(?m)^\s*gem\s+["']{name}["']\s*,\s*["'](?P<spec>[^"']+)["']""",
    ".csproj": r'<PackageReference\s+Include="{name}"\s+Version="(?P<spec>[^"]+)"',
}
_ENTRY_OF["requirements.txt"] = _ENTRY_OF["requirements-dev.txt"] = _ENTRY_OF["pyproject.toml"]


def _the_entry(name: str, package: str) -> re.Pattern[str] | None:
    base = name.rsplit("/", 1)[-1]
    pattern = _ENTRY_OF.get(".csproj" if base.endswith(".csproj") else base)
    if pattern is None or not package:
        return None
    written = package.rsplit(":", 1)[-1] if base == "pom.xml" else package
    return re.compile(pattern.replace("{name}", re.escape(written)))


def version_written(name: str, text: str, package: str) -> str:
    """The version `package` is written at in the manifest `name` whose text is `text`, as written (`^5.1.0`,
    `>=0.115`); "" when the manifest does not write one for it."""
    entry = _the_entry(name, package)
    found = entry.search(str(text or "")) if entry else None
    return found.group("spec").strip() if found else ""


def with_version(name: str, text: str, package: str, spec: str) -> str:
    """`text` of the manifest `name` with `package`'s first written version set to `spec`; `text` itself when the
    manifest writes no version for it."""
    entry = _the_entry(name, package)
    found = entry.search(str(text or "")) if entry else None
    if not found:
        return text
    return text[: found.start("spec")] + spec + text[found.end("spec"):]


#: One word of a version as some ecosystem writes it: an operator, a version with its own operator (`^1.2`, `>=8,`,
#: `~> 4.1`'s `4.1`, `1.x`, `2.0.0-rc.1`, `^1.0@dev`, NuGet's `[1.0,`), or a Composer branch (`dev-main`, `1.x-dev`).
_A_VERSION_WORD = re.compile(
    r"^(?:\|\||-|,|as|\^|~>|~=|~|>=|<=|>|<|===|==|=|!=)$"
    r"|^[\[(]?(?:\^|~>|~=|~|>=|<=|>|<|===|==|=|!=)?v?(?:\d+|[xX*])(?:\.(?:\d+|[xX*]))*(?:[-+][0-9A-Za-z.-]+)?"
    r"(?:@[A-Za-z]+)?[,\])]*$"
    r"|^dev-\S+$|^\S+-dev$"
)


def is_a_version(spec: Any) -> bool:
    """Whether `spec`, as a manifest writes a package's version, is one in some ecosystem's own grammar: a version or a
    range (`^5.1.0`, `>=8, <9`, `~> 4.1`, `1.x || ^2`, `[1.0, 2.0)`), or one word a registry or a tool reads - a tag
    (`latest`), a property (`${spring.version}`), a path or an address. Several words that are not all versions and
    operators are a description of one: "Latest compatible with React 19" (LF.1876)."""
    words = str(spec or "").split()
    return len(words) <= 1 or all(_A_VERSION_WORD.match(word) for word in words)


def _json_sections(base: str) -> tuple[str, ...]:
    return (("dependencies", "devDependencies", "peerDependencies", "optionalDependencies") if base == "package.json"
            else ("require", "require-dev") if base == "composer.json" else ())


def _name_pattern(package: str) -> str:
    """`package` as a pattern, `-`, `_` and `.` taken as one (pip and Cargo read them so)."""
    return "[-_.]".join(re.escape(part) for part in re.split(r"[-_.]", package))


#: Where a manifest declares a package at all, at any version or none, by its name (a .NET project file by its suffix):
#: a pattern whose `{name}` is the package's name as `_name_pattern` writes it. JSON manifests are read as JSON.
_DECLARED_OF = {
    "pyproject.toml": r"(?im)(?:[\"']\s*|^\s*){name}(?![\w.-])",
    "go.mod": r"(?m)^\s*(?:require\s+)?{name}\s+v",
    "Cargo.toml": r"(?m)^\s*{name}\s*=|^\[(?:[\w-]+\.)*(?:dev-|build-)?dependencies\.{name}\]",
    "pom.xml": r"<artifactId>\s*{name}\s*</artifactId>",
    "Gemfile": r"""(?m)^\s*gem\s+["']{name}["']""",
    ".csproj": r'(?i)<PackageReference\s+Include="{name}"',
}
_DECLARED_OF["requirements.txt"] = _DECLARED_OF["requirements-dev.txt"] = r"(?im)^\s*{name}(?![\w.-])"
#: Manifests where a package's line put back at the end still declares it.
_AN_ENTRY_MAY_END_IT = frozenset({"requirements.txt", "requirements-dev.txt", "Gemfile"})
#: A line declaring some package, in each manifest whose packages are a line each: one put back may follow it.
_AN_ENTRY_LINE = {
    "requirements.txt": r"^\s*[A-Za-z0-9][\w.\-]*(?:\[[^\]]*\])?\s*(?:[<>=!~;]|$)",
    "pyproject.toml": r"""^\s*["'][A-Za-z0-9][\w.\-]*""",
    "go.mod": r"^\s*(?:require\s+)?[a-z0-9.\-]+\.[a-z]+/\S+\s+v\d",
    "Cargo.toml": r"^\s*[A-Za-z0-9_\-]+\s*=",
    "Gemfile": r"""^\s*gem\s+["']""",
    ".csproj": r"^\s*<PackageReference\s",
}
_AN_ENTRY_LINE["requirements-dev.txt"] = _AN_ENTRY_LINE["requirements.txt"]
#: A heading that opens a block of entries: (its pattern, whether an entry may follow it). The search for a line to
#: follow never goes above one, into another table.
_A_HEADING = {"Cargo.toml": (r"^\s*\[", True), "pyproject.toml": (r"^\s*\[", False), "go.mod": (r"^\s*require\s*\(", True)}


def _the_kind(name: str) -> str:
    base = name.rsplit("/", 1)[-1]
    return ".csproj" if base.endswith(".csproj") else base


def declares(name: str, text: str, package: str) -> bool:
    """Whether the manifest `name` whose text is `text` declares `package` at all, at any version or none."""
    kind = _the_kind(name)
    sections = _json_sections(kind)
    if sections:
        try:
            data = json.loads(text)
        except ValueError:
            return f'"{package}"' in str(text or "")
        return isinstance(data, dict) and any(package in (data.get(s) or {}) for s in sections
                                              if isinstance(data.get(s), dict))
    pattern = _DECLARED_OF.get(kind)
    if pattern is None or not package:
        return False
    written = package.rsplit(":", 1)[-1] if kind == "pom.xml" else package
    return bool(re.search(pattern.replace("{name}", _name_pattern(written)), str(text or "")))


def versions_written(name: str, text: str) -> list[tuple[str, str]]:
    """(package, its version as written) for each package a JSON manifest declares; [] for any other manifest, whose
    own grammar the version is read by (`version_written`)."""
    sections = _json_sections(_the_kind(name))
    try:
        data = json.loads(text) if sections else None
    except ValueError:
        return []
    if not isinstance(data, dict):
        return []
    return [(package, str(spec)) for section in sections if isinstance(data.get(section), dict)
            for package, spec in data[section].items() if isinstance(spec, str)]


def with_entry_from(name: str, text: str, package: str, scaffold: str) -> str:
    """`text` of the manifest `name` with `package` declared again as the manifest's earlier text `scaffold` declared
    it: in the same section of a JSON manifest; in another manifest, its line after the nearest line above it in
    `scaffold` that `text` holds once (a table's or a block's heading), or at the end where an entry may end the file.
    `text` itself when `scaffold` does not declare it, or there is nowhere sure to put it."""
    kind = _the_kind(name)
    sections = _json_sections(kind)
    if sections:
        try:
            data, was = json.loads(text), json.loads(scaffold)
        except ValueError:
            return text
        section = next((s for s in sections if isinstance(was, dict) and package in (was.get(s) or {})), "")
        if not section or not isinstance(data, dict):
            return text
        if not isinstance(data.get(section), dict):
            data[section] = {}
        data[section][package] = was[section][package]
        indent = re.search(r"\n([ \t]+)\S", text)
        out = json.dumps(data, indent=indent.group(1) if indent else 2, ensure_ascii=False)
        return out + ("\n" if text.endswith("\n") else "")
    pattern = _DECLARED_OF.get(kind)
    if pattern is None or kind == "pom.xml":
        return text  # a dependency is a block of lines there, with no line of its own to place
    found = re.search(pattern.replace("{name}", _name_pattern(package)), scaffold)
    if not found:
        return text
    lines = scaffold.splitlines()
    at = scaffold.count("\n", 0, found.end() - 1)
    entry = lines[at]
    if entry.lstrip().startswith("["):
        return text  # a table of its own (`[dependencies.tower]`), whose version is on the lines below it
    mine = text.splitlines()
    heading, heading_holds = _A_HEADING.get(kind, (r"(?!)", False))
    for above in reversed(lines[:at]):
        is_heading = bool(re.match(heading, above))
        if not is_heading and not re.match(_AN_ENTRY_LINE.get(kind, r"(?!)"), above):
            continue
        same = [i for i, line in enumerate(mine) if line.strip() == above.strip()]
        if len(same) == 1 and (heading_holds or not is_heading):
            where = same[0]
            return "\n".join([*mine[:where + 1], entry, *mine[where + 1:]]) + ("\n" if text.endswith("\n") else "")
        if is_heading:
            break
    for below in lines[at + 1:]:
        # Or before the nearest entry below it, when it was the first of its block.
        if re.match(heading, below):
            break
        same = [i for i, line in enumerate(mine) if line.strip() == below.strip()]
        if re.match(_AN_ENTRY_LINE.get(kind, r"(?!)"), below) and len(same) == 1:
            return "\n".join([*mine[:same[0]], entry, *mine[same[0]:]]) + ("\n" if text.endswith("\n") else "")
    if kind in _AN_ENTRY_MAY_END_IT:
        return text + ("" if text.endswith("\n") or not text else "\n") + entry.strip() + "\n"
    return text


def in_the_project(root: str | Path, *, most_files: int = 40) -> list[tuple[str, str, str, str]]:
    """`pins` of the manifests under `root`, skipping the folders a tool fills."""
    import os

    from app.tools.repository import INSTALLED_DIRECTORIES

    base = Path(root)
    files: dict[str, str] = {}
    for directory, folders, names in os.walk(base):
        folders[:] = [f for f in folders if f not in INSTALLED_DIRECTORIES and not f.startswith(".")]
        for name in names:
            if name in MANIFEST_NAMES or name.endswith(".csproj"):
                path = Path(directory, name)
                try:
                    files[path.relative_to(base).as_posix()] = path.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
        if len(files) >= most_files:
            break
    return pins(files)


#: The ecosystem each manifest belongs to, by its name; a .NET project file by its suffix.
_ECOSYSTEM_OF_MANIFEST = {
    "package.json": "node", "deno.json": "node",
    "pyproject.toml": "python", "setup.cfg": "python", "requirements.txt": "python",
    "requirements-dev.txt": "python", "Pipfile": "python",
    "Cargo.toml": "rust", "go.mod": "go",
    "pom.xml": "jvm", "build.gradle": "jvm", "build.gradle.kts": "jvm",
    "Gemfile": "ruby", "composer.json": "php", "mix.exs": "elixir",
}
#: The ecosystem a pack's language builds with.
_ECOSYSTEM_OF_LANGUAGE = {
    "javascript": "node", "typescript": "node", "python": "python", "rust": "rust", "go": "go",
    "java": "jvm", "kotlin": "jvm", "csharp": "dotnet", "ruby": "ruby", "php": "php", "elixir": "elixir",
}
#: Kinds of product whose page is built with the page's own ecosystem, beside the service's.
_KINDS_WITH_A_PAGE = frozenset({"browser_app", "fullstack"})


def ecosystem_of(name: str) -> str:
    """The ecosystem a manifest named `name` belongs to; "" when it is not a manifest."""
    base = Path(name).name
    return "dotnet" if base.endswith((".csproj", ".fsproj")) else _ECOSYSTEM_OF_MANIFEST.get(base, "")


def not_the_product_s(name: str, pack: Any) -> bool:
    """Whether `name` is a manifest no product change of a project on `pack` should rewrite.

    One of another ecosystem than the pack's language: in a project with a page it is the page's when the pack wrote
    it; otherwise it is at most the acceptance runner's. Measured (deep review 2026-11-18, A5): a fix's rewrite was
    offered and rewrote `package.json` in a Rust project. False without a pack, or for a name that is no manifest.
    """
    ecosystem = ecosystem_of(name)
    language = _ECOSYSTEM_OF_LANGUAGE.get(str(getattr(pack, "language", "") or ""), "")
    if pack is None or not ecosystem or not language or ecosystem == language:
        return False
    if getattr(pack, "kind", "") in _KINDS_WITH_A_PAGE:
        return not any(Path(written).name == Path(name).name for written in (getattr(pack, "files", None) or {}))
    return True


__all__ = ["MANIFEST_NAMES", "declares", "ecosystem_of", "in_the_project", "is_a_version", "not_the_product_s", "pins",
           "version_written", "versions_written", "with_entry_from", "with_version"]
