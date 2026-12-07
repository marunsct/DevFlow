"""Defects behind one cause are one fixer's work: one failing layer, one page failing alike, or one set of failing tests.

Bundling existed for identical problems only: one run queued 13 defects from one root cause - every acceptance
criterion failing behind a server that did not serve - and the fixers worked them one by one (Initiative L.1). The
clustering is by failing surface plus first failing layer: a layer error the whole product meets (connection refused,
one auth middleware's 401 behind every API criterion) clusters wholesale; a layer error two criteria meet clusters
only when they share a surface; and assertion-level failures are never a shared layer at all.

Measured live: eight criteria each failed `expect(page).toHaveURL(expected)` on one sign-in page showing "Login
failed", and were queued as eight defects - criteria failing the same way on the same page are one cause.

Measured on one run: "[AC-16] The JSON interface behaves as described" and "[AC-17] Invalid bookmarks are refused"
were carried by one and the same failing test; two fixers worked it one after the other, about 40 and 45 minutes,
and both were left open.
"""

from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from app.agents.specialists import ReportedDefect
from app.graph import workflow
from app.graph.acceptance_nodes import THE_PAGE_WHEN_IT_FAILED
from app.graph.workflow import (
    SAME_FAILURE_BEFORE_ONE_CAUSE,
    _one_defect_per_root_error,
    _share_a_failing_surface,
    _the_first_failing_layer,
)

BANNED = ("task", "tasks", "to-do", "todo", "button", "click", "checkbox")
REFUSED = "page.goto: net::ERR_CONNECTION_REFUSED"
SIGN_IN_PAGE = '- heading "Sign in" [level=1]\n- paragraph: Sign-in failed\n- textbox "Email"'
ON_THE_SIGN_IN_PAGE = "expect(page).toHaveURL(expected) failed"


def _d(description, actual="a", files=(), owner="backend", severity="major"):
    return ReportedDefect(
        description=description, severity=severity, reproduction_steps="r",
        expected_behavior="e", actual_behavior=actual, affected_files=list(files), owner=owner,
    )


def _on_a_page(n: int, page: str, port: int = 1) -> ReportedDefect:
    return _d(f"[AC-{n}] does not work yet.",
              f"[AC-{n}] a test: {ON_THE_SIGN_IN_PAGE} at http://127.0.0.1:{port}/login{THE_PAGE_WHEN_IT_FAILED}{page}")


def _apart(*actual: str) -> list[ReportedDefect]:
    return [_d(f"[AC-{n}] criterion {n}", text) for n, text in enumerate(actual, start=1)]


@pytest.mark.parametrize("text, layer", [
    ("page.goto: net::ERR_CONNECTION_REFUSED at http://localhost:8000", "connection-refused"),
    ("request failed: ECONNREFUSED 127.0.0.1:8000", "connection-refused"),
    ("GET /notes answered 404 Not Found", "not-found"),
    ("expected 200 but the server answered 401 Unauthorized", "unauthorized"),
    ("the server answered 500 Internal Server Error", "server-error"),
    ("locator.getByRole: Timeout 5000ms exceeded", "control-never-shown"),
    ("GET /notes: Timed out after 30s", "timeout"),
    # An assertion is a symptom, not a layer.
    ("expect(received).toBe(expected) // Object.is equality", ""),
    ("the list is empty when it should hold two entries", ""),
])
def test_the_layer_a_failure_meets_is_read_from_its_text(text, layer) -> None:
    assert _the_first_failing_layer(text) == layer


def test_a_layer_the_whole_product_meets_clusters_wholesale() -> None:
    """Four criteria, four surfaces, one server that does not start: one fixer, carrying every member's failure."""
    reported = [
        _d("[AC-1] the list shows the entries", REFUSED),
        _d("[AC-2] a new entry appears", REFUSED),
        _d("[AC-3] an entry can be edited", "request failed: ECONNREFUSED 127.0.0.1:8000"),
        _d("[AC-4] an entry can be deleted", REFUSED, severity="blocking"),
    ]

    merged = _one_defect_per_root_error(reported)

    assert len(merged) == 1
    assert merged[0].description.startswith("[AC-1]")
    assert "the same first failure" in merged[0].description
    assert "[AC-4]" in merged[0].description
    assert merged[0].severity == "blocking"


@pytest.mark.parametrize("reported", [
    _apart("GET /notes answered 404 Not Found", "GET /notes answered 404 Not Found"),
    _apart(*["GET /notes answered 401 Unauthorized", "GET /tags answered 401 Unauthorized",
             "GET /users answered 401 Unauthorized"]),
    # One run queued 13 defects, each failing its first `locator.fill` at the same timeout.
    _apart("[AC-1] register: locator.click: Timeout 3000ms exceeded.",
           "[AC-2] create: locator.fill: Timeout 3000ms exceeded.",
           "[AC-7] search: locator.fill: Timeout 3000ms exceeded."),
    [_on_a_page(n, SIGN_IN_PAGE, 39000 + n) for n in range(SAME_FAILURE_BEFORE_ONE_CAUSE)],
    # What each test typed does not split them.
    [_on_a_page(n, SIGN_IN_PAGE + f": user{chr(97 + n)}@example.com") for n in range(SAME_FAILURE_BEFORE_ONE_CAUSE)],
], ids=["one route's 404", "one middleware's 401", "a control no page showed", "one page failing alike",
        "one page, different input"])
def test_defects_behind_one_cause_become_one(reported) -> None:
    merged = _one_defect_per_root_error(reported)

    assert len(merged) == 1
    assert all(f"[{d.description.split(']')[0][1:]}]" in merged[0].description for d in reported)


@pytest.mark.parametrize("reported", [
    _apart("GET /notes answered 404 Not Found", "GET /tags answered 404 Not Found"),
    # A 404 on three routes is three missing routes, not one fault to hand one fixer.
    _apart("GET /notes answered 404 Not Found", "GET /tags answered 404 Not Found", "GET /users answered 404 Not Found"),
    _apart("GET /notes: Timed out after 30s", "GET /tags: Timed out after 30s", "GET /users: Timed out after 30s"),
    _apart(REFUSED, "GET /notes/1 answered 404 Not Found", "locator.getByRole: Timeout 5000ms exceeded"),
    _apart("expect(received).toBe(expected)", "the page rendered nothing"),
    [_on_a_page(n, SIGN_IN_PAGE) for n in range(SAME_FAILURE_BEFORE_ONE_CAUSE - 1)],
    [_on_a_page(n, f'- heading "Page {chr(65 + n)}"') for n in range(4)],
], ids=["404 on two routes", "404 on three routes", "timeouts on three routes", "different layers", "no layer",
        "fewer than the threshold on one page", "one assertion on different pages"])
def test_defects_with_different_causes_stay_apart(reported) -> None:
    assert _one_defect_per_root_error(reported) == reported


def test_two_defects_in_one_file_share_a_surface() -> None:
    one = _d("[AC-1] x", "404 Not Found", files=["src/routes.js"])
    two = _d("[AC-2] y", "404 Not Found", files=["app/src/routes.js"])
    assert _share_a_failing_surface(one, two)

    three = _d("[AC-3] z", "404 Not Found", files=["src/other.js"])
    assert not _share_a_failing_surface(one, three)


def test_the_round_s_assembly_asks_for_the_clustering(tmp_path) -> None:
    """The round's defects reach the fix stages clustered both ways: one
    problem several checks reported, and criteria failing at one layer."""
    from workflow_nodes import a_test_round

    one_layer = [
        _d("[AC-1] the list shows the entries", REFUSED),
        _d("[AC-2] a new entry appears", REFUSED),
        _d("[AC-3] an entry can be edited", "request failed: ECONNREFUSED 127.0.0.1:8000"),
    ]
    one_problem = [
        _d("Regression: `acceptance: list.spec.js › [AC-4] removing an item` passed before and fails now.")
        .model_copy(update={"source": "regression"}),
        _d("[AC-4] Removing items does not work yet.").model_copy(update={"source": "acceptance suite"}),
    ]

    update, _ = a_test_round(tmp_path, one_layer)
    assert len(update["remediation"].defects) == 1

    update, _ = a_test_round(tmp_path, one_problem)
    assert len(update["remediation"].defects) == 1


def test_the_cluster_s_words_are_plain_language() -> None:
    merged = _one_defect_per_root_error(_apart(REFUSED, REFUSED, REFUSED))[0]

    text = " ".join(str(v) for v in merged.model_dump().values() if v)
    for word in BANNED:
        assert not re.search(rf"\b{word}\b", text, re.IGNORECASE), word


def test_the_same_page_failing_alike_is_said_so() -> None:
    reported = [_on_a_page(n, SIGN_IN_PAGE, 39000 + n) for n in range(SAME_FAILURE_BEFORE_ONE_CAUSE)]

    assert "the same failure on the same page" in _one_defect_per_root_error(reported)[0].description


def _failing(cid, text):
    return SimpleNamespace(
        description=f"[{cid}] {text} - the acceptance suite says this does not work yet.",
        expected_behavior=text, actual_behavior=f"{cid} fails", severity="major", owner="backend",
        reproduction_steps="run the suite", affected_files=[],
    )


SHARED_TEST = {"name": "[AC-16][AC-17] JSON API returns correct status codes", "outcome": "failed"}
RESULT = {"criteria": {
    "AC-16": {"tests": [SHARED_TEST]},
    "AC-17": {"tests": [SHARED_TEST]},
    "AC-15": {"tests": [{"name": "[AC-15] save, list, filter and delete", "outcome": "failed"}, SHARED_TEST]},
}}


def test_two_criteria_on_the_same_failing_tests_become_one():
    reported = [_failing("AC-16", "The JSON interface behaves as described"),
                _failing("AC-17", "Invalid bookmarks are refused"),
                _failing("AC-15", "Bookmarks can be saved, listed, filtered and deleted from the page")]

    merged = workflow._one_defect_per_failing_tests(reported, RESULT)

    assert len(merged) == 2
    assert merged[0].description.startswith("[AC-16][AC-17] ")
    assert "Invalid bookmarks are refused" in merged[0].expected_behavior
    assert merged[1].description.startswith("[AC-15] ")
    assert workflow._one_defect_per_failing_tests(reported[:2], {}) == reported[:2], "nothing merges without a result"
