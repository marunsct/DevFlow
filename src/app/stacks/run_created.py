"""The files a run left in the product by running it, which are nobody's source (M2.22).

Measured on two changes to delivered services and on several builds: the product shipped a note its tests had posted
(`data/notes.json`, which the start script reads when no data folder is set), a test database, probe reports and logs,
dozens of folders named after a command's temporary home, each with a secret key in it, and a compiled server. The
release already empties a data folder that git ignores (`release_audits.remove_the_run_s_own_data`); a product that
existed before the run need not ignore its own.

A file is one of these only when nobody claims it - it was not in the product the run started from, and no stage wrote
it with a write tool - and what it is says so: it lies in the folder a setting of the product names for its data
(only where the run started from a product, so what was there before is known), in a folder named after a shell's home or a temporary home, or it is a
log, a process id, a test runner's report or a compiled program. Anything else stays. They are kept out of every
commit, and removed at release; one that cannot be removed is a gap there.
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
from pathlib import Path, PurePosixPath

logger = logging.getLogger(__name__)

#: Folders never looked into: installed packages, the harness's own records, and where the runners report (the release
#: reads those reports, and no commit holds them).
_SKIPPED = frozenset({".git", ".harness", ".agent-home", "node_modules", ".venv", "venv", "large_tool_results",
                      "test-results", "playwright-report"})
_LEFT_BY_A_PROCESS = (".log", ".pid")
#: How a compiled program begins: ELF, Mach-O (both word sizes and orders, and the fat form), Windows.
_COMPILED = (b"\x7fELF", b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xfe\xed\xfa\xcf", b"\xfe\xed\xfa\xce", b"MZ\x90\x00")
#: A folder no product names: a shell's home written literally, an unset variable, or a command's temporary home.
_A_LEAKED_FOLDER = re.compile(r"^~$|^\$\{?\w+\}?$|.\.agent-home|^\.agent-home.")
_A_TEST_REPORT = re.compile(rb"\A\s*(?:<\?xml[^>]*\?>\s*)?(?:<!--.*?-->\s*)?<testsuites?[\s>]", re.S)
#: Files that say how the product is started or built.
_SAYS_HOW_IT_RUNS = ("*.sh", "Makefile", "Procfile", "Dockerfile", "package.json")


def _git(root: Path, *argv: str) -> str | None:
    from app.tools.version_control import git_safely

    try:
        done = subprocess.run([*git_safely(), "-C", str(root), *argv], capture_output=True, text=True, errors="replace",
                              timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout if done.returncode == 0 else None


def _before_the_run(root: Path) -> set[str] | None:
    """The files of the product the run started from, workspace-relative, as seeded and as moved into the project folder;
    empty for a run that started from nothing, None when it cannot be told."""
    from app.acceptance.regression_contract import SEEDED_FILE, seeded

    if not seeded(root):
        return set()
    try:
        provenance = json.loads((root / SEEDED_FILE).read_text(encoding="utf-8")).get("provenance") or {}
    except (OSError, ValueError, AttributeError):
        provenance = {}
    listed = None
    if provenance.get("commit"):
        listed = _git(root, "ls-tree", "-r", "-z", "--name-only", str(provenance["commit"]))
    if listed is None:
        from app.ci import first_commit

        first = first_commit(root)
        listed = _git(root, "ls-tree", "-r", "-z", "--name-only", first) if first else None
    return None if listed is None else {name for name in listed.split("\0") if name}


def _start(path: Path) -> bytes:
    try:
        with open(path, "rb") as file:
            return file.read(400)
    except OSError:
        return b""


def _needed_to_start(path: Path, base: Path) -> bool:
    """Whether a start or build file names this compiled program without building it."""
    name = re.escape(path.name)
    for pattern in _SAYS_HOW_IT_RUNS:
        for says in base.glob(pattern):
            text = says.read_text(encoding="utf-8", errors="replace")
            if re.search(rf"(?<![\w-]){name}(?![\w-])", text) and not re.search(rf"-o[ =]*\S*{name}(?![\w-])", text):
                return True
    return False


def _written_at_run_time(base: Path, folder: str) -> bool:
    """Whether the product's code or start file gives this folder as a data folder's setting (`DATA_DIR ... data`): a
    folder called `data` that no setting names may hold what the product reads and a command of a stage made."""
    from app.analysis.walk import files_under

    setting = re.compile(rf"[A-Z]_?DIR\b[^\n]*(?<![\w-]){re.escape(folder)}(?![\w-])")
    for path in files_under(base, _SKIPPED | {"target", "dist", "build", "vendor"}):
        try:
            if path.stat().st_size < 200_000 and setting.search(path.read_text(encoding="utf-8", errors="replace")):
                return True
        except OSError:
            continue
    return False


def left_by_the_run(repo_root: str | Path) -> list[str]:
    """Each file and leaked folder (ending in `/`) the run left in the product by running it, workspace-relative.
    [] when what was there before cannot be told. Never raises."""
    try:
        return _left(Path(repo_root))
    except Exception:  # noqa: BLE001 - nothing named, nothing removed
        logger.debug("Could not tell what the run left in the product", exc_info=True)
        return []


def _left(root: Path) -> list[str]:
    from app.acceptance.regression_contract import seeded
    from app.analysis.project_memory import creators
    from app.stacks.release_audits import data_folders
    from app.tools.repository import pinned_project_directory

    project = str(pinned_project_directory(root) or "")
    base = root / project
    before = _before_the_run(root)
    if before is None or not project or not base.is_dir():
        return []
    written = set(creators(root))
    data = tuple(f"{project}/{folder}/" for folder in data_folders(root, project)
                 if (base / folder).is_dir() and _written_at_run_time(base, folder)) if seeded(root) else ()

    from app.stacks import contract
    from app.stacks.languages import is_generated

    record = contract.read(root) or {}
    reports = tuple(f"{project}/{record[key]}" for key in ("unit_report", "acceptance_report") if record.get(key))

    def claimed(relative: str) -> bool:
        return relative in written or relative in before or relative.removeprefix(f"{project}/") in before

    found: list[str] = []
    for directory, folders, files in os.walk(base, onerror=lambda _: None):
        here = Path(directory)
        kept = []
        for name in sorted(folders):
            relative = (here / name).relative_to(root).as_posix()
            if name in _SKIPPED or (here / name).is_symlink() or is_generated(name, files):
                continue
            if _A_LEAKED_FOLDER.search(name) and not any(path.startswith(relative + "/") for path in written) \
                    and not any(path.startswith((relative + "/", relative.removeprefix(f"{project}/") + "/"))
                                for path in before):
                found.append(relative + "/")
                continue
            kept.append(name)
        folders[:] = kept
        for name in sorted(files):
            path = here / name
            relative = path.relative_to(root).as_posix()
            if path.is_symlink() or claimed(relative):
                continue
            if relative.startswith(data) and data and name not in {".gitkeep", ".gitignore"}:
                found.append(relative)
            elif PurePosixPath(name).suffix in _LEFT_BY_A_PROCESS:
                found.append(relative)
            elif name.endswith(".xml") and not relative.startswith(reports or ("\0",)) and _A_TEST_REPORT.match(_start(path)):
                found.append(relative)
            elif _start(path).startswith(_COMPILED) and not _needed_to_start(path, base):
                found.append(relative)
    return found


def remove(repo_root: str | Path) -> list[str]:
    """Remove them from the product; what was removed. Never raises."""
    root = Path(repo_root)
    removed = []
    for relative in left_by_the_run(root):
        path = root / relative
        try:
            shutil.rmtree(path) if relative.endswith("/") else path.unlink()
            removed.append(relative)
            folder = path.parent
            if folder.is_dir() and not any(folder.iterdir()) and folder.resolve() != root.resolve():
                folder.rmdir()
        except OSError:
            logger.debug("Could not remove %s", path, exc_info=True)
    return removed


def gap(repo_root: str | Path) -> str:
    """The release gap for what the run left and could not remove; "" when nothing is."""
    left = left_by_the_run(repo_root)
    if not left:
        return ""
    more = f", and {len(left) - 8} more" if len(left) > 8 else ""
    return ("The product holds files the run made by running it, which could not be removed: "
            + ", ".join(f"`{name}`" for name in left[:8]) + more + ".")


__all__ = ["gap", "left_by_the_run", "remove"]
