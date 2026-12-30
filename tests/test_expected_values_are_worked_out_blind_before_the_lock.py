"""Each locked expected value is worked out again from the brief alone, without the test's own value, before the lock
(LF.2449, behind `EXPECTED_VALUES_WORKED_OUT_BLIND`; frozen-week review 2026-12-30, section 6 item 3).

Measured over a week of runs: three locked suites held a wrong expected value copied from the specification or the
plan - a case-insensitive numeral `mMcMxCiV` expected to read 1994 (it reads 2994), a payment of 90 shared by two
expected to cost each 30 (the brief gives 45), a freed place given to someone who already had one - and a fixer bent a
right product to each. The reader that saw each test's value missed two of the three. The texts below are those runs'
briefs and locked tests, cut down. The judgement model is the edge stood in for: it answers the two requests in turn.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

from langchain_core.messages import AIMessage

from app.acceptance import expected_values_blind as blind
from app.acceptance import junit, suite
from app.acceptance.criteria import Criterion
from app.graph import locked_test_judged_first
from workflow_nodes import an_acceptance_review_measured

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

SPLIT_BRIEF = """# Splitting the trip

The first line is `people:` followed by everyone's name, separated by spaces. Each other line is one payment: who
paid, the amount, and a few words about it. A payment is shared equally by everyone on the people line, unless the
line ends with `|` and a list of names separated by commas; then it is shared equally by just those people, whether
or not the payer is one of them.

It prints each person's balance: what they paid minus their share of everything.
"""

SPLIT_SUITE = """import { test } from 'node:test';
import { trip, runCli, assertSuccess } from './run-cli.js';

test('[AC-3] the payer is credited what they paid even when they are not in the | list', (t) => {
  const { file } = trip(t, 'payer-outside', 'people: anna ben cara\\ncara 90 cabin | anna, ben\\n');
  const finished = runCli([file]);
  assertSuccess(finished, ['anna -30', 'ben -30', 'cara 90']);
});
"""
SPLIT_LINE = 7
TEST = "[AC-3] the payer is credited what they paid even when they are not in the | list"
RULE = "shared equally by just those people, whether or not the payer is one of them"


class Model:
    """The judgement model at its edge: answers the first two requests with `replies` in turn, and the second reading
    by picking the proposed value that holds `picks` ("neither" when none does); records the requests."""

    def __init__(self, *replies, picks="-45"):
        self.replies = [reply if isinstance(reply, str) else json.dumps(reply) for reply in replies]
        self.picks = picks
        self.requests: list[str] = []

    def invoke(self, messages, **_):
        asked = "\n".join(str(m.content) for m in messages)
        self.requests.append(asked)
        if "two values are proposed" in asked:
            items = re.findall(r"^(\d+)\. The blank \S+: A is (.*?); B is (.*?)\.(?: A working given|$)", asked, re.M)
            return AIMessage(content=json.dumps({"answers": [
                {"item": int(n), "working": "", "answer": "A" if self.picks in a else "B" if self.picks in b
                 else "neither"} for n, a, b in items]}))
        return AIMessage(content=self.replies.pop(0) if self.replies else "{}")


def _marked(*texts, line=SPLIT_LINE):
    return {"expected": [{"line": line, "text": text, "test": TEST} for text in texts]}


def _worked(*values, rule=RULE):
    return {"blanks": [{"blank": n, "input": "cara 90 cabin | anna, ben", "value": value,
                        "working": "90 shared by anna and ben is 45 each", "brief_rule": rule}
                       for n, value in enumerate(values, 1)]}


def _lines(model, monkeypatch, tmp_path, suite_text=SPLIT_SUITE, brief=SPLIT_BRIEF):
    monkeypatch.setenv("EXPECTED_VALUES_WORKED_OUT_BLIND", "on")
    folder = tmp_path / "split" / "acceptance"
    folder.mkdir(parents=True, exist_ok=True)
    (tmp_path / ".project-directory").write_text("split\n")
    (folder / "cli.test.js").write_text(suite_text)
    return blind.worked_out_blind(tmp_path, brief, blind.ask_with(lambda: model))


FAILING = suite.AcceptanceResult(ran=True, exit_code=1, report=junit.Report(found=True, tests=[
    junit.TestResult(name=f"cli.test.js > {TEST}", outcome="failed", message="no product")]))


def _reviewed(tmp_path, monkeypatch, model, *, switch="on", rounds=1):
    monkeypatch.setenv("EXPECTED_VALUES_WORKED_OUT_BLIND", switch)
    monkeypatch.setenv("SUITE_JUDGED_AGAINST_THE_BRIEF", "off")
    suite.save_criteria(tmp_path, [Criterion("AC-3", "criterion AC-3", "brief")])
    return an_acceptance_review_measured(
        tmp_path, FAILING,
        files={"run.json": json.dumps({"command": ["run"], "report": "r.xml"}), "cli.test.js": SPLIT_SUITE},
        reviews=(SimpleNamespace(approved=True, findings=[]),),
        state={"document": SimpleNamespace(text=SPLIT_BRIEF), "acceptance_round": rounds},
        patches={"app.graph.context.a_model_to_call": lambda ctx, preferred=None: model})


def test_a_value_the_brief_alone_gives_otherwise_goes_back_before_the_lock_with_both_workings(tmp_path, monkeypatch):
    model = Model(_marked("'anna -30'", "'ben -30'"), _worked("'anna -45'", "'ben -45'"))

    update = _reviewed(tmp_path, monkeypatch, model)

    assert update["stage"] == "acceptance_author" and not suite.is_locked(tmp_path)
    sent = "\n".join(update["acceptance_feedback"])
    assert blind.HEADING in update["acceptance_feedback"]
    assert "'anna -30'" in sent and "'anna -45'" in sent  # the test's value and the one worked out
    assert "90 shared by anna and ben is 45 each" in sent and "assertSuccess(finished, ['anna -30'" in sent
    assert RULE in sent


def test_the_reader_that_works_the_value_out_never_sees_the_test_s_value(tmp_path, monkeypatch):
    model = Model(_marked("'anna -30'", "'ben -30'"), _worked("'anna -45'", "'ben -45'"))

    _lines(model, monkeypatch, tmp_path)

    marking, working, _ = model.requests
    assert "'anna -30'" in marking
    assert "-30" not in working
    assert "cara 90 cabin | anna, ben" in working and "the payer is one of them" in working


def test_with_the_switch_off_the_model_is_not_asked_and_the_suite_locks(tmp_path, monkeypatch):
    model = Model(_marked("'anna -30'"), _worked("'anna -45'"))

    _reviewed(tmp_path, monkeypatch, model, switch="off")

    assert suite.is_locked(tmp_path) and model.requests == []


def test_a_difference_still_open_at_the_lock_locks_its_test_contested(tmp_path, monkeypatch):
    model = Model(_marked("'anna -30'"), _worked("'anna -45'"))

    update = _reviewed(tmp_path, monkeypatch, model, rounds=9)

    assert suite.is_locked(tmp_path)
    assert any(blind.SAID in problem for problem in update["acceptance_open_problems"])
    assert "-45" in locked_test_judged_first.contested_at_the_lock(tmp_path, TEST)


def test_the_same_value_spelled_otherwise_is_no_difference(tmp_path, monkeypatch):
    model = Model(_marked("'anna -30'"), _worked("anna -30.00"))

    assert _lines(model, monkeypatch, tmp_path) == []


def test_a_value_the_second_reading_does_not_give_is_not_sent(tmp_path, monkeypatch):
    """Replayed on stored suites, the first reading guessed status codes the brief never gives."""
    model = Model(_marked("'anna -30'"), _worked("'anna -45'"), picks="no such value")

    assert _lines(model, monkeypatch, tmp_path) == []
    assert "A is 'anna -45'; B is 'anna -30'" in model.requests[-1] or "A is 'anna -30'; B is 'anna -45'" in \
        model.requests[-1]


def test_the_author_s_comments_are_left_out_of_what_the_value_is_worked_out_from():
    """Replayed on a stored suite, the reading copied "cara 90, anna -30, ben -30" from the comment above the call."""
    text = ("test('a payer outside the list', () => {\n  // cara pays 90 shared by anna and ben: anna -30\n"
            "  run('cara 90 cabin | anna, ben');\n});\n")

    assert "-30" not in blind.without_the_author_s_notes(text)
    assert "run('cara 90 cabin | anna, ben');" in blind.without_the_author_s_notes(text)


def test_a_value_using_words_neither_the_brief_nor_the_test_has_is_not_sent(tmp_path, monkeypatch):
    """The brief-only reader's false alarms came from a format or an interface it made up."""
    model = Model(_marked("'anna -30'"), _worked("'Balance for anna: -45 EUR'"))

    assert _lines(model, monkeypatch, tmp_path) == []


def test_a_value_whose_rule_is_not_the_brief_s_own_words_is_not_sent(tmp_path, monkeypatch):
    model = Model(_marked("'anna -30'"), _worked("'anna -45'", rule="the specification splits it between the named"))

    assert _lines(model, monkeypatch, tmp_path) == []


def test_the_brief_s_own_example_value_expected_for_another_input_is_still_questioned(tmp_path, monkeypatch):
    """Replayed on a stored suite: the brief says `mcmxciv` is 1994, and the test expected 1994 of `mMcMxCiV`."""
    brief = "`from_roman(text)` reads upper, lower or mixed case alike, so `mcmxciv` is 1994 too.\n"
    suite_text = 'def test_mixed():\n    assert from_roman("mMcMxCiV") == 1994\n'
    model = Model({"expected": [{"line": 2, "text": "1994", "test": "test_mixed"}]},
                  {"blanks": [{"blank": 1, "input": "mMcMxCiV", "working": "MMCMXCIV is 2994", "value": "2994",
                               "brief_rule": "reads upper, lower or mixed case alike"}]}, picks="2994")

    lines = _lines(model, monkeypatch, tmp_path, suite_text=suite_text, brief=brief)

    assert len(lines) == 1 and "expects 1994" in lines[0] and "gives 2994" in lines[0]


def test_an_unchanged_file_is_not_asked_about_twice(tmp_path, monkeypatch):
    model = Model(_marked("'anna -30'"), _worked("'anna -45'"))
    first = _lines(model, monkeypatch, tmp_path)

    again = _lines(model, monkeypatch, tmp_path)

    assert again == first and len(first) == 1 and len(model.requests) == 3


def test_a_statement_marked_as_an_expected_result_is_never_blanked():
    """Replayed on a stored suite, the first reading marked `assert result.isupper()` as a result."""
    text, slots = blind.blanked("assert result.isupper()\nassert to_roman(4) == 'IV'\n", [
        blind.Expected(line=1, text="assert result.isupper()"), blind.Expected(line=2, text="'IV'")])

    assert text == "assert result.isupper()\nassert to_roman(4) == ⟦1⟧" and [s.original for s in slots] == ["'IV'"]


def test_a_record_that_also_holds_code_has_each_value_inside_it_blanked():
    """Replayed on a stored suite: the record was left whole, and the name in it led the reading to the test's own
    wrong answer (a freed place given to a person who already had one)."""
    line = 'assert after["placed"] == [{"id": bo["id"], "name": "Bo AC9"}]'

    text, slots = blind.blanked(line, [blind.Expected(line=1, text='[{"id": bo["id"], "name": "Bo AC9"}]')])

    assert text == 'assert after["placed"] == [{"id": bo["id"], "name": ⟦1⟧}]'
    assert [slot.original for slot in slots] == ['"Bo AC9"']


def test_a_list_of_accepted_answers_and_a_value_checked_absent_are_never_blanked():
    """Replayed on stored suites: `[204, 404]` read as one answer was worked out as `[204]`, and names a loop asserts
    absent were read as output."""
    suite = ("expect([204, 404], 'gone').toContain(removed.status());\n"
             "for name in ('small.txt', 'b.png'):\n"
             "    assert name not in finished.stdout\n"
             "assert listed == ['a', 'b']\n")
    marks = [blind.Expected(line=1, text="[204, 404]"), blind.Expected(line=2, text="('small.txt', 'b.png')"),
             blind.Expected(line=4, text="['a', 'b']")]

    text, slots = blind.blanked(suite, marks)

    assert [slot.original for slot in slots] == ["['a', 'b']"]
    assert "[204, 404]" in text and "('small.txt', 'b.png')" in text


def test_a_key_marked_with_its_value_has_only_the_value_blanked():
    """Replayed on a stored suite: `"status": "waiting",` blanked whole was worked out as the record's name."""
    record = '    "name": "Bo Ray",\n    "status": "waiting",\n'

    text, slots = blind.blanked(record, [blind.Expected(line=2, text='"status": "waiting",')])

    assert text.splitlines()[1] == '    "status": ⟦1⟧,' and [slot.original for slot in slots] == ['"waiting"']


def test_a_value_written_as_a_sum_of_plain_values_is_that_value():
    """Replayed on stored suites: tests wrote `2 + 3` and `"X" + "IV"`, and the values worked out, 5 and "XIV", were
    sent back as differences."""
    assert blind.same("2 + 3", "5") and blind.same('"X" + "IV"', '"XIV"')
    assert not blind.same("1 + 4", "4")


def test_the_readers_are_told_what_to_mark_and_to_work_each_value_out_on_its_own():
    marking = blind.mark_request("t.py", SPLIT_SUITE)
    working = blind.derive_request(SPLIT_BRIEF, "t.py", SPLIT_SUITE, [1, 2])

    assert "Do not list inputs" in marking and "list the result alone" in marking
    assert "Never list a statement, a call or a name: only a value" in marking
    assert "An expected record or list counts value by value" in marking
    assert "also when the record runs over several lines" in marking
    assert "never take it from another line of the file, its comments or its names" in working
    assert "never assume two inputs give one result because the test groups them" in working
    assert "Read each input exactly as written, one character at a time" in working
    assert "write the changed form out and check it keeps every character of the input" in working
    assert "the value is null" in working and "Quote, word for word, the sentence of the brief" in working
    assert "copied exactly, with only the value changed: that form is the test's and is not in question" in working
    confirming = blind.confirm_request(SPLIT_BRIEF, "t.py", SPLIT_SUITE, [blind.Difference(
        "t.py", TEST, 7, "'anna -30'", "'anna -45'", "45 each", RULE, "")], {1: 1})
    assert "Work the result out yourself from the brief's own words" in confirming
    assert "check each of its steps against the brief and the input rather than trusting it" in confirming
    assert "A working given for" in confirming
    assert 'Answer "neither" when the brief\'s words do not decide the value' in confirming
    assert "the form is the test's and is not in question, only the value is, so judge the values alone" in confirming


def test_what_the_readers_and_the_writers_are_told_avoids_the_banned_words():
    difference = blind.Difference("cli.test.js", TEST, 6, "'anna -30'", "'anna -45'", "45 each", RULE, "x")
    told = [blind.SYSTEM_MARK, blind.SYSTEM_DERIVE, blind.SYSTEM_CONFIRM, blind.mark_request("t.py", "x = 1"),
            blind.derive_request("Brief.", "t.py", "x = ⟦1⟧", [1]),
            blind.confirm_request("Brief.", "t.py", "x = ⟦1⟧", [difference], {1: 1}), blind.HEADING,
            blind.line_for(difference).replace(TEST, "")]

    assert [text for text in told if BANNED.search(text)] == []
