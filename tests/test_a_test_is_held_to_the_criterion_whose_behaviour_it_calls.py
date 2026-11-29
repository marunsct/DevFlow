"""Each acceptance test is held, before the lock, to the criterion whose behaviour it calls (OR.19).

Measured on a library run: the suite was locked with `test_ac7_slugify_...` carrying AC-7 ("textkit.word_count(text)
returns the number of words ...") and calling only `textkit.slugify`, AC-8's and AC-9's tests calling another
criterion's function, and the release said AC-7 passed with no test of `word_count` carrying it. Replayed over 494
stored suites whose criteria name a call or a route, 41 tests in 17 suites carried such an id (40 of 41 read as
real; the other was a file the replay could not rebuild), and in 7 suites a criterion was left with no test of its
own. The suites here are the stored ones.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from app.acceptance import criterion_calls, suite
from app.acceptance.criteria import Criterion

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
STORED = json.loads((Path(__file__).parent / "captured" / "acceptance-suites-whose-tests-carry-another-criterion-s-id.json")
                    .read_text())


def _carried(findings: list[str]) -> set[tuple[str, str]]:
    return {(re.match(r"`([^`]+)`", f).group(1), re.search(r" carries ((?:AC|CR)-\d+)", f).group(1)) for f in findings}


def test_a_library_suite_s_tests_carrying_another_function_s_criterion_are_named():
    found = criterion_calls.misattributed(STORED["library"]["criteria"], STORED["library"]["files"])

    assert _carried([f for f, _ in found]) == {
        ("test_ac7_slugify_only_special_chars", "AC-7"), ("test_ac7_slugify_tabs_and_newlines", "AC-7"),
        ("test_ac8_word_count_empty_string", "AC-8"), ("test_ac9_truncate_invalid_limit", "AC-9"),
        ("test_ac9_truncate_limit_one_below_suffix", "AC-9"),
    }
    # AC-7 has no test of `word_count` at all; AC-8 and AC-9 have their own tests beside these.
    assert {re.search(r" carries (AC-\d+)", f).group(1) for f, alone in found if alone} == {"AC-7"}
    assert all("word_count(...)" in f for f, _ in found if " carries AC-7 " in f)


def test_a_service_suite_s_sign_in_tests_carrying_the_sign_up_criterion_are_named():
    found = criterion_calls.held_to_another(STORED["service"]["criteria"], STORED["service"]["files"])

    carried = _carried(found)
    assert ("test_ac9_signin_unknown_username", "AC-9") in carried
    assert ("test_ac10_no_auth_header_returns_401", "AC-10") in carried
    # A test of the sign-up route carrying the sign-up criterion is not named.
    assert not any(title.startswith("test_ac9_signup") for title, _ in carried)


def _suite(**files: str) -> dict[str, str]:
    return {f"notes/acceptance/{name}": text for name, text in files.items()}


CRITERIA = {
    "AC-8": "POST /notes with {\"title\": ..., \"body\": ...} creates a note and answers 201 with the note",
    "AC-9": "GET /notes answers 200 with a JSON array of every note",
    "AC-10": "GET /notes/{id} answers 200 with the note, or 404 when there is none",
    "AC-2": "List the notes",
}


def test_a_path_sent_through_a_helper_with_no_method_shown_counts_as_the_criterion_s_route():
    """Measured: `fetchJSON(request, `${base}/notes/${id}`)` sends a GET with no method written; it was named."""
    spec = ("test('[AC-10] GET /notes/:id returns the note', async ({ request }) => {\n"
            "  const created = await fetchJSON(request, `${base}/notes`, { method: 'POST', body: '{}' });\n"
            "  const got = await fetchJSON(request, `${base}/notes/${created.body.id}`);\n"
            "  expect(got.status).toBe(200);\n});\n")

    assert criterion_calls.held_to_another(CRITERIA, _suite(**{"api.spec.js": spec})) == []


def test_a_helper_in_another_file_of_the_suite_is_read():
    """Measured: `delete_item` written in the suite's `helpers.py` was not read, and the test was named."""
    helpers = "import httpx\n\ndef delete_note(base, note_id):\n    return httpx.delete(f\"{base}/notes/{note_id}\")\n"
    tests = ("from helpers import delete_note\n\ndef test_ac12_deleted_note_is_gone(base_url):\n"
             "    created = httpx.post(f\"{base_url}/notes\", json={'title': 'a'})\n"
             "    assert delete_note(base_url, created.json()['id']).status_code == 204\n")
    criteria = {**CRITERIA, "AC-12": "DELETE /notes/{id} answers 204, or 404"}

    assert criterion_calls.held_to_another(criteria, _suite(**{"helpers.py": helpers, "test_api.py": tests})) == []


def test_a_criterion_in_plain_words_and_a_test_that_names_nothing_are_never_judged():
    tests = ("def test_ac2_lists(base_url):\n    assert httpx.post(f\"{base_url}/notes\", json={}).status_code == 201\n\n"
             "def test_ac9_lists(base_url, api):\n    assert api.list_all() == []\n")

    assert criterion_calls.held_to_another(CRITERIA, _suite(**{"test_api.py": tests})) == []


def test_what_a_comment_or_docstring_names_is_not_a_call():
    tests = ("def test_ac9_list_holds_the_note(base_url):\n    \"\"\"POST /notes, then GET /notes.\"\"\"\n"
             "    # httpx.get(f\"{base_url}/notes\")\n"
             "    assert httpx.post(f\"{base_url}/notes\", json={'title': 'a'}).status_code == 201\n")

    [found] = criterion_calls.held_to_another(CRITERIA, _suite(**{"test_api.py": tests}))
    assert "carries AC-9" in found and "which AC-8 names" in found


def test_the_review_sends_them_back_in_words_free_of_the_product_s_nouns(tmp_path):
    from app.acceptance import junit
    from workflow_nodes import an_acceptance_review_measured

    suite.save_criteria(tmp_path, [Criterion(ident, text, "brief") for ident, text in CRITERIA.items()])
    # Captured from a stored suite: a create test carrying the list criterion.
    spec = ("test('[AC-9] absent body stored as empty, malformed JSON refused', async ({\n  request,\n}) => {\n"
            "  const res1 = await request.post('/notes', {\n    data: { title: 'Body Absent Note ' + Date.now() },\n"
            "  });\n  expect(res1.status()).toBe(201);\n  const json1 = await res1.json();\n"
            "  expect(json1.body).toBe('');\n});\n"
            "test('[AC-8] create a note', async ({ request }) => {\n"
            "  const res = await request.post('/notes', { data: { title: 'a', body: 'b' } });\n"
            "  expect(res.status()).toBe(201);\n});\n")
    measured = suite.AcceptanceResult(ran=True, exit_code=1, report=junit.Report(found=True, tests=[
        junit.TestResult(name="[AC-9] absent body stored as empty, malformed JSON refused", outcome="failed"),
        junit.TestResult(name="[AC-8] create a note", outcome="failed")]))

    update = an_acceptance_review_measured(tmp_path, measured, pack="node-hono-native-api", files={"notes.spec.js": spec})

    [sent] = [problem for problem in update["acceptance_feedback"] if " carries AC-9 " in str(problem)]
    assert update["stage"] == "acceptance_author"
    assert "no test carrying AC-9 calls `GET /notes` at all" in sent
    assert not BANNED.search(sent)


def test_a_criterion_left_with_no_test_of_its_own_is_as_serious_as_one_with_no_test():
    from app.graph import suite_gate

    assert suite_gate.severity_of_a_check("criteria_tested_only_by_another_s_tests") == "major"
    assert suite_gate.severity_of_a_check("tests_held_to_another_criterion") == "minor"
