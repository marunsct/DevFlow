"""A reviewer's gating finding about the acceptance suite or the specification blocks only while a check confirms it
(launch plan L6).

Measured before it: four blocking findings on one medium run's suite said a test looked for a value "never given to
the product" when the value came from the product's own answer; the specification's contradiction check was false in
31 of 31 sampled findings; the milestone review asked for changes on 5 of 8 sprints later delivered. The thorough
gates took the reviewer's word for each, and held the work. See `app.graph.confirmed_findings`.
"""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import delivery
from app.acceptance import check_findings, suite
from app.acceptance.criteria import Criterion
from app.agents.architecture_reviewer import ArchitectureReviewOutput
from app.graph import design_gate, suite_gate, workflow
from app.stacks import contract, pack_named
from workflow_nodes import a_design_finding, a_specification, an_architecture_review

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.IGNORECASE)

#: The product answers with the record it made; the test reads the title back from that answer.
FROM_THE_ANSWER = """import { test, expect } from '@playwright/test';
test('[AC-1] deleting while filtered', async ({ page, request }) => {
  const made = await (await request.post('/api/items', { data: { title: `delete-${Date.now()}` } })).json();
  await page.goto('/');
  await expect(page.getByRole('listitem').filter({ hasText: made.title })).toBeVisible();
});
"""
#: The test makes a title and never enters it.
NEVER_ENTERED = """import { test, expect } from '@playwright/test';
test('[AC-1] deleting while filtered', async ({ page }) => {
  const title = `note-${Date.now()}`;
  await page.goto('/');
  await expect(page.getByRole('listitem').filter({ hasText: title })).toBeVisible();
});
"""
NEVER_GIVEN = ("`[AC-1] deleting while filtered` looks for a title that was never given to the product, so no "
               "product can show it.")
#: A finding no check of the suite covers.
UNCHECKED = "AC-1: one test expects the newest item first and another the oldest first; both cannot pass."


@pytest.fixture(autouse=True)
def _thorough():
    with delivery.for_the_run("thorough"):
        yield


def _a_suite(root: Path, pack: str, text: str) -> Path:
    contract.write(root, pack_named(pack), "notes", "Notes")
    folder = root / "notes" / "acceptance"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "items.spec.js").write_text(text, encoding="utf-8")
    suite.save_criteria(root, [Criterion(id="AC-1", text="AC-1 holds", source="brief")])
    return root


def _at_the_lock(root: Path, finding: str, rounds: int, state: dict | None = None) -> tuple[dict | None, dict]:
    """The suite gate at the lock of round `rounds`, the QA lead raising `finding` as blocking."""
    state = {"decisions": [], "repository": SimpleNamespace(root_path=str(root)), **(state or {}),
             "acceptance_round": rounds}
    update: dict = {}
    waiting = suite_gate.before_the_lock(state, update, root=root, problems=[], findings=[finding],
                                         graded={finding: "blocking"}, cannot=[], raised=[])
    return waiting, {**state, **update}


def test_a_never_given_finding_its_check_refutes_does_not_hold_the_suite_and_is_recorded(tmp_path):
    root = _a_suite(tmp_path, "browser-javascript", FROM_THE_ANSWER)

    waiting, after = _at_the_lock(root, NEVER_GIVEN, rounds=3)

    assert waiting is None
    [entry] = after[suite_gate.KEY]["findings"]
    assert entry["status"] == "note"
    assert entry["how"].startswith("not confirmed by its check: `tests_that_expect_what_they_never_gave`")
    [decision] = after["decisions"]
    assert "not confirmed by its check" in decision["decision"] and NEVER_GIVEN in decision["rationale"]


def test_a_never_given_finding_its_check_confirms_holds_the_suite_as_before(tmp_path):
    root = _a_suite(tmp_path, "browser-javascript", NEVER_ENTERED)

    waiting, after = _at_the_lock(root, NEVER_GIVEN, rounds=3)

    assert waiting is not None and waiting["stage"] == "escalation"
    assert [entry["status"] for entry in after[suite_gate.KEY]["findings"]] == ["open"]


def test_a_finding_no_check_covers_holds_one_round_then_is_a_note(tmp_path):
    root = _a_suite(tmp_path, "node-hono-native-api", FROM_THE_ANSWER)
    first, held = _at_the_lock(root, UNCHECKED, rounds=3)

    again, after = _at_the_lock(root, UNCHECKED, rounds=4, state=held)

    assert first is not None and first["stage"] == "escalation"
    assert again is None
    [entry] = after[suite_gate.KEY]["findings"]
    assert entry["status"] == "note" and "no check covers it" in entry["how"]


def test_a_finding_the_qa_lead_raised_in_an_earlier_round_is_a_note_at_the_lock(tmp_path):
    """Sent back to the writers once already, it has had its round."""
    root = _a_suite(tmp_path, "node-hono-native-api", FROM_THE_ANSWER)
    check_findings.noted(root, 2, "qa_lead", [UNCHECKED])

    waiting, after = _at_the_lock(root, UNCHECKED, rounds=3)

    assert waiting is None
    assert [entry["status"] for entry in after[suite_gate.KEY]["findings"]] == ["note"]


def test_a_finding_of_the_harness_s_own_check_still_holds_rounds_later(tmp_path):
    root = _a_suite(tmp_path, "node-hono-native-api", FROM_THE_ANSWER)
    problem = "`notes/acceptance/items.spec.js`: no product can pass this test."
    state = {"acceptance_round": 4, "decisions": [], "repository": SimpleNamespace(root_path=str(root)),
             suite_gate.KEY: {"round": 3, "findings": [{"number": 1, "source": "tests_that_cannot_pass",
                                                         "severity": "blocking", "text": problem, "raised": 3,
                                                         "status": "open"}]}}

    waiting = suite_gate.before_the_lock(state, {}, root=root, problems=[problem], findings=[], graded={},
                                         cannot=[problem], raised=[])

    assert waiting is not None and waiting["stage"] == "escalation"


# --- The specification ----------------------------------------------------------------------------------------------

@pytest.fixture
def _design_thoroughly(monkeypatch):
    monkeypatch.setattr(workflow, "_fast_delivery", lambda: False)


QUIET = {"app.graph.workflow._record_document": lambda *args, **kwargs: None,
         "app.graph.workflow._review_enabled": lambda state, point: False}
UNCONFIRMED_DESIGN = "The specification never says how the interface is served beside the service."


def _reviewed(tmp_path, description, state=None, specification=None):
    review = ArchitectureReviewOutput(status="changes_required",
                                      findings=[a_design_finding("blocking", description=description)])
    given = {"decisions": [], **({"technical_specification": specification} if specification else {}), **(state or {})}
    update, _ = an_architecture_review(tmp_path, review, state=given, patches=QUIET)
    return {**given, **{key: value for key, value in update.items() if key != "stage"}}, update


@pytest.mark.usefixtures("_design_thoroughly")
def test_a_design_finding_no_check_covers_asks_for_one_revision_and_no_more(tmp_path):
    state, first = _reviewed(tmp_path, UNCONFIRMED_DESIGN)

    _, second = _reviewed(tmp_path, UNCONFIRMED_DESIGN, state=state)

    assert first["stage"] == "principal_architect"
    assert second["stage"] == "scaffold"
    assert not design_gate.holds({**state, **second})
    assert [entry["status"] for entry in second[design_gate.KEY]["findings"]] == ["note"]


@pytest.mark.usefixtures("_design_thoroughly")
def test_a_design_finding_that_a_section_is_missing_is_a_note_at_once_when_the_specification_has_it(tmp_path):
    present = a_specification(error_catalogue=["DUPLICATE_EMAIL (409): the address is already registered."])

    _, update = _reviewed(tmp_path, "The `error_catalogue` section does not exist.", specification=present)

    assert update["stage"] == "scaffold"
    [entry] = update[design_gate.KEY]["findings"]
    assert entry["status"] == "note" and "DUPLICATE_EMAIL" in entry["how"]


@pytest.mark.usefixtures("_design_thoroughly")
def test_a_design_finding_its_check_confirms_keeps_asking_for_revisions(tmp_path):
    finding = "The specification has no `interface_server` entry: the interface is never said to be served."
    state, _ = _reviewed(tmp_path, finding)

    _, second = _reviewed(tmp_path, finding, state=state)

    assert second["stage"] == "principal_architect"
    assert design_gate.holds({**state, **second})


# --- At release, and the words used ---------------------------------------------------------------------------------

def test_a_finding_made_a_note_is_named_at_release_as_a_note_not_a_blocking_gap(tmp_path):
    from app import completion_verdict
    from app.graph import confirmed_findings

    root = _a_suite(tmp_path, "browser-javascript", FROM_THE_ANSWER)
    _, after = _at_the_lock(root, NEVER_GIVEN, rounds=3)

    [gap] = confirmed_findings.at_release(after)

    assert gap.startswith("Review note, not confirmed (the acceptance suite, S1): ") and NEVER_GIVEN in gap
    assert completion_verdict.verdict([gap]) == completion_verdict.DELIVERED


def test_what_the_rule_writes_names_no_product_word(tmp_path):
    root = _a_suite(tmp_path, "browser-javascript", FROM_THE_ANSWER)
    _, refuted = _at_the_lock(root, NEVER_GIVEN, rounds=3)
    other = _a_suite(tmp_path / "other", "node-hono-native-api", FROM_THE_ANSWER)
    _, held = _at_the_lock(other, UNCHECKED, rounds=3)
    _, aged = _at_the_lock(other, UNCHECKED, rounds=4, state=held)

    written = [text.replace(NEVER_GIVEN, "").replace(UNCHECKED, "")
               for after in (refuted, aged) for decision in after["decisions"]
               for text in (decision["question"], decision["decision"], decision["rationale"])]

    assert written
    for text in written:
        assert not BANNED.search(text), text
