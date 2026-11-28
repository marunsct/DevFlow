"""A defect's first try is given two candidate fixes in the model server's idle slots, each kept only when it passes
its own tests and the regression set (deep review 2026-11-29 item 3, LF.1662, `FIRST_TRY_CANDIDATES`).

Measured before it, over 13 runs: first attempts fixed 23 of 63 (37%), and a run used about 0.9 of its 2 slots; the
first attempt went straight to the fixer's agent loop.

The product is a captured Go notes service (`tests/captured/projects/go-notes-api`); its stored suite's test names are
the ones measured. The model server and the sandbox that runs the suite are stood in for.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

from app import ci
from app.graph import first_try_candidates
from app.models import CompatibleChatOpenAI, server_profile

PROJECTS = Path(__file__).parent / "captured" / "projects"
SERVER = "go-notes-api/server.go"
FIXED = (PROJECTS / SERVER).read_text()
CHECK = 'if strings.TrimSpace(req.Title) == "" {'
#: The product as the defect found it: a title of only spaces is accepted.
BROKEN = FIXED.replace(CHECK, 'if req.Title == "" {')
#: A candidate whose own tests pass and that refuses every title, so a note can no longer be created.
REFUSES_ALL = FIXED.replace(CHECK, "if true {")
#: A candidate that changes the check and still accepts a title of only spaces: its own tests fail.
STILL_ACCEPTS = FIXED.replace(CHECK, "if len(req.Title) == 0 {")
OWN = "api.spec.js › [AC-13] POST /notes rejects whitespace-only title"
CREATES = "api.spec.js › [AC-1][AC-7][AC-8] POST /notes creates a note and returns 201"
BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
#: The seed each request carried, in the order sent.
SEEDS: list[int | None] = []


def _a_server(replies: dict[int, str]):
    class TheModelServer(CompatibleChatOpenAI):
        """The self-hosted model server: each seed samples its own rewrite."""

        def invoke(self, messages, *args, **kwargs):  # type: ignore[override]
            SEEDS.append(kwargs.get("seed"))
            return AIMessage(content=f"```go\n{replies.get(kwargs.get('seed'), STILL_ACCEPTS)}```")

    return TheModelServer(model="local", base_url="http://127.0.0.1:9/v1", api_key="k", max_retries=0)


def _the_file(root: Path) -> str:
    return (root / SERVER).read_text()


def _measured(root: Path):
    """The whole suite on the workspace as it is: the defect's own test and the create test."""
    def take(where, label, **kwargs):
        text = _the_file(root)
        return ci.Snapshot(label=label, acceptance={
            OWN: "passed" if CHECK in text or "if true {" in text else "failed",
            CREATES: "failed" if "if true {" in text else "passed"}, acceptance_ran=True)
    return take


class _LiveRuns:
    def __init__(self, others: int) -> None:
        self.others = others

    def count_in_flight(self, excluding: str = "") -> int:
        return self.others


@pytest.fixture(autouse=True)
def _arranged(monkeypatch, tmp_path):
    SEEDS.clear()
    monkeypatch.setenv("FIRST_TRY_CANDIDATES", "on")
    monkeypatch.setenv("MODEL_CALL_GATE_DIR", str(tmp_path / "gate"))


def _first_try(tmp_path, monkeypatch, replies: dict[int, str], *, slots: int = 4, others_live: int = 0):
    """A first fix attempt at a defect its failure places in one file, on a server of `slots` slots shared with
    `others_live` other live runs."""
    from app.server import run_store
    from workflow_nodes import a_defect, a_fix_stage

    shutil.copytree(PROJECTS / "go-notes-api", tmp_path / "go-notes-api")
    (tmp_path / SERVER).write_text(BROKEN)
    (tmp_path / ".project-directory").write_text("go-notes-api")
    ci.commit(tmp_path, "as the defect found it")
    ci.save(tmp_path, ci.Snapshot(label="latest", acceptance={OWN: "failed", CREATES: "passed"}, acceptance_ran=True))
    monkeypatch.setattr(server_profile, "current", lambda: server_profile.ServerProfile(slots=slots))
    monkeypatch.setattr(run_store.RunStore, "shared", classmethod(lambda cls: _LiveRuns(others_live)))
    monkeypatch.setattr("app.models.call_gate._this_run", lambda: ("run-mine", "defect_fix_2_0"))
    model = _a_server(replies)
    defect = a_defect("[AC-13] POST /notes accepts a title of only spaces", affected_files=[SERVER])
    _, asked = a_fix_stage(tmp_path, [defect], patches={
        "app.graph.workflow._the_run_approves_its_own_writes": lambda run_id: True,
        "app.graph.workflow._fast_delivery": lambda: False,
        "app.graph.workflow.concurrent_requests": lambda: 2,
        "app.graph.workflow._the_defect_s_tests_pass": lambda where, defect: CHECK in _the_file(tmp_path)
        or "if true {" in _the_file(tmp_path),
        "app.graph.rewritten_fixes.what_failed": lambda *args, **kwargs: "Expected: 422\nReceived: 201",
        "app.graph.bounded_fixes.the_candidate_model": lambda *args: model,
        "app.ci.take": _measured(tmp_path),
    })
    return _the_file(tmp_path), bool(asked["gated"])


def test_of_two_first_try_candidates_the_one_that_holds_the_regression_set_is_kept(tmp_path, monkeypatch):
    product, fixer_sent = _first_try(tmp_path, monkeypatch, {0: REFUSES_ALL, 1: FIXED})

    assert (product == FIXED, fixer_sent, sorted(SEEDS)) == (True, False, [0, 1])


def test_two_candidates_that_fail_their_own_tests_are_put_back_and_the_fixer_is_sent(tmp_path, monkeypatch):
    product, fixer_sent = _first_try(tmp_path, monkeypatch, {})

    assert (product == BROKEN, fixer_sent, len(SEEDS)) == (True, True, 2)


def test_no_candidate_is_asked_in_a_slot_another_live_run_holds(tmp_path, monkeypatch):
    # Two slots, another run live between its calls: its share is one slot, so one is free - not the two needed.
    product, fixer_sent = _first_try(tmp_path, monkeypatch, {1: FIXED}, slots=2, others_live=1)

    assert (SEEDS, fixer_sent) == ([], True)


def test_switched_off_a_first_try_goes_to_the_fixer_as_before(tmp_path, monkeypatch):
    monkeypatch.setenv("FIRST_TRY_CANDIDATES", "off")

    product, fixer_sent = _first_try(tmp_path, monkeypatch, {1: FIXED})

    assert (SEEDS, fixer_sent) == ([], True)


@pytest.mark.parametrize("files, idle, expected", [
    (["a.go"], 2, 2), (["a.go", "b.go"], 3, 0), (["a.go", "b.go"], 4, 2), (["a.go", "b.go", "c.go"], 6, 0), ([], 4, 0),
])
def test_a_first_try_is_given_candidates_only_for_placed_files_that_fit_the_idle_slots(files, idle, expected):
    assert first_try_candidates.width(files, idle=idle) == expected


def test_the_record_s_words_avoid_the_product_words():
    assert not BANNED.search(first_try_candidates.SAID)
