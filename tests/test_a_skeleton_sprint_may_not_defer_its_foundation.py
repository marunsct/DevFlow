"""Sprint 1 of a plan is a walking skeleton, and what later work builds on is not deferred past it (LF.2112).

Measured on a medium run: sprint 1 carried 15 adopted specialist items beside sign-up and sign-in, passed 13 of its 22
tests (59%, over the half the foundation rule asked for), and deferred sign-up itself; three sprints of tests that sign
up followed. Its page answered 404 from sprint 1 to the end, and the foundation smoke never asked for the page.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from workflow_nodes import a_specification, run_node

from app.acceptance import foundation_smoke as smoke
from app.acceptance import interface_contract as ic
from app.acceptance import junit, suite
from app.acceptance.criteria import Criterion, number
from app.agents.scrum_master import SprintDefinition, SprintPlanOutput
from app.graph import foundation, plan_gate

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

BRIEF = "# Brief\n## Features\n- Sign up\n- Sign in\n- Add a note\n- List notes\n- Delete a note\n- Search notes\n"
CONTRACT = ["AC-1 POST /api/signup -> 201", "AC-2 POST /api/signin -> 200", "AC-3 POST /api/notes -> 201",
            "AC-4 GET /api/notes -> 200", "AC-5 DELETE /api/notes/{id} -> 204", "AC-6 GET /api/search -> 200"]
NOT_FOUND = "assert 404 == 201"


def _plan() -> SprintPlanOutput:
    return SprintPlanOutput(sprints=[
        SprintDefinition(goal="Accounts and notes", user_value="v", criteria=["AC-1", "AC-2", "AC-3"]),
        SprintDefinition(goal="More notes", user_value="v", criteria=["AC-4", "AC-5", "AC-6"]),
    ])


def _suite(root: Path, outcomes: dict[str, list[str]], later_files: dict[str, str] | None = None) -> None:
    """The locked suite and contract, each criterion's tests failing with the messages given ("" passes)."""
    (root / ".project-directory").write_text("notes\n")
    suite.save_criteria(root, number(BRIEF))
    folder = root / "notes" / "acceptance"
    folder.mkdir(parents=True, exist_ok=True)
    names = [f"[{item}] t{k}" for item, messages in outcomes.items() for k in range(len(messages))]
    (folder / "notes.spec.js").write_text("".join(f"test('{name}', ()=>{{}});\n" for name in names))
    for name, text in (later_files or {}).items():
        (folder / name).write_text(text)
    suite.lock(root)
    ic.record_at_lock(root, CONTRACT)
    report = junit.Report(found=True, tests=[
        junit.TestResult(name=f"[{item}] t{k}", outcome="failed" if message else "passed", message=message)
        for item, messages in outcomes.items() for k, message in enumerate(messages)
    ])
    suite._judged(root, suite.AcceptanceResult(ran=True, command="npm run test:acceptance", report=report), True)


def _state(root: Path) -> dict[str, Any]:
    return {"repository": SimpleNamespace(root_path=str(root)), "sprint_plan": _plan(), "current_sprint_index": 0}


#: Sprint 1 passes 7 of its 8 tests; later sprints' work is not built yet.
MOSTLY_PASSING = {
    "AC-1": ["", "", "assert 500 == 201"], "AC-2": ["", "", ""], "AC-3": ["", ""],
    "AC-4": [NOT_FOUND], "AC-5": [NOT_FOUND], "AC-6": [NOT_FOUND],
}


def test_a_failing_sign_up_holds_the_deferral_whatever_the_pass_share(tmp_path):
    _suite(tmp_path, MOSTLY_PASSING)

    reasons = foundation.what_later_work_needs(_state(tmp_path), [{"id": "AC-1"}])

    assert reasons and "AC-1" in reasons[0] and "POST /api/signup" in reasons[0]


def test_a_route_a_later_test_file_calls_holds_the_deferral(tmp_path):
    later = "test('[AC-5] a note is deleted', async ({ request }) => { await request.post('/api/notes', {}); });\n"
    _suite(tmp_path, {**MOSTLY_PASSING, "AC-1": ["", "", ""], "AC-3": ["", "assert 500 == 201"]},
           later_files={"later.spec.js": later})

    reasons = foundation.what_later_work_needs(_state(tmp_path), [{"id": "AC-3"}])

    assert any("AC-3" in reason and "POST /api/notes" in reason for reason in reasons)


def test_a_failing_route_no_later_work_calls_keeps_the_old_answer(tmp_path):
    _suite(tmp_path, {**MOSTLY_PASSING, "AC-1": ["", "", ""], "AC-3": ["", "assert 500 == 201"]})

    assert foundation.what_later_work_needs(_state(tmp_path), [{"id": "AC-3"}]) == []


def test_a_failed_foundation_smoke_holds_the_deferral(tmp_path):
    _suite(tmp_path, {**MOSTLY_PASSING, "AC-1": ["", "", ""], "AC-3": ["", "assert 500 == 201"]})
    smoke.record(tmp_path, "test_round", smoke.Result(held=False, step="page", method="GET", path="/", status=404))

    reasons = foundation.what_later_work_needs(_state(tmp_path), [{"id": "AC-3"}])

    assert any("page answers with HTML" in reason and "404" in reason for reason in reasons)


def test_a_failing_sign_up_the_smoke_passed_holds_nothing_by_ownership(tmp_path):
    """LF.2398: the smoke made an account, signed in, made and read a record; the sign-up "owned" by a failing
    criterion is no reason to stop the sprint."""
    _suite(tmp_path, MOSTLY_PASSING)
    smoke.record(tmp_path, "test_round", smoke.Result(
        held=True, passed=["start", "sign_up", "sign_in", "create", "read"],
        routes=["POST /api/signup", "POST /api/signin", "POST /api/notes", "GET /api/notes"]))

    assert foundation.what_later_work_needs(_state(tmp_path), [{"id": "AC-1"}]) == []


def test_a_smoke_record_of_steps_alone_proves_the_account_routes_it_passed(tmp_path):
    _suite(tmp_path, MOSTLY_PASSING)
    smoke.record(tmp_path, "test_round", smoke.Result(held=True, passed=["start", "sign_up", "sign_in"]))

    assert foundation.what_later_work_needs(_state(tmp_path), [{"id": "AC-1"}]) == []


def test_a_route_the_smoke_did_not_pass_still_holds_the_deferral(tmp_path):
    _suite(tmp_path, {**MOSTLY_PASSING, "AC-1": ["", "", ""], "AC-2": ["", "", "assert 401 == 200"]})
    smoke.record(tmp_path, "test_round", smoke.Result(
        held=False, step="sign_in", method="POST", path="/api/signin", status=401, passed=["start", "sign_up"],
        routes=["POST /api/signup"]))

    reasons = foundation.what_later_work_needs(_state(tmp_path), [{"id": "AC-2"}])

    assert any("AC-2 fails and owns POST /api/signin" in reason for reason in reasons)


def test_the_smoke_names_the_routes_its_passed_steps_were_asked_at():
    plan = {"sign_in": {"signup": "/api/signup", "signin": "/api/signin"},
            "create": {"path": "/api/notes", "read": "/api/notes/{id}", "list": "/api/notes"}}

    assert smoke.routes_proved(plan, ["start", "sign_up", "sign_in"]) == ["POST /api/signup", "POST /api/signin"]
    assert smoke.routes_proved(plan, ["start", "sign_up", "sign_in", "create", "read"])[2:] == [
        "POST /api/notes", "GET /api/notes/{id}"]


# --- the smoke asks for the page ---------------------------------------------------------------------------------

class _Product(BaseHTTPRequestHandler):
    """Items over HTTP; `page` is what `/` answers: "missing" (404), "json" (200, not a page) or "html"."""

    page = "missing"
    items: dict = {}

    def log_message(self, *args):  # noqa: D401 - quiet
        pass

    def _answer(self, status, raw, kind):
        self.send_response(status)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):  # noqa: N802
        if self.path == "/api/items":
            return self._answer(200, json.dumps(list(type(self).items.values())).encode(), "application/json")
        if self.path == "/" and type(self).page == "html":
            return self._answer(200, b"<!doctype html><html><body><div id=root></div></body></html>", "text/html")
        if self.path == "/" and type(self).page == "json":
            return self._answer(200, b'{"status": "ok"}', "application/json")
        self._answer(404, b'{"detail": "Not Found"}', "application/json")

    def do_POST(self):  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers.get("content-length") or 0)) or b"{}")
        if self.path == "/api/items" and str(body.get("title") or "").strip():
            made = {"id": len(type(self).items) + 1, "title": body["title"]}
            type(self).items[str(made["id"])] = made
            return self._answer(201, json.dumps(made).encode(), "application/json")
        self._answer(422, b"{}", "application/json")


def _a_product(tmp_path, monkeypatch, *, page: str, kind: str):
    from app.stacks import contract

    project = tmp_path / "app"
    (project / "acceptance").mkdir(parents=True)
    handler = type("Product", (_Product,), {"page": page, "items": {}})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    (project / "acceptance" / "conftest.py").write_text(
        f"import pytest\n\n@pytest.fixture\ndef base_url():\n    return 'http://127.0.0.1:{server.server_port}'\n")
    monkeypatch.setattr(contract, "the_pack",
                        lambda root: (SimpleNamespace(probe_runner="pytest", kind=kind), {"project": "app"}))
    suite.save_criteria(tmp_path, [Criterion("AC-1", 'A user adds an item: POST /api/items with {"title": ...} '
                                                     "answers 201, and GET /api/items lists it.", "brief")])
    ic.record_at_lock(tmp_path, ["AC-1 POST /api/items -> 201", "AC-1 GET /api/items -> 200"])

    def run(argv, _kind, _project):
        env = {**os.environ, "NO_PROXY": "127.0.0.1,localhost", "no_proxy": "127.0.0.1,localhost"}
        done = subprocess.run([sys.executable, *argv[1:], "-o", "addopts="], cwd=project, capture_output=True,
                              text=True, env=env, timeout=180)
        return {"returncode": done.returncode, "stdout": done.stdout}

    monkeypatch.setattr(suite, "_sandbox_runner", lambda root: run)
    monkeypatch.setattr(suite, "is_locked", lambda root: True)
    return server


@pytest.mark.parametrize("page, status", [("missing", 404), ("json", 200)])
def test_a_product_with_a_page_whose_page_is_not_served_fails_the_smoke_there(tmp_path, monkeypatch, page, status):
    server = _a_product(tmp_path, monkeypatch, page=page, kind="fullstack")

    result = smoke.run(tmp_path)

    server.shutdown()
    assert (result.held, result.step, result.method, result.path, result.status) == (False, "page", "GET", "/", status)
    assert "GET /" in smoke.description(result)


def test_a_served_page_passes_and_the_smoke_goes_on(tmp_path, monkeypatch):
    server = _a_product(tmp_path, monkeypatch, page="html", kind="fullstack")

    result = smoke.run(tmp_path)

    server.shutdown()
    assert result.held is True and result.passed == ["start", "page", "create", "read"]
    assert result.routes == ["POST /api/items", "GET /api/items"]


def test_a_service_with_no_page_is_not_asked_for_one(tmp_path, monkeypatch):
    server = _a_product(tmp_path, monkeypatch, page="missing", kind="http_api")

    result = smoke.run(tmp_path)

    server.shutdown()
    assert result.held is True and "page" not in result.passed


def test_the_playwright_spec_asks_for_the_page_too(tmp_path):
    import shutil

    if shutil.which("node") is None:
        pytest.skip("no node to read the spec")
    plan, _ = smoke.the_smoke(ic.parse(["AC-1 POST /api/items -> 201"])[0], [{"title": "milk"}], page="/")
    (tmp_path / "smoke.spec.mjs").write_text(smoke.playwright_smoke([plan]))

    done = subprocess.run(["node", "--check", str(tmp_path / "smoke.spec.mjs")], capture_output=True, text=True)

    assert done.returncode == 0, done.stderr
    assert plan["page"] == "/"


# --- the plan's first sprint is the skeleton -------------------------------------------------------------------------

ADVICE = {"backend": ["Keep each handler under 40 lines."],
          "security_reliability": ["Hash passwords with a slow hash.", "Rate limit sign-in to 20 per 15 minutes."]}


def _advised_plan() -> SprintPlanOutput:
    return SprintPlanOutput(sprints=[
        SprintDefinition(goal="Accounts", user_value="v", criteria=["AC-1", "AC-2"], advice=["BE-1", "SR-2"],
                         in_scope=["Sign-up route (AC-1) with hashed passwords (SR-1)", "Rate limit on sign-in (SR-2)",
                                   "The page served at /"]),
        SprintDefinition(goal="Notes", user_value="v", criteria=["AC-3"], advice=[]),
    ])


def test_advice_placed_in_sprint_one_is_owed_from_sprint_two():
    from app.agents.advice_review import items_due

    plan, notes = plan_gate.with_the_skeleton_bare(_advised_plan())
    specification = a_specification(specialist_advice_decisions=[
        "BE-1: adopted - file_plan", "SR-1: adopted - security", "SR-2: adopted - security"])

    first, _ = items_due(ADVICE, specification, "security_reliability", plan, 0)
    second, _ = items_due(ADVICE, specification, "security_reliability", plan, 1)

    assert first == [] and [line.split(":")[0] for line in second] == ["SR-1", "SR-2"]
    assert "Sign-up route (AC-1) with hashed passwords" in plan.sprints[0].in_scope[0], "sprint 1 keeps its criterion"
    assert notes and "SR-2" in notes[0]


def test_a_plan_of_one_sprint_keeps_its_advice():
    plan = SprintPlanOutput(sprints=[_advised_plan().sprints[0]])

    assert plan_gate.with_the_skeleton_bare(plan) == (plan, [])


def test_the_sprint_planner_is_told_the_skeleton_and_its_plan_is_kept_bare(tmp_path):
    asked = []

    def gated(state, config, *, initial_request, output_key, **kwargs):
        asked.append(initial_request["messages"][-1]["content"])
        return {output_key: _advised_plan()}

    update = run_node("scrum_master", {
        "repository": SimpleNamespace(root_path=str(tmp_path)), "product_intake": {"product_name": "Notes"},
        "technical_specification": a_specification(specialist_advice_decisions=[
            "BE-1: adopted - file_plan", "SR-1: adopted - security", "SR-2: adopted - security"]),
        "specialist_advice": ADVICE,
    }, str(tmp_path), {
        "app.graph.workflow.create_scrum_master_agent": lambda **kwargs: MagicMock(),
        "app.graph.workflow._run_gated_agent": gated,
    })

    assert "sprint 1 is the thinnest whole path" in asked[0]
    assert "serves its page" in asked[0] and "builds none of the specialists' adopted advice" in asked[0]
    first = update["sprint_plan"].sprints[0]
    assert first.advice == [] and not any(re.search(r"\b(?:BE|SR)-\d", line) for line in first.in_scope)


def test_the_skeleton_rule_and_the_smoke_s_words_hold_no_product_words():
    failed = smoke.Result(held=False, step="page", method="GET", path="/", status=404, why="broken")
    defect = smoke.a_defect(failed, "frontend")

    assert not BANNED.search(plan_gate.SKELETON_RULE)
    assert not BANNED.search(" ".join([defect.description, defect.reproduction_steps, defect.expected_behavior]))
