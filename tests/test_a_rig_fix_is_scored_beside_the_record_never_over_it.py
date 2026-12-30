"""A rig fix scores a past run again beside its record, never over it, and the counts read it (frozen-week review,
item 11).

Measured: a page family's run read 4 of 9 hidden tests and a false acceptance because the rig took a live region
holding the list for an announcement. The rig was fixed and the run would score 9 of 9, but `loop.sh score` would
have written over its bench record and made its mutation, quality and KPI records again; so it was left, and every
count still read the run as a false acceptance.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import os
import stat
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOOP = ROOT / "scripts" / "loop"
RUN = "run-past"


def _script(name: str, path: Path):
    sys.path.insert(0, str(path.parent))
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(path.parent))


scorecard = _script("scorecard_rig_fixed", LOOP / "scorecard.py")


def _record(passed: int) -> dict:
    accepted = passed < 9
    return {"benchmark": "a-page", "passed": passed, "total": 9, "score": round(passed / 9, 3), "verdict": "delivered",
            "harness": {"status": "completed", "verdict": "delivered"}, "false_acceptance": accepted,
            "silent_loss": accepted, "started_at": "2026-12-25T00:37:00Z", "tests": []}


def test_a_record_with_a_side_record_counts_as_the_fixed_rig_scored_it(tmp_path):
    bench = tmp_path / "bench"
    (bench / "rig-fixed").mkdir(parents=True)
    (bench / f"{RUN}.json").write_text(json.dumps(_record(4)))
    (bench / "rig-fixed" / f"{RUN}.json").write_text(json.dumps(
        {"run": RUN, "rig_fixed_by": "the live-region fix", "was": {"passed": 4}, "rescored": _record(9)}))

    [run] = scorecard.load(bench, tmp_path / "ledger.csv")

    assert run["passed"] == 9 and run["record"]["false_acceptance"] is False
    assert run["record"]["rig_fixed_by"] == "the live-region fix"


# --- loop.sh score ----------------------------------------------------------------------------------------------------

#: Stands in for `docker`: the worker names the product's folder, and copying the score out of it gives `$RESCORED`.
FAKE_DOCKER = """#!/bin/sh
echo "$*" >> "$CALLS"
case "$*" in
  *".project-directory"*) echo product ;;
  "cp "*":/tmp/bench-run"*) for last; do :; done; cp "$RESCORED" "$last" ;;
esac
"""


def _executable(path: Path, text: str) -> None:
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)


def _loop(tmp_path: Path):
    (tmp_path / "scripts" / "loop").mkdir(parents=True)
    (tmp_path / "scripts" / "bench").mkdir(parents=True)
    shutil.copy(LOOP / "loop.sh", tmp_path / "scripts" / "loop" / "loop.sh")
    for name in ("score.py", "rig_fixed.py"):
        if (ROOT / "scripts" / "bench" / name).is_file():
            shutil.copy(ROOT / "scripts" / "bench" / name, tmp_path / "scripts" / "bench" / name)
    (tmp_path / ".venv" / "bin").mkdir(parents=True)
    (tmp_path / ".venv" / "bin" / "python").symlink_to(sys.executable)
    (tmp_path / "benchmarks" / "a-page" / "hidden").mkdir(parents=True)
    (tmp_path / "data" / "bench").mkdir(parents=True)
    (tmp_path / "data" / "bench" / f"{RUN}.json").write_text(json.dumps(_record(4)))
    rescored = tmp_path / "rescored.json"
    rescored.write_text(json.dumps(_record(9)))
    stand_ins = tmp_path / "stand-ins"
    stand_ins.mkdir()
    _executable(stand_ins / "docker", FAKE_DOCKER)
    calls = tmp_path / "calls"
    calls.write_text("")

    def run(**environment):
        done = subprocess.run(["bash", str(tmp_path / "scripts" / "loop" / "loop.sh"), "score", RUN, "a-page"],
                              capture_output=True, text=True, timeout=120,
                              env={"PATH": f"{stand_ins}{os.pathsep}{os.environ['PATH']}", "CALLS": str(calls),
                                   "RESCORED": str(rescored), "MUTATE": "0", **environment})
        return done, calls.read_text()

    return run


def test_a_run_scored_already_is_not_scored_over(tmp_path):
    before = (tmp_path / "data" / "bench" / f"{RUN}.json")
    run = _loop(tmp_path)

    done, calls = run()

    assert done.returncode == 2 and "scored already" in done.stderr
    assert json.loads(before.read_text())["passed"] == 4
    assert "score.py" not in calls


def test_a_rig_fix_writes_a_side_record_and_leaves_the_record_and_its_kpis_alone(tmp_path):
    record = tmp_path / "data" / "bench" / f"{RUN}.json"
    run = _loop(tmp_path)

    done, calls = run(RIG_FIX="the live-region fix")

    assert done.returncode == 0, done.stderr
    assert json.loads(record.read_text())["passed"] == 4
    side = json.loads((tmp_path / "data" / "bench" / "rig-fixed" / f"{RUN}.json").read_text())
    assert side["rig_fixed_by"] == "the live-region fix"
    assert side["was"]["false_acceptance"] is True and side["rescored"]["false_acceptance"] is False
    assert "kpi" not in calls and not (tmp_path / "data" / "kpi").exists()
