"""Tests for the Senior Architect Reviewer Deep Agent (Step 4.3)."""

from __future__ import annotations

import re

from app.agents.architecture_reviewer import _SYSTEM_PROMPT

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def test_architecture_reviewer_prompt_has_no_write_artifact_or_banned_words() -> None:
    # The architecture reviewer has can_write=False and no artifact tool;
    # it must never instruct the model to call write_artifact or edit files.
    assert "write_artifact" not in _SYSTEM_PROMPT
    assert "approved artifact tool" not in _SYSTEM_PROMPT

    # The new constraint added to the prompt must contain no banned words
    rule_start = _SYSTEM_PROMPT.index("Do not modify application source code, documents, or the specification itself")
    rule_end = _SYSTEM_PROMPT.index("Never approve based only on the Principal Architect's own confidence")

    assert not BANNED.search(_SYSTEM_PROMPT[rule_start:rule_end])
