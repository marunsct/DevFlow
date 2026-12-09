"""The test server's contract is stated before any test is written, and kept (LF.2109).

Measured on two medium runs: a sign-in limit the brief never asked for came from adopted security advice into the
sprint plan; a locked test required it; 72 other tests signed in 78 times from one address against one service. The
reconciliation before the lock read only four sections of the specification and left no record, so the acceptance start
gave the product no count, the product grew limit variables nothing set, and 22 of the final 37 failures were 429.

- the acceptance start gives `CLIENT_RATE_LIMIT` to every command that tests the product, whatever was reconciled;
- the stages that write and judge the specification are told the contract from the first draft;
- a limit written in the sprint plan, the criteria or adopted advice is reconciled like one in the specification.
"""
from __future__ import annotations

import re
import subprocess
from types import SimpleNamespace

import pytest

from app.acceptance import client_limits, suite
from app.acceptance.criteria import Criterion
from app.agents.scrum_master import SprintDefinition, SprintPlanOutput
from app.agents.shared_facts import what_the_setup_decides
from app.stacks import pack_named
from tests.the_acceptance_review import a_service_suite

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

#: The measured plan's sentence, from adopted security advice.
THE_PLAN_S_LIMIT = "Rate limiting on register (5/15min) and login (20/15min) per IP"
#: A suite whose every test signs in, as the measured one did.
SIGNS_IN = """import { test, expect } from '@playwright/test';
""" + "".join(f"""test('[AC-1] signs in {n}', async ({{ request }}) => {{
  const signedIn = await request.post('/api/auth/login', {{ data: {{ email: 'a@x.io', password: 'pw123456' }} }});
  expect(signedIn.status()).toBe(200);
}});
""" for n in range(30))


def _a_test_command_s_environment(root, monkeypatch) -> dict:
    from app.tools import sandbox

    given: dict = {}

    def run(argv, **kwargs):
        given.update(kwargs["env"])
        return subprocess.CompletedProcess(argv, 0, "ok", "")

    monkeypatch.setattr(sandbox, "_run_and_watch_the_tree", run)
    monkeypatch.setattr(sandbox.SandboxExecutor, "_resolve_executable",
                        staticmethod(lambda name, *a, **k: "/usr/bin/" + name))
    sandbox.SandboxExecutor._execute_here(["npm", "test"], str(root), "testing_specialist", "test", 30, None)
    return given


def test_a_test_command_gives_the_product_the_count_though_no_limit_was_ever_reconciled(tmp_path, monkeypatch):
    a_service_suite(tmp_path, SIGNS_IN)

    given = _a_test_command_s_environment(tmp_path, monkeypatch)

    assert given["CLIENT_RATE_LIMIT"] == "1000"


def _a_state(root, *, specification=None, sprint_plan=None, advice=None) -> dict:
    return {"repository": SimpleNamespace(root_path=str(root)), "document": SimpleNamespace(text="Users sign in."),
            "technical_specification": specification or SimpleNamespace(
                security_and_privacy=["Passwords are hashed."], interface_contract=[],
                specialist_advice_decisions=["SR-1: adopted - security_and_privacy"]),
            **({"sprint_plan": sprint_plan} if sprint_plan is not None else {}),
            **({"specialist_advice": advice} if advice is not None else {})}


@pytest.mark.parametrize("where", ["the sprint plan", "the criteria", "adopted advice"])
def test_a_limit_written_outside_the_specification_is_reconciled_before_the_lock(tmp_path, where):
    root = a_service_suite(tmp_path, SIGNS_IN)
    plan = SprintPlanOutput(sprints=[SprintDefinition(goal="Accounts", user_value="v", criteria=["AC-1"],
                                                      security_checks=[THE_PLAN_S_LIMIT])])
    if where == "the criteria":
        suite.save_criteria(root, [Criterion("AC-1", "Users sign in", "brief"),
                                   Criterion("AC-2", f"{THE_PLAN_S_LIMIT}.", "specialist")])
    state = _a_state(root, sprint_plan=plan if where == "the sprint plan" else None,
                     advice={"security_reliability": [THE_PLAN_S_LIMIT]} if where == "adopted advice" else None)

    finding = client_limits.reconcile_before_the_lock(state, {})

    assert "allows 20 per 15 min" in finding and "declined for this release" in finding
    assert (root / client_limits.RECORD_FILE).is_file()


def test_declined_advice_sets_no_limit(tmp_path):
    root = a_service_suite(tmp_path, SIGNS_IN)
    specification = SimpleNamespace(security_and_privacy=[], interface_contract=[],
                                    specialist_advice_decisions=["SR-1: declined - the brief asks for no limit"])
    state = _a_state(root, specification=specification, advice={"security_reliability": [THE_PLAN_S_LIMIT]})

    assert client_limits.reconcile_before_the_lock(state, {}) == ""


@pytest.mark.parametrize("pack", ["node-hono-native-api", "python-http-api", "fullstack-react-fastapi"])
def test_the_design_stages_of_a_service_are_told_the_test_server_s_contract(pack):
    told = "\n".join(what_the_setup_decides(pack_named(pack), "app", "app"))

    assert "`CLIENT_RATE_LIMIT`" in told and "one address" in told
    assert "unless it calls under a client identity of its own that no other test uses" in told


def test_a_library_s_design_stages_are_told_no_test_server_contract():
    told = "\n".join(what_the_setup_decides(pack_named("python-library"), "lib", "lib"))

    assert "CLIENT_RATE_LIMIT" not in told


def test_the_contract_names_no_product_word():
    assert not BANNED.search(client_limits.TEST_SERVER_CONTRACT)
    assert not BANNED.search(client_limits.SPEND_A_LIMIT_ONCE)
