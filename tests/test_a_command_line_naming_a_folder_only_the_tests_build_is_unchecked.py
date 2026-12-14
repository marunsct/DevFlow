"""A contract line whose argument names a folder or file the release never builds is unchecked, not broken.

Measured on a dupes-cli release that passed every hidden test: nine lines such as `command dupes photos -> stdout
'No duplicate files found in photos.' exit 0` named `photos`, the folder of duplicates the locked tests build in a
temporary place. Run at release in the product's folder, the product rightly answered `dupes: folder not found:
photos` with exit 2, and each line was reported as a broken contract. LF.2097 knew only a file named by its extension.
A bare word may be a subcommand or a value, so it counts only where the product says that word is missing.
"""
from __future__ import annotations

import pytest

from app.acceptance import interface_contract

THE_RUN_S_LINES = [
    "command dupes photos -> stdout 'No duplicate files found in photos.' exit 0",
    "AC-7 command dupes photos --json -> stdout '{\"folder\": \"photos\", \"groups\": []}' exit 0",
    "AC-6 command dupes photos --min-size 1024 -> stdout 'the same text document, with only files whose size_bytes "
    "is >= 1024 considered' exit 0",
    "command dupes photos -> stdout 'the text document for the scanned folder' exit 0",
]
SAID = "dupes: folder not found: photos\n"


def _release(tmp_path, line: str, code: int, stderr: str = "", stdout: str = "", folders: tuple[str, ...] = ()):
    (tmp_path / "dupes").mkdir(exist_ok=True)
    for name in folders:
        (tmp_path / "dupes" / name).mkdir()
    checks, unreadable = interface_contract.parse([line])
    assert unreadable == []
    failed: list[str] = []
    unchecked: list[str] = []
    interface_contract._run_each_command(
        checks, "dupes", lambda argv, category, where: {"returncode": code, "stdout": stdout, "stderr": stderr},
        failed, unchecked, root=tmp_path)
    return failed, unchecked


@pytest.mark.parametrize("line", THE_RUN_S_LINES)
def test_a_folder_the_product_says_is_missing_leaves_the_line_unchecked(tmp_path, line):
    failed, unchecked = _release(tmp_path, line, code=2, stderr=SAID)

    assert failed == [] and len(unchecked) == 1 and "`photos`" in unchecked[0] and "exited 2" in unchecked[0]


def test_a_folder_the_product_carries_still_fails_the_line(tmp_path):
    failed, unchecked = _release(tmp_path, THE_RUN_S_LINES[0], code=2, stderr=SAID, folders=("photos",))

    assert unchecked == [] and len(failed) == 1 and "it exited 2" in failed[0]


@pytest.mark.parametrize("stderr", ["", "dupes: unknown command photos\n", "Traceback (most recent call last):\n"])
def test_a_product_that_does_not_say_the_path_is_missing_still_fails_the_line(tmp_path, stderr):
    failed, unchecked = _release(tmp_path, THE_RUN_S_LINES[0], code=2, stderr=stderr)

    assert unchecked == [] and len(failed) == 1 and "it exited 2" in failed[0]


def test_a_subcommand_is_never_taken_for_a_missing_path_by_another_word(tmp_path):
    line = "AC-3 command notes show milk -> stdout 'milk' exit 0"

    failed, unchecked = _release(tmp_path, line, code=1, stderr="notes: show: no such command\n")

    assert unchecked == [] and len(failed) == 1
