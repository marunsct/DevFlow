"""A dependency release known to break what brings it is held back in the product's own requirements (LF.2076-2078).

Measured: a framework asked for one of its dependencies with no upper bound (`>=` only), that dependency published a
release that changed a call the framework makes, and from then on every fresh install of every product on that
framework answered each request with a `TypeError` raised inside the framework itself. Nothing the product's code did
caused it and no fix to that code could remove it. The release already ships the versions its tests ran with
(`measured_versions`, LF.2074), but a run scaffolded after the publication installed the broken release at the
scaffold and failed inside the run, and the fixers were left to chase an error that is not theirs.

So each stack pack may name such a combination once (`StackPack.held_back`, a `HeldBack` each): the packages whose
declaration brings the broken pull, the package held back and the range that keeps it below the broken release, a
version known broken, why, and when the entry is to be removed. Wherever one of those packages is declared in a
requirements file the project's install reads - whichever pack or proven setup the project was built from, since the
entries of every pack apply - the held-back requirement is written into that same file, with its reason and removal
condition as the line's comment, so the product's own install, its container definition, its CI and a stranger
following its README all take it (`apply`):

1. at the scaffold, after its files are written and before its install (`scaffold.scaffold`, and a proven setup's
   own install, `custom_setup`);
2. before every install the harness makes (`contract.install_if_the_manifests_changed`, which every measurement runs
   first) - so a line a stage removed or loosened is written back, and a product scaffolded before the entry existed
   (a resumed run) gets it at its next measurement: the manifest changes, and the install runs again and moves the
   environment off the broken release;
3. every stage that writes code is told the line is the harness's and why (`section`, in `contract.describe`).

A line for the held package that already rules out the broken version (`==1.45.3`, `<1.46`, a release's pin of what
was measured) is left as written; one that admits it is replaced. Nothing else in the file changes. An entry past its
`review_by` date is still applied - removing it could break every product again - and logs a warning that it is due
for review.
"""

from __future__ import annotations

import logging
import re
from datetime import date
from pathlib import Path
from typing import Any, Iterable, NamedTuple

logger = logging.getLogger(__name__)


class HeldBack(NamedTuple):
    """One dependency release known to break what brings it.

    `brought_by`: the packages whose declaration brings the broken pull; `package`: the package held back;
    `requirement`: the range written for it (`<1.46`); `broken`: a version known to break, which the range must rule
    out; `reason` and `remove_when`: written beside the line, for the product's own reader; `review_by`: an ISO date
    after which the entry is due for review.
    """

    brought_by: tuple[str, ...]
    package: str
    requirement: str
    broken: str
    reason: str
    remove_when: str
    review_by: str = ""

    @property
    def line(self) -> str:
        return f"{self.package}{self.requirement}"

    @property
    def written(self) -> str:
        return f"{self.line}  # held back by the harness: {self.reason}; remove when {self.remove_when}"


#: The program arguments that name a requirements file pip reads, in an argument list or in a shell line.
_A_REQUIREMENTS_FILE = re.compile(r"(?:^|\s)(?:-r|--requirement)(?:\s+|=)(\S+)")
#: A requirement's name and what follows it, as a requirements file writes it.
_A_REQUIREMENT = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[[^\]]*\])?\s*([^;#]*)")


def _normalised(name: str) -> str:
    return re.sub(r"[-_.]+", "-", str(name or "")).lower()


def entries() -> tuple[HeldBack, ...]:
    """Every pack's entries, each once."""
    from app.stacks.packs import ALL_PACKS

    found: dict[HeldBack, None] = {}
    for pack in ALL_PACKS:
        for entry in getattr(pack, "held_back", ()) or ():
            found[entry] = None
    return tuple(found)


def requirements_files(project_root: str | Path, install: Iterable[Iterable[Any]]) -> list[Path]:
    """The requirements files the install commands read, inside the project, each once, in the order named."""
    root = Path(project_root)
    files: dict[Path, None] = {}
    for argv in install or ():
        said = " ".join(str(part) for part in (argv or ()))
        for name in _A_REQUIREMENTS_FILE.findall(said):
            path = (root / name.strip("'\"")).resolve()
            if path.is_relative_to(root.resolve()) and path.is_file():
                files[path] = None
    return list(files)


def _declared(line: str) -> tuple[str, str] | None:
    """(normalised name, its range) of a requirement line; None for a comment, an option, a path or a URL."""
    text = line.split("#", 1)[0].strip()
    if not text or text.startswith(("-", ".", "/")) or "://" in text or " @ " in text:
        return None
    found = _A_REQUIREMENT.match(text)
    return (_normalised(found.group(1)), found.group(2).strip()) if found else None


def _rules_out(specifier: str, version: str) -> bool:
    """Whether a stated range rules the version out; False when the range cannot be read."""
    try:
        from packaging.specifiers import SpecifierSet

        return bool(specifier) and not SpecifierSet(specifier).contains(version, prereleases=True)
    except Exception:  # noqa: BLE001 - a range not read is written again
        return False


def _hold_in(text: str, entry: HeldBack) -> str | None:
    """The file's text with the entry held, or None when it needs nothing (no package bringing it, or already held)."""
    lines = text.splitlines()
    declared = [_declared(line) for line in lines]
    bringers = {_normalised(name) for name in entry.brought_by}
    held = _normalised(entry.package)
    after = next((i for i, d in enumerate(declared) if d and d[0] in bringers), None)
    if after is None:
        return None
    mentions = [i for i, d in enumerate(declared) if d and d[0] == held]
    if mentions and all(_rules_out(declared[i][1], entry.broken) for i in mentions):  # type: ignore[index]
        return None
    if mentions:
        at = mentions[0]
        kept = [line for i, line in enumerate(lines) if i not in mentions[1:]]
        kept[at] = entry.written
    else:
        kept = [*lines[:after + 1], entry.written, *lines[after + 1:]]
    return "\n".join(kept) + "\n"


def _due_for_review(entry: HeldBack) -> bool:
    try:
        return bool(entry.review_by) and date.today() > date.fromisoformat(entry.review_by)
    except ValueError:
        return False


def apply(project_root: str | Path, install: Iterable[Iterable[Any]],
          held: Iterable[HeldBack] | None = None) -> list[str]:
    """Hold back each known-broken release in the requirements files the install reads; one note per line written,
    [] when nothing changed. `held`: the entries (default: every pack's). Never raises."""
    notes: list[str] = []
    try:
        chosen = tuple(entries() if held is None else held)
        if not chosen:
            return notes
        root = Path(project_root)
        for path in requirements_files(root, install):
            try:
                text = original = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            for entry in chosen:
                written = _hold_in(text, entry)
                if written is None:
                    continue
                if _due_for_review(entry):
                    logger.warning("Held back past its review date (%s): `%s` - check whether %s",
                                   entry.review_by, entry.line, entry.remove_when)
                text = written
                notes.append(f"`{path.relative_to(root.resolve()).as_posix()}`: `{entry.line}` written by the "
                             f"harness - {entry.reason}.")
            if text != original:
                path.write_text(text, encoding="utf-8")
        for note in notes:
            logger.warning("Held back: %s", note)
    except Exception:  # noqa: BLE001 - the install goes on as it would have
        logger.debug("Could not hold back a known-broken release", exc_info=True)
    return notes


def in_effect(project_root: str | Path, install: Iterable[Iterable[Any]],
              held: Iterable[HeldBack] | None = None) -> list[tuple[str, HeldBack]]:
    """(file, entry) for each entry a requirements file the install reads applies to. Never raises."""
    found: list[tuple[str, HeldBack]] = []
    try:
        chosen = tuple(entries() if held is None else held)
        root = Path(project_root)
        for path in requirements_files(root, install):
            names = {d[0] for line in path.read_text(encoding="utf-8").splitlines() if (d := _declared(line))}
            found += [(path.relative_to(root.resolve()).as_posix(), entry) for entry in chosen
                      if names & {_normalised(name) for name in entry.brought_by}]
    except Exception:  # noqa: BLE001
        logger.debug("Could not read the held-back releases", exc_info=True)
    return found


def section(project_root: str | Path, project: str, install: Iterable[Iterable[Any]]) -> str:
    """The line every stage that writes code reads about the held-back releases of this project, or ""."""
    held = in_effect(project_root, install)
    if not held:
        return ""
    shown = "; ".join(f"`{entry.line}` in `{project}/{name}` ({entry.reason})" if project
                      else f"`{entry.line}` in `{name}` ({entry.reason})" for name, entry in held)
    return (f"- Held back by the harness: {shown}. Keep that line as it is - the harness writes it back before every "
            "install - and do not upgrade past it: the release it rules out breaks the framework itself, not this "
            "product's code.")


__all__ = ["HeldBack", "apply", "entries", "in_effect", "requirements_files", "section"]
