"""A release the scaffold pinned is not replaced by an older one from the model's memory (LF.1780-LF.1782).

Measured on a Java run: the scaffold pinned and installed Spring Boot 4.1.3, the stack stage had written "Spring Boot
3.x" from memory, and the drafted `pom.xml` - shown the scaffold's `pom.xml` "as it is now; keep what still holds" and
told nothing else about its version - came back on 3.2.5. The code was then written for one line and built on the
other, and 3.2.5 would also have shipped advisories the release refuses. Over the stored transcripts, a stage wrote a
pin older than the scaffold's in half the Java runs (the Spring Boot parent, every time), in eight of fifteen C# runs
(the test project's xUnit, test SDK and ASP.NET testing packages), and in some npm, Python and PHP runs (Express 5 to 4,
`@types/node` 22 to 20, pytest 8 to 7, Slim 4.14 to 4.0). Nothing held a pin: the release the brief asks for wins at
the scaffold (`stated_releases`, LF.1311), the registry's releases are shown before a manifest is drafted
(`registry_versions`), and the kept files' own toolchain is put back for `package.json` alone
(`contract._put_back_the_toolchain`) - none of them sees a pin moved back after the scaffold.

So, for every stack, through the one table of manifests (`app.analysis.manifests`):

1. when the scaffold is proven, each version its product manifests pin is held (`keep`), in `.harness/`, except a
   package the brief asks for on another line - "Express 4", "Spring Boot 3" through the pack's release families -
   which is the brief's to choose;
2. every stage that writes is told the held releases (`section`): the drafting of each file and the project setup
   every builder and fixer reads (`contract.describe`);
3. a manifest that writes a held package at an older version is put back to the held one, with what was put back said
   (`put_back`, from `contract.enforce`, which runs before every suite and after a drafted manifest). A newer version,
   a range that still takes the held release, or a package removed is the stage's own choice and left alone.

A run scaffolded before this has nothing held, and is left exactly as it was.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Mapping

logger = logging.getLogger(__name__)

#: Where the held releases are kept, from the workspace root.
HELD_FILE = ".harness/scaffold-pins.json"
#: Releases named to a writing stage; the rest are still held.
MOST_SHOWN = 16

HEADING = "--- The releases this project's setup pinned ---"
NOTE = (
    "The setup installed these releases, and the project is built and checked on them. Keep each at this release or "
    "a newer one, and write the code for the release shown here, not for an older one you remember: a manifest that "
    "names an older release of one of them is put back to the release shown."
)


def _is_a_manifest(relative: str) -> bool:
    from app.analysis.manifests import MANIFEST_NAMES

    base = relative.rsplit("/", 1)[-1]
    return base in MANIFEST_NAMES or base.endswith(".csproj")


def _numbers(spec: str) -> tuple[int, ...]:
    from app.tools.release_fit import numbers

    return numbers(spec)


def older(written: str, held: str) -> bool:
    """Whether the version `written` is on an older release than `held`, compared as far as both name a number:
    `3.2.5` is older than `4.1.3`, `^4.21.0` than `^5.1.0`, `7.0` than `8`; `^5` and `8.0.*` are not older than `^5.1.0`
    and `8.0.11` (they take it), and a version with no number (`latest`, a property) is never older."""
    a, b = _numbers(written), _numbers(held)
    width = min(len(a), len(b))
    return bool(width) and a[:width] < b[:width]


def _asked_on_another_line(brief: str, package: str, spec: str, pack: Any) -> bool:
    """Whether the brief asks for `package` on a release line `spec` is not on: by the package's own name (`express
    4`, `pytest 7`), or by the name of a release family of the pack that keeps it (`Spring Boot 3`)."""
    from app.stacks.stated_releases import asked_line
    from app.tools.release_fit import on_the_line

    if not brief:
        return False
    short = package.rsplit(":", 1)[-1]
    names = {package, short, short.rsplit("/", 1)[-1]}
    lines = [asked_line(brief, SimpleNamespace(names=tuple(names)))]
    for family in getattr(pack, "release_families", ()) or ():
        if any(member == package for member, _path, _pattern in family.places):
            lines.append(asked_line(brief, family))
    return any(line and not on_the_line(spec, line) for line in lines)


def held_from(files: Mapping[str, str], brief: str = "", pack: Any = None) -> list[dict[str, str]]:
    """Each version the manifests among `files` (by path in the project) pin, as written, but a package the brief asks
    for on another line: [{"file", "package", "spec"}]."""
    from app.analysis.manifests import pins, version_written

    held: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    manifests = {path: text for path, text in files.items() if _is_a_manifest(path)}
    for path, _ecosystem, package, _version in pins(manifests):
        spec = version_written(path, manifests[path], package)
        if not spec or (path, package) in seen or _asked_on_another_line(brief, package, spec, pack):
            continue
        seen.add((path, package))
        held.append({"file": path, "package": package, "spec": spec})
    return held


def keep(repo_root: str | Path, brief: str = "") -> list[dict[str, str]]:
    """Hold the versions the proven scaffold's product manifests pin, as they are on disk now; the held list. The
    harness's kept files are put back whole already and are not held here. Never raises."""
    try:
        from app.stacks import contract

        found = contract.the_pack(repo_root)
        if found is None:
            return []
        pack, record = found
        project = str(record.get("project") or "")
        folder = Path(repo_root) / project
        kept = set(pack.kept_files)
        files: dict[str, str] = {}
        for relative in pack.render(project, str(record.get("title") or project), record.get("package")):
            if relative in kept or not _is_a_manifest(relative):
                continue
            try:
                files[relative] = (folder / relative).read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
        held = held_from(files, brief, pack)
        path = Path(repo_root) / HELD_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"project": project, "held": held}, indent=1) + "\n", encoding="utf-8")
        return held
    except Exception:  # noqa: BLE001 - nothing held is the run as it was
        logger.warning("Could not hold the scaffold's pinned releases", exc_info=True)
        return []


def _read(repo_root: str | Path | None) -> tuple[str, list[dict[str, str]]]:
    if not repo_root:
        return "", []
    try:
        data = json.loads((Path(repo_root) / HELD_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "", []
    if not isinstance(data, dict):
        return "", []
    held = [entry for entry in data.get("held") or [] if isinstance(entry, dict)
            and entry.get("file") and entry.get("package") and entry.get("spec")]
    return str(data.get("project") or ""), held


def put_back_in(files: Mapping[str, str], held: list[dict[str, str]]) -> tuple[dict[str, str], list[tuple[str, str, str, str]]]:
    """`files` (by path in the project) with each held package that a manifest writes at an older version set back to
    the held one, and (file, package, written, held) for each put back."""
    from app.analysis.manifests import version_written, with_version

    out = dict(files)
    changed: list[tuple[str, str, str, str]] = []
    for entry in held:
        path, package, spec = str(entry["file"]), str(entry["package"]), str(entry["spec"])
        text = out.get(path)
        if text is None:
            continue
        written = version_written(path, text, package)
        if written and older(written, spec):
            out[path] = with_version(path, text, package, spec)
            changed.append((path, package, written, spec))
    return out, changed


def put_back(repo_root: str | Path) -> list[str]:
    """Put back each held release a manifest now names at an older version; one line per manifest put back, for the
    log and the next stage's brief. [] when nothing is held or nothing moved back. Never raises."""
    try:
        project, held = _read(repo_root)
        if not held:
            return []
        folder = Path(repo_root) / project
        files: dict[str, str] = {}
        for path in dict.fromkeys(str(entry["file"]) for entry in held):
            try:
                files[path] = (folder / path).read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
        out, changed = put_back_in(files, held)
        repairs: list[str] = []
        for path in dict.fromkeys(path for path, *_ in changed):
            (folder / path).write_text(out[path], encoding="utf-8")
            moved = [(package, written, spec) for where, package, written, spec in changed if where == path]
            shown = f"{project}/{path}" if project else path
            repairs.append(
                f"{shown} named " + ", ".join(f"{package} {written}" for package, written, _ in moved)
                + ", older than the release the setup installed and the project is built on; put back to "
                + ", ".join(f"{package} {spec}" for package, _, spec in moved)
                + ". Write the code for the release put back."
            )
        return repairs
    except Exception:  # noqa: BLE001 - a repair that fails leaves the files as they were
        logger.warning("Could not put back the scaffold's pinned releases", exc_info=True)
        return []


def section(repo_root: str | Path | None) -> str:
    """The held releases for a stage that writes: "" when nothing is held."""
    project, held = _read(repo_root)
    if not held:
        return ""
    lines = [f"- `{project}/{entry['file']}`: {entry['package']} {entry['spec']}" if project
             else f"- `{entry['file']}`: {entry['package']} {entry['spec']}" for entry in held[:MOST_SHOWN]]
    return f"{HEADING}\n{NOTE}\n" + "\n".join(lines)


__all__ = ["HEADING", "HELD_FILE", "NOTE", "held_from", "keep", "older", "put_back", "put_back_in", "section"]
