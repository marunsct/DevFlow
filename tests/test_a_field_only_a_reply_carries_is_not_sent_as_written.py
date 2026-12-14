"""A field only the product's replies carry is never sent to a write as if the write took it.

Measured on one run: the edge probe sent `PATCH /expenses/{id}` with `error` a list and an object, the product ignored
the unknown key and answered 200, and the release held the run as "a value a field cannot hold ... accepted" - on a
product whose PATCH worked. `{"error": "internal server error"}` is the specification's error reply. It was taken for
a request body because the words before it on its line included an earlier example's text ("request body must be
valid JSON"), and an error reply read rightly as a reply still filled the last of the example-body places, whose
fields the probe varies.
"""
from __future__ import annotations

from types import SimpleNamespace

from app.acceptance import edge_probe
from app.acceptance import interface_contract as ic

# The run's own data contracts, as its specification wrote them.
DATA_CONTRACTS = [
    'POST /expenses request body: {"amount": number|string (required; finite, > 0), "category": string (required; '
    'non-empty after trimming), "date_spent": string "YYYY-MM-DD" (optional; absent or null = today), "note": string '
    '(optional)}. Unknown keys ignored, never stored, never echoed. Example: {"amount": 12.5, "category": "groceries", '
    '"date_spent": "2026-12-12", "note": "weekly shop"}.',
    'PATCH /expenses/<id> request body: a subset — {"amount"?: number|string, "date_spent"?: string "YYYY-MM-DD", '
    '"note"?: string | null}. Only present keys change; unknown keys ignored; category is not updatable; an empty object '
    '{} is accepted and returns the unchanged expense. Each present field validated with the add rules. Example: '
    '{"amount": 13.75}.',
    'Error response (every failure, one shape): {"error": string}. Examples: {"error": "amount must be greater than '
    'zero"}, {"error": "expense not found"}, {"error": "request body must be valid JSON"}, {"error": "internal server '
    'error"}.',
]
# Its test cases, which write the request bodies the probes send first.
TEST_CASES = [
    "id: TC-AC-1f; suite: test_app.py; test: test_add_refuses_amount_zero_nothing_saved; criterion: AC-1; setup: App "
    'with tmp database.; steps: POST /expenses with {"amount": 0, "category": "test"}.; assertions: Response status '
    '400, body {"error": "amount must be greater than zero"}.',
    "id: TC-AC-3c; suite: test_app.py; test: test_add_with_null_date_stores_today; criterion: AC-3; setup: App with "
    'tmp database. Record today.; steps: POST /expenses with {"amount": 5.0, "category": "misc", "date_spent": null}.; '
    "assertions: Response 201. The created expense's date_spent equals today.",
]
LINES = [
    "AC-9 POST /expenses 400 for a validation failure or unparseable body -> 201",
    "AC-1 POST /expenses when amount is missing, null, boolean, non-numeric, NaN, Infinity or <= 0 -> 400",
    "AC-12 PATCH /expenses/<id> 400 for a validation failure on a present field; 404 for an id no expense has -> 200",
]


def _bodies() -> list:
    return ic.example_bodies(SimpleNamespace(data_contracts=DATA_CONTRACTS, test_cases=TEST_CASES))


def _varied_fields() -> set[str]:
    checks, _ = ic.parse(LINES)
    return {case["what"].split("`")[1] for case in edge_probe.edge_cases(checks, _bodies())
            if case["what"].startswith("with `")}


def test_an_error_reply_is_no_example_of_a_request_body():
    assert [body for body in _bodies() if "error" in body] == []


def test_the_probe_varies_the_fields_the_writes_take_and_never_the_reply_s():
    fields = _varied_fields()
    assert {"amount", "category", "date_spent"} <= fields
    assert "error" not in fields


def test_a_shell_setting_s_default_is_no_example_body():
    """The same specification's settings line: `${PORT:-8000}` read as script notation was `{"PORT": -8000}`."""
    settings = ("Environment settings: PORT (integer, consumed by the harness-kept start.sh as ${PORT:-8000}; product "
                "code does not read it), DATA_DIR (directory the SQLite file lives in; read by app.py). "
                "create_app(database_path=...) overrides it for tests.")
    bodies = ic.example_bodies(SimpleNamespace(data_contracts=[*DATA_CONTRACTS, settings], test_cases=TEST_CASES))
    assert [body for body in bodies if "PORT" in body] == []


def test_a_reply_is_still_an_example_when_the_specification_gives_no_request_body():
    """With no request shape at all, a reply's shape is all there is to send, as before."""
    bodies = ic.example_bodies(SimpleNamespace(data_contracts=['Expense response: {"amount": "12.50", "note": null}']))
    assert bodies == [{"amount": "12.50", "note": None}]
