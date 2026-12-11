"""A test that holds a summary of the whole store to exact values, on a service every test writes to, cannot pass (LF.2068).

Measured on one service run: a summary route gave one total per category of every record stored, and locked tests made
a record or two and expected the summary to hold exactly their own sums - `set(totals.keys()) == {"rent"}` ("no other
categories"), `totals == {}` after deleting their own record, `totals["groceries"] == 50.0` on a category every other
test also wrote. The suite starts the service once for all its tests, so no product could pass them. No check named
them (the list checks read a list's length on a route tests write to); the dispute called six wrong on judgement alone,
three went past its cap and shipped deferred saying they "may not be repaired again", though none had been repaired.
These files are read as text, never run.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

import pytest

from app.acceptance import junit, spec_dry_run, suite
from app.stacks import contract, pack_named

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
CHECK = "tests_that_hold_a_summary_of_a_shared_store_exactly"

SUITE = '''import httpx


def test_ac1_total_after_create(base_url):
    resp = httpx.post(f"{base_url}/expenses", json={"amount": 50.0, "category": "groceries"})
    assert resp.status_code == 201
    totals = httpx.get(f"{base_url}/categories/totals").json()
    assert totals["groceries"] == 50.0


def test_ac1_totals_after_delete(base_url):
    created = httpx.post(f"{base_url}/expenses", json={"amount": 20.0, "category": "rent"})
    httpx.delete(f"{base_url}/expenses/{created.json()['id']}")
    totals_resp = httpx.get(f"{base_url}/categories/totals")
    assert totals_resp.json() == {}


def test_ac1_only_its_categories(base_url):
    httpx.post(f"{base_url}/expenses", json={"amount": 30.0, "category": "rent"})
    totals = httpx.get(f"{base_url}/categories/totals").json()
    # No other categories should be present
    assert set(totals.keys()) == {"rent"}, f"got {totals}"


def test_ac1_category_moves(base_url):
    created = httpx.post(f"{base_url}/expenses", json={"amount": 25.0, "category": "groceries"})
    httpx.put(f"{base_url}/expenses/{created.json()['id']}", json={"category": "utilities"})
    totals = httpx.get(f"{base_url}/categories/totals").json()
    assert "groceries" not in totals
'''
NAMES = ["test_ac1_total_after_create", "test_ac1_totals_after_delete", "test_ac1_only_its_categories",
         "test_ac1_category_moves"]


def _suite(tmp_path, text, pack="python-http-api"):
    contract.write(tmp_path, pack_named(pack), "expenses", "Expenses")
    folder = tmp_path / "expenses" / "acceptance"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "test_totals.py").write_text(text)
    return tmp_path


def _named(root, result=None):
    return [re.search(r"`(test_\w+)`", found).group(1)
            for found in suite.tests_that_hold_a_summary_of_a_shared_store_exactly(root, result)]


def test_each_test_holding_the_whole_store_s_summary_exactly_is_named_before_the_lock(tmp_path, monkeypatch):
    monkeypatch.setattr(spec_dry_run, "findings", lambda root: [])
    root = _suite(tmp_path, SUITE)

    found = suite.tests_that_cannot_pass(root, suite.AcceptanceResult(ran=False))
    mine = [item for item in found if found.checks[item] == CHECK]

    assert [re.search(r"`(test_\w+)`", item).group(1) for item in mine] == NAMES
    assert all("`expenses/acceptance/test_totals.py` line" in item and "`/categories/totals`" in item for item in mine)
    by_name = dict(zip(NAMES, mine))
    assert "\"groceries\"" in by_name["test_ac1_total_after_create"]
    assert "value no other test uses" in by_name["test_ac1_total_after_create"]
    assert "before the test's own change" in by_name["test_ac1_total_after_create"]
    assert "never that nothing else is there" in by_name["test_ac1_only_its_categories"]
    assert "removes every record through the product first" in by_name["test_ac1_totals_after_delete"]
    assert not any(BANNED.search(item) for item in mine)


WRITER = '''import httpx


def test_ac1_other_writer(base_url):
    resp = httpx.post(f"{base_url}/expenses", json={"amount": 7.0, "category": "groceries"})
    assert resp.status_code == 201

'''


@pytest.mark.parametrize("test", [
    # Keys only this test writes.
    '''def test_ac1_own_category(base_url):
    httpx.post(f"{base_url}/expenses", json={"amount": 50.0, "category": "solo-cat"})
    totals = httpx.get(f"{base_url}/categories/totals").json()
    assert totals["solo-cat"] == 50.0
''',
    # The store emptied first, by a loop over what the service lists.
    '''def test_ac1_empty(base_url):
    listed = httpx.get(f"{base_url}/expenses")
    for expense in listed.json():
        httpx.delete(f"{base_url}/expenses/{expense['id']}")
    httpx.post(f"{base_url}/expenses", json={"amount": 5.0, "category": "groceries"})
    totals = httpx.get(f"{base_url}/categories/totals").json()
    assert totals == {"groceries": 5.0}
''',
    # ... or by a helper that does so.
    '''def _delete_all_expenses(base_url):
    ids = [e["id"] for e in httpx.get(f"{base_url}/expenses").json()]
    for eid in ids:
        httpx.delete(f"{base_url}/expenses/{eid}")


def test_ac1_empty(base_url):
    _delete_all_expenses(base_url)
    resp = httpx.get(f"{base_url}/categories/totals")
    assert resp.json() == {}
''',
    # Read before the test's own change and compared after.
    '''def test_ac1_moves_by_its_own(base_url):
    before = httpx.get(f"{base_url}/categories/totals").json().get("groceries", 0)
    httpx.post(f"{base_url}/expenses", json={"amount": 50.0, "category": "groceries"})
    totals = httpx.get(f"{base_url}/categories/totals").json()
    assert totals["groceries"] == before + 50.0
''',
    # A fixed answer of a route nobody writes, and a record's own fields.
    '''def test_ac1_health(base_url):
    created = httpx.post(f"{base_url}/expenses", json={"amount": 1.0, "category": "groceries"})
    assert set(created.json().keys()) == {"id", "amount", "category"}
    health = httpx.get(f"{base_url}/health").json()
    assert health == {"status": "ok"}
''',
], ids=["own-key", "emptied-by-a-loop", "emptied-by-a-helper", "before-and-after", "fixed-shape"])
def test_a_fair_summary_test_is_left_alone(tmp_path, test):
    assert _named(_suite(tmp_path, WRITER + test)) == []


def test_a_figure_over_every_record_is_named(tmp_path):
    test = '''def test_ac1_count(base_url):
    httpx.post(f"{base_url}/expenses", json={"amount": 1.0, "category": "solo-cat"})
    stats = httpx.get(f"{base_url}/stats").json()
    assert stats["expense_count"] == 1
'''
    [found] = suite.tests_that_hold_a_summary_of_a_shared_store_exactly(_suite(tmp_path, WRITER + test))
    assert "`test_ac1_count`" in found and "a figure over every record" in found and "`/stats`" in found


def test_a_command_line_suite_is_not_read(tmp_path):
    assert _named(_suite(tmp_path, SUITE, pack="python-cli")) == []


def _ran(**outcomes):
    """Results for SUITE's tests: each name failed with the message given; the rest passed."""
    return suite.AcceptanceResult(ran=True, report=junit.Report(tests=[
        junit.TestResult(name=f"acceptance.test_totals.{name}", outcome="failed" if name in outcomes else "passed",
                         message=outcomes.get(name, "")) for name in NAMES], found=True))


@pytest.mark.parametrize("name, message", [
    ("test_ac1_total_after_create", "AssertionError: assert 199.5 == 50.0"),
    ("test_ac1_totals_after_delete",
     "AssertionError: assert {'groceries'...: 25.0} == {}\n  Left contains 2 more items:\n"
     "  {'groceries': 199.5, 'utilities': 25.0}"),
    ("test_ac1_only_its_categories",
     "AssertionError: assert {'groceries', 'rent'} == {'rent'}\n  Extra items in the left set:\n  'groceries'"),
    ("test_ac1_category_moves",
     "AssertionError: assert 'groceries' not in {'groceries': 50.0, 'rent': 30.0, 'utilities': 25.0}"),
], ids=["more-summed", "more-entries", "more-keys", "absent"])
def test_once_locked_a_failure_showing_other_tests_records_is_named(tmp_path, name, message):
    assert _named(_suite(tmp_path, SUITE), _ran(**{name: message})) == [name]


@pytest.mark.parametrize("name, message", [
    ("test_ac1_total_after_create", "AssertionError: assert 20.0 == 50.0"),
    ("test_ac1_total_after_create", "AssertionError: assert 500 == 201"),
    ("test_ac1_only_its_categories", "AssertionError: assert set() == {'rent'}\n  Extra items in the right set:\n  'rent'"),
], ids=["fewer-summed", "stopped-earlier", "nothing-there"])
def test_once_locked_a_failure_showing_none_is_the_product_s(tmp_path, name, message):
    assert _named(_suite(tmp_path, SUITE), _ran(**{name: message})) == []


def test_a_passing_test_is_never_named(tmp_path):
    assert _named(_suite(tmp_path, SUITE), _ran()) == []


def test_the_suite_s_writer_and_reviewer_are_told_to_check_a_summary_at_their_own_values_only():
    from app.acceptance import requests
    from app.agents import acceptance_reviewer

    for rule in (requests.TESTS_ASSUME_ONLY_WHAT_THEY_MADE, acceptance_reviewer.TESTS_ASSUME_ONLY_WHAT_THEY_MADE):
        assert "checked only at the entries of values no other test uses" in rule
        assert "never as a whole or by its whole set of keys" in rule
        assert not BANNED.search(rule)


# The dispute (LF.1998): a ruling the harness's own check proves is no judgement, takes no place under the cap, and goes
# to the repair; a ruling on judgement alone past the cap, on a test already repaired once (LF.2187), is deferred saying
# why.
#: As the dispute is shown them: a pytest test by its own name.
FAILING = [("test_ac1_total_after_create", "AC-1: totals are right", "assert 199.5 == 50.0"),
           ("test_ac2_judged", "AC-2: a judged criterion", "assert 1 == 2")]
RULINGS = ["`test_ac1_total_after_create` cannot pass: other tests write \"groceries\" too.",
           "`test_ac2_judged` asserts what the standard never says."]


def _dispute(monkeypatch, tmp_path):
    from workflow_node_stubs import run_node

    from app.graph.dispute_outcomes import OUTCOMES_FILE

    root = _suite(tmp_path, SUITE + "\n\ndef test_ac2_judged(base_url):\n    assert 1 == 2\n")
    seen = SimpleNamespace(reopened=[])

    def reopen(state, to_repair, **kwargs):
        seen.reopened.append(list(to_repair))
        return {"stage": "acceptance_review"}

    run_node(monkeypatch, root, "acceptance_dispute", answer="the QA lead's ruling", overrides={
        "app.graph.workflow._the_locked_tests_still_failing": lambda state: list(FAILING),
        "app.agents.suite_dispute.build_dispute_request": lambda *a, **k: {"messages": [{"role": "user", "content": ""}]},
        "app.agents.suite_dispute.tests_it_names": lambda answer, names, **k: list(RULINGS),
        "app.graph.acceptance_nodes.tests_that_fail_alone": lambda root, named: (list(named), []),
        "app.graph.acceptance_nodes.tests_whose_service_stayed_up": lambda root, named: (list(named), []),
        "app.graph.acceptance_nodes.reopen_the_suite_for": reopen,
    }, current_sprint_index=0, suite_reclassified_causes=3, suite_repaired_tests=["test_ac2_judged"])
    seen.outcome = json.loads((root / OUTCOMES_FILE).read_text().splitlines()[-1])
    return seen


def test_with_the_cap_spent_a_summary_test_the_check_proves_goes_to_the_repair(monkeypatch, tmp_path):
    seen = _dispute(monkeypatch, tmp_path)

    [to_repair] = seen.reopened
    assert [line.split("`")[1] for line in to_repair] == ["test_ac1_total_after_create"]
    assert seen.outcome["past_the_cap"] == ["test_ac2_judged"]


def test_a_judged_test_past_the_cap_is_deferred_saying_it_had_its_repair(monkeypatch, tmp_path):
    _dispute(monkeypatch, tmp_path)

    reason = suite.deferred(tmp_path)["AC-2"]
    assert reason.startswith(suite.DEFERRED_BY_THE_HARNESS[1])
    assert "again after its repair" in reason and "may not be repaired again" not in reason
    assert "AC-1" not in suite.deferred(tmp_path)
