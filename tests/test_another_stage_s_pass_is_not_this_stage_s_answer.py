"""A command another stage passed is not withheld from this one.

The refusal says "you already have the answer, N copies of it". That is true of passes this stage ran and false of
passes another stage ran. One run's `defect_fix_1_1` was told to reproduce its defect, asked for `npm test`, and was
refused because three earlier stages had passed it - output it had never seen. It spent some twenty calls hunting for it.
"""

from __future__ import annotations

import pytest

from app.tools.sandbox import _record_execution, succeeded_this_way_before

COMMAND = ["npm", "test"]


def _as_stage(monkeypatch, name: str) -> None:
    monkeypatch.setattr("app.observability.transcript._stage_from_config", lambda fallback: name)


@pytest.mark.parametrize("passed_in, asked_in, counted", [
    ("test_round_0", "defect_fix_1_1", 0),
    ("test_round_0", "test_round_0", 3),  # the waste the rule exists for: one stage re-running a green command
    ("", "", 3),  # outside a run every pass counts
], ids=["another-stage-s-passes", "this-stage-s-own-passes", "outside-a-run"])
def test_only_this_stage_s_own_passes_count(tmp_path, monkeypatch, passed_in, asked_in, counted):
    _as_stage(monkeypatch, passed_in)
    for _ in range(3):
        _record_execution(str(tmp_path), "testing_specialist", COMMAND, {"returncode": 0})
    _as_stage(monkeypatch, asked_in)

    assert succeeded_this_way_before(str(tmp_path), COMMAND) == counted
