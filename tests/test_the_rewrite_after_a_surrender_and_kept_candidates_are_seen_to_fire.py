"""`SURRENDER_TO_REWRITE` and `KEPT_FIX_CANDIDATES` leave a firing signal when they act.

Measured over the KPI ledger (fixer review 2026-12-07, section 4 item 4): both declared no signal and read "fired 0" in
122 rows, so whether either ever acted - and so its value - could not be judged. Each now writes a transcript record
of its own when it acts; writing it changes nothing the run does.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app import ci
from app.graph import kept_fix_candidates, surrender_to_rewrite
from app.observability import transcript
from app.observability.switch_firing import fired

RUN = "run-silent-switches"
DEFECT = SimpleNamespace(description="[AC-1] Creating a note fails")


@pytest.fixture(autouse=True)
def _a_run(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("RUN_TRANSCRIPT", "true")


def _fired() -> list[str]:
    return fired(transcript.read_transcript(RUN))


@pytest.mark.parametrize("rewrite", [SimpleNamespace(changed_files=["app/notes.py"]), None],
                         ids=["it-wrote", "it-declined"])
def test_a_rewrite_asked_after_a_surrender_reads_fired(monkeypatch, rewrite):
    monkeypatch.setenv("SURRENDER_TO_REWRITE", "on")
    surrendered = SimpleNamespace(changed_files=[])

    with transcript.asked_for("defect_fix_1_0", RUN):
        answer = surrender_to_rewrite.after_a_surrender(surrendered, lambda: rewrite)

    assert answer is (rewrite or surrendered), "the record changes no answer"
    assert "SURRENDER_TO_REWRITE" in _fired()


def test_a_fixer_that_changed_files_asks_no_rewrite_and_reads_not_fired(monkeypatch):
    monkeypatch.setenv("SURRENDER_TO_REWRITE", "on")

    with transcript.asked_for("defect_fix_1_0", RUN):
        surrender_to_rewrite.after_a_surrender(SimpleNamespace(changed_files=["a.py"]), lambda: None)

    assert "SURRENDER_TO_REWRITE" not in _fired()


def _workspace(tmp_path):
    """The product's workspace, apart from the run's data folder that the transcript is in."""
    root = tmp_path / "workspace"
    root.mkdir()
    (root / "a.py").write_text("one = 1\n")
    return root


def test_a_reverted_fix_kept_and_replayed_reads_fired(tmp_path, monkeypatch):
    monkeypatch.setenv("KEPT_FIX_CANDIDATES", "on")
    root = _workspace(tmp_path)
    base = ci.commit(root, "base")
    (root / "a.py").write_text("one = 11\n")

    with transcript.asked_for("defect_fix_1_0", RUN):
        kept = kept_fix_candidates.keep(root, base, DEFECT, "defect_fix_1_0", lambda: True, ["unit: other"])
    assert kept is True
    assert "KEPT_FIX_CANDIDATES" in _fired()
    assert ci.revert_to(root, base)
    (root / "b.py").write_text("b = 1\n")
    ci.commit(root, "another fix landed")

    with transcript.asked_for("defect_fix_2_0", RUN):
        replayed = kept_fix_candidates.replayed(root, DEFECT, "defect_fix_2_0")

    assert replayed.changed_files == ["a.py"]
    acted = [r for r in transcript.read_transcript(RUN) if r.get("kind") == kept_fix_candidates.RECORD_KIND]
    assert [(r["stage"], r["action"]) for r in acted] == [("defect_fix_1_0", "kept"), ("defect_fix_2_0", "replayed")]


def test_a_fix_whose_own_tests_fail_is_not_kept_and_reads_not_fired(tmp_path, monkeypatch):
    monkeypatch.setenv("KEPT_FIX_CANDIDATES", "on")
    root = _workspace(tmp_path)
    base = ci.commit(root, "base")
    (root / "a.py").write_text("one = 11\n")

    with transcript.asked_for("defect_fix_1_0", RUN):
        kept_fix_candidates.keep(root, base, DEFECT, "defect_fix_1_0", lambda: False, ["unit: other"])

    assert "KEPT_FIX_CANDIDATES" not in _fired()
