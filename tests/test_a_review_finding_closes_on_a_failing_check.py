"""A gating review finding closes on a check (plan item 3, arm C; `REVIEW_FINDINGS_JUDGED_BY_THEIR_CHECKS`, LF.2348,
LF.2442-LF.2445; the old name `FINDINGS_CLOSE_ON_A_FAILING_CHECK` turns it and the work-order proofs on).

Measured over a week of runs: 1,695 defects raised, 42% fixed, 55% left open, 167 fixes put back, 14% of fix-stage
minutes ending in a fix; findings against rules the specification invented held sprints while the product was fine.
With the switch on, a blocking or major finding of the code or milestone review carries a check the harness runs once;
one whose check does not fail now, cannot run, or that gives none, is a note; the check is run before its quote is
judged, and one that fails but quotes none of the brief, the numbered criteria and the interface is a note with what
it showed. A blocking finding that quotes the product's code and a numbered criterion is never a note. A defect
raised from a failing check is shown it first, closes when it passes, and fix rounds stop when two in a row change no
test's or check's state. The model is stubbed at its edge; the sandbox is a recording spy; the workspace
is a real temporary folder.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from app.agents.finding_check import FindingCheck
from app.agents.finding_check import MilestoneReviewFinding as CheckedFinding
from app.agents.finding_check import MilestoneReviewOutput as CheckedReview
from app.agents.milestone_reviewer import MilestoneReviewFinding, MilestoneReviewOutput
from app.graph import findings_on_a_check as arm
from app.graph.workflow import start_workflow
from test_graph_routing import (  # noqa: F401 - `agents` is a fixture
    ScriptedAgents,
    _document,
    _graph,
    _milestone,
    _milestone_review,
    _repository,
    _script_through_architecture,
    _approved_review,
    _security_review,
    _specialist,
    _sprint_plan,
    agents,
    responds_with,
)
from workflow_nodes import a_test_round, reported

SWITCH = "REVIEW_FINDINGS_JUDGED_BY_THEIR_CHECKS"
ORDERS_SWITCH = "WORK_ORDERS_PROVED_BEFORE_THE_REVIEW"
OLD_SWITCH = "FINDINGS_CLOSE_ON_A_FAILING_CHECK"
BRIEF = "Notes are kept between runs. Listing the notes with --json prints them as a JSON array."
BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


@pytest.fixture
def switched_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(SWITCH, "on")


class Sandbox:
    """A recording stand-in for the sandbox: every argv it is asked to run, and one fixed answer."""

    def __init__(self, **answer: Any) -> None:
        self.answer = answer
        self.ran: list[list[str]] = []

    def __call__(self, argv: Any, category: str, working_directory: str) -> dict[str, Any]:  # noqa: ARG002
        self.ran.append(list(argv))
        return dict(self.answer)


def _check(**fields: Any) -> FindingCheck:
    return FindingCheck(**{"kind": "command", "command": "notes list --json", "expect_exit": 0, "expect_output": "[",
                           "quote": "Listing the notes with --json prints them as a JSON array", **fields})


def _state(root: Path) -> dict[str, Any]:
    return {"repository": SimpleNamespace(root_path=str(root)), "document": SimpleNamespace(text=BRIEF),
            "current_sprint_index": 0, "test_round": 1}


def _review(*findings: Any) -> CheckedReview:
    return CheckedReview(status="changes_required", findings=list(findings), acceptance_evidence="read",
                         documentation_reviewed=True, tests_reviewed=True)


def _finding(check: FindingCheck | None, severity: str = "major") -> CheckedFinding:
    return CheckedFinding(severity=severity, category="correctness", description="The list prints nothing as JSON.",
                          required_remediation="Print the notes as a JSON array.", check=check)


# --- rule 1: a finding with no failing check is a note -------------------------------------------------------------

def test_a_milestone_finding_with_no_check_is_a_note_and_does_not_send_the_sprint_back(
    agents: ScriptedAgents, tmp_path: Any, switched_on: None,
) -> None:
    """The old code sent the sprint back to the lead over a major finding nothing could run."""
    _script_through_architecture(agents, _approved_review())
    agents.script("scrum_master", [responds_with(_sprint_plan())])
    agents.script("technical_lead", [responds_with(_milestone("testing")), responds_with(_milestone("testing"))])
    agents.script("specialist_testing", [responds_with(_specialist()) for _ in range(4)])
    agents.script("security_reviewer", [responds_with(_security_review()) for _ in range(2)])
    unchecked = MilestoneReviewOutput(
        status="changes_required",
        findings=[MilestoneReviewFinding(severity="major", category="correctness",
                                         description="The error catalogue wording differs from the house style.",
                                         required_remediation="Reword every error message.")],
        acceptance_evidence="read", documentation_reviewed=True, tests_reviewed=True,
    )
    agents.script("milestone_reviewer", [responds_with(unchecked), responds_with(_milestone_review())])

    state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-unchecked-finding")

    assert state["stage"] == "complete", state.get("error")
    assert state.get("milestone_revision_count", 0) == 0
    assert "Reword every error message." not in agents.last_request_text("technical_lead")
    kept = state["milestone_review"].findings[0]
    assert kept.severity == "minor" and arm.NO_CHECK in kept.description
    assert type(state["milestone_review"]) is MilestoneReviewOutput


def test_a_finding_whose_check_fails_now_keeps_its_severity_and_starts_from_its_check(
    tmp_path: Path, switched_on: None,
) -> None:
    sandbox = Sandbox(returncode=0, stdout="", stderr="")

    judged = arm.milestone_findings_judged(_review(_finding(_check())), _state(tmp_path), str(tmp_path), 1,
                                           runner=sandbox)

    finding = judged.findings[0]
    assert finding.severity == "major"
    assert finding.required_remediation.startswith("Start from this check")
    assert "`notes list --json`" in finding.required_remediation
    assert sandbox.ran == [["notes", "list", "--json"]]
    assert type(judged) is MilestoneReviewOutput and "check" not in type(judged).model_fields


@pytest.mark.parametrize(("answer", "reason"), [
    ({"returncode": 0, "stdout": "[]", "stderr": ""}, arm.PASSES_NOW),
    ({"returncode": 127, "stdout": "", "stderr": "notes: command not found"}, arm.CANNOT_RUN),
    ({"error": "the sandbox refused the program"}, arm.CANNOT_RUN),
])
def test_a_finding_whose_check_does_not_fail_now_is_a_note_with_its_reason(
    tmp_path: Path, switched_on: None, answer: dict[str, Any], reason: str,
) -> None:
    judged = arm.milestone_findings_judged(_review(_finding(_check())), _state(tmp_path), str(tmp_path), 1,
                                           runner=Sandbox(**answer))

    assert judged.findings[0].severity == "minor"
    assert reason in judged.findings[0].description


def test_a_check_that_quotes_a_rule_no_source_states_is_run_and_stays_a_note_with_what_it_showed(
    tmp_path: Path, switched_on: None,
) -> None:
    """Measured: a finding held a sprint over a "forbidden" route the specification made up, so a check that quotes no
    source stays a note. But 23 of 51 judged findings became notes on the quote alone with their check never run, one
    of them a real crash its check showed: the check is run first and what it showed is kept (LF.2442)."""
    sandbox = Sandbox(returncode=1, stdout="", stderr="KeyError: 'title'")
    invented = _check(quote="The service must never answer on a health route")

    judged = arm.milestone_findings_judged(_review(_finding(invented)), _state(tmp_path), str(tmp_path), 1,
                                           runner=sandbox)

    assert sandbox.ran == [["notes", "list", "--json"]]
    assert judged.findings[0].severity == "minor"
    assert "quotes none of the brief" in judged.findings[0].description
    assert "KeyError: 'title'" in arm.recorded(tmp_path)[-1]["observed"]


CRITERION = "Adding a note twice keeps both notes and lists them in the order they were added"


def _with_criteria(root: Path) -> None:
    from app.acceptance import suite
    from app.acceptance.criteria import Criterion

    suite.save_criteria(root, [Criterion("AC-1", CRITERION, "intake")])


@pytest.mark.parametrize("switch", [SWITCH, OLD_SWITCH])
def test_a_gating_finding_whose_check_fails_and_quotes_a_numbered_criterion_is_a_defect_its_check_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, switch: str,
) -> None:
    """Measured: a numerals library's blocking finding quoted a numbered acceptance criterion with a command that
    crashed the product; it was made a note for quoting "neither the brief nor the interface", its check never run,
    and the run lost the test it named (LF.2443)."""
    monkeypatch.setenv(switch, "on")
    _with_criteria(tmp_path)
    sandbox = Sandbox(returncode=1, stdout="", stderr="Traceback: ValueError")

    judged = arm.milestone_findings_judged(_review(_finding(_check(quote=CRITERION))), _state(tmp_path),
                                           str(tmp_path), 1, runner=sandbox)

    finding = judged.findings[0]
    assert finding.severity == "major"
    assert finding.required_remediation.startswith("Start from this check")
    assert sandbox.ran == [["notes", "list", "--json"]]


# --- a blocking finding that quotes the product's code and a criterion ---------------------------------------------

_CODE_LINE = "return sorted(notes, key=lambda note: note.title)"


def _product(root: Path) -> None:
    (root / "notes").mkdir()
    (root / "notes" / "store.py").write_text(f"def listed(notes):\n    {_CODE_LINE}\n", encoding="utf-8")


def _grounded(severity: str = "blocking", code: str = _CODE_LINE, check: FindingCheck | None = None) -> CheckedFinding:
    return CheckedFinding(severity=severity, category="correctness",
                          description=f"`{code}` in notes/store.py lists the notes by title, which contradicts AC-1.",
                          required_remediation="List the notes in the order they were added.", check=check)


@pytest.mark.parametrize("check, answer", [
    (None, {}),
    (_check(), {"returncode": 0, "stdout": "[]", "stderr": ""}),
    (_check(), {"returncode": 127, "stdout": "", "stderr": "notes: command not found"}),
    (_check(quote="The notes are shown in a pleasing order"), {"returncode": 0, "stdout": "[]", "stderr": ""}),
])
def test_a_blocking_finding_that_quotes_the_product_s_code_and_a_criterion_is_never_made_a_note(
    tmp_path: Path, switched_on: None, check: FindingCheck | None, answer: dict[str, Any],
) -> None:
    """Measured: the numerals finding quoted the code line at fault and a numbered criterion; its check was judged
    on the quote alone and the finding made a note (LF.2444)."""
    _product(tmp_path)
    _with_criteria(tmp_path)

    judged = arm.milestone_findings_judged(_review(_grounded(check=check)), _state(tmp_path), str(tmp_path), 1,
                                           runner=Sandbox(**answer))

    assert judged.findings[0].severity == "blocking"
    assert not judged.findings[0].description.startswith("Recorded as a note")
    assert arm.recorded(tmp_path)[-1]["verdict"] != "note"


@pytest.mark.parametrize("finding", [
    _grounded(severity="major", check=_check()),
    _grounded(code="return reversed(notes) if notes else []", check=_check()),
])
def test_a_finding_not_both_blocking_and_quoting_the_product_s_code_is_still_judged_by_its_check(
    tmp_path: Path, switched_on: None, finding: CheckedFinding,
) -> None:
    _product(tmp_path)
    _with_criteria(tmp_path)

    judged = arm.milestone_findings_judged(_review(finding), _state(tmp_path), str(tmp_path), 1,
                                           runner=Sandbox(returncode=0, stdout="[]", stderr=""))

    assert judged.findings[0].severity == "minor"


def test_a_quote_is_the_brief_s_own_words_even_cut_or_with_a_word_changed() -> None:
    assert arm.quoted_from("listing the notes with --json prints them as a JSON array", [BRIEF])
    assert arm.quoted_from("Notes are kept ... between runs", [BRIEF])
    assert arm.quoted_from("Listing notes with --json prints them as a JSON array", [BRIEF])
    assert not arm.quoted_from("as a JSON", [BRIEF])
    assert not arm.quoted_from("Every note is printed in upper case", [BRIEF])


def test_with_the_switch_off_the_review_is_left_as_written_and_nothing_runs(tmp_path: Path) -> None:
    sandbox = Sandbox(returncode=0, stdout="[]", stderr="")

    judged = arm.milestone_findings_judged(_review(_finding(None)), _state(tmp_path), str(tmp_path), 1,
                                           runner=sandbox)

    assert judged.findings[0].severity == "major"
    assert sandbox.ran == []


def test_a_code_review_finding_nothing_measured_is_a_defect_only_when_its_own_check_fails_now(
    tmp_path: Path, switched_on: None,
) -> None:
    failing = SimpleNamespace(problem="The list prints nothing.", check=_check())
    passing = SimpleNamespace(problem="The list is sorted wrongly.", check=_check(command="notes list --json --all"))
    measured = SimpleNamespace(problem="AC-2 fails.", check=None)

    def sandbox(argv: Any, category: str, working_directory: str) -> dict[str, Any]:  # noqa: ARG001
        return {"returncode": 0, "stdout": "[]" if "--all" in argv else "", "stderr": ""}

    shown, carried = arm.code_review_shown(
        _state(tmp_path), [(failing, ""), (passing, ""), (measured, "AC-2 fails in the suite.")], runner=sandbox)

    assert [bool(why) for _, why in shown] == [True, False, True]
    assert shown[0][1].startswith("Its check fails now")
    defect = arm.carrying(reported("The list prints nothing."), carried.get(id(failing)))
    assert arm.check_in(defect) == _check()
    assert id(passing) not in carried and id(measured) not in carried


# --- an HTTP check, sent as the contract probe sends a request -----------------------------------------------------

_A_SERVICE = '''
import http.server, threading
import pytest


class _Answers(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        status, body = (500, b'{"error": "boom"}') if self.path == "/notes/1" else (200, b'[{"id": 1}]')
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@pytest.fixture(scope="session")
def base_url():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Answers)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
'''


def test_an_http_check_is_held_to_the_status_and_text_a_correct_product_answers(tmp_path: Path) -> None:
    from app.acceptance import junit

    checks = [FindingCheck(kind="http", method="GET", path="/notes/1", expect_status=404, quote="the notes are listed"),
              FindingCheck(kind="http", method="GET", path="/notes", expect_status=200, expect_output='"id": 1',
                           quote="the notes are listed")]
    (tmp_path / "conftest.py").write_text(_A_SERVICE, encoding="utf-8")
    (tmp_path / "test_checks.py").write_text(arm.finding_checks_module("pytest", checks), encoding="utf-8")

    subprocess.run([sys.executable, "-m", "pytest", "test_checks.py", "-q", "-p", "no:cacheprovider",
                    "--junitxml=report.xml"], cwd=tmp_path, capture_output=True, timeout=120)

    outcomes = {t.name: t.outcome for t in junit.read(tmp_path / "report.xml").tests if "finding check" in t.name}
    assert outcomes == {"test_finding_check[finding check 1: GET /notes/1]": "failed",
                        "test_finding_check[finding check 2: GET /notes]": "passed"}


def test_an_http_check_on_a_stack_no_runner_sends_requests_to_could_not_run(tmp_path: Path) -> None:
    outcome = arm.run_check(FindingCheck(kind="http", method="GET", path="/notes", expect_status=200, quote="the notes are listed"),
                            tmp_path, runner=Sandbox(returncode=0))

    assert not outcome.ran


# --- rule 2: the fix visit starts from the check; the defect closes when it passes ---------------------------------

def _cycle_with(*defects: Any) -> Any:
    from app.sprint import Defect, start_remediation

    cycle = start_remediation("Build features", max_attempts=10)
    return cycle.model_copy(update={"defects": [
        Defect(description=d.description, severity="major", reproduction_steps="r", expected_behavior="e",
               actual_behavior="a", owner="backend", evidence=list(d.evidence), source="code review",
               failing_criteria=list(getattr(d, "failing_criteria", []) or []))
        for d in defects]})


def _carrying_its_check(description: str = "The list prints nothing.") -> Any:
    return arm.carrying(reported(description), {"finding_check": _check().model_dump(), "key": arm.check_key(_check())})


def test_a_fixer_of_a_defect_raised_from_a_check_reads_that_check_first(switched_on: None) -> None:
    told = arm.for_a_fixer(_carrying_its_check())

    assert told.startswith("--- Start here: the check that shows this defect ---")
    assert "`notes list --json`" in told and "prints them as a JSON array" in told
    assert not BANNED.search(told)


def test_a_defect_closes_when_its_check_passes_and_the_locked_suite_holds(tmp_path: Path, switched_on: None) -> None:
    cycle = _cycle_with(_carrying_its_check())

    closed, states = arm.closed_by_their_checks(_state(tmp_path), cycle, 2, [],
                                                runner=Sandbox(returncode=0, stdout="[]", stderr=""))

    assert closed.defects[0].status == "fixed"
    assert closed.defects[0].regression_test.startswith("Its check:")
    assert states == {arm.check_key(_check()): True}


def test_a_defect_whose_check_passes_stays_open_while_a_due_criterion_no_other_defect_names_fails(
    tmp_path: Path, switched_on: None,
) -> None:
    cycle = _cycle_with(_carrying_its_check())

    kept, _ = arm.closed_by_their_checks(_state(tmp_path), cycle, 2, [{"id": "AC-3"}],
                                         runner=Sandbox(returncode=0, stdout="[]", stderr=""))

    assert kept.defects[0].status == "open"


def test_two_fix_rounds_in_a_row_that_change_no_test_or_check_end_the_attempt(tmp_path: Path, switched_on: None) -> None:
    """The old code sent the same open defect to another fix round after three rounds measured the same state."""
    found = _carrying_its_check()
    sandbox = Sandbox(returncode=0, stdout="", stderr="")
    state: dict[str, Any] = {"remediation": _cycle_with(found), "document": SimpleNamespace(text=BRIEF)}
    stages = []
    for test_round in (1, 2, 3):
        update, _ = a_test_round(tmp_path, [found], state={**state, "test_round": test_round},
                                 patches={"app.acceptance.suite._sandbox_runner": lambda root: sandbox})
        stages.append(update.get("stage"))
        state["remediation"] = update.get("remediation") or state["remediation"]

    assert stages[:2] == ["defect_remediation", "defect_remediation"]
    assert stages[2] != "defect_remediation"


@pytest.mark.parametrize(("history", "expected"), [
    ([{"attempt": "a", "round": 1, "fingerprint": "x"}, {"attempt": "a", "round": 2, "fingerprint": "x"}], True),
    ([{"attempt": "a", "round": 1, "fingerprint": "y"}, {"attempt": "a", "round": 2, "fingerprint": "x"}], False),
    ([{"attempt": "b", "round": 1, "fingerprint": "x"}, {"attempt": "a", "round": 2, "fingerprint": "x"}], False),
    ([{"attempt": "a", "round": 2, "fingerprint": "x"}], False),
])
def test_rounds_end_only_after_two_unchanged_rounds_of_one_attempt(history: list[dict], expected: bool) -> None:
    assert arm.two_rounds_changed_nothing(history, "a", 3, "x") is expected


# --- what a run records, and what a model is told ------------------------------------------------------------------

def test_a_run_s_judged_findings_are_counted_by_kind_and_reason() -> None:
    from app.observability import defect_ledger as ledger

    records = [{"kind": "defect", "event": ledger.FINDING_CHECK_FAILS},
               {"kind": "defect", "event": ledger.FINDING_MADE_A_NOTE, "reason": arm.PASSES_NOW},
               {"kind": "defect", "event": ledger.FINDING_MADE_A_NOTE, "reason": arm.PASSES_NOW},
               {"kind": "defect", "event": ledger.FINDING_MADE_A_NOTE, "reason": arm.NO_CHECK},
               {"kind": "defect", "event": ledger.CLOSED_BY_ITS_CHECK},
               {"kind": "defect", "event": ledger.ROUNDS_CHANGED_NOTHING},
               {"kind": "defect", "event": ledger.ORDER_NOT_PERFORMED, "outcome": "sent back"},
               {"kind": "defect", "event": ledger.ORDER_NOT_PERFORMED, "outcome": "recorded"},
               {"kind": "model_request", "event": ledger.FINDING_CHECK_FAILS}]

    assert ledger.finding_check_counts(records) == {
        "failing check": 1, "notes": {arm.PASSES_NOW: 2, arm.NO_CHECK: 1}, "closed by check": 1,
        "rounds stopped": 1, "orders sent back": 1, "orders recorded": 1}


def test_the_reviewers_are_asked_for_the_check_only_with_the_switch_on(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.agents.code_reviewer import CodeReviewOutput

    off = arm.with_checks_asked({"messages": [{"role": "user", "content": "Review."}]})
    off_schema = arm.code_review_schema(CodeReviewOutput)
    monkeypatch.setenv(SWITCH, "on")
    on = arm.with_checks_asked({"messages": [{"role": "user", "content": "Review."}]})
    on_schema = arm.code_review_schema(CodeReviewOutput)

    assert off["messages"][-1]["content"] == "Review."
    assert "carries `check`" in on["messages"][-1]["content"]
    assert off_schema is CodeReviewOutput
    assert on_schema.__name__ == "CodeReviewOutput"  # the answer tool keeps its name
    assert "check" in json.dumps(on_schema.model_json_schema()["$defs"]["CodeReviewFinding"]["properties"])
    assert not BANNED.search(on["messages"][-1]["content"])


def test_the_reviewers_are_told_a_numbered_criterion_is_a_source_a_check_may_quote(switched_on: None) -> None:
    asked = arm.with_checks_asked({"messages": [{"role": "user", "content": "Review."}]})["messages"][-1]["content"]

    assert "numbered acceptance criterion" in asked
    assert not BANNED.search(asked)


# --- two switches: finding checks, and work-order proofs; the old name turns both on -------------------------------

def _orders_state(root: Path) -> dict[str, Any]:
    order = SimpleNamespace(specialist_role="backend", title="Book a slot", task_description="Add booking of a slot",
                            files=["src/booking.py"], interfaces=[])
    return {"repository": SimpleNamespace(root_path=str(root)), "current_sprint_index": 0,
            "milestone_plan": SimpleNamespace(delegated_tasks=[order]), "milestone_revision_count": 0,
            "revision_comments": []}


_BY_SWITCH = [(SWITCH, True, False), (ORDERS_SWITCH, False, True), (OLD_SWITCH, True, True)]


@pytest.mark.parametrize("switch, checks_asked, order_sent_back", _BY_SWITCH)
def test_the_reviewers_are_asked_for_checks_by_the_finding_switch_or_the_old_name_only(
    monkeypatch: pytest.MonkeyPatch, switch: str, checks_asked: bool, order_sent_back: bool,  # noqa: ARG001
) -> None:
    """Measured: one switch held three mechanisms; where it sent a work order back, second-pass time rose 22 minutes,
    so the two halves are measured apart (LF.2445). Recorded runs and queue lines name the old switch."""
    monkeypatch.setenv(switch, "on")

    asked = arm.with_checks_asked({"messages": [{"role": "user", "content": "Review."}]})["messages"][-1]["content"]

    assert ("carries `check`" in asked) is checks_asked


@pytest.mark.parametrize("switch, checks_asked, order_sent_back", _BY_SWITCH)
def test_a_work_order_not_performed_is_sent_back_by_the_proof_switch_or_the_old_name_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, switch: str, checks_asked: bool,  # noqa: ARG001
    order_sent_back: bool,
) -> None:
    monkeypatch.setenv(switch, "on")

    sent_back = arm.orders_not_performed(_orders_state(tmp_path), [], most_revisions=3)

    assert (sent_back is not None) is order_sent_back
