"""A locked test the runner never collects is the suite's to fix; one the harness left out on purpose is not.

One run's suite left a test unclosed, so the next two - its only tests of two
criteria - were written inside its body. Counted from the text, all three
were there and the suite was locked. Playwright never registered the inner
two, so their criteria read "untested", and failed the outer one with "did not
expect test() to be called here". Round after round these went to the
product's fixers, who cannot change the suite.

Another run's sprint was filtered to the criteria it delivers; two tests of a later sprint's criterion, written
(rightly) in the same file and deselected, were named as lost, and five rounds of the suite's writers followed.
"""

from __future__ import annotations

from pathlib import Path

from app.acceptance import junit, sprint_scope, suite
from app.acceptance.criteria import number
from app.stacks import contract, pack_named

BRIEF = "# Brief\n## Features\n- Add a note\n- Delete a note\n- Edit a note\n"

NESTED = """test('[AC-1] adds a note', async ({ page }) => {
  await page.goto('/');
});

test('[AC-2] deletes a note', async ({ page }) => {
  await page.goto('/');

test('[AC-3] edits a note', async ({ page }) => {
  await page.goto('/');
});
});
"""
CLOSED = "".join(f"test('[AC-{n}] {title}', async ({{ page }}) => {{\n  await page.goto('/');\n}});\n\n"
                 for n, title in ((1, "adds a note"), (2, "deletes a note"), (3, "edits a note")))


def _suite(root: Path, spec: str = NESTED, name: str = "notes.spec.js") -> None:
    (root / ".project-directory").write_text("notes\n")
    suite.save_criteria(root, number(BRIEF))
    path = root / "notes" / "acceptance" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(spec)


def _ran(*tests: junit.TestResult) -> suite.AcceptanceResult:
    return suite.AcceptanceResult(ran=True, exit_code=1, command="npm run test:acceptance",
                                  report=junit.Report(found=True, tests=list(tests)))


NESTED_RUN = (junit.TestResult(name="[AC-1] adds a note"),
              junit.TestResult(name="Notes › [AC-2] deletes a note", outcome="failed",
                               message="Error: Playwright Test did not expect test() to be called here."))


def test_a_test_written_inside_another_is_named(tmp_path) -> None:
    _suite(tmp_path)

    missing = suite.tests_the_runner_never_ran(tmp_path, _ran(*NESTED_RUN))

    assert len(missing) == 1 and "[AC-3] edits a note" in missing[0]
    assert "never ran it" in missing[0]


def test_a_suite_whose_every_test_ran_has_nothing_to_say(tmp_path) -> None:
    _suite(tmp_path)
    result = _ran(*(junit.TestResult(name=n) for n in
                    ("[AC-1] adds a note", "[AC-2] deletes a note", "[AC-3] edits a note")))

    assert suite.tests_the_runner_never_ran(tmp_path, result) == []


def test_a_suite_that_did_not_run_says_nothing_here(tmp_path) -> None:
    """That is `run`'s own problem to report, not one test's."""
    _suite(tmp_path)

    assert suite.tests_the_runner_never_ran(tmp_path, suite.AcceptanceResult(ran=False)) == []


def test_a_title_with_an_escaped_quote_is_found_in_the_report(tmp_path) -> None:
    """The text reader stops at `\\'`; one stored suite's `a task\\'s state` read as `a task\\`."""
    _suite(tmp_path, "test('[AC-1] keeps a note\\'s text', async ({ page }) => {});\n")

    result = _ran(junit.TestResult(name="[AC-1] keeps a note's text"))

    assert suite.tests_the_runner_never_ran(tmp_path, result) == []


def test_a_title_with_double_quotes_in_a_report_that_escapes_twice_is_found(tmp_path) -> None:
    """Measured: Node's JUnit reporter wrote `"` in a title as `&amp;quot;`, so the parsed name kept `&quot;` and two
    tests that ran were named "never ran" for five rounds; the run failed with a suite that "proved nothing"."""
    _suite(tmp_path, "test('[AC-1] shares a \"| a, b\" payment', () => {});\n"
                     "test('[AC-2] keeps <b> & \"c\"', () => {});\n")
    report = junit.parse(
        '<?xml version="1.0" encoding="utf-8"?>\n<testsuites>\n'
        '\t<testcase name="[AC-1] shares a &amp;quot;| a, b&amp;quot; payment" time="0.01" classname="test"/>\n'
        '\t<testcase name="[AC-2] keeps &amp;lt;b&amp;gt; &amp;amp; &amp;quot;c&amp;quot;" time="0.01" classname="test"/>\n'
        '</testsuites>\n<!-- tests 2 -->\n')
    result = suite.AcceptanceResult(ran=True, exit_code=0, command="npm run test:acceptance", report=report)

    assert suite.tests_the_runner_never_ran(tmp_path, result) == []
    assert [test.name for test in report.tests] == ['[AC-1] shares a "| a, b" payment', '[AC-2] keeps <b> & "c"']


def test_a_report_escaped_once_keeps_its_titles_as_written() -> None:
    report = junit.parse('<testsuites><testcase name="[AC-1] a &quot;quoted&quot; &amp; plain title"/></testsuites>')

    assert [test.name for test in report.tests] == ['[AC-1] a "quoted" & plain title']


def test_a_file_the_runner_does_not_collect_is_named_as_the_reason(tmp_path) -> None:
    """Measured: a TypeScript service's QA wrote `api.spec.ts` where the runner collects `*.spec.js`; four rounds said
    only "make it a test of its own", the model kept the file, and the run failed with a suite that proved nothing."""
    _suite(tmp_path, "test('[AC-1] adds a note', async ({ request }) => {});\n", name="api.spec.ts")
    contract.write(tmp_path, pack_named("node-hono-api"), "notes", "Notes")

    missing = suite.tests_the_runner_never_ran(tmp_path, _ran(junit.TestResult(name="[AC-2] other")))

    assert len(missing) == 1
    assert "`api.spec.ts` does not match" in missing[0] and "`*.spec.js`" in missing[0]
    assert "inside another test's body" not in missing[0]


def test_a_file_the_runner_does_collect_keeps_the_general_advice(tmp_path) -> None:
    _suite(tmp_path)
    contract.write(tmp_path, pack_named("node-hono-api"), "notes", "Notes")

    missing = suite.tests_the_runner_never_ran(tmp_path, _ran(*NESTED_RUN))

    assert len(missing) == 1 and "inside another test's body" in missing[0] and "does not match" not in missing[0]


def test_a_test_of_a_later_sprint_s_criterion_is_not_reported_as_never_run(tmp_path, monkeypatch) -> None:
    _suite(tmp_path, CLOSED)
    monkeypatch.setattr(sprint_scope, "not_yet_due", lambda root: ["AC-3"])

    assert suite.tests_the_runner_never_ran(tmp_path, _ran(*NESTED_RUN[:1], junit.TestResult(
        name="[AC-2] deletes a note"))) == []


def test_a_due_test_missing_from_the_report_is_still_named(tmp_path, monkeypatch) -> None:
    """Missing between two that ran: a test lost only from a file's end is the report's (LF.2186)."""
    _suite(tmp_path, CLOSED)
    monkeypatch.setattr(sprint_scope, "not_yet_due", lambda root: [])

    (missing,) = suite.tests_the_runner_never_ran(tmp_path, _ran(*NESTED_RUN[:1], junit.TestResult(
        name="[AC-3] edits a note")))

    assert "[AC-2] deletes a note" in missing and "never ran it" in missing
