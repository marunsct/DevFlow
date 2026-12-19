"""A locked test that keeps failing is judged with what the suite's review left open about it at the lock.

Measured on one run: the review named a test's stale count at its line, the writers ran out of rounds and the suite
was locked with the remark open. The judge of the dispute was never shown it, ruled the test sound, and the run failed.
The same run's writer had been told to show "stored nothing" by the list's length before and after, not when to read
the first length, and took it from a read made before its own second save.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

from app.acceptance.requests import TESTS_ASSUME_ONLY_WHAT_THEY_MADE
from app.graph import workflow
from app.graph.nodes import reviews

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
STALE = "AC-12: the first length is taken from a read made before the test's own second save"


def _the_request(tmp_path, monkeypatch, open_problems: list[str]) -> str:
    asked: list[str] = []

    def judge(state, config, **kwargs):
        asked.append(str(kwargs["initial_request"]))
        return {}

    monkeypatch.setattr(workflow, "_run_gated_agent", judge)
    monkeypatch.setattr(workflow, "create_suite_dispute_agent", lambda **kwargs: object())
    monkeypatch.setattr(workflow, "_the_locked_tests_still_failing",
                        lambda state: [("[AC-12] a refusal stores nothing", "AC-12", "expected 17, received 18")])
    state = {"repository": SimpleNamespace(root_path=str(tmp_path)), "document": SimpleNamespace(text="A brief."),
             "acceptance_open_problems": open_problems}
    ctx = SimpleNamespace(judgement_model=None, checkpointer=None, repo_root=str(tmp_path), allow_subdirectories=True)
    reviews.acceptance_dispute_node(state, {}, ctx)
    return asked[0]


def test_the_judge_is_shown_the_open_remark_on_the_failing_test_s_criterion(tmp_path, monkeypatch):
    request = _the_request(tmp_path, monkeypatch, [STALE, "AC-1: the title check proves little"])

    assert STALE in request
    assert "AC-1: the title check" not in request, "a remark on a criterion that is not failing is not shown"
    shown = request.split("left open about these criteria")[1].split("--- The suite's code")[0]
    assert not BANNED.search(shown)


def test_nothing_is_added_when_the_lock_left_nothing_open_about_them(tmp_path, monkeypatch):
    assert "left open about these criteria" not in _the_request(tmp_path, monkeypatch, [])


def test_the_writer_is_told_when_to_read_the_first_length():
    said = " ".join(TESTS_ASSUME_ONLY_WHAT_THEY_MADE.split())

    assert "the first read just before that write" in said
    assert not BANNED.search(said.split("shows a refused write stored nothing")[1].split(". ")[0])
