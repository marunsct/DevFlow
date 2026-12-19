"""A request that lists things answers the list itself where the brief names no key for it.

Measured: a brief said a request "lists every" record and named no key; the specification wrapped the array in one of
its own, the suite followed the specification, and the run delivered with every locked test green while a client that
read the brief could not read the list.
"""

from __future__ import annotations

import re

from app.agents import principal_architect


def _rule() -> str:
    prompt = principal_architect._SYSTEM_PROMPT
    start = prompt.index("- Where a request lists things")
    return prompt[start:prompt.index("\n- ", start + 2)]


def test_the_architect_is_told_to_answer_the_list_itself_where_the_brief_names_no_key() -> None:
    rule = " ".join(_rule().split())

    assert "the brief names no key for the list" in rule
    assert "the array of them itself" in rule


def test_the_rule_uses_none_of_the_banned_words() -> None:
    assert not re.search(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", _rule(), re.IGNORECASE)
