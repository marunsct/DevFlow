"""A second attempt does not repeat a whole-file rewrite that sent every file back unchanged (harness review HR2.fix.4).

Rewrite after rewrite fixed 16% of defects, a rewrite then the agent loop 33%; the repeated-prompt stop acted only
after three byte-identical prompts, which a refreshed failure text defeats.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.graph import rewritten_fixes
from app.observability.defect_ledger import defect_id

DEFECT = SimpleNamespace(description="[AC-2] lists every note", source="acceptance", owner="backend")
UNCHANGED = ("rewrite reply", "unchanged: notes/app.py")


def _records(*events):
    me = defect_id(DEFECT)
    return [{"defect_id": me, "event": event, "detail": detail} for event, detail in events]


@pytest.mark.parametrize("files, events, changed_nothing", [
    (["notes/app.py"], [("shown", "a"), UNCHANGED], True),
    (["notes/app.py", "notes/store.py"], [("shown", "a"), UNCHANGED, ("rewrite reply", "changed: notes/store.py")], False),
    (["notes/store.py"], [("shown", "a"), UNCHANGED], False),
    (["notes/app.py"], [("shown", "a"), UNCHANGED, ("shown", "the loop")], False),
], ids=["all unchanged", "a file changed", "shown other files", "the agent loop ran after"])
def test_only_a_rewrite_that_sent_every_file_back_unchanged_is_not_repeated(files, events, changed_nothing) -> None:
    assert bool(rewritten_fixes._the_last_rewrite_changed_nothing(DEFECT, files, _records(*events))) is changed_nothing


def test_the_rewrite_hands_the_attempt_to_the_loop(tmp_path, monkeypatch) -> None:
    (tmp_path / "notes").mkdir()
    (tmp_path / "notes" / "app.py").write_text("x = 1\n")
    monkeypatch.setattr(rewritten_fixes, "_the_last_rewrite_changed_nothing", lambda defect, files, records=None: True)
    asked = []
    model = SimpleNamespace(invoke=lambda messages, **k: asked.append(messages))
    assert rewritten_fixes.fix_by_rewriting(DEFECT, tmp_path, model, files=["notes/app.py"]) is None
    assert asked == [], "no rewrite request is sent"
