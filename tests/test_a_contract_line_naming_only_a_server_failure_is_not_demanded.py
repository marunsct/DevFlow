"""A contract line whose only status is a server failure (`GET /items -> 500`) is never demanded of a working product.

Measured on one run: the specification listed, for each route, the 500 it answers when its database fails, and the
interface contract carried those as lines of their own (`GET /expenses -> 500`, `DELETE /expenses/{id} -> 500`). The
release probe asked each with an ordinary request and failed it for the 200 or 204 the working product gave, so a product
passing every hidden test and its locked suite was "not deliverable"; at the lock QA was told to write tests asserting
those 500s, which no black-box request can draw. A real 5xx on such a route is still a failure: its success line and the
server-error probe ask the same request.
"""
from __future__ import annotations

import ast
import json
import re
from types import SimpleNamespace
from xml.sax.saxutils import escape

from app.acceptance import contract_coverage as cc
from app.acceptance import interface_contract as ic
from app.acceptance import probe_coverage
from app.stacks import contract, pack_named

LINES = [
    "AC-1 POST /items -> 201",
    "AC-1 POST /items -> 500",
    "AC-2 GET /items -> 200",
    "AC-2 GET /items -> 500",
    "PUT /items/{item_id} -> 200",
    "PUT /items/{item_id} -> 404",
    "PUT /items/{item_id} -> 500",
    "DELETE /items/{item_id} -> 204",
    "DELETE /items/{item_id} -> 500",
]
SPECIFICATION = {"api_and_event_contracts": ['POST /items: body {"name": "pens", "amount": 3}']}


def _a_product(answers):
    """A stub of the pytest probe's run: each compiled case gets the status `answers(method, path)` gives it."""
    def run(argv, category, where, root):
        module = (root / where / ic.PYTEST_PROBE_FILE).read_text()
        cases = json.loads(ast.literal_eval(re.search(r"CASES = json\.loads\((.*)\)\n", module).group(1)))
        rows = []
        for case in cases:
            status = answers(case["method"], case["path"])
            failed = "" if status in case["allowed"] else f'<failure message="{escape(f"Received: {status}.")}"/>'
            rows.append(f'<testcase name="test_contract[{escape(case["id"])}]">{failed}</testcase>')
        (root / where / "test-results").mkdir(exist_ok=True)
        (root / where / ic.REPORT_FILE).write_text(
            f'<testsuites><testsuite name="c" tests="{len(rows)}">{"".join(rows)}</testsuite></testsuites>')
        return {"returncode": "0"}
    return run


def _released(tmp_path, monkeypatch, answers):
    monkeypatch.setattr(contract, "the_pack", lambda root: (SimpleNamespace(probe_runner="pytest"), {"project": "app"}))
    (tmp_path / "app").mkdir()
    ic.record_at_lock(tmp_path, LINES, specification=SPECIFICATION)
    run = _a_product(answers)
    return ic.what_the_contract_checks_find(tmp_path, runner=lambda argv, category, where: run(argv, category, where, tmp_path))


def _working(method, path):
    if "999999999" in path:
        return 404
    return {"GET": 200, "POST": 201, "PUT": 200, "DELETE": 204}[method]


def test_a_working_product_keeps_a_contract_that_names_its_server_failures(tmp_path, monkeypatch):
    gaps = _released(tmp_path, monkeypatch, _working)

    assert not [g for g in gaps if "does not keep its interface contract" in g]
    unchecked = next(g for g in gaps if "were not checked at release" in g)
    assert "AC-2 GET /items -> 500 (a server failure" in unchecked


def test_a_route_that_answers_500_still_breaks_the_contract(tmp_path, monkeypatch):
    gaps = _released(tmp_path, monkeypatch, lambda method, path: 500 if method == "GET" else _working(method, path))

    assert any("does not keep its interface contract" in g and "GET /items -> 200" in g for g in gaps)


def test_the_bare_request_probe_says_why_it_does_not_ask_a_server_failure_line():
    check = ic.parse(["AC-2 GET /items -> 500"])[0][0]

    assert not ic.checkable([check])
    assert "server failure" in probe_coverage.reason_a_line_is_not_probed(check)


def test_qa_is_not_told_to_assert_a_server_failure_no_request_can_draw(tmp_path):
    contract.write(tmp_path, pack_named("node-hono-native-api"), "items", "Items")
    (tmp_path / "items" / "acceptance").mkdir(parents=True)
    (tmp_path / "items" / "acceptance" / "api.spec.js").write_text(
        "const r = await request.get('/items');\nexpect(r.status()).toBe(200);\n"
        "const d = await request.delete(`/items/${id}`);\nexpect(d.status()).toBe(204);\n")

    assert cc.lines_with_no_test(tmp_path, [
        "AC-2 GET /items -> 200", "AC-2 GET /items -> 500",
        "DELETE /items/{id} -> 204", "DELETE /items/{id} -> 500", "DELETE /items/{id} -> 404",
    ]) == ["DELETE /items/{id} -> 404"]
