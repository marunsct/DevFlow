"""A locked test that passes alone and fails beside the rest of the suite, on the same product, is the suite's fault or
the product's, and the harness acts on which (LF.1708-1711).

Measured on one run (a Go service, three spec files on one shared service): each file counted ids for itself from 1 and
asserted the service gave those, while the notes of the files before it were already in the one store. The dispute
ruled six such tests wrong, ran them alone, saw all six pass and kept them locked; fix stages and two re-plans then went
at a right product against tests that fail only beside the rest of the suite.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

from app.acceptance import junit, order_dependence, requests, spec_dry_run, suite
from app.acceptance.criteria import Criterion
from app.graph import acceptance_nodes
from app.graph.dispute_outcomes import OUTCOMES_FILE
from app.stacks import contract, pack_named

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

#: Two whole-suite failures as the runner printed them on that run: the product answered, with another id.
ANOTHER_ID = ("Error: expect(received).toBe(expected) // Object.is equality\n\n    Expected: 1\n    Received: 6\n\n"
              "    > 34 |   expect(note.id).toBe(id);\n")
NOT_FOUND = "Error: expect(received).toBeDefined()\n\n    Received: undefined\n"
#: The product itself failed under the whole suite.
SERVER_ERROR = "Error: expect(received).toBe(expected) // Object.is equality\n\n    Expected: 200\n    Received: 500\n"

FAILING = [
    ("[AC-7] note response has exactly id", "AC-7: A note is JSON", ANOTHER_ID),
    ("[AC-8] POST /notes returns 201", "AC-8: POST creates a note", ANOTHER_ID),
    ("[AC-9] GET /notes returns an array", "AC-9: GET lists the notes", NOT_FOUND),
    ("[AC-10] GET /notes/{id} returns the note", "AC-10: GET fetches a note", SERVER_ERROR),
]
RULINGS = [f"`{name}` asserts a value its own code never guarantees." for name, _, _ in FAILING]


def _dispute(monkeypatch, tmp_path, *, unchanged: bool, failing=FAILING, rulings=RULINGS):
    """The dispute node on `failing`: the QA lead calls `rulings` wrong and every one of them passes alone."""
    from workflow_node_stubs import run_node

    seen = SimpleNamespace(reopened=[], deferred=[])

    def reopen(state, to_repair, **kwargs):
        seen.reopened.append((list(to_repair), kwargs))
        return {"stage": "acceptance_review"}

    seen.update = run_node(monkeypatch, tmp_path, "acceptance_dispute", answer="the QA lead's ruling", overrides={
        "app.graph.workflow._the_locked_tests_still_failing": lambda state: list(failing),
        "app.acceptance.suite.suite_files": lambda root: [],
        "app.acceptance.requests.shares_one_service": lambda root: True,
        "app.agents.suite_dispute.build_dispute_request": lambda *a, **k: {"messages": [{"role": "user", "content": ""}]},
        "app.agents.suite_dispute.tests_it_names": lambda answer, names, **k: list(rulings),
        "app.graph.acceptance_nodes.tests_that_fail_alone": lambda root, named: ([], list(named)),
        "app.graph.acceptance_nodes.tests_whose_service_stayed_up": lambda root, named: (list(named), []),
        "app.acceptance.unstable.unchanged_since_the_suite_measured": lambda root: unchanged,
        "app.graph.acceptance_nodes.defer_what_is_beyond_repair":
            lambda state, beyond, why, **_: seen.deferred.append(list(beyond)),
        "app.graph.acceptance_nodes.reopen_the_suite_for": reopen,
    }, current_sprint_index=0).update
    seen.outcome = json.loads((tmp_path / OUTCOMES_FILE).read_text().splitlines()[-1])
    return seen


# --- LF.1708: the suite's fault goes to the repair, with what was measured -------------------------------------------


def test_tests_that_pass_alone_on_the_product_they_failed_on_go_to_the_repair_as_one_cause(monkeypatch, tmp_path):
    seen = _dispute(monkeypatch, tmp_path, unchanged=True)

    ((to_repair, how),) = seen.reopened
    repaired = [line for line in to_repair if "Measured by the harness" in line]
    assert [line.split("`")[1] for line in repaired] == [name for name, _, _ in FAILING[:3]]
    # The measurement, as the repair reads it: alone it passed, beside the rest it saw another id.
    assert "passed when its file ran alone" in repaired[0] and "Expected: 1; Received: 6" in repaired[0]
    assert "keep every assertion its criterion makes" in repaired[0]
    # Three tests, one cause: within a cap of two, none is deferred.
    assert how["reclassifying"] is True and seen.deferred == []
    assert seen.outcome["isolation_faults"] == [name for name, _, _ in FAILING[:3]]
    assert seen.outcome["reopened"] is True


def test_on_a_product_changed_since_the_suite_measured_them_they_stay_locked_as_before(monkeypatch, tmp_path):
    seen = _dispute(monkeypatch, tmp_path, unchanged=False)

    assert seen.reopened == []
    assert seen.outcome["isolation_faults"] == [] and seen.outcome["product_faults"] == []


def test_the_repair_line_names_no_product_word():
    assert not BANNED.search(order_dependence.repair_line("`[AC-7] x` is wrong.", ANOTHER_ID))


# --- LF.1709: the product's fault stays locked, and its fixer is told -------------------------------------------------


def test_a_test_under_which_the_product_failed_stays_locked_and_is_recorded_as_the_product_s(monkeypatch, tmp_path):
    seen = _dispute(monkeypatch, tmp_path, unchanged=True)

    ((to_repair, _),) = seen.reopened
    assert not any("[AC-10]" in line for line in to_repair)
    assert seen.outcome["product_faults"] == ["[AC-10] GET /notes/{id} returns the note"]


def test_the_fixer_of_such_a_criterion_is_told_the_product_breaks_beside_the_suite(monkeypatch, tmp_path):
    monkeypatch.setattr(spec_dry_run, "findings", lambda root: [])
    order_dependence.record_product_faults(tmp_path, [("[AC-10] GET /notes/{id} returns the note", "Received: 500")])
    suite.save_criteria(tmp_path, [Criterion("AC-10", "GET fetches a note", "brief")])
    suite.lock(tmp_path)
    (tmp_path / suite.RESULT_FILE).write_text(json.dumps({"ran": True, "command": "npm test", "criteria": {"AC-10": {
        "id": "AC-10", "text": "GET fetches a note", "status": "failed",
        "tests": [{"name": "fetch.spec.js › [AC-10] GET /notes/{id} returns the note", "outcome": "failed",
                   "message": SERVER_ERROR}]}}}))

    [defect] = acceptance_nodes.failing_due_defects({"repository": SimpleNamespace(root_path=str(tmp_path))}, [])

    told = defect.actual_behavior
    assert "passed when its file ran alone" in told and "Received: 500" in told
    assert "The test is right" in told
    assert not BANNED.search(told)


def test_what_shows_the_product_failing_is_told_apart_from_another_answer():
    assert order_dependence.the_product_failed(SERVER_ERROR) == "Received: 500"
    assert "ECONNREFUSED" in order_dependence.the_product_failed("apiRequestContext.get: connect ECONNREFUSED 127.0.0.1")
    assert order_dependence.the_product_failed(ANOTHER_ID) == ""
    assert order_dependence.the_product_failed(NOT_FOUND) == ""


# --- LF.1710: before the lock, ids a file counts for itself on a shared store ----------------------------------------

HEAD = "import { test, expect } from '@playwright/test';\n"
WRITER = HEAD + """test('[AC-1] creates a note', async ({ request }) => {
  const made = await request.post('/notes', { data: { title: 'a' } });
  expect(made.status()).toBe(201);
});
"""
COUNTED = HEAD + """let nextId = 0;
function makeId() { return ++nextId; }

/**
 * AC-7: the shape of a note.
 */
test('[AC-7] a note has its id', async ({ request }) => {
  const id = makeId();
  const made = await request.post('/notes', { data: { title: 'Shape-' + id } });
  const note = await made.json();
  expect(note.id).toBe(id);
});

test('[AC-10] a note is fetched', async ({ request }) => {
  const id = makeId();
  await request.post('/notes', { data: { title: 'Fetch-' + id } });
  const got = await request.get('/notes/' + id);
  expect(got.status()).toBe(200);
});
"""
FROM_THE_ANSWER = HEAD + """let nextId = 0;
function makeId() { return ++nextId; }

test('[AC-7] a note has its id', async ({ request }) => {
  const marker = 'Shape-' + makeId();
  const made = await request.post('/notes', { data: { title: marker } });
  const note = await made.json();
  const got = await request.get('/notes/' + note.id);
  expect((await got.json()).title).toBe(marker);
});
"""


def _suite(tmp_path, files, pack="node-hono-native-api"):
    contract.write(tmp_path, pack_named(pack), "notes", "Notes")
    folder = tmp_path / "notes" / "acceptance"
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (folder / name).write_text(text)
    return tmp_path


def test_ids_a_file_counts_for_itself_on_a_store_other_files_write_to_are_found_before_the_lock(tmp_path, monkeypatch):
    monkeypatch.setattr(spec_dry_run, "findings", lambda root: [])
    root = _suite(tmp_path, {"a.spec.js": WRITER, "b.spec.js": COUNTED})

    found = [f for f in suite.tests_that_cannot_pass(root, suite.AcceptanceResult(ran=False)) if "counts for itself" in f]

    assert len(found) == 1
    assert found[0].startswith("`notes/acceptance/b.spec.js` line(s) 12, 18:")
    assert "`[AC-7] a note has its id`" in found[0] and "`[AC-10] a note is fetched`" in found[0]
    assert "the response to the create" in found[0]
    assert not BANNED.search(found[0])


def test_ids_taken_from_the_service_s_answer_or_a_suite_of_one_file_are_left_alone(tmp_path):
    assert suite.tests_that_expect_the_ids_they_counted(
        _suite(tmp_path / "answer", {"a.spec.js": WRITER, "b.spec.js": FROM_THE_ANSWER})) == []
    assert suite.tests_that_expect_the_ids_they_counted(_suite(tmp_path / "alone", {"b.spec.js": COUNTED})) == []


def test_once_measured_only_a_failing_test_is_named(tmp_path):
    root = _suite(tmp_path, {"a.spec.js": WRITER, "b.spec.js": COUNTED})
    ran = suite.AcceptanceResult(ran=True, report=junit.Report(found=True, tests=[
        junit.TestResult(name="b.spec.js › [AC-7] a note has its id", outcome="passed"),
        junit.TestResult(name="b.spec.js › [AC-10] a note is fetched", outcome="failed", message="Expected: 200"),
    ]))

    [found] = suite.tests_that_expect_the_ids_they_counted(root, ran)

    assert "line(s) 18:" in found and "[AC-7]" not in found


# --- LF.1711: the writer is told where an id comes from ----------------------------------------------------------------


def test_the_writer_of_a_suite_on_one_shared_service_is_told_to_take_ids_from_the_answer():
    assert "the service's answer gives it" in requests.SHARED_STORE
    assert "counts for itself" in requests.SHARED_STORE
    assert not BANNED.search(requests.SHARED_STORE)
    guide = pack_named("python-http-api").acceptance_guide
    assert "never one the test counts for itself" in guide and not BANNED.search(guide)
