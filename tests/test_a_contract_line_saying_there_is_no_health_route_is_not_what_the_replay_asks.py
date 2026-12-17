"""A contract line saying the product has no health route is not the route the stranger replay asks.

Measured: a service's contract said "GET /health - no health endpoint exists in this product; `/health` is an unknown
path and answers 404". The release's stranger replay asked any line whose path names health and demanded success, got
the 404 the contract promised, and read it as "the README start line fails as written"; a product that started and
answered every route of the brief, and passed every hidden test, was held as not deliverable.
"""
from __future__ import annotations

from types import SimpleNamespace

from app.acceptance import stranger_replay


def _get(path, status, statuses=None):
    return SimpleNamespace(kind="http", method="GET", path=path, status=status, statuses=statuses or [status],
                           role="", made_through="")


def test_a_health_line_answering_only_not_found_leaves_the_replay_to_ask_a_listed_route():
    lines = [_get("/health", 404), _get("/teams", 200)]

    assert stranger_replay.the_route_to_ask(lines) == ("/teams", False)


def test_a_health_line_that_can_answer_with_success_is_still_asked_and_must_succeed():
    lines = [_get("/teams", 200), _get("/health", 200, [200, 503])]

    assert stranger_replay.the_route_to_ask(lines) == ("/health", True)
