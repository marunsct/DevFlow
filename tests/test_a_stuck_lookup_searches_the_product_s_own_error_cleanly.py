"""A stuck fixer's lookup searches the product's own error, cleaned of what the removals left behind.

Measured over three days of runs: a third of the searches went out as the harness's or the test runner's wording
("Requests at the edges of the interface contract ...", "A fix was tried and reverted ...", Playwright's "Process from
config.webServer was not able to start"), and some as "path to : ' ' does not exist" - none of it anything others wrote.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.graph import stuck_lookup
from app.tools.lookups import cleaned


def _error_of(actual: str, description: str = "") -> str:
    return stuck_lookup._the_error_line(SimpleNamespace(actual_behavior=actual, description=description))


HARNESS_WORDING = ("Requests at the edges of the interface contract are not handled: `GET /notes/{id}` at id `x` "
                   "answered 500 (it said: Internal Server Error)")


@pytest.mark.parametrize("actual, description", [
    (HARNESS_WORDING, HARNESS_WORDING),
    ("A fix was tried and reverted, because it broke what passed before it: the product no longer builds", ""),
    ("Error: Timed out waiting 60000ms from config.webServer.", ""),
], ids=["the-harness-s-own-wording", "a-revert-notice", "a-runner-start-line-alone"])
def test_what_nobody_else_wrote_is_not_searched(actual, description):
    assert _error_of(actual, description) == ""


@pytest.mark.parametrize("said, kept, dropped", [
    ("Error: Process from config.webServer was not able to start. Exit code: 1\n"
     "Caused by: org.hibernate.HibernateException: Unable to determine Dialect without JDBC metadata",
     "HibernateException", "webServer"),
    # Measured on one run: a stuck fix was searched as the compiler's closing count, the last line it stated.
    ("error[E0277]: the trait bound `fn(Path<u64>) -> Response: Handler<_, _>` is not satisfied\n"
     "error: could not compile `notes_api` (lib) due to 17 previous errors; 1 warning emitted",
     "E0277", "previous errors"),
], ids=["a-runner-start-line", "a-build-summary-line"])
def test_a_wrapping_line_gives_way_to_the_product_s_error(said, kept, dropped):
    found = _error_of(said)

    assert kept in found and dropped not in found


@pytest.mark.parametrize("said, searched", [
    ("java.sql.SQLException: path to ' ': ' ' does not exist", "java.sql.SQLException: path to does not exist"),
    ("KeyError: 'id'", "KeyError: 'id'"),
], ids=["an-emptied-quote-is-dropped", "a-short-quoted-value-stays"])
def test_a_search_is_cleaned_of_emptied_quotes(said, searched):
    assert cleaned(said) == searched
