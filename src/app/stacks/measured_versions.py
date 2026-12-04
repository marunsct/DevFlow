"""The product's own install takes the versions its tests ran with (LF.2074).

Measured on a delivered Python service: its `requirements.txt` stated ranges (`fastapi>=0.115`, `uvicorn>=0.30`) and
nothing else. The harness installed them at the start of the run, and its locked suite passed in full on what that
install resolved (FastAPI 0.165.1 with `opentelemetry-api` 1.45.3, a package FastAPI brings). Two hours later
`opentelemetry-api` 1.46.0 was published, with `get_logger`'s arguments made keyword-only; FastAPI 0.165.1 calls it
positionally and asks only for `opentelemetry-api>=1.44.0`. Every install of the delivered product from then on - a
user following its README, its container definition, its CI file, the scorer - resolved 1.46.0, and every request
answered 500 ("get_logger() takes 1 positional argument but 3 positional arguments ... were given"). The product the
harness measured was not the product anyone could install.

Most installers write the versions they resolved into a lock file the product ships and its install reads back
(`package-lock.json`, `Cargo.lock`, `go.sum`, `Gemfile.lock`, `composer.lock`), and Maven and NuGet take the exact
versions their manifests name. A requirements file has no such file: it is installed afresh, from the ranges it
states, every time. So, once the release's last measurement is taken, for each language whose row names a writer
(`LanguageSupport.measured_versions`):

- **requirements files** (`requirements.txt` first, then the others such as `requirements-dev.txt`, which the
  install reads together): each requirement installed in the product's virtual environment is written at exactly the
  version installed there, its stated range kept beside it as a comment; then everything those requirements brought,
  as installed, is pinned under one comment line, each package once, in the first file that brings it. A
  requirement the environment does not hold, or holds at a version outside its stated range, is left as written: that
  is not what was measured. A file already locked with hashes, and every option line (`-r`, `-e`, an index), is left
  as written. Written again at a later release (after a change request), the pins follow what was measured then.

A library is installed into its users' own environments, beside their other packages: its ranges are what it
promises, so its manifests are left as written.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger(__name__)

#: The comment line under which the packages the requirements brought are pinned; read back on a later release.
BROUGHT = "# Pinned at release: the packages the requirements above bring, at the versions the tests ran with."
#: What follows a pinned requirement: the range it stated before the release pinned it.
STATED = "# stated: "

#: A product kind whose manifests keep their ranges (`StackPack.kind`).
_KEEPS_ITS_RANGES = frozenset({"library"})


def _normalised(name: str) -> str:
    return re.sub(r"[-_.]+", "-", str(name or "")).lower()


# --- what the virtual environment holds ------------------------------------------------------------------------

@dataclass
class _Installed:
    name: str
    version: str
    #: Each `Requires-Dist` line, as written.
    requires: list[str] = field(default_factory=list)


def _installed(project: Path) -> tuple[dict[str, _Installed], dict[str, str]]:
    """(every distribution in the project's virtual environment by normalised name, the marker environment it runs)."""
    found: dict[str, _Installed] = {}
    environment: dict[str, str] = {}
    for venv in (project / ".venv", project / "venv"):
        for metadata in sorted(venv.glob("lib/python*/site-packages/*.dist-info/METADATA")):
            try:
                head = metadata.read_text(encoding="utf-8", errors="replace").split("\n\n", 1)[0]
            except OSError:
                continue
            name = re.search(r"^Name:\s*(\S+)", head, re.M)
            version = re.search(r"^Version:\s*(\S+)", head, re.M)
            if not name or not version:
                continue
            key = _normalised(name.group(1))
            if key in found:
                continue
            found[key] = _Installed(name.group(1), version.group(1),
                                    [line.strip() for line in re.findall(r"^Requires-Dist:\s*(.+)$", head, re.M)])
            if not environment:
                environment = _environment_of(metadata.parents[2], venv)
        if found:
            break
    return found, environment


def _environment_of(lib_python: Path, venv: Path) -> dict[str, str]:
    """The interpreter version the environment was made for, as markers read it (`lib/python3.12`, `pyvenv.cfg`)."""
    environment: dict[str, str] = {}
    short = re.fullmatch(r"python(\d+\.\d+)", lib_python.name)
    if short:
        environment["python_version"] = short.group(1)
        environment["python_full_version"] = short.group(1) + ".0"
    try:
        full = re.search(r"^version(?:_info)?\s*=\s*(\d+\.\d+\.\d+)", (venv / "pyvenv.cfg").read_text(), re.M)
    except OSError:
        full = None
    if full:
        environment["python_full_version"] = full.group(1)
        environment["python_version"] = ".".join(full.group(1).split(".")[:2])
    return environment


# --- reading a requirement -------------------------------------------------------------------------------------

@dataclass
class _Requirement:
    name: str
    extras: tuple[str, ...]
    specifier: str
    marker: str


_A_REQUIREMENT = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[([^\]]*)\])?\s*([^;]*?)\s*(?:;\s*(.*))?$")


def _requirement(text: str) -> _Requirement | None:
    """A requirement as a requirements file or `Requires-Dist` writes it; None for anything else (a URL, a path)."""
    text = str(text or "").strip()
    if not text or text.startswith(("-", ".", "/")) or "://" in text or " @ " in text:
        return None
    found = _A_REQUIREMENT.match(text)
    if not found:
        return None
    specifier = found.group(3).strip().strip("()").strip()
    if specifier and not re.fullmatch(r"(?:\s*(?:===|==|!=|~=|<=|>=|<|>)\s*[^,\s]+\s*,?)+", specifier):
        return None
    extras = tuple(e.strip() for e in (found.group(2) or "").split(",") if e.strip())
    return _Requirement(found.group(1), extras, specifier, (found.group(4) or "").strip())


def _marker_holds(marker: str, environment: dict[str, str], extras: tuple[str, ...]) -> bool | None:
    """Whether a marker holds in the environment, with each of `extras` asked; None when it cannot be read."""
    if not marker:
        return True
    try:
        from packaging.markers import Marker, default_environment

        parsed = Marker(marker)
        base = {**default_environment(), **environment}
        return any(parsed.evaluate({**base, "extra": extra}) for extra in (extras or ("",)))
    except Exception:  # noqa: BLE001 - a marker not read is not guessed at
        return None


def _within(version: str, specifier: str) -> bool:
    """Whether a version is inside a stated range; True when the range cannot be read (the environment is the fact)."""
    if not specifier:
        return True
    try:
        from packaging.specifiers import SpecifierSet

        return SpecifierSet(specifier).contains(version, prereleases=True)
    except Exception:  # noqa: BLE001
        return True


_AN_EXTRA = r"""extra\s*==\s*["'][^"']*["']"""


def _on_the_platform(marker: str) -> str:
    """The part of a dependency's marker a requirements file can carry: its platform clauses, its extra dropped (the
    extra was asked, or the dependency would not be installed); "" when it holds everywhere or cannot be split."""
    marker = str(marker or "").strip()
    if "extra" not in marker:
        return marker
    rest = re.sub(rf"^\s*\(?\s*{_AN_EXTRA}\s*\)?\s*(?:and\s+|$)|\s+and\s+\(?\s*{_AN_EXTRA}\s*\)?", "", marker).strip()
    return "" if not rest or "extra" in rest or " or " in rest else rest


def _brought(roots: list[_Requirement], installed: dict[str, _Installed],
             environment: dict[str, str]) -> dict[str, str]:
    """Every installed distribution `roots` bring, by normalised name -> the marker it is brought under ("" for
    always): a package reached only under a marker on the platform (not an extra) keeps that marker in its pin."""
    reached: dict[str, set[str]] = {}
    todo: list[tuple[str, tuple[str, ...]]] = [(_normalised(r.name), r.extras) for r in roots]
    expanded: set[tuple[str, tuple[str, ...]]] = set()
    while todo:
        key, extras = todo.pop()
        if (key, extras) in expanded or key not in installed:
            continue
        expanded.add((key, extras))
        for line in installed[key].requires:
            needed = _requirement(line)
            if needed is None:
                continue
            target = _normalised(needed.name)
            if target not in installed or _marker_holds(needed.marker, environment, extras) is False:
                continue
            reached.setdefault(target, set()).add(_on_the_platform(needed.marker))
            todo.append((target, needed.extras))
    return {key: ("" if "" in markers else next(iter(markers)) if len(markers) == 1
                  else " or ".join(f"({m})" for m in sorted(markers)))
            for key, markers in reached.items()}


# --- requirements files ----------------------------------------------------------------------------------------

def _requirements_files(project: Path) -> list[Path]:
    """The project's requirements files, the runtime one first: the install reads them in that order."""
    files = sorted(project.glob("requirements*.txt"), key=lambda p: (p.name != "requirements.txt", p.name))
    return [path for path in files if path.is_file()]


def _pinned_line(requirement: _Requirement, version: str, stated: str) -> str:
    extras = f"[{','.join(requirement.extras)}]" if requirement.extras else ""
    marker = f"; {requirement.marker}" if requirement.marker else ""
    return f"{requirement.name}{extras}=={version}{marker}  {STATED}{stated or 'any release'}"


def _pin_requirements(project: Path) -> list[str]:
    installed, environment = _installed(project)
    if not installed:
        return []
    pinned_before: set[str] = set()
    notes: list[str] = []
    for path in _requirements_files(project):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        if "--hash" in text:
            pinned_before |= {_normalised(r.name) for line in text.splitlines() if (r := _requirement(line.split("#")[0]))}
            continue
        own = text.split(BROUGHT, 1)[0].rstrip("\n").splitlines()
        lines: list[str] = []
        direct: list[_Requirement] = []
        changed_here: list[str] = []
        for raw in own:
            body, _, comment = raw.partition("#")
            requirement = _requirement(body)
            if requirement is None:
                lines.append(raw)
                continue
            ours = STATED.lstrip("# ")
            if comment.strip().startswith(ours):
                # Pinned at an earlier release: the range it stated is read back, so the pin follows what is measured now.
                stated = comment.strip()[len(ours):].strip()
            else:
                stated = requirement.specifier + (f" - {comment.strip()}" if comment.strip() else "")
            stated = "" if stated == "any release" else stated
            key = _normalised(requirement.name)
            held = installed.get(key)
            applies = _marker_holds(requirement.marker, environment, ())
            if held is None or applies is False or not _within(held.version, stated.split(" - ", 1)[0]):
                lines.append(raw)
                continue
            direct.append(requirement)
            line = _pinned_line(requirement, held.version, stated)
            if line != raw.strip():
                changed_here.append(f"{requirement.name}=={held.version}")
            lines.append(line)
            pinned_before.add(key)
        brought = {key: marker for key, marker in _brought(direct, installed, environment).items()
                   if key not in pinned_before}
        if brought:
            lines += ["", BROUGHT]
            for key in sorted(brought):
                marker = f"; {brought[key]}" if brought[key] else ""
                lines.append(f"{installed[key].name}=={installed[key].version}{marker}")
            pinned_before |= set(brought)
        written = "\n".join(lines).rstrip("\n") + "\n"
        if not direct or written.rstrip() == text.rstrip():
            continue
        if written != text:
            path.write_text(written, encoding="utf-8")
            notes.append(
                f"`{path.name}` pinned to the versions the tests ran with"
                + (f" ({', '.join(changed_here[:6])}{', ...' if len(changed_here) > 6 else ''})" if changed_here else "")
                + (f", with the {len(brought)} package(s) they bring" if brought else "")
                + ": a fresh install takes what was measured, not whatever was published since.")
    return notes


#: Each writer a language's row names (`LanguageSupport.measured_versions`): (the project folder) -> notes.
WRITERS: dict[str, Callable[[Path], list[str]]] = {"requirements": _pin_requirements}


def pin(project: str | Path, pack: Any = None) -> list[str]:
    """Write the versions the tests ran with into the manifests of `project` whose install would otherwise resolve
    afresh; one note per file changed, [] when nothing changed. Never raises."""
    if str(getattr(pack, "kind", "") or "") in _KEEPS_ITS_RANGES:
        return []
    import fnmatch

    from app.stacks.languages import LANGUAGES, Gap

    folder = Path(project)
    notes: list[str] = []
    try:
        names = [path.name for path in folder.iterdir() if path.is_file()]
    except OSError:
        return notes
    seen: set[str] = set()
    for row in LANGUAGES:
        writer = row.measured_versions
        if isinstance(writer, Gap) or writer in seen or writer not in WRITERS:
            continue
        if not any(fnmatch.fnmatchcase(name, glob) for name in names for glob in row.manifests):
            continue
        seen.add(writer)
        try:
            notes.extend(WRITERS[writer](folder))
        except Exception:  # noqa: BLE001 - the manifests as they were; the release goes on
            logger.warning("Could not pin the versions the tests ran with (%s)", writer, exc_info=True)
    for note in notes:
        logger.info("At release: %s", note)
    return notes


__all__ = ["BROUGHT", "STATED", "WRITERS", "pin"]
