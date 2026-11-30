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
   a range that still takes the held release, or a package removed is the stage's own choice and left alone - but for
   the two cases below.

Measured on a React run (LF.1876-LF.1878): the drafted `package.json` came back with
`"@testing-library/react": "Latest compatible with React 19"` - the specification's configuration default, copied - and
without the scaffold's `jsdom`, `@testing-library/jest-dom` and `axe-core`. A description holding "19" read as newer
than the held `^16.1.0`, and removed entries were left alone, so nothing acted: the install failed (ETARGET), the unit
tests could not run, and each fix that made the install work again was reverted for the 18 tests the missing `jsdom` and
`jest-dom` then broke - which the drafted manifest, not the fix, had broken. Over 935 stored transcripts a stage
dropped an entry the scaffold's own setup uses about 80 times, in every ecosystem: `pytest-timeout` (16 drafts), the C#
JUnit logger (13), `axe-core` (11), `phpstan` (9), the axum test helpers (12), `slim/psr7` (5), `jsdom` and `jest-dom`
(4 each), the RSpec JUnit formatter (4). So also:

4. a package written at something that is not a version (`manifests.is_a_version`) is put back: to the held release,
   or, for a package nothing holds, to the manifest's "any release" where it has one (`*`);
5. a held package a stage dropped from every manifest is put back as the scaffold declared it (`needed`) when the
   project's own setup still uses it: the harness's kept files and the files they load name it, the pack's commands
   run it, or the pack lists it (`StackPack.setup_packages`). A package nothing of the setup names is the stage's to
   remove or replace.

A run scaffolded before this has nothing held, and is left exactly as it was.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Collection, Mapping, NamedTuple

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
        # The manifests as the scaffold wrote them, so an entry dropped since is put back as it was declared.
        scaffold = {relative: text for relative, text in files.items() if any(e["file"] == relative for e in held)}
        path.write_text(json.dumps({"project": project, "held": held, "scaffold": scaffold}, indent=1) + "\n",
                        encoding="utf-8")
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


class Put(NamedTuple):
    """One entry put back: the manifest, the package, what it was written as ("" when dropped), what it is now, and
    why: `OLDER`, `NOT_A_VERSION`, `DROPPED`, or `UNPLACED` (dropped, with nowhere sure to put it, so only said)."""

    file: str
    package: str
    written: str
    spec: str
    why: str


OLDER, NOT_A_VERSION, DROPPED, UNPLACED = "older", "not a version", "dropped", "unplaced"
#: What a manifest writes for "any release" of a package, where its grammar has one.
_ANY_RELEASE = {"package.json": "*", "composer.json": "*"}


def put_back_in(files: Mapping[str, str], held: list[dict[str, str]], *, needed: Collection[str] = (),
                scaffold: Mapping[str, str] | None = None) -> tuple[dict[str, str], list[Put]]:
    """`files` (by path in the project) with each held package that a manifest writes at an older version, or at
    something that is not a version, set back to the held one; a package nothing holds written at something that is
    not a version set to the manifest's "any release"; and each held package in `needed` that no manifest among `files`
    declares any more declared again as `scaffold` (the manifests as the scaffold wrote them) declared it. With what was
    put back, entry by entry."""
    from app.analysis.manifests import (declares, is_a_version, version_written, versions_written, with_entry_from,
                                        with_version)

    out = dict(files)
    changed: list[Put] = []
    for entry in held:
        path, package, spec = str(entry["file"]), str(entry["package"]), str(entry["spec"])
        text = out.get(path)
        if text is None:
            continue
        written = version_written(path, text, package)
        if written and not is_a_version(written):
            out[path] = with_version(path, text, package, spec)
            changed.append(Put(path, package, written, spec, NOT_A_VERSION))
        elif written and older(written, spec):
            out[path] = with_version(path, text, package, spec)
            changed.append(Put(path, package, written, spec, OLDER))
        elif package in needed and not any(declares(other, out[other], package) for other in out):
            placed = with_entry_from(path, text, package, str((scaffold or {}).get(path) or ""))
            out[path] = placed
            changed.append(Put(path, package, "", spec, DROPPED if placed != text else UNPLACED))
    held_names = {(str(entry["file"]), str(entry["package"])) for entry in held}
    for path, text in list(out.items()):
        anything = _ANY_RELEASE.get(path.rsplit("/", 1)[-1])
        for package, written in versions_written(path, text):
            if anything and (path, package) not in held_names and not is_a_version(written):
                out[path] = with_version(path, out[path], package, anything)
                changed.append(Put(path, package, written, anything, NOT_A_VERSION))
    return out, changed


def _references(text: str, package: str) -> bool:
    """Whether `text` names `package` as code, configuration or a command does: `'jsdom'`, `axe-core/axe.min.js`,
    `bin/uvicorn`, `http_body_util::`; never as part of another name (`react` in `@testing-library/react`)."""
    forms = {package.rsplit(":", 1)[-1]}
    if "/" not in package:
        forms.add(package.replace("-", "_"))
    for form in forms:
        for found in re.finditer(rf"(?<![\w@.-]){re.escape(form)}(?![\w-])", text):
            if not re.search(r"@[\w.-]+/$", text[max(0, found.start() - 64):found.start()]):
                return True
    return False


def needed(repo_root: str | Path, packages: Collection[str]) -> set[str]:
    """The `packages` the project's own setup uses: named by the harness's kept files, as the pack renders them, or by
    a file of the scaffold one of them loads by name (`setupFiles: ['./vitest.setup.ts']`), as it is now; run by the
    pack's commands or its kept scripts; or listed by the pack (`setup_packages`). {} without a proven scaffold."""
    from app.analysis.manifests import MANIFEST_NAMES
    from app.stacks import contract

    found = contract.the_pack(repo_root)
    if found is None or not contract.scaffolded(found[1]):
        return set()
    pack, record = found
    project = str(record.get("project") or "")
    rendered = pack.render(project, str(record.get("title") or project), record.get("package"))

    def a_manifest(relative: str) -> bool:
        return relative.rsplit("/", 1)[-1] in MANIFEST_NAMES or relative.endswith(".csproj")

    kept = [rendered.get(relative) or "" for relative in pack.kept_files if not a_manifest(relative)]
    texts = [*kept, *(" ".join(command) for command in (pack.install or ())),
             *(" ".join(command) for command in (pack.unit_test, pack.acceptance_test, pack.typecheck,
                                                 pack.production_build) if command),
             *(str(script) for script in (pack.kept_scripts or {}).values())]
    for relative in rendered:
        name = relative.rsplit("/", 1)[-1]
        if relative in pack.kept_files or a_manifest(relative) or not any(name in text for text in kept):
            continue
        try:
            texts.append((Path(repo_root) / project / relative).read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError):
            continue
    joined = "\n".join(texts)
    listed = set(getattr(pack, "setup_packages", ()) or ())
    return {package for package in packages if package in listed or _references(joined, package)}


def _repair_line(shown: str, puts: list[Put]) -> str:
    said = []
    older_ones = [p for p in puts if p.why == OLDER]
    if older_ones:
        said.append("named " + ", ".join(f"{p.package} {p.written}" for p in older_ones)
                    + ", older than the release the setup installed and the project is built on; put back to "
                    + ", ".join(f"{p.package} {p.spec}" for p in older_ones) + ". Write the code for the release put back.")
    words = [p for p in puts if p.why == NOT_A_VERSION]
    if words:
        said.append("gave " + ", ".join(f'{p.package} the version "{p.written}"' for p in words)
                    + ", which is no version its installer reads; put back to "
                    + ", ".join(f"{p.package} {p.spec}" for p in words)
                    + ". A manifest names a version or a range, never a description of one.")
    dropped = [p for p in puts if p.why == DROPPED]
    if dropped:
        said.append("no longer declared " + ", ".join(p.package for p in dropped)
                    + ", which this project's own test and build setup uses; put back as the setup declared them ("
                    + ", ".join(f"{p.package} {p.spec}" for p in dropped) + "). Keep them.")
    unplaced = [p for p in puts if p.why == UNPLACED]
    if unplaced:
        said.append("no longer declares " + ", ".join(p.package for p in unplaced)
                    + ", which this project's own test and build setup uses: declare "
                    + ", ".join(f"{p.package} {p.spec}" for p in unplaced) + " again.")
    return f"{shown} " + " It also ".join(said)


def put_back(repo_root: str | Path) -> list[str]:
    """Put back each held release a manifest now names at an older version or at no version, each version of another
    package written as no version, and each held package the project's setup uses that no manifest declares any more;
    one line per manifest, for the log and the next stage's brief. [] when nothing is held or nothing moved. Never
    raises."""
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
        from app.analysis.manifests import declares

        dropped = {str(entry["package"]) for entry in held
                   if str(entry["file"]) in files and not any(declares(path, text, str(entry["package"]))
                                                              for path, text in files.items())}
        out, changed = put_back_in(files, held, needed=needed(repo_root, dropped) if dropped else set(),
                                   scaffold=_scaffold(repo_root))
        repairs: list[str] = []
        for path in dict.fromkeys(put.file for put in changed):
            if out[path] != files[path]:
                (folder / path).write_text(out[path], encoding="utf-8")
            repairs.append(_repair_line(f"{project}/{path}" if project else path,
                                        [put for put in changed if put.file == path]))
        return repairs
    except Exception:  # noqa: BLE001 - a repair that fails leaves the files as they were
        logger.warning("Could not put back the scaffold's pinned releases", exc_info=True)
        return []


def _scaffold(repo_root: str | Path) -> dict[str, str]:
    """The manifests as the scaffold wrote them, from the held file; else as the pack renders them."""
    try:
        data = json.loads((Path(repo_root) / HELD_FILE).read_text(encoding="utf-8"))
        kept = data.get("scaffold") if isinstance(data, dict) else None
        if isinstance(kept, dict) and kept:
            return {str(path): str(text) for path, text in kept.items()}
        from app.stacks import contract

        found = contract.the_pack(repo_root)
        if found is None:
            return {}
        pack, record = found
        project = str(record.get("project") or "")
        return dict(pack.render(project, str(record.get("title") or project), record.get("package")))
    except Exception:  # noqa: BLE001 - nothing to put back from
        return {}


def section(repo_root: str | Path | None) -> str:
    """The held releases for a stage that writes: "" when nothing is held."""
    project, held = _read(repo_root)
    if not held:
        return ""
    lines = [f"- `{project}/{entry['file']}`: {entry['package']} {entry['spec']}" if project
             else f"- `{entry['file']}`: {entry['package']} {entry['spec']}" for entry in held[:MOST_SHOWN]]
    return f"{HEADING}\n{NOTE}\n" + "\n".join(lines)


__all__ = ["HEADING", "HELD_FILE", "NOTE", "held_from", "keep", "older", "put_back", "put_back_in", "section"]
