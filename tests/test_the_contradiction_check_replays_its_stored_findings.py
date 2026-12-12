"""The contradiction check is held to the findings it has made (LF.1679-1680).

Every "The specification says opposite things on ..." point stored in the bench files was read: none was a
contradiction that mattered. After LF.1633, 24 of them were still named. They were two true statements about different
things: "preventing external network access" against "no external network access is possible" (both deny it), a
quoted message ("Active: 'No active tasks'"), "Without --json, counts are formatted ..." (a condition), "No database
access performed" (the outcome of a case), "Logs exclude DATA_DIR paths" (an act on what is logged), "No request body
size limit" (a bound, not the body), "GET /: ... No request body" (one route), a list item under "## Deferred scope", a
type's own denial ("NoteResponse: No extra fields"). LF.2196 added a command-line tool's eight: what an empty value
means ("`client` null means no client filter"), an error message quoted as code ("`cannot read file '<path>'`") and
an input refused ("equal times are rejected as not-after-start"). The stored pairs, cut to the clauses that matter, are
the corpus `tests/captured/contradiction_check_stored_findings.json`; a statement the stored point had cut before its
subject is left out. The contradictions that matter are still caught.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import BaseModel

from app.graph import design_revision_cross_checked as cross
from app.graph import one_design_review

STORED = json.loads((Path(__file__).parent / "captured" / "contradiction_check_stored_findings.json").read_text())


def _named(one: tuple[str, str], other: tuple[str, str]) -> list:
    """The pairs the check names between two statements, each as its section holds it, both ways round."""
    mine, theirs = {one[0]: cross.claims(one[1])}, {other[0]: cross.claims(other[1])}
    return cross.opposite_statements(mine, theirs) + cross.opposite_statements(theirs, mine)


def test_no_stored_finding_is_named_again():
    named = [(pair["subject"], pair["one"][1][:120]) for pair in STORED if _named(pair["one"], pair["other"])]

    assert len(STORED) > 400
    assert named == []


# Contradictions that matter: the one each earlier fix kept caught, and the denial shapes this one adds.
REAL = [
    ("graceful shutdown",
     ("reliability_and_observability", "No graceful shutdown: the process exits at once."),
     ("deployment", "Graceful shutdown on SIGTERM: close the server, then exit 0")),
    ("graceful shutdown",
     ("function_contracts", "start_server(port): listens on PORT; No graceful shutdown"),
     ("deployment", "Graceful shutdown on SIGTERM: close the server, then exit 0")),
    ("rate limiting",
     ("product_scope", "An HTTP API that stores short notes. It does not implement authentication, search, filtering, "
                       "rate limiting, access controls, or API versioning."),
     ("api_and_event_contracts", "Rate limiting: 5 requests per minute per IP on /auth/login. Returns 429 when "
                                 "exceeded.")),
    ("response body",
     ("api_and_event_contracts", "DELETE /notes/{id} (204): No response body."),
     ("test_cases", "DELETE /notes/{id}: assert 200 and the response body is the deleted note.")),
    ("request logging",
     ("reliability_and_observability", "No request logging: the service writes nothing per request."),
     ("deployment", "Request logging: each request writes its method, path and status to stdout.")),
    # A denial in a field written as JSON is still a denial, not a quoted message.
    ("graceful shutdown",
     ("reliability_and_observability", '{"concern": "shutdown", "notes": "No graceful shutdown: exits at once"}'),
     ("deployment", "Graceful shutdown on SIGTERM drains requests in flight.")),
    # What a design means, not what an empty value means, still denies; a design turned down is still left out.
    ("session store",
     ("product_scope", "A stateless design means no session store."),
     ("deployment", "Session store: Redis holds each signed-in user's session.")),
    ("oauth login",
     ("decisions", "OAuth login was rejected in favour of API keys."),
     ("api_and_event_contracts", "OAuth login: users sign in through the identity provider's consent page.")),
]


@pytest.mark.parametrize("subject, one, other", REAL, ids=[f"{n}-{case[0]}" for n, case in enumerate(REAL)])
def test_a_contradiction_that_matters_is_still_named(subject, one, other):
    assert subject in {pair[0] for pair in _named(one, other)}


def test_disabling_something_denies_it():
    """Measured: "enforces single-connection mode disabling connection pooling" was read as stating the pooling."""
    named = _named(("configuration", "spring.datasource.hikari.maximum-pool-size=1; enforces single-connection mode "
                                     "disabling connection pooling"),
                   ("component_boundaries", "Repository: connection pooling through HikariCP with ten connections."))

    assert {pair[0] for pair in named} == {"connection pooling"}


class _Spec(BaseModel):
    product_scope: str = ""
    domain_model: list[str] = []
    decisions: list[dict] = []
    api_and_event_contracts: list[str] = []


def test_an_item_under_a_deferred_heading_is_not_said_of_the_product():
    """Measured: "- Note body length limits" under "## Deferred scope" was taken as stating length limits."""
    found = one_design_review.contradictions(_Spec(
        product_scope="## In scope\n- Create, read, update and delete notes\n\n## Deferred scope\n- Note body length "
                      "limits\n",
        domain_model=["Note: id, title, body. No length limits on title or body."]))

    assert found == []


def test_a_list_of_what_is_deferred_keeps_its_items_after_a_semicolon():
    """Measured on a live design escalation: the last item of "This release defers: ...; and authentication/user
    accounts." was read as stating user accounts, against a statement denying them."""
    named = _named(
        ("product_scope", "This release defers: task due dates or deadlines; search functionality; collaborative or "
                          "multi-user features; and authentication/user accounts."),
        ("security_and_privacy", "No Authentication: The product does not implement any authentication, user "
                                 "accounts, or session management."))

    assert named == []


@pytest.mark.parametrize("one, other", [
    # An act listed with another: what a case does not do, not what the product lacks.
    (("data_flows", "Filter flow: the visible list is recomputed from the filter. No data mutation or localStorage "
                    "write occurs."),
     ("product_scope", "Tasks are stored in the browser's localStorage and persist between page refreshes.")),
    # An error case's condition.
    (("error_catalogue", "ERR-6: localStorage unavailable — Condition: localStorage is disabled by browser settings or "
                         "not available (e.g., private mode)."),
     ("product_scope", "Tasks are stored in the browser's localStorage and persist between page refreshes.")),
], ids=["an-act-in-a-list", "an-error-condition"])
def test_a_case_captured_from_a_specification_is_not_a_denial(one, other):
    """Measured on the full specifications written since 11-24: both were named against the product's storage."""
    assert _named(one, other) == []


def test_a_bound_on_something_is_not_a_denial_of_it():
    """Measured: a decision "No request body size limit" was named against the create route's request body."""
    found = one_design_review.contradictions(_Spec(
        decisions=[{"title": "No request body size limit", "context": "The brief leaves note size open.",
                    "alternatives": ["A 1 MB cap"], "decision": "Accept a body of any size."}],
        api_and_event_contracts=["POST /notes: creates a note from the request body {title, body}; 201."],
    ))

    assert found == []


# OR.20, measured on a library design: four points named statements about different subjects as opposites, were settled
# one by one, and one escalated.
LIBRARY_SCOPE = ("Python package `textkit` providing four text manipulation utility functions accessible via `import "
                 "textkit`. Explicitly deferred: packaging and distribution mechanism, public API documentation, "
                 "versioning and release strategy, error handling for non-string inputs or other edge cases not "
                 "explicitly covered.")


@pytest.mark.parametrize("one, other", [
    (("domain_model", "No classes, module-level state, or side effects exist; the model consists solely of immutable "
                      "string inputs and their transformed string or integer outputs."),
     ("function_contracts", "Errors: None defined in the contract; non-string inputs are deferred.")),
    (("domain_model", "No classes, module-level state, or side effects exist; the model consists solely of immutable "
                      "string inputs and their transformed string or integer outputs."),
     ("product_scope", LIBRARY_SCOPE)),
    # The same on two other stored specifications.
    (("data_flows", "The `word_count` function receives a string input, splits it on whitespace runs using "
                    "`str.split()`, and returns the length of the resulting list as an integer."),
     ("product_scope", "This release explicitly defers: package distribution (PyPI publishing, setup.py/pyproject.toml), "
                       "error handling beyond ValueError for truncate's invalid limit, and support for non-string input "
                       "types.")),
    (("component_boundaries", "1. HTTP layer (app.rb) - Sinatra routes receive requests, parse JSON bodies, validate "
                              "inputs, call the service layer, and return JSON responses."),
     ("security_and_privacy", "Input Validation: Missing or empty titles are rejected (SR-3). Non-JSON bodies are "
                              "rejected (SR-4).")),
], ids=["non-string-deferred", "non-string-in-a-deferred-list", "non-string-input-types", "non-json-bodies"])
def test_a_word_joined_on_by_a_hyphen_names_another_subject(one, other):
    """"non-string inputs" is not "string inputs": the check read the phrase inside the longer word."""
    assert _named(one, other) == []


def test_kinds_of_case_are_no_part_of_the_product():
    """"edge cases" in a deferral of error handling and in what the unit tests cover are inputs, not a part."""
    named = _named(("component_boundaries", "tests/ unit tests (text-toolkit-library/tests/test_textkit.py): pytest "
                                            "test functions importing textkit to verify internal behavior with "
                                            "parameterized inputs covering normal cases and edge cases for all four "
                                            "functions."),
                   ("product_scope", LIBRARY_SCOPE))

    assert named == []


def test_a_phrase_written_with_a_hyphen_is_still_the_phrase():
    """The hyphen between the phrase's own words still joins them: a denial of "request-logging" stays opposite."""
    named = _named(("reliability_and_observability", "The service does not implement request-logging."),
                   ("deployment", "Request logging: each request writes its method, path and status to stdout."))

    assert {pair[0] for pair in named} == {"request logging"}
