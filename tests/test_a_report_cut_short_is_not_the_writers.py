"""A runner's report that lost tests from its end is the harness's to read again, not the suite's writers' (LF.2186).

Measured on a command-line program on Node 24: the acceptance file declared 33 plain top-level tests, and the report
the harness read held the first 20 of them - whole, its own `<!-- tests 20 -->` agreeing. `--test-force-exit` makes
each child process exit once its last test ends, before all of its results have reached the runner; the same file
reported 20 to 33 tests from run to run. The 13 it lost were named "written but the runner never ran it ... a test
written inside another test's body, or after a block left unclosed", the writers could find nothing to change, and the
run ended not deliverable after five rounds over a suite that was right.

Two answers. The pack's acceptance run keeps every file in the runner's own process, so nothing is lost on the way.
And a test missing only from the end of a file whose earlier tests ran, written at the file's top level, is not taken
for one the runner never collects: a test inside another's body, or after a block left unclosed, still is.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from app.acceptance import junit, sprint_scope, suite
from app.analysis.syntax_balance import outside_every_bracket
from app.stacks import pack_named

CAPTURED = Path(__file__).parent / "captured" / "node-24-test-force-exit-cuts-a-file-s-report"


def _workspace(root: Path) -> None:
    (root / ".project-directory").write_text("hours\n")
    target = root / "hours" / "acceptance" / "hours.test.js"
    target.parent.mkdir(parents=True)
    shutil.copyfile(CAPTURED / "hours.test.js.txt", target)


def _measured(report: junit.Report) -> suite.AcceptanceResult:
    return suite.AcceptanceResult(ran=True, exit_code=1, command="npm run test:acceptance", report=report)


def test_the_real_report_holds_the_twenty_tests_node_counted() -> None:
    report = junit.read(CAPTURED / "acceptance.xml")

    assert (len(report.tests), report.counted) == (20, 20)


def test_tests_lost_from_the_end_of_the_real_report_are_not_sent_to_the_writers(tmp_path, monkeypatch) -> None:
    _workspace(tmp_path)
    monkeypatch.setattr(sprint_scope, "not_yet_due", lambda root: [])

    missing = suite.tests_the_runner_never_ran(tmp_path, _measured(junit.read(CAPTURED / "acceptance.xml")))

    assert missing == []


def test_a_report_counting_more_tests_than_it_holds_was_read_in_part(tmp_path, monkeypatch) -> None:
    """Missing from the middle too: the runner's own total says the report holds more than was read."""
    _workspace(tmp_path)
    monkeypatch.setattr(sprint_scope, "not_yet_due", lambda root: [])
    read = junit.read(CAPTURED / "acceptance.xml").tests
    held = junit.Report(found=True, tests=[*read[:5], *read[6:]], counted=33)

    assert suite.tests_the_runner_never_ran(tmp_path, _measured(held)) == []


def test_a_test_missing_between_two_that_ran_is_still_the_writers(tmp_path, monkeypatch) -> None:
    """Nothing says the report was cut: the runner skipped one test in the middle of a file it ran."""
    _workspace(tmp_path)
    monkeypatch.setattr(sprint_scope, "not_yet_due", lambda root: [])
    read = junit.read(CAPTURED / "acceptance.xml").tests

    (missing,) = suite.tests_the_runner_never_ran(tmp_path, _measured(junit.Report(found=True, tests=[*read[:5], *read[6:]])))

    assert "[AC-2] the brief" in missing and "never ran it" in missing


def test_a_test_left_inside_an_unclosed_one_at_the_file_s_end_is_still_the_writers(tmp_path, monkeypatch) -> None:
    (tmp_path / ".project-directory").write_text("notes\n")
    path = tmp_path / "notes" / "acceptance" / "notes.test.js"
    path.parent.mkdir(parents=True)
    path.write_text("import { test } from 'node:test';\n"
                    "test('[AC-1] adds a note', () => {\n"
                    "  assert.match(out, /^\\s*\\{/);\n"
                    "test('[AC-2] edits a note', () => {});\n"
                    "});\n")
    monkeypatch.setattr(sprint_scope, "not_yet_due", lambda root: [])

    (missing,) = suite.tests_the_runner_never_ran(
        tmp_path, _measured(junit.Report(found=True, tests=[junit.TestResult(name="[AC-1] adds a note")])))

    assert "[AC-2] edits a note" in missing and "inside another test's body" in missing


@pytest.mark.parametrize("source,top_level", [
    ("test('a', () => { assert.doesNotMatch(x, /^\\s*\\{/); });\ntest('b', () => {});\n", True),
    ("test('a', () => { const s = `${ {a: 1}.a } }`; });\ntest('b', () => {});\n", True),
    ("test('a', () => { const half = n / 2; const t = n / 3; });\ntest('b', () => {});\n", True),
    ("describe('d', () => {\ntest('a', () => {});\ntest('b', () => {});\n});\n", False),
    ("test('a', () => {\ntest('b', () => {});\n});\n", False),
    ("// test('a', () => {\ntest('b', () => {});\n", True),
])
def test_a_second_test_reads_as_top_level_only_outside_every_bracket(source, top_level) -> None:
    second = source.rindex("test('b'")

    assert (second in outside_every_bracket(source, [second])) is top_level


def _node_major() -> int:
    node = shutil.which("node")
    if not node:
        return 0
    try:
        return int(subprocess.run([node, "--version"], capture_output=True, text=True).stdout.lstrip("v").split(".")[0])
    except (OSError, ValueError):
        return 0


#: Fast tests in three files: the shape whose results the force-exited children lost most often (all 300 in 1 of 15).
_MANY_FAST_TESTS = "import { test } from 'node:test';\n" + "".join(
    f"test('[AC-{n % 9 + 1}] case {n}', () => {{}});\n" for n in range(100))


@pytest.mark.skipif(_node_major() < 24, reason="the pack's runner is Node 24")
def test_the_node_programs_acceptance_run_reports_every_test_it_runs(tmp_path) -> None:
    manifest = re.sub(r"\{\{\w+\}\}", "p", pack_named("node-cli").files["package.json"])
    script = json.loads(manifest)["scripts"]["test:acceptance"]
    (tmp_path / "package.json").write_text('{"type": "module"}', encoding="utf-8")
    (tmp_path / "acceptance").mkdir()
    for name in ("a", "b", "c"):
        (tmp_path / "acceptance" / f"{name}.test.js").write_text(_MANY_FAST_TESTS, encoding="utf-8")

    counts = []
    for _ in range(4):
        subprocess.run(["sh", "-c", script], cwd=tmp_path, capture_output=True, text=True, timeout=60)
        counts.append(len(junit.read(tmp_path / "test-results" / "acceptance.xml").tests))

    assert counts == [300, 300, 300, 300]
