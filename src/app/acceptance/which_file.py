"""Which file of the locked suite a ruling on a test is about, and whether it covers another test of its title (LF.2576).

Found in a review of the code: a ruling was kept, and looked up, by a test's title alone. A test ruled wrong in one file
also exempted a right test of the same title in another: its failure went to no fixer, and a fix that broke it was kept.

A title only one file holds says which test is meant, so nothing is asked of files there - which also keeps every
ruling stored without one working. Where several files hold it, a ruling kept with files covers the tests of those files
alone; a test whose file cannot be told is covered only when every file that holds its title was ruled on. Never raises.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, Sequence

logger = logging.getLogger(__name__)

_WHERE = " \u203a "
_LEADING_TAGS = re.compile(r"^(?:\s*\[[^\]]+\])+\s*")
#: Where a failure's text stops being the runner's own: the page and the service's log follow.
_APPENDED = re.compile(r"\n--- ")


def _title(name: Any) -> str:
    from app.acceptance.repair_outcome import its_own_name

    own = its_own_name(str(name or "").removeprefix("acceptance: "))
    # A Python runner's dotted name: `acceptance.test_notes.test_list`.
    own = own.rsplit(".", 1)[-1] if own and re.fullmatch(r"[\w.]+", own) else own
    return _LEADING_TAGS.sub("", own).strip() or own


def holding(root: str | Path, name: Any) -> list[str]:
    """The suite's files that declare a test of `name`'s title, by their path in the workspace."""
    from app.acceptance import suite

    title = _title(name)
    return list(dict.fromkeys(shown for shown, declared in suite.declared_tests(root) if _title(declared) == title))


def _named_in(text: Any, files: Sequence[str]) -> str:
    """The one of `files` that `text` names: by its folder and name, its name, or its stem as a module has it
    (`acceptance.test_notes`), in that order; "" for none, or several."""
    for part_of in (lambda file: "/".join(file.parts[-2:]), lambda file: file.name, lambda file: file.stem):
        found = [file for file in files if re.search(
            rf"(?<![\w-]){re.escape(part_of(PurePosixPath(file)))}(?![\w-])", str(text or ""))]
        if found:
            return found[0] if len(found) == 1 else ""
    return ""


def _measured(root: str | Path, name: Any) -> list[dict[str, Any]]:
    from app.acceptance import suite

    title = _title(name)
    saved = suite.last_result(root) or {}
    return [test for kind in ("criteria", "change_requests") for entry in (saved.get(kind) or {}).values()
            if isinstance(entry, dict) for test in entry.get("tests") or []
            if isinstance(test, dict) and _title(test.get("name")) == title]


def _file_of(test: dict[str, Any], files: Sequence[str]) -> str:
    return _named_in(test.get("file"), files) or _named_in(_APPENDED.split(str(test.get("message") or ""), 1)[0], files)


def told(root: str | Path, name: Any, test: dict[str, Any] | None = None) -> list[str]:
    """The files of the test `name`: the one file that holds its title; of several, the one its measured name or `test`
    (its entry in a measurement) says, else those it fails in by the last measurement. [] when nothing tells."""
    try:
        files = holding(root, name)
        if len(files) <= 1:
            return files
        where = str(name or "").rpartition(_WHERE)[0]
        if (said := _named_in(where, files)) or (test is not None and (said := _file_of(test, files))):
            return [said]
        if test is not None:
            return []
        failing = [_file_of(entry, files) for entry in _measured(root, name) if entry.get("outcome") == "failed"]
        return sorted(set(failing)) if failing and all(failing) else []
    except Exception:  # noqa: BLE001 - no file is known
        logger.debug("Could not tell which file a locked test is in", exc_info=True)
        return []


def covers(root: str | Path, ruled: Iterable[str] | None, name: Any, test: dict[str, Any] | None = None) -> bool:
    """Whether a ruling kept for the files `ruled` is about the test `name`, whose title it is on. One kept without a
    file covers every test of the title, as rulings did before they named one."""
    try:
        about = set(ruled or ())
        if not about:
            return True
        files = holding(root, name)
        return len(files) <= 1 or set(told(root, name, test) or files) <= about
    except Exception:  # noqa: BLE001 - by the title, as before
        logger.debug("Could not tell whether a ruling is about a test", exc_info=True)
        return True


__all__ = ["covers", "holding", "told"]
