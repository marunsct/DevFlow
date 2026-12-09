"""A limit on how often one client may call, spent by the suite's own growth, is the suite's to repair (LF.1894-LF.1897).

Measured on a medium run: the product limited sign-ins to 20 in 15 minutes and sign-ups too; one service served the
whole acceptance suite; each earlier sprint's file signed up or signed in for each test, and a later sprint's file
spent more. 23 tests of the earlier files that had passed were then answered 429, the round raised the refusal as the
product's, and the sprint ran 257 active minutes against a budget of 126 with its fixers at product code.

- the writers of the suite are told, when the brief, criteria or specification state a limit, how not to spend it;
- before a fixer is sent, tests that fail on a refusal for calling too often go to the QA lead (any count since LF.2109);
- the dispute names them even when the judge kept them, and the repair is told the limit is the cause;
- a fixer told the product's limit is the cause is told what the suite's own start gives the product.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import the_fix_stage
from app import ci
from app.acceptance import order_dependence, requests, suite
from app.acceptance.criteria import Criterion
from app.graph import acceptance_nodes
from app.sprint import Defect

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
REFUSED = "Error: expect(received).toBe(expected) // Object.is equality\n\n    Expected: 200\n    Received: 429\n"
#: Tests of the earlier sprints, every one passing when the last sprint was accepted.
EARLIER = ["[AC-1] signs up a user", "[AC-1] signs in a user", "[AC-2] lists the items", "[AC-2] adds an item"]
#: The test this sprint's lock added.
ADDED = "[AC-5] shares an item with another user"


def _measured(root: Path, *, grown: bool = True, refused: int = 4) -> Path:
    """The last sprint accepted with every earlier test passing; the latest measurement refusing `refused` of them."""
    ci.save(root, ci.Snapshot(label="accepted", acceptance={f"items.spec.js › {name}": "passed" for name in EARLIER},
                              acceptance_ran=True), accepted=True)
    tests = [{"name": name, "outcome": "failed" if n < refused else "passed", "message": REFUSED if n < refused else ""}
             for n, name in enumerate(EARLIER)]
    criteria = {"AC-1": {"id": "AC-1", "text": "A user signs up and signs in", "status": "failed", "tests": tests[:2]},
                "AC-2": {"id": "AC-2", "text": "A user lists and adds items", "status": "failed", "tests": tests[2:]}}
    if grown:
        criteria["AC-5"] = {"id": "AC-5", "text": "A user shares an item", "status": "passed",
                            "tests": [{"name": ADDED, "outcome": "passed", "message": ""}]}
    (root / suite.RESULT_FILE).parent.mkdir(parents=True, exist_ok=True)
    (root / suite.RESULT_FILE).write_text(json.dumps({"ran": True, "criteria": criteria}))
    return root


def _the_refusal_defect() -> Defect:
    """The one defect the round raises for one refusal behind the failing tests."""
    return Defect(description=f"4 acceptance tests across 2 criteria are all answered 429 where they expect another "
                              f"answer: {acceptance_nodes.A_LIMIT_THE_SUITE_MEETS}.",
                  severity="blocking", reproduction_steps="Run the acceptance suite.",
                  expected_behavior="Each route answers as the interface says.",
                  actual_behavior="Every such call answers 429.", owner="backend", affected_files=[], found_in_round=1)


def _dispatched(root: Path, monkeypatch):
    monkeypatch.setattr("app.graph.workflow._a_dispute_may_be_held_now", lambda state, also=None: True)
    return the_fix_stage.run(root, the_fix_stage.a_state(root, _the_refusal_defect()))


# --- LF.1895: held for the QA lead before a fixer is sent -------------------------------------------------------------


def test_earlier_tests_refused_by_a_limit_only_since_the_suite_grew_go_to_the_lead_before_a_fixer(tmp_path, monkeypatch):
    root = _measured(tmp_path)

    update, seen = _dispatched(root, monkeypatch)

    assert update["stage"] == "acceptance_dispute" and update["dispute_returns_to"] == "test_and_triage"
    assert "agent loop" not in seen.events, "no fixer before the lead has judged the suite"
    reason = update["dispute_reason"]
    assert all(f"`{name}`" in reason for name in EARLIER)
    assert "429" in reason and "shared setup" in reason and "`CLIENT_RATE_LIMIT=1000`" in reason
    assert not BANNED.search(reason)


# --- LF.2109: any refusal for calling too often is the test server's contract broken, before any fixer ----------------


def test_a_single_refusal_with_no_test_added_since_goes_to_the_lead_before_a_fixer(tmp_path, monkeypatch):
    """Generalises LF.1895: by the test server's contract a measured 429 in any test, at any count, whether or not the
    suite grew, is the contract's fault before it is a fixer's."""
    root = _measured(tmp_path, grown=False, refused=1)

    update, seen = _dispatched(root, monkeypatch)

    assert update["stage"] == "acceptance_dispute"
    assert "agent loop" not in seen.events
    assert f"`{EARLIER[0]}`" in update["dispute_reason"]


def test_a_test_expecting_a_refusal_the_contract_rules_out_goes_to_the_lead_before_a_fixer(tmp_path, monkeypatch):
    """The other half of the measured collision: once the limit reads the acceptance start's count, the locked test
    that called 21 times for a 429 gets 200 - the contract's fault, not a limit for a fixer to tighten."""
    root = _measured(tmp_path, grown=False, refused=0)
    expected_a_refusal = "Error: expect(received).toBe(expected)\n\n    Expected: 429\n    Received: 200\n"
    saved = json.loads((root / suite.RESULT_FILE).read_text())
    saved["criteria"]["AC-1"]["tests"][0].update(outcome="failed", message=expected_a_refusal)
    (root / suite.RESULT_FILE).write_text(json.dumps(saved))

    update, seen = _dispatched(root, monkeypatch)

    assert update["stage"] == "acceptance_dispute"
    assert "expected" in update["dispute_reason"] and "identity of its own" in update["dispute_reason"]


# --- LF.1896: the dispute names them, and the repair is told the cause ------------------------------------------------


def _dispute(monkeypatch, tmp_path):
    """The dispute node shown the four refused tests; the QA lead calls none wrong, and every named one passes alone."""
    from workflow_node_stubs import run_node

    reopened = []
    failing = [(name, f"{name[1:5]}: a criterion", REFUSED) for name in EARLIER]
    run_node(monkeypatch, tmp_path, "acceptance_dispute", answer="the QA lead's ruling", overrides={
        "app.graph.workflow._the_locked_tests_still_failing": lambda state: list(failing),
        "app.acceptance.suite.suite_files": lambda root: [],
        "app.acceptance.requests.shares_one_service": lambda root: True,
        "app.agents.suite_dispute.build_dispute_request": lambda *a, **k: {"messages": [{"role": "user", "content": ""}]},
        "app.agents.suite_dispute.tests_it_names": lambda answer, names, **k: [],
        "app.graph.acceptance_nodes.tests_that_fail_alone": lambda root, named: ([], list(named)),
        "app.graph.acceptance_nodes.tests_whose_service_stayed_up": lambda root, named: (list(named), []),
        "app.acceptance.unstable.unchanged_since_the_suite_measured": lambda root: True,
        "app.graph.acceptance_nodes.reopen_the_suite_for":
            lambda state, to_repair, **kwargs: reopened.append(list(to_repair)) or {"stage": "acceptance_review"},
    }, current_sprint_index=0)
    return reopened


def test_the_dispute_sends_the_refused_tests_to_the_repair_though_the_judge_kept_them(monkeypatch, tmp_path):
    _measured(tmp_path)

    ((to_repair),) = _dispute(monkeypatch, tmp_path)

    assert sorted(line.split("`")[1] for line in to_repair) == sorted(EARLIER)
    told = to_repair[0]
    assert "429" in told and "shared setup" in told
    assert "read back what the service answered" not in told
    assert not BANNED.search(told)


def test_the_repair_of_a_test_refused_by_a_limit_is_told_how_the_suite_spends_it():
    told = order_dependence.repair_line("`[AC-1] signs in a user` fails.", REFUSED)

    assert "passed when its file ran alone" in told
    assert "sign in as few times as the suite needs" in told and "shared setup" in told
    assert "Assert no count that depends on how many requests" in told
    assert not BANNED.search(told)


# --- LF.1894: the writers are told how not to spend a stated limit ---------------------------------------------------


def _author(tmp_path: Path, brief: str, criterion: str = "A user signs in") -> str:
    request = requests.build_author_request(tmp_path, [Criterion("AC-1", criterion, "brief")], brief=brief)
    return " ".join(request["messages"][0]["content"].split())


def test_a_brief_that_limits_sign_ins_tells_the_writers_to_sign_in_once_and_share_it(tmp_path):
    said = _author(tmp_path, "Users sign in. Sign-in is limited to 20 attempts per 15 minutes per address.")

    assert "limits how often one client may call" in said
    assert "once, in the suite's shared setup" in said
    assert "unless it calls under a client identity of its own that no other test uses" in said
    assert "Assert no count that depends on how many requests the files before it made" in said


def test_a_criterion_stating_a_lockout_is_read_as_a_limit_too(tmp_path):
    said = _author(tmp_path, "Users sign in.", criterion="An account is locked out after five failed sign-ins")

    assert "once, in the suite's shared setup" in said


def test_a_brief_with_no_limit_adds_no_such_rule(tmp_path):
    said = _author(tmp_path, "Users keep a list of notes and sign in to see them.")

    assert "limits how often one client may call" not in said


def test_the_writers_rule_names_no_product_word(tmp_path):
    from app.acceptance import client_limits

    rule = client_limits.author_rule("Requests are rate limited.")

    assert rule and not BANNED.search(rule)


# --- LF.1897: a fixer told the product's limit is the cause --------------------------------------------------------


def test_the_fixer_is_told_the_suite_s_own_start_sets_only_the_port_and_the_data_directory():
    said = acceptance_nodes.A_LIMIT_THE_SUITE_MEETS

    assert "Keep the limit" in said and "size it for the use the brief describes" in said
    assert "`PORT`" in said and "`DATA_DIR`" in said and "`CLIENT_RATE_LIMIT`" in said
    assert not BANNED.search(said)
