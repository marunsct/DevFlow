"""The check for behaviour the brief never asked for reads only what the specification builds (M2.35).

Measured on one batch of runs: of 18 findings read, 16 held a specification for an item of its own list of what is not
built, or for an alternative it had turned down.
"""
from __future__ import annotations

import pytest

from app.agents.held_to_the_brief import in_the_specification_s_prose

BRIEF = "A small service that keeps notes."


@pytest.mark.parametrize("text", [
    "Defers (not built, not stubbed): authentication or any access control; sorting; soft delete, undo;",
    "- Explicitly deferred, because the brief does not ask for them: authentication of any kind, pagination, filtering, "
    "timestamps or versions, bulk operations, soft delete, an audit trail, rate limiting, documentation.",
    "Also out of scope by the brief's silence, and not added: any length cap on a note, any cap on notes, any rate limit.",
    "SR-10: adopted in part; its rate-limit clause is declined because the brief names nothing of it.",
    "No test asserts a timestamp, a duration, a rate limit or any other field, because the product has none of them.",
])
def test_an_item_left_out_or_turned_down_is_not_added(text) -> None:
    assert in_the_specification_s_prose({"product_scope": text}, BRIEF) == []


def test_an_alternative_a_decision_turned_down_is_not_added() -> None:
    record = {"title": "No caps", "context": "The notes are short.", "alternatives": ["A request rate limit"],
              "decision": "No cap is applied.", "rationale": "The brief states no rule."}
    assert in_the_specification_s_prose({"decisions": [record]}, BRIEF) == []


@pytest.mark.parametrize("specification", [
    {"security": "Sign-in has a per-client rate limit of 20 in 15 minutes."},
    # What follows the list's own sentence is built again.
    {"product_scope": "Defers: accounts; pagination. Writes are held to a rate limit of 20 a minute."},
    {"decisions": [{"title": "Abuse", "context": "", "alternatives": [], "decision": "A rate limit on every write.",
                    "rationale": ""}]},
], ids=["in-prose", "after-the-list", "decided"])
def test_a_behaviour_the_specification_builds_is_still_named(specification) -> None:
    assert [what for what, _ in in_the_specification_s_prose(specification, BRIEF)] == ["a rate limit"]
