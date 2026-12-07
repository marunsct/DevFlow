"""A surrendered fix stage's rewrite records what it did - wrote, or declined and why (harness review F2).

Measured on 2026-11-07: `SURRENDER_TO_REWRITE` was on in the worker, yet all eight budget-scale fix stages that
wrote nothing since it was built were left open, and nothing said whether the rewrite ran, declined, or wrote nothing.
A mechanism that cannot be seen firing cannot be fixed.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.graph import surrender_to_rewrite as s


@pytest.mark.parametrize("stage_changed, rewrote, said", [
    ([], ["notes/app.py"], ["wrote notes/app.py"]),
    ([], None, ["declined"]),
    ([], [], ["declined"]),
    (["a.py"], None, []),
], ids=["wrote", "declined", "wrote-nothing", "the-stage-changed-files"])
def test_the_rewrite_after_a_surrender_records_what_it_did(monkeypatch, stage_changed, rewrote, said):
    monkeypatch.setattr(s, "enabled", lambda: True)
    rewritten = None if rewrote is None else SimpleNamespace(changed_files=rewrote)
    noted = []

    s.after_a_surrender(SimpleNamespace(changed_files=stage_changed), lambda: rewritten, note=noted.append)

    assert noted == said


def test_the_fix_stage_records_it_with_the_reason(tmp_path, monkeypatch):
    """In the run's own ledger, where the audit reads it: a rewrite the run may not make says why."""
    import the_fix_stage

    from app.agents.specialists import SpecialistOutput
    from app.observability.transcript import read_transcript

    monkeypatch.setenv("SURRENDER_TO_REWRITE", "on")
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    # A node run on its own has no graph config to name its run by.
    monkeypatch.setattr("app.observability.transcript._run_id_from_config", lambda: "r")

    the_fix_stage.run(tmp_path, the_fix_stage.a_state(tmp_path), answer=SpecialistOutput(changed_files=[]), approves=False)

    [entry] = [r for r in read_transcript("r", {"defect"}) if r.get("event") == "rewrite after surrender"]
    assert entry["stage"] == "defect_fix_2_0"
    assert entry["detail"] == "declined: the run does not approve its own writes"
