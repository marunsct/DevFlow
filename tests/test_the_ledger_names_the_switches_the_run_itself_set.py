"""A run's KPI row names the switches the run itself set, whatever the process read (frozen-week review, item 11).

Measured: five queue runs' ledger rows listed none of their arms (and not the switch kept on in every run), though each
run's provenance segment recorded the run's own settings in `switch_overrides` and the arms acted. The switches had
been read without the run's settings; any reading of the ledger (the switch gate, the scorecard) then put those runs
in the wrong arm. The ledger also had no column for where product commands ran (sealed containers or the worker).
"""
from __future__ import annotations

from app import switches
from app.observability import provenance

#: Two switches a run may set.
FIRST, SECOND = "MILESTONE_EVIDENCE_GATE", "UNIT_TEST_QUARANTINE"


class _Store:
    def __init__(self, overrides):
        self.overrides = overrides

    def switch_overrides(self, run_id):
        return dict(self.overrides.get(run_id, {}))


def test_the_row_names_a_switch_the_run_turned_on_and_not_one_it_turned_off():
    segment = {"kind": "provenance", "harness_commit": "abc", "switches_on": ["AGENT_LOOP_FIX_LIMITS", FIRST],
               "switch_overrides": [f"{FIRST}=off", f"{SECOND}=on"]}

    row = provenance.summary([segment])

    assert row["switches_on"].split() == ["AGENT_LOOP_FIX_LIMITS", SECOND]


def test_a_built_in_fix_stays_listed_whatever_a_setting_says():
    built_in = sorted(switches.BUILT_IN)[0]
    segment = {"kind": "provenance", "switches_on": [built_in], "switch_overrides": [f"{built_in}=off"]}

    assert provenance.summary([segment])["switches_on"].split() == [built_in]


def test_the_segment_written_names_the_run_s_own_settings_when_the_process_read_none(tmp_path, monkeypatch):
    """The process read its switches from the environment alone; the run's store holds its own settings."""
    from app.observability.transcript import read_transcript

    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("SWITCH_OVERRIDES_FROM_SETTINGS", raising=False)
    monkeypatch.setenv(FIRST, "on")
    monkeypatch.delenv(SECOND, raising=False)
    monkeypatch.setattr("app.server.run_store.RunStore.shared",
                        classmethod(lambda cls: _Store({"run-arm": {FIRST: False, SECOND: True}})))
    switches._RUN_OVERRIDES.clear()

    provenance.record_the_segment("run-arm")

    [segment] = read_transcript("run-arm", {"provenance"})
    switches._RUN_OVERRIDES.clear()
    assert SECOND in segment["switches_on"] and FIRST not in segment["switches_on"]


def test_the_row_says_where_product_commands_ran():
    segments = [{"kind": "provenance", "execution_mode": "worker"}, {"kind": "provenance", "execution_mode": "sandbox"}]

    assert provenance.summary(segments)["execution_mode"] == "sandbox"
