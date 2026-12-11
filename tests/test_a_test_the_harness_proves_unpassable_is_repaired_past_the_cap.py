"""A locked test the harness itself proves cannot pass is repaired, whatever judgement-only rulings spent (LF.1998).

Measured on one full-stack run: the dispute's reclassification cap (three causes) went on three rulings resting on the
QA lead's judgement alone. Two later disputes then called wrong tests no product could pass - one expecting the page's
empty state on a store every test writes to - and both shipped deferred because "the suite may not be repaired again",
though the suite had been repaired only once; fix rounds had been spent against them meanwhile. A test proven by the
harness's own check is bounded by its own repair, not by the cap, which guards against reclassification on judgement.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

from app.graph.dispute_outcomes import OUTCOMES_FILE
from app.stacks import contract, pack_named

EMPTY = "[AC-3] Empty state displays correctly on narrow screens"
JUDGED = "[AC-2] a judged test"
SPEC = f"""import {{ test, expect }} from '@playwright/test';

test('[AC-3] Adding an entry works on narrow screens', async ({{ page }}) => {{
  const title = `Mobile Add ${{Date.now()}}`;
  await page.goto('/');
  await page.getByLabel('Title', {{ exact: true }}).fill(title);
  await page.getByRole('button', {{ name: 'Add', exact: true }}).click();
}});

test('{EMPTY}', async ({{ page }}) => {{
  await page.goto('/');
  await expect(page.getByText('No entries yet. Add one above!')).toBeVisible();
}});
"""
FAILING = [
    (f"layout.spec.js › {EMPTY}", "AC-3: usable on narrow screens", "Error: element(s) not found"),
    (JUDGED, "AC-2: a count is shown", "Expected: 0 Received: 1"),
]


def _dispute(monkeypatch, tmp_path, *, reopens: bool):
    """The dispute on `FAILING` with the cap spent: the lead rules only `JUDGED` wrong, on its judgement, again after its
    repair (a test never sent for repair is not held to the cap, LF.2187)."""
    from workflow_node_stubs import run_node

    contract.write(tmp_path, pack_named("fullstack-node"), "entries", "Entries")
    (tmp_path / "entries" / "acceptance").mkdir(parents=True)
    (tmp_path / "entries" / "acceptance" / "layout.spec.js").write_text(SPEC, encoding="utf-8")
    seen = SimpleNamespace(reopened=[], deferred=[])

    def reopen(state, to_repair, **kwargs):
        seen.reopened.append(list(to_repair))
        return {"stage": "acceptance_review"} if reopens else None

    run_node(monkeypatch, tmp_path, "acceptance_dispute", answer="the QA lead's ruling", overrides={
        "app.graph.workflow._the_locked_tests_still_failing": lambda state: list(FAILING),
        "app.agents.suite_dispute.build_dispute_request": lambda *a, **k: {"messages": [{"role": "user", "content": ""}]},
        "app.agents.suite_dispute.tests_it_names":
            lambda answer, names, **k: [f"`{JUDGED}` asserts what the standard never says."],
        "app.graph.acceptance_nodes.tests_that_fail_alone": lambda root, named: (list(named), []),
        "app.graph.acceptance_nodes.tests_whose_service_stayed_up": lambda root, named: (list(named), []),
        "app.graph.acceptance_nodes.defer_what_is_beyond_repair":
            lambda state, beyond, why, **_: seen.deferred.append((list(beyond), list(why))),
        "app.graph.acceptance_nodes.reopen_the_suite_for": reopen,
    }, current_sprint_index=0, suite_reclassified_causes=3, suite_repaired_tests=[JUDGED])
    seen.outcome = json.loads((tmp_path / OUTCOMES_FILE).read_text().splitlines()[-1])
    return seen


def test_with_the_cap_spent_the_proven_test_goes_to_the_repair_and_the_judged_one_is_deferred(monkeypatch, tmp_path):
    seen = _dispute(monkeypatch, tmp_path, reopens=True)

    [to_repair] = seen.reopened
    assert [line.split("`")[1] for line in to_repair] == [f"layout.spec.js › {EMPTY}"]
    assert "remove every record the service lists" in to_repair[0]
    assert [criteria for criteria, _ in seen.deferred] == [["AC-2"]]
    assert seen.outcome["past_the_cap"] == [JUDGED]


def test_a_proven_test_that_has_had_its_repair_is_deferred_saying_so(monkeypatch, tmp_path):
    seen = _dispute(monkeypatch, tmp_path, reopens=False)

    assert seen.deferred[-1][0] == ["AC-3"]
    assert "the harness showed it cannot pass, and it has had its repair" in seen.deferred[-1][1][0]
