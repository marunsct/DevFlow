"""Which names a sprint's scope writes are no work order's file (M2.34).

The plan check sends the lead's plan back for a file the scope names and no work order lists. Measured on one batch of
128 runs: 188 plans were sent back, about 18 minutes of the lead's time a run, most of them for a file no work order
can be given: the acceptance suite's (the specification planned `acceptance/<its own name>`, the harness's test author
writes that folder and removes any other file from it once it is locked), a test run's report, a file the product makes
in its data folder when it runs, or a module's dotted name (`tasks_api.db` for `tasks_api/db.py`).

Each is decided by where the scope or the specification puts the name, never by the name alone: one that is also put
in another folder is still a file somebody must write. Nothing here names a language or a framework.
"""
from __future__ import annotations

import re
from pathlib import Path, PurePosixPath

#: A folder named by a setting, before a file: `DATA_DIR/`, `<DATA_DIR>/`, `$DATA_DIR/`, `${DATA_DIR}/`.
_A_SETTING_S_FOLDER = re.compile(r"(?:\$?[{<(]?\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b[}>)]?|\$\{?[A-Z][A-Z0-9]*\}?)")
#: The folder test runs leave their reports in when the project's record names none.
_TEST_REPORTS = "test-results"
#: Endings of a dotted name that is no source file, so "importing `java.sql`" names a module.
_NOT_A_SOURCE_ENDING = frozenset({"sql", "db", "json", "csv", "xml"})


def folders_written_by_others(repo_root: str | Path | None) -> list[str]:
    """The folders inside the project that no work order writes: the acceptance suite's and the test reports'."""
    folders = [_TEST_REPORTS]
    try:
        from app.acceptance import suite
        from app.stacks import contract

        if repo_root and (where := suite.location(repo_root)):
            folders.append(where[1].strip("/"))
        record = (contract.read(repo_root) or {}) if repo_root else {}
        for key in ("unit_report", "acceptance_report"):
            folders.append(str(PurePosixPath(str(record.get(key) or _TEST_REPORTS + "/x")).parent))
    except Exception:  # noqa: BLE001 - then only the usual reports' folder is known
        pass
    return [folder for folder in dict.fromkeys(folders) if folder and folder != "."]


def _folders_of(name: str, text: str) -> list[str]:
    """The folder written before each mention of the file `name`: "shop/acceptance" of `shop/acceptance/ui.js`."""
    pattern = re.compile(rf"(?<![\w./$<{{(-])([\w.$<>{{}}()/-]+)/{re.escape(name)}(?![\w-]|\.\w)", re.I)
    return [match.group(1).strip("()") for match in pattern.finditer(text)]


def is_nobodys(name: str, text: str, folders: list[str]) -> bool:
    """Whether `name`, as `text` (the scope and the specification) writes it, is a file no work order can be given."""
    placed = _folders_of(name, text)
    if placed:
        return all(_written_by_others(folder, folders) for folder in placed)
    return _a_module_s_name(name, text)


def _written_by_others(folder: str, folders: list[str]) -> bool:
    inside = f"/{folder.strip('/')}/"
    return any(f"/{other}/" in inside for other in folders) or bool(
        _A_SETTING_S_FOLDER.fullmatch(folder.split("/", 1)[0]))


def _a_module_s_name(name: str, text: str) -> bool:
    """`name` is a module written with a dot: its path stands beside it (`shop_api.db` and `shop_api/db.py`), or it is
    what something imports and its ending is no source file's ("the only class importing `java.sql`")."""
    package, _, module = name.rpartition(".")
    if not package or not module:
        return False
    if re.search(rf"(?<![\w.-]){re.escape(package.replace('.', '/'))}/{re.escape(module)}\.\w+", text):
        return True
    return module.lower() in _NOT_A_SOURCE_ENDING and bool(
        re.search(rf"(?i)\bimport(?:s|ed|ing)?\s+[`'\"]?{re.escape(name)}(?![\w])", text))


def the_specification_s_text(repo_root: str | Path | None) -> str:
    """The specification document's text, or "" when there is none."""
    path = Path(repo_root or "") / "docs" / "technical_specification.md"
    return path.read_text(encoding="utf-8", errors="replace") if repo_root and path.is_file() else ""


__all__ = ["folders_written_by_others", "is_nobodys", "the_specification_s_text"]
