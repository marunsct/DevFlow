"""A contract call line is held to a table's row in the locked suite, and a value with a condition is two checks.

Measured on a delivered library that passed every hidden test, shipped "with known defects" on two lines. The suite's
example had been corrected by a dispute, in a row of a parametrized test the reader did not read. And a line giving
`"ab..." and len(...) == 5` was compared with the whole expression's value, `True`, on a product returning `ab...`.
"""
from __future__ import annotations

import os
import subprocess
import sys

import pytest

from app.acceptance import contract_calls, interface_contract as ic
from app.stacks import contract, pack_named

LIBRARY = '''
__all__ = ["title_case", "truncate"]

def title_case(text):
    return " ".join(word[:1].upper() + word[1:].lower() for word in text.split())

def truncate(text, limit):
    return text if len(text) <= limit else text[:limit - 3] + "..."
'''
TABLE = '''
import pytest

@pytest.mark.parametrize("given, expected", [
    ("two words", "Two Words"),
    pytest.param("HELLO world", "Hello World", id="capitals"),
])
def test_ac_4_title_case(given, expected):
    result = phrases.title_case(given)
    assert result == expected
'''


def _made(tmp_path, line: str, suite_text: str = "") -> tuple[list[str], list[str]]:
    package = tmp_path / "phrases" / "phrases"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text(LIBRARY)
    tests = tmp_path / "phrases" / "acceptance"
    tests.mkdir()
    (tests / "test_phrases.py").write_text(suite_text)
    pack = pack_named("python-library")
    contract.write(tmp_path, pack, "phrases", "Phrases", "phrases")
    checks, unreadable = ic.parse([line])
    assert unreadable == []

    def runner(argv, category, where):
        local = [sys.executable, *argv[1:]] if os.path.basename(argv[0]) in ("python", "python3") else argv
        done = subprocess.run(local, cwd=tmp_path / where, capture_output=True, text=True, timeout=60)
        return {"returncode": done.returncode, "stdout": done.stdout, "stderr": done.stderr}

    held, _ = contract_calls.held_to_the_suite(checks, tests)
    return contract_calls.kept(held, tmp_path, "phrases", pack, contract.read(tmp_path), runner)


@pytest.mark.parametrize("call", ["phrases.title_case('HELLO world')", "phrases.title_case('two words')"])
def test_a_line_a_row_of_the_suite_s_table_contradicts_is_held_to_the_row(tmp_path, call):
    assert _made(tmp_path, f"AC-4 call {call} -> 'HELLO World'", TABLE) == ([], [])


def test_a_line_no_row_makes_is_still_held_as_written(tmp_path):
    failed, _ = _made(tmp_path, "AC-4 call phrases.title_case('OTHER word') -> 'OTHER Word'", TABLE)

    assert len(failed) == 1 and "it returned 'Other Word'" in failed[0]


def test_a_value_and_a_condition_that_both_hold_keep_the_line(tmp_path):
    line = "AC-7 call phrases.truncate('abcdefg', 5) -> 'ab...' and len(phrases.truncate('abcdefg', 5)) == 5"

    assert _made(tmp_path, line) == ([], [])


@pytest.mark.parametrize(("result", "why"), [
    ("'abc...' and len(phrases.truncate('abcdefg', 5)) == 5", "it returned 'ab...'"),
    ("'ab...' and len(phrases.truncate('abcdefg', 5)) == 6", "a condition the line adds does not hold"),
])
def test_either_one_that_does_not_hold_breaks_the_line(tmp_path, result, why):
    (failed,), unchecked = _made(tmp_path, f"AC-7 call phrases.truncate('abcdefg', 5) -> {result}")

    assert why in failed and unchecked == []


def test_a_condition_that_cannot_be_worked_out_is_unchecked_not_broken(tmp_path):
    line = "AC-7 call phrases.truncate('abcdefg', 5) -> 'ab...' and len(text) == 5"

    failed, unchecked = _made(tmp_path, line)

    assert failed == [] and len(unchecked) == 1
