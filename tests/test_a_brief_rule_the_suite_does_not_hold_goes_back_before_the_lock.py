"""A behaviour the brief states, held wrongly or not at all by the suite, goes back to its writers before the lock.

Measured on six runs of three families, the brief and suite texts below taken from them:
- a library's suite asserted `slugify("ABC 123") == "abc123"`, the specification's example, while the brief says each
  run of any other characters becomes a single hyphen; a fixer later bent the product to the wrong locked test;
- a parser's brief allows small differences in spacing; the locked tests spaced the `;` and the hyphen of a day range
  but not the hyphen between two times nor the comma between two intervals (the specification's grammar allowed no
  space there, and the suite's writers dropped such a case when a stand-in built from the specification refused it),
  and the product refused `sat  10:00 - 14:00`;
- a page's brief says entries are still there after closing the browser and opening the page again; the locked test
  reloaded the page, the QA lead named that at its last round, the suite was locked with it "still open", and the
  product kept its entries in per-tab storage.
The judgement model is the edge stood in for (`SUITE_JUDGED_AGAINST_THE_BRIEF`).
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage

from app.acceptance import junit, suite
from app.acceptance.criteria import Criterion
from app.acceptance import suite_against_the_brief as against
from workflow_nodes import an_acceptance_review_measured

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

SLUG_BRIEF = """# Product Brief: Text Toolkit Library

## Interface
- A Python package named `textkit`, used as `import textkit`.
- `textkit.slugify(text)` returns the text's letters and digits in lower case, with each run of any other characters \
turned into a single hyphen and no hyphen at either end: `slugify("Hello, World!")` is `"hello-world"`.
- `textkit.word_count(text)` returns the number of words, a word being a run of characters that are not whitespace: \
`word_count("a  b\\nc")` is 3 and `word_count("")` is 0.
"""

SLUG_SUITE = '''import pytest
import textkit


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Hello, World!", "hello-world"),
        # A run of several separators collapses to a single hyphen.
        ("Hello --- World", "hello-world"),
        # Letters of any case and digits are kept, lower-cased.
        ("ABC 123", "abc123"),
    ],
)
def test_ac1_ac6_slugify_documented_example_and_edge_cases(text, expected):
    assert textkit.slugify(text) == expected
'''

HOURS_BRIEF = """# Opening hours

I give it a shop's week written the way it hangs on our door, for example `Mon-Fri 09:00-17:30; Sat 10:00-14:00`, and
a date and time, and it tells me whether the shop is open at that moment. People type these by
hand, so allow small differences in spacing and capital letters, and hours like `9:00`.
"""

#: The second run's spacing tests, as locked: the `;` and the day range's hyphen are spaced, the hours' hyphen never.
HOURS_SUITE = '''    def test_ac05_extra_spacing(self):
        # AC-5: extra spaces, and a space before the `;`, change nothing - the
        # hand-typed week parses to the canonical schedule, not a different one.
        self.assertEqual(
            self.openhours.parse_week("  Mon-Fri   09:00-17:30 ;  Sat 10:00-14:00  "),
            self.canonical(),
        )

    def test_ac05_spaces_around_the_range_hyphen(self):
        # AC-5: a range written `MONDAY - FRIDAY` is the same range as `Mon-Fri`.
        self.assertEqual(
            self.openhours.parse_week("MONDAY - FRIDAY 09:00-17:30; SATURDAY 10:00-14:00"),
            self.canonical(),
        )
'''

REOPEN_BRIEF = """# Days until

The numbers have to be right on whatever day we open the page, not the day we added the entry. Everything should still
be there when we close the browser and open the page again on the same computer; there is no server, the page keeps it
itself. An entry needs a name and a date, so don't add one without both.
"""

REOPEN_SUITE = '''import { test, expect } from '@playwright/test';

test('[AC-5] entries are present after closing and reopening the browser', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Name').fill('Grandma visits');
  await page.getByLabel('Date').fill('2026-12-25');
  await page.getByLabel('Date').press('Enter');
  await page.reload();
  await expect(page.getByRole('listitem').filter({ hasText: 'Grandma visits' })).toBeVisible();
});
'''

#: The QA lead's finding at its last round, as it was locked "still open".
RELOAD_FINDING = ("AC-5: persistence.spec.js simulates 'closing and reopening the browser' with page.reload(). A "
                  "reload keeps the tab's sessionStorage alive, so a product that stores entries in sessionStorage "
                  "(which dies when the browser closes, so it does not meet 'entries are present after closing and "
                  "reopening the browser') passes this test.")

SLUG_VERDICT = {"contradictions": [{
    "test": "test_ac1_ac6_slugify_documented_example_and_edge_cases",
    "asserted": '("ABC 123", "abc123")', "result": '"abc123"',
    "brief_rule": "each run of any other characters turned into a single hyphen", "brief_result": '"abc-123"'}],
    "unpinned": []}
HOURS_VERDICT = {"contradictions": [], "unpinned": [{
    "brief_rule": "allow small differences in spacing and capital letters", "kind": "tolerance",
    "cases": "spaces around the hyphen between the opening and closing times, as in `sat  10:00 - 14:00`, and "
             "around the comma between two intervals",
    "how": "assert `Sat 10:00 - 14:00` gives the same answers as `Sat 10:00-14:00`", "open_finding": None}]}
REOPEN_VERDICT = {"contradictions": [], "unpinned": [{
    "brief_rule": "Everything should still be there when we close the browser and open the page again on the same "
                  "computer", "kind": "persistence",
    "cases": "a product that keeps entries only for the open tab passes a reload",
    "how": "close the page and open a new page in the same browser context, then look for the entries",
    "open_finding": 1}]}

FAILING = suite.AcceptanceResult(ran=True, exit_code=1, report=junit.Report(found=True, tests=[
    junit.TestResult(name="acceptance.test_slug.test_ac1_ac6_slugify_documented_example_and_edge_cases",
                     outcome="failed", message="no product")]))
REOPEN_FAILING = suite.AcceptanceResult(ran=True, exit_code=1, report=junit.Report(found=True, tests=[
    junit.TestResult(name="persistence.spec.js > [AC-5] entries are present after closing and reopening the browser",
                     outcome="failed", message="no product")]))


class Model:
    """The judgement model at its edge: replies with `reply` to each request, which it records."""

    def __init__(self, reply):
        self.reply = reply if isinstance(reply, str) else json.dumps(reply)
        self.requests: list[str] = []

    def invoke(self, messages, **_):
        self.requests.append("\n".join(str(m.content) for m in messages))
        return AIMessage(content=self.reply)


def _reviewed(tmp_path, monkeypatch, model, *, brief=SLUG_BRIEF, files=None, review=None, rounds=1, switch="on",
              criteria=("AC-1", "AC-6"), measured=FAILING):
    monkeypatch.setenv("SUITE_JUDGED_AGAINST_THE_BRIEF", switch)
    files = files or {"test_slug.py": SLUG_SUITE}
    (tmp_path / ".project-directory").write_text("notes\n")
    suite.save_criteria(tmp_path, [Criterion(cid, f"criterion {cid}", "brief") for cid in criteria])
    return an_acceptance_review_measured(
        tmp_path, measured,
        files={"run.json": json.dumps({"command": ["run"], "report": "r.xml"}), **files},
        reviews=(review or SimpleNamespace(approved=True, findings=[]),),
        state={"document": SimpleNamespace(text=brief), "acceptance_round": rounds},
        patches={"app.graph.context.a_model_to_call": lambda ctx, preferred=None: model})


def test_a_result_the_brief_s_rule_contradicts_goes_back_before_the_lock(tmp_path, monkeypatch):
    update = _reviewed(tmp_path, monkeypatch, Model(SLUG_VERDICT))

    assert update["stage"] == "acceptance_author"
    assert not suite.is_locked(tmp_path)
    sent = "\n".join(update["acceptance_feedback"])
    assert '("ABC 123", "abc123")' in sent and "abc-123" in sent
    assert "each run of any other characters turned into a single hyphen" in sent


def test_a_reload_named_open_by_the_qa_lead_at_its_last_round_goes_back_instead_of_locking(tmp_path, monkeypatch):
    review = SimpleNamespace(approved=False, findings=[_Finding(RELOAD_FINDING, "major")])

    update = _reviewed(tmp_path, monkeypatch, Model(REOPEN_VERDICT), brief=REOPEN_BRIEF,
                       files={"persistence.spec.js": REOPEN_SUITE}, review=review, rounds=3, criteria=("AC-5",),
                       measured=REOPEN_FAILING)

    assert update["stage"] == "acceptance_author"
    sent = "\n".join(update["acceptance_feedback"])
    assert "close the browser and open the page again" in sent
    assert "sessionStorage" in sent  # the QA lead's own finding goes with it


class _Finding:
    def __init__(self, text, severity):
        self.text, self.severity = text, severity

    def __str__(self):
        return self.text


PORT_FINDING = "No test starts the service with PORT set, so a start command that ignores PORT passes every test."


@pytest.mark.parametrize("severity, goes", [("critical", True), ("major", True), ("minor", False),
                                            ("suggestion", False)])
def test_a_send_back_after_the_review_s_last_round_carries_the_reviewer_s_findings_that_gate(
        tmp_path, monkeypatch, severity, goes):
    """Measured on a web run: rounds past the review's limit sent the writers only the lines read against the brief,
    so the QA lead's major finding, raised at two reviews, never reached them and the suite locked without its test."""
    review = SimpleNamespace(approved=False, findings=[_Finding(PORT_FINDING, severity)])

    update = _reviewed(tmp_path, monkeypatch, Model(SLUG_VERDICT), review=review, rounds=3)

    assert update["stage"] == "acceptance_author"
    assert (PORT_FINDING in update["acceptance_feedback"]) is goes


def test_with_no_round_left_the_line_is_locked_open_as_before(tmp_path, monkeypatch):
    update = _reviewed(tmp_path, monkeypatch, Model(SLUG_VERDICT), rounds=5)

    assert suite.is_locked(tmp_path)
    assert any("abc123" in problem for problem in update["acceptance_open_problems"])


def test_with_the_switch_off_the_model_is_not_asked_and_the_suite_locks(tmp_path, monkeypatch):
    model = Model(SLUG_VERDICT)

    _reviewed(tmp_path, monkeypatch, model, switch="off")

    assert suite.is_locked(tmp_path) and model.requests == []


def test_the_model_is_asked_with_the_brief_the_suite_and_the_findings_left_open(tmp_path, monkeypatch):
    model = Model({"contradictions": [], "unpinned": []})
    monkeypatch.setenv("SUITE_JUDGED_AGAINST_THE_BRIEF", "on")

    against.read_against_the_brief(tmp_path, REOPEN_BRIEF, [RELOAD_FINDING], against.judge_with(lambda: model),
                                   suite_text=REOPEN_SUITE)

    assert len(model.requests) == 1
    asked = model.requests[0]
    assert "close the browser and open the page again" in asked and "page.reload()" in asked
    assert "1. AC-5: persistence.spec.js" in asked


def test_an_unchanged_suite_is_not_asked_about_twice(tmp_path, monkeypatch):
    model = Model(SLUG_VERDICT)
    monkeypatch.setenv("SUITE_JUDGED_AGAINST_THE_BRIEF", "on")
    judge = against.judge_with(lambda: model)
    first = against.read_against_the_brief(tmp_path, SLUG_BRIEF, [], judge, suite_text=SLUG_SUITE)

    again = against.read_against_the_brief(tmp_path, SLUG_BRIEF, [], judge, suite_text=SLUG_SUITE)

    assert again == first and len(first) == 1 and len(model.requests) == 1


def test_a_spacing_rule_with_a_separator_no_test_spaces_is_sent_with_the_case_named():
    lines = against.lines_from(against.Verdict.model_validate(HOURS_VERDICT), HOURS_BRIEF, HOURS_SUITE)

    assert len(lines) == 1
    assert "allow small differences in spacing and capital letters" in lines[0]
    assert "10:00 - 14:00" in lines[0]
    # The writers dropped such a case once because a stand-in built from the specification refused it.
    assert "stand-in" in lines[0] and "the brief decides" in lines[0]


def test_the_model_is_told_every_separator_of_the_form_is_a_case_of_a_spacing_rule():
    asked = against.request(HOURS_BRIEF, HOURS_SUITE)

    assert "spaces around each separator of the form" in asked
    assert "spaces some separators and not others does not hold a spacing rule" in asked
    assert "the brief decides" in asked


@pytest.mark.parametrize("change", [
    # The brief gives the result itself: its own example is not contradicted.
    {"result": '"hello-world"', "asserted": '("Hello, World!", "hello-world")'},
    # The quoted rule is not the brief's.
    {"brief_rule": "letters and digits are kept and everything else is dropped"},
    # The suite never writes the result named.
    {"result": '"abc_123"'},
    # The brief's result is the test's.
    {"brief_result": '"abc123"'},
])
def test_a_contradiction_the_texts_do_not_bear_out_is_not_sent(change):
    verdict = against.Verdict.model_validate({"contradictions": [{**SLUG_VERDICT["contradictions"][0], **change}]})

    assert against.lines_from(verdict, SLUG_BRIEF, SLUG_SUITE) == []


@pytest.mark.parametrize("change", [
    {"brief_rule": "entries are kept forever in the cloud"},
    {"kind": "performance"},
    {"cases": ""},
])
def test_a_rule_the_texts_do_not_bear_out_is_not_sent(change):
    verdict = against.Verdict.model_validate({"unpinned": [{**REOPEN_VERDICT["unpinned"][0], **change}]})

    assert against.lines_from(verdict, REOPEN_BRIEF, REOPEN_SUITE, [RELOAD_FINDING]) == []


#: A brief whose rule is split over two sentences: what a function does, and what one of its words means.
LABEL_BRIEF = """# Labels

- `shapes.label(text)` capitalises the first letter of every word and leaves every other character as it was.
- In this library a word is a run of characters between separators, and a separator is a space, a comma or a hyphen.
"""
LABEL_SUITE = '''def test_label_keeps_the_rest():
    assert shapes.label("one-two") == "One-two"
'''


def _label_verdict(brief_rule):
    return against.Verdict.model_validate({"contradictions": [{
        "test": "test_label_keeps_the_rest", "asserted": 'shapes.label("one-two") == "One-two"',
        "result": '"One-two"', "brief_rule": brief_rule, "brief_result": '"One-Two"'}]})


def test_a_rule_quoted_as_two_of_the_brief_s_sentences_joined_by_the_reply_s_words_is_sent():
    """Measured: the one verdict that named a lost edge quoted its rule as two of the brief's sentences joined by its
    own words ('"..." with the brief's own definition of a word: "..."'), the brief held no such single quote, and the
    line was dropped twice; the product shipped the locked wrong result and lost the hidden test, silently."""
    verdict = _label_verdict(
        '"shapes.label(text) capitalises the first letter of every word and leaves every other character as it was." '
        'read with the brief\'s own meaning of a word: "a word is a run of characters between separators, and a '
        'separator is a space, a comma or a hyphen"')

    lines = against.lines_from(verdict, LABEL_BRIEF, LABEL_SUITE)

    assert len(lines) == 1
    assert '"One-two"' in lines[0] and '"One-Two"' in lines[0]
    # The line quotes the brief's own words only, never the reply's joining words.
    assert "capitalises the first letter of every word and leaves every other character as it was" in lines[0]
    assert "a separator is a space, a comma or a hyphen" in lines[0]
    assert "own meaning" not in lines[0]


def test_a_rule_mostly_in_the_reply_s_own_words_is_still_not_the_brief_s():
    verdict = _label_verdict('only a space starts a new word, and a hyphen never does, so "every word" here means '
                             'each piece between spaces as the specification defines it')

    assert against.lines_from(verdict, LABEL_BRIEF, LABEL_SUITE) == []


def test_what_the_model_and_the_writers_are_told_avoids_the_banned_words():
    told = "\n".join([
        against.SYSTEM, against.HEADING, against.request(SLUG_BRIEF, "suite", ["a finding"]),
        *against.lines_from(against.Verdict.model_validate(SLUG_VERDICT), SLUG_BRIEF, SLUG_SUITE),
        *against.lines_from(against.Verdict.model_validate(HOURS_VERDICT), HOURS_BRIEF, "suite"),
    ])

    assert not BANNED.search(told)
