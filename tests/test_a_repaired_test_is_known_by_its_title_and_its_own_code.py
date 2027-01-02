"""A repaired test is known by its title as the runner reports it, and by its own code alone (LF.2466, LF.2467).

Measured on two runs. A title written with an escaped quote was cut there, so the one test a dispute sent for repair was
"not sent for" and its correction was put back three times. And a test was read as running to where the next one
begins: its rewrite took the next test's decorator with it, and the correction of a table below it was put back as a
change to it, so a suite with every failing test wrong kept them all.
"""
from __future__ import annotations

import re

from a_locked_suite import locked, sent_for_repair

from app.acceptance import suite
from app.graph import rewritten_tests

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

QUOTED = ("test('[AC-1] only that month\\'s lines are counted', () => {\n  expect(report('may')).toBe('A 2');\n});\n\n"
          "test('[AC-2] an empty month is said', () => {\n  expect(report('june')).toBe('none');\n});\n")
RULED = "[AC-1] only that month's lines are counted"

TABLES = '''import pytest

from lib import clean


def test_ac1_round_trip():
    assert clean("a") == "a"


CASES = [("a-b", "ab"), ("c d", "c d")]


@pytest.mark.parametrize("given, wanted", CASES)
def test_ac1_separators(given, wanted):
    assert clean(given) == wanted


@pytest.mark.parametrize("given", ["x", "y"])
def test_ac2_letters(given):
    assert clean(given) == given
'''


def test_the_correction_of_a_test_whose_title_has_an_escaped_quote_is_kept(tmp_path):
    folder = locked(tmp_path, {"a.spec.js": QUOTED}, pattern="*.spec.js")
    sent_for_repair(tmp_path, [RULED])
    repaired = QUOTED.replace("'A 2'", "'A 3'")
    (folder / "a.spec.js").write_text(repaired)

    assert suite.put_back_tests_the_repair_was_not_sent_for(tmp_path) == []
    assert (folder / "a.spec.js").read_text() == repaired


def test_a_ruling_past_the_cap_is_kept_against_the_test_it_names(tmp_path):
    locked(tmp_path, {"a.spec.js": QUOTED, "test_b.py": TABLES}, pattern="*.spec.js")
    suite.defer(tmp_path, {"AC-1": f"{suite.JUDGED_A_FAULTY_TEST} `{RULED}`"})

    suite.record_judged_unpassable(tmp_path, {"AC-1": [RULED]})

    assert suite.tests_ruled_wrong(tmp_path) == {RULED: "AC-1"}


def test_a_ruling_on_one_case_of_a_test_is_kept_and_its_deferral_stands_while_the_test_does(tmp_path):
    folder = locked(tmp_path, {"test_b.py": TABLES})
    case = "test_ac1_separators[c d-c d]"
    suite.defer(tmp_path, {"AC-1": f"{suite.JUDGED_A_FAULTY_TEST} `{case}`"})
    suite.record_judged_unpassable(tmp_path, {"AC-1": [case]})

    assert suite.tests_ruled_wrong(tmp_path) == {case: "AC-1"}
    assert suite.undefer_what_a_test_now_carries(tmp_path) == []

    (folder / "test_b.py").write_text(TABLES.replace("assert clean(given) == wanted", "assert clean(given) == given"))
    assert suite.undefer_what_a_test_now_carries(tmp_path) == ["AC-1"]


def test_a_rewritten_test_leaves_the_next_one_s_decorator_where_it_is():
    fixed = 'def test_ac1_separators(given, wanted):\n    assert clean(given.strip()) == wanted\n'
    block = '@pytest.mark.parametrize("given, wanted", CASES)\n' + fixed

    text = rewritten_tests.spliced(TABLES, "test_ac1_separators", block)

    assert text == TABLES.replace("assert clean(given) == wanted", "assert clean(given.strip()) == wanted")


def test_a_table_several_tests_read_is_corrected_and_a_test_not_sent_for_is_still_put_back(tmp_path):
    folder = locked(tmp_path, {"test_b.py": TABLES})
    sent_for_repair(tmp_path, ["test_ac1_separators[c d-c d]"])
    corrected = TABLES.replace('("c d", "c d")', '("c d", "cd")')
    (folder / "test_b.py").write_text(corrected)

    assert suite.put_back_tests_the_repair_was_not_sent_for(tmp_path) == []
    assert (folder / "test_b.py").read_text() == corrected

    (folder / "test_b.py").write_text(corrected.replace('clean("a") == "a"', 'clean("a")').replace('["x", "y"]', '["x"]'))
    assert suite.put_back_tests_the_repair_was_not_sent_for(tmp_path) == ["test_ac1_round_trip", "test_ac2_letters"]
    assert (folder / "test_b.py").read_text() == corrected, "neither a looser check nor a dropped case is kept"


def test_the_one_call_repair_shows_what_the_tests_share_and_leaves_a_fault_there_alone(tmp_path):
    locked(tmp_path, {"test_b.py": TABLES}, {"test_ac1_separators[c d-c d]": "failed"})
    sent_for_repair(tmp_path, ["test_ac1_separators"])
    asked = []

    class Model:
        def invoke(self, messages, **_):
            asked.append(messages[1].content)
            raise RuntimeError("only the request is read here")

    rewritten_tests.repair(tmp_path, ["`test_ac1_separators` cannot pass: a space is taken out"], Model(),
                           which_test=lambda finding: "test_ac1_separators")

    shared = asked[0].split("its text outside them ---")[1]
    assert 'CASES = [("a-b", "ab"), ("c d", "c d")]' in shared
    assert rewritten_tests.IN_WHAT_THEY_SHARE in shared and "def test_ac2_letters" not in shared
    assert not BANNED.search(rewritten_tests.IN_WHAT_THEY_SHARE)


def test_a_ruling_s_test_is_found_in_its_file_by_the_title_the_runner_reports(tmp_path):
    from app.graph import contested_tests

    here, other = tmp_path / "a.spec.js", tmp_path / "b.spec.js"

    assert contested_tests._the_file_of(RULED, {here: QUOTED, other: QUOTED.replace("that month", "this month")}) == here
