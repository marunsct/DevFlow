"""A contract line's route ends before the full stop of the sentence it opens.

Measured on one run: the specification wrote its contract lines as sentences - `AC-14 GET /health. Answers 200 with
body {"status": "ok"}. Touches no storage. -> 200` - and the lock kept the route as `/health.`. The stranger replay
asked `GET /health.` of a product serving `/health`, called its 404 a broken README start line, and the run ended not
deliverable on a product that passed every hidden test; the README's route table listed `/health.` and `/links.` too.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.acceptance import interface_contract as ic
from app.acceptance import stranger_replay

# As the specification wrote them.
SENTENCE_LINES = [
    'AC-14 GET /health. Answers 200 with body {"status": "ok"}. Touches no storage. -> 200',
    "AC-4 GET /links. Answers 200 with a JSON array of every link. Order is not part of the contract. -> 200",
    "AC-3 GET /r/{code}. Answers 302 with the stored url verbatim in the Location header. -> 302",
    'AC-5 DELETE /links/{code}. Answers 204 with an empty body when a link with that code existed. -> 204',
]


def test_a_route_written_as_a_sentence_s_opening_is_read_without_its_full_stop():
    checks, unreadable = ic.parse(SENTENCE_LINES)
    assert unreadable == []
    assert [(c.method, c.path) for c in checks] == [
        ("GET", "/health"), ("GET", "/links"), ("GET", "/r/{code}"), ("DELETE", "/links/{code}")]


def test_the_stranger_replay_asks_the_health_route_the_product_serves():
    checks, _ = ic.parse(SENTENCE_LINES)
    assert stranger_replay.the_route_to_ask(checks) == ("/health", True)


@pytest.mark.parametrize("line, path", [
    ("AC-1 GET /health -> 200", "/health"),
    ("AC-2 GET /files/report.txt -> 200", "/files/report.txt"),
    ("AC-3 GET /v1.2/items -> 200", "/v1.2/items"),
    ("AC-4 GET / -> 200", "/"),
])
def test_a_route_s_own_dots_and_a_bare_route_are_kept(line, path):
    checks, _ = ic.parse([line])
    assert [c.path for c in checks] == [path]


def test_a_route_asked_of_an_earlier_lock_ends_before_its_full_stop_too():
    """A lock recorded before the reading was fixed keeps `/health.`: the replay asks the route without it."""
    kept = [SimpleNamespace(kind="http", method="GET", path="/health.", role="", made_through="", status=200)]
    assert stranger_replay.the_route_to_ask(kept) == ("/health", True)
