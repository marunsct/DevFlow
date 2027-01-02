"""A failing locked test is judged against the brief before any fixer works on it, once for one product and one failure,
and one that fails in its own code goes back to its author unjudged (LF.2577, LF.2578; behind
`LOCKED_TEST_JUDGED_AT_ITS_FIRST_FAILURE`).

Measured over 161 small runs: 61% of the failing locked tests a dispute was shown were ruled wrong, and the median wait
from the first run on a built product to the first such ruling was 22 minutes. One test passed a body to a function of
its HTTP client that takes none, died before any request, and still went to fixers.
"""
from __future__ import annotations

import re
import subprocess
from types import SimpleNamespace

import pytest

import the_fix_stage
from a_locked_suite import PROJECT, locked, measured
from the_fix_stage import a_defect, a_state

from app.acceptance import junit, suite
from app.agents import suite_dispute
from app.graph import acceptance_nodes, workflow
from app.graph.nodes import reviews

SWITCH = "LOCKED_TEST_JUDGED_AT_ITS_FIRST_FAILURE"
BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
TEST = "test_ac1_total_of_two_orders"
SAID = "assert 5 == 6\nE  AssertionError on port 41234"
SUITE = f"def {TEST}(shop):\n    assert shop.total([2, 3]) == 6\n"


def _git(root, *args):
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True,
                   capture_output=True)


@pytest.fixture
def built(tmp_path, monkeypatch):
    """A product just built, its one locked test failing."""
    monkeypatch.setenv(SWITCH, "on")
    monkeypatch.setattr("app.stacks.scaffold.sandbox_runner",
                        lambda root: lambda argv, category, project: {"returncode": 1, "stdout": ""})
    locked(tmp_path, {"test_shop.py": SUITE}, {TEST: "failed"}, messages={TEST: SAID})
    (tmp_path / PROJECT / "shop.py").write_text("def total(orders):\n    return sum(orders)\n")
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "built")
    return tmp_path


def _state(root, **more):
    return a_state(root, a_defect(f"[AC-1] {TEST} fails", **more), document=SimpleNamespace(text="A total is a sum."))


def _round(root, state=None, **how):
    """What the round does with the failing test: the stage it hands on to, and what was sent."""
    update, seen = the_fix_stage.run(root, state or _state(root), **how)
    return update, seen.events


def _dispute(root, monkeypatch, sent, *, wrong=(), state=None):
    """The judge asked once for what the round sent; (the update, what the judge was shown)."""
    asked = []
    monkeypatch.setattr(workflow, "create_suite_dispute_agent", lambda **_: object())
    monkeypatch.setattr(workflow, "_run_gated_agent", lambda state, config, *, initial_request, **_: (
        asked.append(initial_request["messages"][-1]["content"]),
        {"__suite_dispute__": suite_dispute.SuiteDispute(cannot_pass=list(wrong))})[1])
    update = reviews.acceptance_dispute_node({**(state or _state(root)), **sent}, {"configurable": {}}, SimpleNamespace(
        judgement_model=None, checkpointer=None, repo_root=str(root), allow_subdirectories=True))
    return update, asked


@pytest.mark.parametrize("side_by_side", [False, True])
def test_it_goes_to_the_judge_before_the_first_fixer(built, side_by_side):
    update, sent = _round(built, side_by_side=side_by_side)

    assert update["stage"] == "acceptance_dispute" and sent == []


def test_it_goes_to_its_fixer_with_the_switch_off(built, monkeypatch):
    monkeypatch.setenv(SWITCH, "off")

    update, sent = _round(built)

    assert update.get("stage") != "acceptance_dispute" and "agent" in sent


def test_the_judge_is_told_that_no_fix_was_tried_and_nothing_says_which_is_wrong(built, monkeypatch):
    update, _ = _round(built)

    _, asked = _dispute(built, monkeypatch, update)

    told = " ".join(asked[0].split())
    assert TEST in told and "No fix has been tried for them yet" in told
    assert "nothing so far says whether the test or the product is wrong" in told
    assert "failed through every round" not in told
    assert not BANNED.search(update["dispute_reason"])


def test_a_test_the_judge_kept_goes_to_a_fixer_and_the_attempt_keeps_its_own_dispute(built, monkeypatch):
    update, _ = _round(built)

    after, _ = _dispute(built, monkeypatch, update)

    assert after["stage"] == "defect_remediation" and after["disputed_sprints"] == []
    assert "agent" in _round(built)[1]


def test_a_test_ruled_wrong_goes_back_to_its_author(built, monkeypatch):
    update, _ = _round(built)

    after, _ = _dispute(built, monkeypatch, update, wrong=[f"{TEST}: its own orders add up to five, never to six"])

    assert after["stage"] == "acceptance_author" and TEST in after["acceptance_feedback"][0]


LATER = {"dispute_returns_to": "test_and_triage", "dispute_reason": "Fixes of AC-1 failed."}


@pytest.mark.parametrize("change, judged", [
    (None, False),
    ("another port", False),
    ("another failure", True),
    ("another product", True),
    ("another test", True),
])
def test_it_is_judged_again_only_on_another_product_or_another_failure(built, monkeypatch, change, judged):
    _dispute(built, monkeypatch, _round(built)[0])
    if change == "another port":
        measured(built, {TEST: "failed"}, {TEST: SAID.replace("41234", "52001")})
    if change == "another failure":
        measured(built, {TEST: "failed"}, {TEST: "TypeError: the shop gave no total"})
    if change == "another product":
        (built / PROJECT / "shop.py").write_text("def total(orders):\n    return max(orders)\n")
    if change == "another test":
        (built / PROJECT / "acceptance" / "test_shop.py").write_text(SUITE.replace("== 6", "== 7"))

    after, asked = _dispute(built, monkeypatch, LATER)

    assert bool(asked) is judged
    assert after["stage"] == "defect_remediation" and after["disputed_sprints"] == ["0:0"]


def test_a_fix_that_failed_already_is_judged_by_the_evidence_as_before(built):
    update, sent = _round(built, _state(built, fix_attempts=1))

    assert update.get("stage") != "acceptance_dispute" and sent


def test_a_product_that_did_not_start_says_nothing_of_its_tests(built):
    measured(built, {TEST: "failed"}, {TEST: "Failed: The service did not start: it exited with code 1"})

    assert "agent" in _round(built)[1]


# --- a test that fails in its own code --------------------------------------------------------------------------------

LINE = 'call(f"{url}/notes/9", json={"title": "x"})'
FAILED = (f">       response = {LINE}\nE       TypeError: get() got an unexpected keyword argument 'json'\n\n"
          "acceptance/test_shop.py:108: TypeError")


def _named_for_repair(root, monkeypatch, message=FAILED):
    result = suite.AcceptanceResult(ran=True, report=junit.Report(found=True, tests=[
        junit.TestResult(name=TEST, outcome="failed", message=message)]))
    monkeypatch.setattr(acceptance_nodes, "run_for_sprint", lambda state: (result, []))
    return [item for item in acceptance_nodes.acceptance_for_round(_state(root))[1] if TEST in item]


def test_a_call_its_client_does_not_take_sends_the_test_back_unjudged(built, monkeypatch):
    named = _named_for_repair(built, monkeypatch)

    assert len(named) == 1 and LINE in named[0] and "unexpected keyword argument 'json'" in named[0]


def test_nothing_is_sent_back_for_it_with_the_switch_off(built, monkeypatch):
    monkeypatch.setenv(SWITCH, "off")

    assert _named_for_repair(built, monkeypatch) == []


@pytest.mark.parametrize("message", [
    FAILED.replace("get()", "total()"),
    FAILED.replace("acceptance/test_shop.py:108", "shop.py:2"),
    FAILED.replace(LINE, "Note(**response.json())"),
    "E       KeyError: 'id'\n\nacceptance/test_shop.py:108: KeyError",
    "E       AssertionError: assert 200 == 404\n\nacceptance/test_shop.py:108: AssertionError",
], ids=["a function of the product", "raised in the product", "the product's answer unpacked", "a field not answered",
        "an assertion"])
def test_a_failure_the_product_may_answer_for_is_not_the_test_s_own(built, monkeypatch, message):
    assert _named_for_repair(built, monkeypatch, message) == []
