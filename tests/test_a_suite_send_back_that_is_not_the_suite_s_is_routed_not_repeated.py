"""A suite send-back that cannot be the suite's is routed to the product, and an unchanged one is not sent again.

Fable deep review 2026-12-10, B5. Measured over 15 runs: the suite's writers made 51 visits, and 14 wrote nothing
(47 minutes).

- One run: a locked test's failure read "fails because of an error in the test's own code ... NameError: name
  'auth_owner' is not defined"; the `NameError` was raised in the service's own module and logged by the service.
  Every repair visit wrote nothing and named that module in its blockers; nothing read them; the suite was sent back
  seven times (40 minutes), and a dispute then cut two criteria from a product that passed every hidden test.
- 9 of 34 send-backs repeated only findings sent the visit before; all 9 visits wrote nothing.
- On two command-line families, "the suite runs against one service" was raised about 19 times on suites whose
  harness-kept setup runs each test in its own empty directory.
"""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from app.acceptance import check_findings, suite
from app.acceptance.criteria import Criterion
from app.graph import acceptance_nodes as nodes
from app.stacks import contract, pack_named

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
CONFIG = {"configurable": {"thread_id": "t"}}
CTX = nodes.Context(model=None, judgement_model=None, checkpointer=None, repo_root=None)

#: The product's own error, as the test quoted the service's output when it would not answer.
PRODUCT_S_NAME_ERROR = (
    "AssertionError: the service never answered /health\n"
    "Traceback (most recent call last):\n"
    '  File "/workspace/notes/notes_api/main.py", line 141, in <module>\n'
    "    owner = auth_owner()\n"
    "NameError: name 'auth_owner' is not defined\n"
)
#: The test's own error: a name its own code never defined.
TEST_S_NAME_ERROR = (
    "acceptance/test_notes.py:12: in test_ac1_adds\n"
    "    created = make_note(base_url)\n"
    "E   NameError: name 'make_note' is not defined\n"
)
#: The same product error with no frame, while the service logged it.
BARE_NAME_ERROR = "E   NameError: name 'auth_owner' is not defined\n"


def _a_service(root: Path) -> Path:
    contract.write(root, pack_named("python-http-api"), "notes", "Notes")
    project = root / "notes"
    (project / "notes_api").mkdir(parents=True)
    (project / "notes_api" / "main.py").write_text("owner = auth_owner()\n")
    (project / "acceptance").mkdir()
    (project / "acceptance" / "test_notes.py").write_text("def test_ac1_adds(base_url):\n    make_note(base_url)\n")
    suite.save_criteria(root, [Criterion("AC-1", "A note can be added", "brief")])
    return project


def _failed(message: str, server_log: str = "") -> Any:
    return SimpleNamespace(ran=True, server_log=server_log, report=SimpleNamespace(found=True, tests=[
        SimpleNamespace(name="test_ac1_adds", outcome="failed", message=message)]))


# --- the classifier ---------------------------------------------------------------------------------------------

def test_an_error_raised_in_the_product_s_own_code_is_not_the_test_s(tmp_path: Path) -> None:
    _a_service(tmp_path)

    assert suite.tests_that_broke_themselves(tmp_path, _failed(PRODUCT_S_NAME_ERROR)) == []


def test_an_error_the_service_logged_is_not_the_test_s(tmp_path: Path) -> None:
    _a_service(tmp_path)
    logged = "Traceback (most recent call last):\nNameError: name 'auth_owner' is not defined\n"

    assert suite.tests_that_broke_themselves(tmp_path, _failed(BARE_NAME_ERROR, server_log=logged)) == []


def test_an_error_raised_in_the_test_s_own_code_is_still_the_test_s(tmp_path: Path) -> None:
    _a_service(tmp_path)

    [found] = suite.tests_that_broke_themselves(tmp_path, _failed(TEST_S_NAME_ERROR))

    assert "error in the test's own code" in found and "make_note" in found


# --- a repair visit that wrote nothing and named the product ------------------------------------------------------

class _Writers:
    """The suite's writers on a repair: they change nothing and answer with `blockers`."""

    def __init__(self, blockers: list[str]):
        self.blockers, self.visits = blockers, 0

    def __call__(self, state, config, *, stage_name, agent, initial_request, output_key, next_stage):
        self.visits += 1
        return {output_key: SimpleNamespace(blockers=self.blockers), "stage": next_stage}


def _a_repair(root: Path, monkeypatch: pytest.MonkeyPatch, blockers: list[str]) -> dict[str, Any]:
    _a_service(root)
    (root / ".project-directory").write_text("notes\n")
    suite.lock(root)
    suite.repairing(root, ["test_ac1_adds"])
    monkeypatch.setattr("app.graph.workflow._run_gated_agent", _Writers(blockers))
    monkeypatch.setattr("app.agents.specialists.create_specialist_agent", lambda *a, **k: object())
    monkeypatch.setattr(suite, "run", lambda root_, **kw: suite.AcceptanceResult(ran=True, command="pytest"))
    return {
        "repository": SimpleNamespace(root_path=str(root)),
        "document": SimpleNamespace(text="# Brief\n## Features\n- A note can be added\n"),
        "product_intake": SimpleNamespace(product_name="Notes", success_measures=[]),
        "stack_selection": SimpleNamespace(technology_stack=SimpleNamespace(product_kind="http_api")),
        "acceptance_return_to": "test_and_triage",
        "acceptance_round": 0,
        "acceptance_feedback": ["`test_ac1_adds` fails because of an error in the test's own code"],
    }


def test_a_repair_that_changed_nothing_and_named_the_product_s_code_raises_a_product_defect(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _a_repair(tmp_path, monkeypatch, [
        "test_ac1_adds is right: the NameError is raised at notes_api/main.py line 141, the product's own module"])

    update = nodes.acceptance_author(state, CONFIG, CTX)

    assert update["stage"] == "test_and_triage", "back to the run, not to another review of an unchanged suite"
    assert update["acceptance_open_problems"] == [], "the finding is withdrawn"
    [defect] = update["review_defects"]
    assert defect.affected_files == ["notes_api/main.py"]
    assert "notes_api/main.py line 141" in defect.actual_behavior
    assert suite.is_locked(tmp_path)
    assert not BANNED.search(defect.description + defect.expected_behavior + defect.reproduction_steps)


def test_a_repair_that_named_no_product_file_goes_to_its_review_as_before(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _a_repair(tmp_path, monkeypatch, ["the test looks right to me"])

    update = nodes.acceptance_author(state, CONFIG, CTX)

    assert update["stage"] == "acceptance_review"
    assert not update.get("review_defects")
    assert check_findings.the_last_visit_wrote_nothing(tmp_path)


# --- an unchanged finding is not sent again -----------------------------------------------------------------------

SPEC = """test('[AC-1] adds', async () => {});
test('[AC-2] delete answers json', async ({ request }) => {
  const res = await request.delete('/notes/1');
  expect(res.headers()['content-type']).toContain('application/json');
});
test('[AC-3] persists', async () => {});
"""


class _TheQaLead:
    def __init__(self):
        self.requests: list[str] = []

    def __call__(self, state, config, *, output_key, next_stage, initial_request, **kwargs):
        self.requests.append(initial_request["messages"][-1]["content"])
        return {output_key: SimpleNamespace(approved=True, findings=[]), "stage": next_stage}


def test_a_finding_the_writers_answered_by_changing_nothing_is_not_sent_to_them_again(tmp_path: Path) -> None:
    from workflow_nodes import an_acceptance_review

    contract.write(tmp_path, pack_named("node-hono-native-api"), "notes", "Notes")
    lead = _TheQaLead()

    def review() -> dict[str, Any]:
        return an_acceptance_review(
            tmp_path, SPEC, failed=["[AC-1] adds", "[AC-2] delete answers json", "[AC-3] persists"],
            state={"technical_specification": SimpleNamespace(interface_contract=["AC-2 DELETE /notes/{id} -> 204"]),
                   "acceptance_round": 1},
            patches={"app.graph.workflow._run_gated_agent": lead})

    first = review()
    assert [item for item in first["acceptance_feedback"] if "204" in item]
    check_findings.visited(tmp_path, wrote=False)  # the writers' visit in between changed nothing

    second = review()

    assert not [item for item in second.get("acceptance_feedback") or [] if "204" in item]
    assert lead.requests and "204" in lead.requests[-1].split(check_findings.SUSPECTED_HEADING, 1)[1]


# --- the shared-record finding needs a shared service ---------------------------------------------------------------

SHARED = '''
def test_ac9_lists_none(run_cli):
    run_cli("add", "notes.txt")
    assert run_cli("list").stdout.splitlines() == []


def test_ac10_adds(run_cli):
    assert run_cli("add", "notes.txt").returncode == 0
'''


@pytest.mark.parametrize(("pack", "found"), [("python-cli", False), ("python-http-api", True)])
def test_a_record_shared_between_tests_is_a_finding_only_where_they_share_a_service(
    tmp_path: Path, pack: str, found: bool,
) -> None:
    contract.write(tmp_path, pack_named(pack), "notes", "Notes")
    (tmp_path / ".project-directory").write_text("notes\n")
    (tmp_path / "notes" / "acceptance").mkdir(parents=True)
    (tmp_path / "notes" / "acceptance" / "test_notes.py").write_text(SHARED)
    message = "assert ['notes.txt'] == []\n  Left contains 1 more item"

    findings = suite.tests_that_make_what_other_tests_make(tmp_path, _failed_named("test_ac9_lists_none", message))

    assert bool(findings) is found


def _failed_named(name: str, message: str) -> Any:
    return SimpleNamespace(ran=True, report=SimpleNamespace(found=True, tests=[
        SimpleNamespace(name=name, outcome="failed", message=message)]))
