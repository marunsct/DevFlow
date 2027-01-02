"""Walk a workspace without entering the directories nobody reads.

Every check that looked for files did `root.rglob(...)` and threw away what was
under `node_modules`, `.venv`, `.git` and the rest afterwards. The filter was
right and the walk was not: it still entered every one of those directories and
stat-ed every file in them, on every check, on every round. A workspace from one
run held 1,744 files of which 1,310 were in `node_modules`; a project with a
Python virtual environment holds tens of thousands.

Pointed at `/`, the same `rglob` descended into the whole machine and the
process died with a segmentation fault in the walk itself - which is how a unit
test that passed `/` as a repository root took the full suite down with it.

So the directories are pruned before they are entered, symlinked directories
are not followed (a link back to an ancestor never ends), and a directory that
cannot be read is skipped rather than raising. An environment or a folder of installed
packages is pruned whatever it is called (`languages.holds_installs`).
"""

from __future__ import annotations

import fnmatch
import os
from collections.abc import Iterable, Iterator
from pathlib import Path

from app.stacks.languages import GENERATED_BESIDE, holds_installs, is_generated


#: A toolchain's build output or installed packages, known by the manifest beside it (a name pattern): never a
#: project's own files, whatever a caller's list says. Measured on a Rust run: the release checks read cargo's generated
#: docs under `target/doc` and the mutation probe changed their JavaScript, so the run's mutation score measured
#: nothing. A folder of the same name with no such manifest beside it is the project's own, and is walked. Read from
#: the language table (`app.stacks.languages`): Composer's `vendor/` beside `composer.json` and Gradle's `build/`
#: beside `build.gradle` are pruned as cargo's `target/` is.
BUILD_OUTPUT_BESIDE: dict[str, tuple[str, ...]] = GENERATED_BESIDE


def is_build_output(name: str, siblings: Iterable[str]) -> bool:
    """Whether a folder called `name`, beside files called `siblings`, is a toolchain's build output or installs."""
    return is_generated(name, siblings)


def _walk(root: Path, skip: Iterable[str], skip_hidden: bool = False) -> Iterator[tuple[Path, list[str], list[str]]]:
    skipped = set(skip)
    for directory, subdirectories, files in os.walk(root, followlinks=False, onerror=lambda _: None):
        # Pruned in place: `os.walk` does not descend into what is removed here.
        subdirectories[:] = sorted(
            d for d in subdirectories
            if d not in skipped and not (skip_hidden and d.startswith(".")) and not is_build_output(d, files)
            and not holds_installs(Path(directory, d))
        )
        yield Path(directory), subdirectories, sorted(files)


def files_under(root: str | Path, skip: Iterable[str] = (), name: str = "*", *, skip_hidden: bool = False) -> Iterator[Path]:
    """Every file under `root` whose basename matches `name`, outside `skip`.

    `skip` names directories, matched against each directory's own name at any
    depth - the same test the callers applied to `path.parts` afterwards.
    `skip_hidden` leaves out every directory whose name starts with a dot too.
    """
    for directory, _, files in _walk(Path(root), skip, skip_hidden):
        for file_name in files:
            if name == "*" or fnmatch.fnmatchcase(file_name, name):
                yield directory / file_name


def directories_under(root: str | Path, skip: Iterable[str] = (), name: str = "*") -> Iterator[Path]:
    """Every directory under `root` whose name matches `name`, outside `skip`."""
    for directory, subdirectories, _ in _walk(Path(root), skip):
        for sub in subdirectories:
            if name == "*" or fnmatch.fnmatchcase(sub, name):
                yield directory / sub


def the_file_ending(root: str | Path, name: str, skip: Iterable[str] = ()) -> Path | None:
    """The one file under `root` whose path ends with `name`, the shallowest such; None when none, or two tie.

    A failure names a file as its traceback prints it: `store.py`,
    `items/store.py`, rarely the whole path. Looked up as `root/name` or one
    folder down, a file deeper in a large codebase's tree -
    `services/api/items/store.py` - was never found, and the defect that named
    it went to an agent loop to find it by reading.
    """
    wanted = name.strip().lstrip("./")
    if not wanted:
        return None
    ending = "/" + wanted
    best: list[Path] = []
    depth = None
    base = Path(root)
    for path in files_under(base, skip, Path(wanted).name):
        relative = "/" + path.relative_to(base).as_posix()
        if not relative.endswith(ending):
            continue
        parts = relative.count("/")
        if depth is None or parts < depth:
            best, depth = [path], parts
        elif parts == depth:
            best.append(path)
    return best[0] if len(best) == 1 else None


__all__ = ["directories_under", "files_under", "the_file_ending"]
