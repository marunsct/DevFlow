"""The gate replay classifies each stored run's recorded gaps with today's verdict and says, per gap kind, how often it
was right (root-cause review 2026-12-12, T1).

Each gate change used to be proven on one run and tried on the next live one; the stored scored records are a labelled
set that judges it on every run at once. A kind is right on a run that lost a hidden or quality test and wrong on one
that lost nothing; demoting a kind to a note shows the false alarms it removes and the losses that would then ship.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

#: A kind that blocks today (the interface contract not kept is a known defect since LF.2203).
CONTRACT = "The project setup was never proven: its smoke tests did not pass"
PROBE = "At release a harness probe still finds: The server fails on a request with no body"
NOTE = "Assumed at intake where the brief does not say: one file at a time"
CONTRACT_KIND = "The project setup was never proven:"
PROBE_KIND = "At release a harness probe still"


def _module():
    path = Path(__file__).resolve().parents[1] / "scripts" / "loop" / "gate_replay.py"
    spec = importlib.util.spec_from_file_location("loop_gate_replay_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # its dataclasses look their module up by name
    spec.loader.exec_module(module)
    return module


def record(gaps, *, failed=0, quality=(6, 6), verdict="delivered", status="completed"):
    """A scored record as `score.py` writes it, with what the test cares about as arguments."""
    passed = 9 - failed
    return {"score": passed / 9, "passed": passed, "failed": failed, "total": 9,
            "quality_passed": quality[0], "quality_total": quality[1], "verdict": verdict,
            "harness": {"status": status, "verdict": verdict, "completion_gaps": gaps},
            "completion_gaps": gaps}


def write(tmp_path: Path, records: dict[str, dict]) -> Path:
    for name, body in records.items():
        (tmp_path / f"{name}.json").write_text(json.dumps(body), encoding="utf-8")
    return tmp_path


def replay(capsys, directory: Path, *extra: str) -> tuple[int, str]:
    status = _module().main(["--from-dir", str(directory), *extra])
    return status, capsys.readouterr().out


def row(out: str, kind: str) -> list[str]:
    """The numbers of a kind's row: fired, right, wrong, right%, blocks, sole, ND then/today."""
    line = next(line for line in out.splitlines() if line.rstrip().endswith(kind) and line[:1] == " ")
    return line.split()[:7]


def test_each_kind_counts_the_runs_it_fired_on_that_lost_something_and_those_that_did_not(tmp_path, capsys):
    bench = write(tmp_path, {
        "run-a": record([CONTRACT, NOTE], failed=2, verdict="not_deliverable"),
        "run-b": record([CONTRACT, PROBE], quality=(5, 6), verdict="not_deliverable"),
        "run-c": record([CONTRACT], verdict="delivered"),
        "run-d": record([NOTE]),
    })

    status, out = replay(capsys, bench)

    assert status == 0
    assert row(out, CONTRACT_KIND) == ["3", "2", "1", "67%", "3", "2", "2/3"]
    assert row(out, PROBE_KIND) == ["1", "1", "0", "100%", "1", "0", "1/1"]
    assert row(out, "Assumed at intake where the brief")[:5] == ["2", "1", "1", "50%", "0"]


def test_a_run_s_recorded_verdict_is_set_beside_the_one_today_s_classification_gives(tmp_path, capsys):
    bench = write(tmp_path, {"run-a": record([CONTRACT], verdict="delivered")})

    _, out = replay(capsys, bench)

    changed = [line for line in out.splitlines() if "changed" in line]
    assert len(changed) == 1
    assert changed[0].split()[:3] == ["delivered", "->", "not_deliverable"]


def test_demoting_a_kind_shows_the_false_alarms_it_removes_and_the_losses_that_would_ship(tmp_path, capsys):
    bench = write(tmp_path, {
        "run-lost": record([CONTRACT], failed=1, verdict="not_deliverable"),
        "run-clean": record([CONTRACT], verdict="not_deliverable"),
        "run-both": record([CONTRACT, PROBE], verdict="not_deliverable"),
        "run-probe": record([PROBE], failed=1, verdict="not_deliverable"),
    })

    status, out = replay(capsys, bench, "--without", CONTRACT_KIND)

    assert status == 0
    after = out[out.index("(demoted to a note)"):]
    assert "blocked runs: 4 -> 2 (-2)" in after
    assert "false alarms (blocked, lost nothing): 2 -> 1 (1 removed)" in after
    assert "recall lost (lost something, would now ship): 1" in after
    assert "run-lost -> delivered" in after
    assert "run-probe" not in after


def test_a_kind_is_named_for_demotion_by_the_start_of_its_name(tmp_path, capsys):
    bench = write(tmp_path, {"run-a": record([CONTRACT], verdict="not_deliverable")})

    _, out = replay(capsys, bench, "--without", "The project setup")

    assert "blocked runs: 1 -> 0 (-1)" in out


def test_a_demotion_that_names_no_kind_fails_instead_of_reporting_no_change(tmp_path, capsys):
    bench = write(tmp_path, {"run-a": record([CONTRACT])})

    status, out = replay(capsys, bench, "--without", "No such check")

    assert status == 2
    assert "No such check" in out
    assert "blocked runs:" not in out


def test_a_record_with_no_gaps_is_replayed_as_delivered_and_one_with_no_gaps_field_is_left_out(tmp_path, capsys):
    unrecorded = record([], failed=3)
    del unrecorded["completion_gaps"], unrecorded["harness"]["completion_gaps"]
    bench = write(tmp_path, {"run-none": record([]), "run-unrecorded": unrecorded})

    _, out = replay(capsys, bench)

    assert "2 records, 1 replayed" in out
    assert "1 no gaps recorded" in out
    assert "base rate: 0 of 1 runs" in out
    assert any(line.split()[:3] == ["delivered", "->", "delivered"] for line in out.splitlines())


def test_a_record_missing_fields_is_read_for_what_it_has_or_left_out_with_the_reason(tmp_path, capsys):
    bare = {"score": 0.5, "completion_gaps": [CONTRACT], "harness": {"status": "completed"}}
    bench = write(tmp_path, {
        "run-bare": bare,
        "run-no-harness": {"score": 1.0, "completion_gaps": []},
        "run-no-score": {"harness": {"status": "completed", "completion_gaps": []}},
        "run-failed": record([CONTRACT], status="failed"),
        "run-other-brief": dict(record([]), brief_mismatch=True),
        "run-broken": {},
    })
    (bench / "run-garbled.json").write_text("{not json", encoding="utf-8")

    status, out = replay(capsys, bench)

    assert status == 0
    first = out.splitlines()[0]
    assert "7 records, 1 replayed" in first
    for reason in ("2 no score", "2 not completed", "1 scored against another brief", "1 unreadable"):
        assert reason in first
    assert "base rate: 1 of 1 runs" in out
    assert row(out, CONTRACT_KIND) == ["1", "1", "0", "100%", "1", "1", "0/1"]
    assert any(line.split()[:4] == ["(none", "recorded)", "->", "not_deliverable"] for line in out.splitlines())


def test_the_audit_s_blocking_kinds_tell_the_stranger_replay_s_steps_apart(tmp_path, capsys):
    install = ("At release the stranger replay fails: the product's install fails on a fresh checkout of what ships: "
               "`npm ci` exited 1: npm error")
    ci = "At release the stranger replay fails: the CI file's test command fails as written: `npm test` exited 1"
    bench = write(tmp_path, {"run-a": record([install], failed=1), "run-b": record([ci])})

    _, out = replay(capsys, bench, "--by", "blocking", "--without",
                    "At release the stranger replay fails: the CI file's test command")

    assert row(out, "the product's install fails on a fresh checkout of what ships")[:3] == ["1", "1", "0"]
    assert row(out, "the CI file's test command fails as written")[:3] == ["1", "0", "1"]
    assert "blocked runs: 2 -> 1 (-1)" in out
