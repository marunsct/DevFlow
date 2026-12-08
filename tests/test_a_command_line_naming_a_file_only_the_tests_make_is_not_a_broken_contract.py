"""A contract line that names a fixture file the tests create is unchecked at release, not a broken contract.

Measured on a command-line product that passed every hidden test and every edge of its brief: ten of its contract's lines
(`python -m wordstats sample.txt -> exit 0`) named fixtures the locked tests write under a temporary folder and never
commit. Run at release in the project folder, the product rightly answered "no such file" with the brief's exit 2, and the
release called its contract broken.
"""
from __future__ import annotations

import re

from app.acceptance import interface_contract
from app.acceptance.interface_contract import Check

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def _check(command: str, exit_code: int = 0, stdout: str = "") -> Check:
    return Check(criterion="AC-6", kind="command", line=f"AC-6 command {command} -> exit {exit_code}",
                 command=command, exit_code=exit_code, stdout=stdout)


BRIEF = "A file that does not exist: an error to standard error, exit status 2."


def _release(tmp_path, command, code, exit_code=0, stdout="", printed="", fixture=False, brief=BRIEF):
    (tmp_path / "proj").mkdir(exist_ok=True)
    if fixture:
        (tmp_path / "proj" / "sample.txt").write_text("hello\n")
    failed: list[str] = []
    unchecked: list[str] = []
    interface_contract._run_each_command(
        [_check(command, exit_code, stdout)], "proj",
        lambda argv, category, where: {"returncode": code, "stdout": printed}, failed, unchecked, brief=brief, root=tmp_path)
    return failed, unchecked


def test_a_fixture_the_product_does_not_carry_leaves_the_line_unchecked(tmp_path):
    failed, unchecked = _release(tmp_path, "python -m wordstats sample.txt", code=2)
    assert failed == []
    assert len(unchecked) == 1 and "sample.txt" in unchecked[0] and "only the locked tests make" in unchecked[0]
    assert not BANNED.search(unchecked[0])


def test_a_file_the_product_does_carry_still_fails_the_line(tmp_path):
    failed, unchecked = _release(tmp_path, "python -m wordstats sample.txt", code=2, fixture=True)
    assert unchecked == [] and len(failed) == 1 and "it exited 2" in failed[0]


def test_a_line_that_wants_the_refusal_of_a_missing_file_is_kept_as_before(tmp_path):
    assert _release(tmp_path, "python -m wordstats missing.txt", code=2, exit_code=2) == ([], [])


def test_a_line_naming_no_file_still_fails_on_the_wrong_exit(tmp_path):
    failed, unchecked = _release(tmp_path, "python -m wordstats --top 2", code=2)
    assert len(failed) == 1 and unchecked == []


def test_an_answer_to_the_missing_file_that_is_not_the_one_the_brief_sets_stays_a_failure(tmp_path):
    failed, unchecked = _release(tmp_path, "python -m wordstats sample.txt", code=1)
    assert len(failed) == 1 and unchecked == []


def test_the_product_naming_the_missing_file_in_its_output_is_enough_with_no_brief_code(tmp_path):
    (tmp_path / "proj").mkdir()
    failed: list[str] = []
    unchecked: list[str] = []
    interface_contract._run_each_command(
        [_check("python -m wordstats sample.txt")], "proj",
        lambda argv, category, where: {"returncode": 1, "stderr": "wordstats: sample.txt: no such file"},
        failed, unchecked, root=tmp_path)
    assert failed == [] and len(unchecked) == 1
