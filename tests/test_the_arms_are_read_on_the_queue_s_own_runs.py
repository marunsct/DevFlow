"""The arm tool reads the queue's own runs only, within family and harness version, and says how often each switch
acted (frozen-week review, item 11).

Measured: `loop.sh arms analyse` with no commit read every scored run, 958, so each "off" group held the runs from
before the queue too, and every switch showed a second-pass difference "clear of zero" that was the period against the
week, not on against off. The week also ran on five harness versions; a switch on in more runs of a slower version
would pass for the switch. Nothing said how many on-runs a switch acted in, and only minutes were read, which move
with how many runs share the model.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LOOP = ROOT / "scripts" / "loop"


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


arms = _script("arms_queue_only", LOOP / "arms.py")

SWITCH = "A_ONE"


class _Runs:
    """A bench folder, a KPI ledger and a taken ledger, written as the loop writes them."""

    def __init__(self, root: Path):
        self.root = root
        self.bench = root / "bench"
        self.bench.mkdir()
        self.rows: list[dict] = []
        self.taken: dict[str, dict] = {}

    def add(self, run: str, *, queue: bool, on: bool = False, second_pass: float = 60.0, output_tokens: int = 100_000,
            commit: str = "aaaa1111", fired: str = "none", family: str = "some-api") -> None:
        record = {"benchmark": family, "score": 1.0, "passed": 1, "total": 1, "verdict": "delivered",
                  "harness": {"status": "completed", "verdict": "delivered"}, "silent_loss": False,
                  "false_acceptance": False, "false_alarm": False}
        (self.bench / f"{run}.json").write_text(json.dumps(record))
        self.rows.append({"run": run, "harness_commits": commit, "mixed_versions": "False",
                          "switches_on": SWITCH if on else "", "second_pass_minutes": second_pass,
                          "output_tokens": output_tokens, "switches_fired": fired, "switches_reached": fired})
        if queue:
            self.taken[str(len(self.taken) + 1)] = {"run": run, "family": family, "on": [SWITCH] if on else [],
                                                    "off": [] if on else [SWITCH]}

    def analyse(self, capsys) -> str:
        ledger = self.root / "ledger.csv"
        columns = list(dict.fromkeys(key for row in self.rows for key in row))
        with ledger.open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
            writer.writerows(self.rows)
        taken = self.root / "taken.json"
        taken.write_text(json.dumps(self.taken))
        queue = self.root / "queue.json"
        queue.write_text(json.dumps({"switches": [SWITCH], "lines": []}))
        assert arms.main(["analyse", "--bench", str(self.bench), "--ledger", str(ledger), "--taken", str(taken),
                          "--queue", str(queue)]) == 0
        return capsys.readouterr().out


def _line(text: str, label: str) -> str:
    """What the analysis says of one measure: the text after `- <label>: `."""
    return next(line for line in text.splitlines() if line.startswith(f"- {label}:")).split(": ", 1)[1]


def test_runs_from_outside_the_queue_are_no_off_arm(tmp_path, capsys):
    """Ten older runs, the switch absent, with a long second pass; ten queue runs split evenly, all alike."""
    runs = _Runs(tmp_path)
    for i in range(10):
        runs.add(f"run-before-{i}", queue=False, second_pass=180.0)
    for i in range(10):
        runs.add(f"run-queue-{i}", queue=True, on=i % 2 == 0, second_pass=60.0 + i // 2)

    said = _line(runs.analyse(capsys), "second-pass minutes")

    assert said.startswith("+0.00") and "on 5, off 5" in said


def test_a_switch_on_in_more_runs_of_a_slower_version_does_not_pass_for_an_effect():
    """Version one is slow and the switch was on in three of its four runs; version two is fast and it was on in one of
    four. Within each version the switch changed nothing."""
    def run(block: str, on: bool, minutes: float) -> dict:
        measures = {key: None for key, _, _ in arms.COMPARED}
        measures["second_pass"] = minutes
        return {"run": f"{block}-{on}-{minutes}", "family": "some-api", "block": block, "on": {SWITCH} if on else set(),
                "measures": measures}

    runs = [run("slow", True, 120.0), run("slow", True, 120.0), run("slow", True, 120.0), run("slow", False, 120.0),
            run("fast", True, 40.0), run("fast", False, 40.0), run("fast", False, 40.0), run("fast", False, 40.0)]

    estimate, *_ = arms.compare(runs, SWITCH)["second_pass"]

    assert estimate == pytest.approx(0.0)


def test_each_switch_says_how_many_of_its_on_runs_it_acted_in(tmp_path, capsys):
    runs = _Runs(tmp_path)
    for i in range(4):
        runs.add(f"run-on-{i}", queue=True, on=True, fired=SWITCH if i < 3 else "none")
        runs.add(f"run-off-{i}", queue=True, on=False)

    said = runs.analyse(capsys)

    assert "Acted in 3 of 4 on-runs" in said
    assert "off-runs where it acted: 0" in said


def test_output_tokens_are_read_beside_the_minutes(tmp_path, capsys):
    """Minutes move with the load; a switch that makes the model write less shows in its output tokens."""
    runs = _Runs(tmp_path)
    for i in range(6):
        runs.add(f"run-q-{i}", queue=True, on=i % 2 == 0, output_tokens=80_000 + 1_000 * (i // 2) if i % 2 == 0
                 else 100_000 + 1_000 * (i // 2))

    said = _line(runs.analyse(capsys), "output tokens (load-free)")

    assert said.startswith("-20000")


def test_a_queue_run_with_no_scored_record_is_named_as_a_failed_start(tmp_path, capsys):
    runs = _Runs(tmp_path)
    runs.add("run-scored-a", queue=True, on=True)
    runs.add("run-scored-b", queue=True, on=False)
    runs.taken["3"] = {"run": "run-never-scored", "family": "some-api", "on": [SWITCH], "off": []}

    said = runs.analyse(capsys)

    assert "1 run(s) the queue started have no scored record" in said and "run-never-s" in said
