"""A stranger replay failing at release holds the release once, with the failing command and its output as the work.

Measured on a static-page product that passed every hidden test and every edge: its README said to start it with
`npm start` and its package file had no `start` script, so the release's stranger replay failed ("npm error Missing
script: start") and the product shipped as not deliverable - a defect its own files could repair in one line, found
at the last step and never sent back. Now the last sprint goes again once, with the command and what it printed as its
work order; the release after that replays again and names what still fails. Never a loop.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

from app.acceptance import stranger_replay
from app.graph import delivery

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
GAP = ("At release the stranger replay fails: the README start line fails as written: `npm start` (only `PORT` set) - "
       "it exited 1. It printed: npm error Missing script: \"start\"")


def _release(root, monkeypatch, found: list[str], **state):
    from app.analysis import integration_checks

    (root / ".project-directory").write_text("app")
    (root / "app").mkdir(exist_ok=True)
    monkeypatch.setattr(integration_checks, "problems_that_break_the_product", lambda root, stack=None, brief="": [])
    monkeypatch.setattr(delivery, "_unit_tests_failing", lambda root: [])
    # The replay starts the product and runs its CI command in the sandbox: what it finds is given here.
    monkeypatch.setattr(stranger_replay, "what_a_stranger_finds", lambda root, runner=None: list(found))
    return delivery.release(
        {"repository": SimpleNamespace(root_path=str(root)), "current_sprint_index": 0, "sprint_attempts": [],
         **state},
        {"configurable": {}},
        SimpleNamespace(judgement_model=None, checkpointer=None, repo_root=str(root), allow_subdirectories=True),
    )


def test_a_replay_gap_sends_the_last_sprint_again_once_with_the_command_and_what_it_printed(tmp_path, monkeypatch):
    held = _release(tmp_path, monkeypatch, [GAP])

    assert held["stage"] == "technical_lead"
    assert held["release_attempts"] == 1
    work = "\n".join(held["revision_comments"])
    assert "`npm start`" in work
    assert "Missing script" in work
    assert "README" in work and "acceptance" in work


def test_the_replay_failing_again_after_the_repair_is_a_gap_and_holds_nothing(tmp_path, monkeypatch):
    first = _release(tmp_path, monkeypatch, [GAP])
    after = {key: value for key, value in first.items()
             if key in ("release_attempts", "revision_comments") or key.startswith("stranger_")}

    released = _release(tmp_path, monkeypatch, [GAP], **after)

    assert released["stage"] != "technical_lead"
    assert GAP in released["completion_gaps"]


def test_a_replay_that_finds_nothing_holds_nothing(tmp_path, monkeypatch):
    released = _release(tmp_path, monkeypatch, [])

    assert released["stage"] != "technical_lead"
    assert "release_attempts" not in released


def test_a_release_out_of_attempts_is_not_held_for_the_replay(tmp_path, monkeypatch):
    released = _release(tmp_path, monkeypatch, [GAP], release_attempts=2)

    assert released["stage"] != "technical_lead"
    assert GAP in released["completion_gaps"]


def test_the_work_order_the_lead_reads_avoids_the_banned_words(tmp_path, monkeypatch):
    held = _release(tmp_path, monkeypatch, [GAP])

    assert not [comment for comment in held["revision_comments"] if BANNED.search(comment)]
