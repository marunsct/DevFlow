"""A contract line whose command is the locked suite's own is left unchecked, not failed, when the suite exits non-zero.

Measured on a command-line product that passed every hidden test: the contract held the line `npm run test:acceptance ->
exit 0`; the locked suite had one test the run judged wrong and set aside as a cut, so it exited 1, and the release
called the product's interface contract broken - not deliverable. The release already runs the suite and names the tests
it fails.
"""
from __future__ import annotations

from app.acceptance import interface_contract, suite


def _check(line: str):
    checks, _ = interface_contract.parse([line])
    return checks[0]


def _release(line: str, root, code: int = 1):
    failed: list[str] = []
    unchecked: list[str] = []
    interface_contract._run_each_command(
        [_check(line)], "proj", lambda argv, category, where: {"returncode": code}, failed, unchecked, root=root)
    return failed, unchecked


def test_the_locked_suite_s_own_command_failing_is_no_broken_contract(monkeypatch, tmp_path):
    monkeypatch.setattr(suite, "_command", lambda root: (["npm", "run", "test:acceptance"], "r.xml", "proj"))

    failed, unchecked = _release("AC-7 command npm run test:acceptance -> exit 0", tmp_path)

    assert failed == []
    assert len(unchecked) == 1 and "runs the locked suite itself" in unchecked[0]


def test_any_other_command_failing_is_still_a_broken_contract(monkeypatch, tmp_path):
    monkeypatch.setattr(suite, "_command", lambda root: (["npm", "run", "test:acceptance"], "r.xml", "proj"))

    failed, unchecked = _release("AC-7 command hours --help -> exit 0", tmp_path)

    assert len(failed) == 1 and "exited 1" in failed[0] and unchecked == []


def test_with_no_suite_known_the_line_is_run_as_before(monkeypatch, tmp_path):
    monkeypatch.setattr(suite, "_command", lambda root: None)

    failed, _ = _release("AC-7 command npm run test:acceptance -> exit 0", tmp_path)

    assert len(failed) == 1
