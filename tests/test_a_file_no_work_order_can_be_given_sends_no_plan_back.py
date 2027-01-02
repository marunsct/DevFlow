"""The lead's plan goes back only for a file a work order could be given (M2.34).

Measured on one batch of runs: 188 plans sent back, most of them for a file of the locked acceptance suite, a test
report, a file the product makes in its data folder when it runs, or a module's dotted name.
"""
from __future__ import annotations

import re

import pytest

from app.agents.principal_architect import TechnicalSpecificationOutput
from app.agents.technical_lead import MilestonePlanOutput, SpecialistTask
from app.analysis.work_orders import readiness_problems, with_the_harness_s_files_left_out
from app.stacks import contract, pack_named


@pytest.fixture(autouse=True)
def _the_definition_of_ready_is_asked(monkeypatch):
    monkeypatch.setenv("WORKFLOW_WORK_ORDER_READINESS", "on")


def _workspace(tmp_path, specification: str = ""):
    contract.write(tmp_path, pack_named("node-hono-native-api"), "shop", "Shop")
    (tmp_path / "shop").mkdir(exist_ok=True)
    if specification:
        (tmp_path / "docs").mkdir()
        (tmp_path / "docs" / "technical_specification.md").write_text(specification)
    return tmp_path


def _order(role: str, *files: str, title: str = "An order") -> SpecialistTask:
    return SpecialistTask(specialist_role=role, title=title, task_description=title, files=list(files),
                          test_cases=["given a shop, when asked, then it answers"])


def _plan(*orders: SpecialistTask) -> MilestonePlanOutput:
    return MilestonePlanOutput(delegated_tasks=list(orders))


def _named(root, scope: str) -> list[str]:
    plan = _plan(_order("backend", "shop/src/app.ts"), _order("testing", "shop/tests/app.test.ts"))
    return [p for p in readiness_problems(plan, root, sprint_scope=scope) if "scope names" in p]


@pytest.mark.parametrize("scope, specification", [
    ("shop/acceptance/shop.spec.js - drives the service", ""),
    ("the restart is proved by shop.spec.js", "## File Plan\n- shop/acceptance/shop.spec.js - the suite\n"),
    ("`npm test` writes test-results/unit.xml", ""),
    ("the secret is made once in `DATA_DIR/jwt-secret.txt`", ""),
    ("jwt-secret.txt is reused on a later start", "The service makes `<DATA_DIR>/jwt-secret.txt`, mode 0600."),
    ("`shop_store.db` opens the store; the data directory holds it",
     "## File Plan\n- shop/shop_store/db.py - the store, imported as `shop_store.db`\n"),
    ("the only class importing `java.sql`", ""),
], ids=["the-suite-s", "the-suite-s-by-the-specification", "a-report", "made-at-run-time",
        "made-at-run-time-by-the-specification", "a-module-beside-its-file", "a-module-imported"])
def test_a_name_no_work_order_can_be_given_is_no_problem(tmp_path, scope, specification) -> None:
    found = _named(_workspace(tmp_path, specification), scope)
    assert not any(name in " ".join(found) for name in
                   ("shop.spec.js", "unit.xml", "jwt-secret.txt", "shop_store.db", "java.sql")), found


@pytest.mark.parametrize("scope, name", [
    ("shop/src/orders.ts - the orders", "orders.ts"),
    # The same name in the suite's folder and in the unit tests': the second is somebody's.
    ("shop/acceptance/orders.test.ts and shop/tests/orders.test.ts", "orders.test.ts"),
    ("orders.ts imports `prices.ts`", "prices.ts"),
])
def test_a_file_somebody_must_write_still_sends_the_plan_back(tmp_path, scope, name) -> None:
    assert name in " ".join(_named(_workspace(tmp_path), scope))


def _locked(root):
    from app.acceptance import suite

    folder = root / "shop" / "acceptance"
    folder.mkdir(parents=True)
    (folder / "suite.spec.js").write_text("// [AC-1]\n")
    suite.lock(root)
    return root


def test_a_work_order_for_the_locked_suite_alone_is_not_handed_out(tmp_path) -> None:
    plan = with_the_harness_s_files_left_out(_plan(
        _order("backend", "shop/src/app.ts"), _order("testing", "shop/tests/app.test.ts"),
        _order("testing", "shop/acceptance/orders.spec.js", title="Write the acceptance file"),
    ), _locked(_workspace(tmp_path)))
    assert [task.files for task in plan.delegated_tasks] == [["shop/src/app.ts"], ["shop/tests/app.test.ts"]]
    assert "Write the acceptance file" in " ".join(plan.integration_notes)


def test_a_plan_of_nothing_else_keeps_its_work_order(tmp_path) -> None:
    plan = with_the_harness_s_files_left_out(
        _plan(_order("testing", "shop/acceptance/orders.spec.js")), _locked(_workspace(tmp_path)))
    assert len(plan.delegated_tasks) == 1


def test_the_architect_is_told_to_plan_no_suite_file_in_plain_words() -> None:
    told = TechnicalSpecificationOutput.model_fields["file_plan"].description
    assert "Leave out the acceptance suite's own test files" in told
    assert not re.search(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", told, re.I)
