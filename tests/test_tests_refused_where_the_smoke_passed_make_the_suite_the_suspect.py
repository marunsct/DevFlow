"""Locked tests refused at a route the harness's own smoke passed make the suite the suspect, before any fixer (LF.2404).

Measured on a medium run: the foundation smoke made a fresh account, signed in, made a record and read it back, while
nine locked tests stopped at the suite's sign-up helper answered 409 - it registered one fixed name again in a fresh
process. The defect went to fixers of a product that passed 19 of 20 hidden tests.
"""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

from app.acceptance import foundation_smoke as smoke
from app.acceptance import junit, suite
from app.acceptance.criteria import number
from app.graph import first_failure
from app.sprint import Defect, RemediationCycle

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
BRIEF = "# Brief\n## Features\n- Sign up\n- Sign in\n- Add a product\n- Place an order\n"
HELPER = ("export async function signUp(request, name) {\n"
          "  const res = await request.post('/auth/register', { data: { username: name } });\n"
          "  if (!res.ok()) throw new Error(`register for ${name} answered ${res.status()}`);\n}\n")
THREW = ("Error: register for manager answered 409\n\n"
         "    at signUp (/w/shop/acceptance/support/session.js:3:9)\n"
         "    at /w/shop/acceptance/orders.spec.js:{line}:3")
ROUTES = ["POST /auth/register", "POST /auth/login", "POST /api/products", "GET /api/products/{id}"]
STEP = Defect(
    description="3 acceptance tests across 3 criteria stop at the suite's shared step `session.js:3`, answered 409.",
    severity="blocking", reproduction_steps="Run the acceptance tests.",
    expected_behavior="The step answers as the interface says.",
    actual_behavior="Fix it in the one place these tests share. Criteria it stops: AC-2, AC-3, AC-4.",
    owner="backend", affected_files=[])


def _a_workspace(root: Path) -> None:
    (root / ".project-directory").write_text("shop\n")
    suite.save_criteria(root, number(BRIEF))
    folder = root / "shop" / "acceptance"
    (folder / "support").mkdir(parents=True)
    (folder / "support" / "session.js").write_text(HELPER)
    names = [f"[AC-{n}] t{n}" for n in range(1, 5)]
    (folder / "orders.spec.js").write_text("".join(f"test('{name}', ()=>{{}});\n" for name in names))
    suite.lock(root)
    report = junit.Report(found=True, tests=[
        junit.TestResult(name="[AC-1] t1", outcome="passed"),
        *(junit.TestResult(name=f"[AC-{n}] t{n}", outcome="failed", message=THREW.format(line=10 * n))
          for n in range(2, 5))])
    suite._judged(root, suite.AcceptanceResult(ran=True, command="npm run test:acceptance", report=report), True)


def _held(root: Path, monkeypatch):
    monkeypatch.setattr("app.graph.workflow._a_dispute_may_be_held_now", lambda state, also=None: True)
    state = {"repository": SimpleNamespace(root_path=str(root)), "test_round": 1, "current_sprint_index": 0,
             "remediation": RemediationCycle(sprint_goal="g", defects=[STEP])}
    return first_failure.held_as_a_dispute(state, state["remediation"], 0)


def test_tests_refused_at_a_route_the_smoke_passed_go_to_the_dispute_before_a_fixer(tmp_path, monkeypatch):
    _a_workspace(tmp_path)
    smoke.record(tmp_path, "test_round_1", smoke.Result(
        held=True, passed=["start", "sign_up", "sign_in", "create", "read"], routes=ROUTES))

    update = _held(tmp_path, monkeypatch)

    assert update is not None and update["stage"] == "acceptance_dispute"
    reason = update["dispute_reason"]
    assert "POST /auth/register" in reason and "`[AC-2] t2`: POST /auth answered 409" in reason
    assert "The suite is the suspect" in reason and not BANNED.search(reason)


def test_a_route_beside_the_smoke_s_failing_step_sends_the_fixer_as_before(tmp_path, monkeypatch):
    """The sign-up passed but the sign-in under the same resource failed: there the product is in question too."""
    _a_workspace(tmp_path)
    smoke.record(tmp_path, "test_round_1", smoke.Result(
        held=False, step="sign_in", method="POST", path="/auth/login", status=401, passed=["start", "sign_up"],
        routes=["POST /auth/register"]))

    assert first_failure.refused_where_the_smoke_passed(tmp_path) == []
    assert _held(tmp_path, monkeypatch) is None
