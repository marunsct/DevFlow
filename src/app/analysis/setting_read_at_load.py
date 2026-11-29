"""Failing unit tests that set the data folder themselves, beside a product that reads it once, as a module loads (LF.1728).

Measured on a full-stack run: the store read `DATA_DIR` in a statement at its module's top level and loaded its records
there. Both unit test files gave their tests a folder of their own - one in a hook before each test, one in a line
above its imports - and neither reached the store: the module had read the setting when the test file first loaded
the product's code, before any test set it (an ES module's imports are loaded before any other line of the file). The
first fixer found the cause, its change was reverted for an unrelated break, the next attempt was held to the tests,
and at release 28 unit tests failed ("DATA_DIR environment variable must be set", "7 !== 2", "500 !== 201"). The
same top-level read was in the stores of two of the three other recent runs of the stack whose workspaces were read.

So a fixer of failing unit tests is told, when both halves are there: the product's lines that read the data folder at
a module's top level (its language's `setting_read_at_load` patterns, `app.stacks.languages`, on a line that names
`DATA_DIR`), the failing tests' files that set it themselves, and the change - read the setting where the store opens
its file, and keep no records only in a module's own variables. A failing test whose file never names the setting,
or a product that reads it inside a function, is given nothing.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Iterable

from app.analysis.stand_in_tests import (
    Failing, failing_in_the_pack_s_report, failing_tests, read_text, row_for, test_files, the_file_of,
)
from app.stacks.languages import NOT_THE_PRODUCT, Gap

#: The data folder every product is started with (`app.agents.environment_contract`): the setting a test points at a
#: fresh folder to start from an empty store.
SETTING = "DATA_DIR"
#: How the fixer's section begins: the effects report counts it (`loop.sh effects`).
HEADING = "--- The product reads its data folder once, when a module is first loaded ---"
#: Lines and test files named in the section, each.
MOST_NAMED = 3
#: Files of the product's own code read.
MOST_PRODUCT_FILES = 300
#: Characters of a line shown.
MOST_LINE = 160

_NAMED = re.compile(rf"(?<![\w$]){SETTING}(?![\w$])")
_COMMENT = re.compile(r"^\s*(?://|#|/\*|\*)")


def reads_at_load(path: str, text: str) -> list[tuple[int, str]]:
    """The lines of the source file `path` that read the data folder at its module's top level: (line number, line)."""
    row = row_for(path)
    if row is None or isinstance(row.setting_read_at_load, Gap):
        return []
    patterns = [re.compile(pattern) for pattern in row.setting_read_at_load]
    found: list[tuple[int, str]] = []
    for number, line in enumerate(str(text or "").splitlines(), start=1):
        if _COMMENT.match(line) or not _NAMED.search(line):
            continue
        if any(pattern.search(line) for pattern in patterns):
            found.append((number, line.strip()))
    return found


def _product_files(root: Path) -> Iterable[Path]:
    from app.analysis.file_kinds import classify_file

    count = 0
    for folder, folders, files in os.walk(root):
        folders[:] = sorted(f for f in folders if f not in NOT_THE_PRODUCT and not f.startswith("."))
        for name in sorted(files):
            if row_for(name) is None:
                continue
            relative = (Path(folder) / name).relative_to(root).as_posix()
            if classify_file(relative) != "application":
                continue
            yield Path(folder) / name
            count += 1
            if count >= MOST_PRODUCT_FILES:
                return


def _failing_files(root: Path, defect: Any) -> list[Path]:
    """The test files the defect's failing tests are in, in the order first named."""
    text = "\n".join(str(getattr(defect, field, "") or "") for field in ("description", "actual_behavior"))
    seen: dict[str, Failing] = {}
    for test in [*failing_in_the_pack_s_report(root), *failing_tests(text)]:
        seen.setdefault(test.name, test)
    files = test_files(root)
    found: dict[Path, None] = {}
    for test in seen.values():
        located = the_file_of(root, test, files)
        if located is not None:
            found.setdefault(located[0], None)
    return list(found)


def _named(items: Iterable[str]) -> str:
    return ", ".join(f"`{item}`" for item in list(items)[:MOST_NAMED])


def for_a_fixer(root: str | Path, defect: Any) -> str:
    """The fixer's section for failing unit tests whose data folder the product reads as a module loads; "" otherwise.

    Never raises."""
    try:
        root = Path(root)
        setting = [path for path in _failing_files(root, defect) if _NAMED.search(read_text(path))]
        if not setting:
            return ""
        reads: list[str] = []
        for path in _product_files(root):
            for number, line in reads_at_load(path.name, read_text(path)):
                reads.append(f"- `{path.relative_to(root).as_posix()}` line {number}: `{line[:MOST_LINE]}`")
            if len(reads) >= MOST_NAMED:
                break
        if not reads:
            return ""
        tests = _named(path.relative_to(root).as_posix() for path in setting)
        return (
            f"\n{HEADING}\n" + "\n".join(reads[:MOST_NAMED]) + "\n"
            f"Each of these runs once, when the module is first loaded - as a test file loads the product's code, before "
            f"any test of it starts. The failing tests set `{SETTING}` themselves ({tests}), so the folder a test sets "
            "never reaches the store: every test of a file meets the store the first load opened, or none at all. "
            f"Read `{SETTING}` where the store opens its file - when the app is built, or at each read and write - and "
            "keep no records only in a module's own variables, so the folder each test sets is the one its records go "
            "to. Tests that give each test a fresh folder are right; the change is the product's.\n"
        )
    except Exception:  # noqa: BLE001 - a fixer is better without it than without its request
        return ""


__all__ = ["HEADING", "SETTING", "for_a_fixer", "reads_at_load"]
