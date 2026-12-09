"""A criterion that computes or parses has a test whose input is not the brief's own example (AWKWARD_DATA_IN_THE_SUITE).

Measured on a command-line brief that summarises data files: every acceptance test used round numbers and tidy files,
the suite passed, and the product's four bugs - a total of two non-round decimals, a separator inside a quoted text
value, a value at a limit, a malformed record - all sat outside those examples. With the switch on, the suite's writer
is asked for such an input, and the suite's review sends back a criterion that computes or parses none of whose tests
feeds one. Off, neither is said.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.acceptance import awkward_data, requests, suite
from app.acceptance.criteria import Criterion
from the_acceptance_review import measured, recorded_checks, reviewed

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
BRIEF = "# Tally\n\n## Interface\n- `python -m tally <file>` prints the total and the average of each column: for `1,2` it prints `total 3, average 1.5`.\n"

TIDY = '''
def test_ac1_total_and_average(run):
    out = run("a,b\\n1,2\\n3,4\\n")
    assert "total 4" in out


def test_ac2_reads_the_file(run):
    assert run("a\\n1\\n")
'''


def _a_suite(root: Path, text: str) -> Path:
    folder = root / "tally" / "acceptance"
    folder.mkdir(parents=True)
    (folder / "run.json").write_text(json.dumps({"command": ["run"], "report": "r.xml"}))
    (folder / "test_tally.py").write_text(text)
    (root / ".project-directory").write_text("tally\n")
    suite.save_criteria(root, [
        Criterion("AC-1", "It prints the total and the average of each column", "brief"),
        Criterion("AC-2", "It runs as python -m tally <file>", "brief"),
    ])
    return root


@pytest.fixture
def on(monkeypatch):
    monkeypatch.delenv("SWITCH_OVERRIDES_FROM_SETTINGS", raising=False)
    monkeypatch.setenv("AWKWARD_DATA_IN_THE_SUITE", "on")


@pytest.fixture
def off(monkeypatch):
    monkeypatch.delenv("SWITCH_OVERRIDES_FROM_SETTINGS", raising=False)
    monkeypatch.delenv("AWKWARD_DATA_IN_THE_SUITE", raising=False)


def _request(criteria_texts):
    criteria = [SimpleNamespace(id=f"AC-{i}", text=text) for i, text in enumerate(criteria_texts, 1)]
    return requests.build_author_request("tmp_path", criteria, brief=BRIEF)["messages"][0]["content"]


def test_on_the_suite_s_writer_is_asked_for_an_input_other_than_the_brief_s_example(on):
    content = _request(["It prints the total and the average of each column"])

    rules = content.split("--- Rules ---", 1)[1]
    assert "at least one of its tests feeds an input that is not the brief's own example" in rules
    assert "a decimal that is not round" in rules and "a malformed record" in rules
    assert not BANNED.search(awkward_data.AUTHOR_RULE)


def test_on_nothing_is_asked_when_no_criterion_computes_or_parses(on):
    assert awkward_data.SAID not in _request(["Delete a note", "Notes persist across restarts"])


def test_off_the_writer_is_not_asked(off):
    assert awkward_data.SAID not in _request(["It prints the total and the average of each column"])


def test_on_a_criterion_tested_only_with_tidy_values_is_found(tmp_path, on):
    _a_suite(tmp_path, TIDY)

    found = awkward_data.tests_fed_only_the_brief_s_data(tmp_path, BRIEF)

    assert len(found) == 1
    assert found[0].startswith("AC-1 computes or parses") and "`test_ac1_total_and_average`" in found[0]
    assert not BANNED.search(found[0])


def test_off_nothing_is_found(tmp_path, off):
    _a_suite(tmp_path, TIDY)

    assert awkward_data.tests_fed_only_the_brief_s_data(tmp_path, BRIEF) == []


@pytest.mark.parametrize("line", [
    pytest.param('    assert "total 0.3" in run("a\\n0.1\\n0.2\\n")\n', id="a decimal that is not round"),
    pytest.param("    assert run('name,n\\n\"Widget, large\",3\\n')\n", id="the separator inside a quoted value"),
    pytest.param("    assert run('a;b\\n1,5;2\\n')\n", id="the other separator inside a value"),
    pytest.param('    assert run("a\\n" + "9" * 400)\n', id="a long input at a limit"),
    pytest.param('    assert run("a\\n-7\\n")\n', id="a negative value"),
])
def test_on_one_awkward_input_in_a_test_of_it_holds(tmp_path, on, line):
    _a_suite(tmp_path, TIDY.replace('    assert "total 4" in out\n', '    assert "total 4" in out\n' + line))

    assert awkward_data.tests_fed_only_the_brief_s_data(tmp_path, BRIEF) == []


def test_on_a_test_named_for_a_malformed_record_holds(tmp_path, on):
    _a_suite(tmp_path, TIDY + '\n\ndef test_ac1_a_malformed_row_is_an_error(run):\n    assert run("a\\n1,\\n")\n')

    assert awkward_data.tests_fed_only_the_brief_s_data(tmp_path, BRIEF) == []


def test_on_the_brief_s_own_example_is_not_awkward(tmp_path, on):
    """`1.5` is the brief's own example average: a test using only it is tested with the brief's data."""
    _a_suite(tmp_path, TIDY.replace('assert "total 4" in out', 'assert "average 1.5" in run("a\\n1\\n2\\n")'))

    assert len(awkward_data.tests_fed_only_the_brief_s_data(tmp_path, BRIEF)) == 1


#: Both tests of the suite, passing.
BOTH_PASS = measured(("test_tally.py::test_ac1_total_and_average", "passed"),
                     ("test_tally.py::test_ac2_reads_the_file", "passed"))


def test_on_the_review_sends_it_back_under_its_own_name(tmp_path, on):
    _a_suite(tmp_path, TIDY)

    update, _ = reviewed(tmp_path, BOTH_PASS, rounds=1, brief=BRIEF)

    assert update["stage"] == "acceptance_author"
    assert any(item.startswith("AC-1 computes or parses") for item in update["acceptance_feedback"])
    assert "tests_fed_only_the_brief_s_data" in recorded_checks(tmp_path)
