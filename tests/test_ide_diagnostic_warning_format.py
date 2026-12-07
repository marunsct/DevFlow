"""Tests for IDE diagnostic warning format (Pillar 7 & Change 3).

The language service note returned on file edits must be explicit and direct,
warning the model of high-confidence errors so they are fixed immediately.
"""

from __future__ import annotations

import re
from app.analysis.language_service import Underlined

BANNED = ("task", "tasks", "to-do", "todo", "button", "click", "checkbox")


def test_the_ide_diagnostic_note_is_direct_and_names_no_banned_word() -> None:
    note = Underlined(here=[{"line": 15, "message": "Cannot find name 'missingVar'", "text": "missingVar()"}],
                      elsewhere=[]).note()

    assert "IDE DIAGNOSTIC WARNING" in note
    assert "Fix these errors now before completing this stage" in note
    assert "missingVar" in note
    outside = re.sub(r"`[^`]*`", "", note).lower()
    assert [word for word in BANNED if re.search(rf"\b{word}\b", outside)] == []
