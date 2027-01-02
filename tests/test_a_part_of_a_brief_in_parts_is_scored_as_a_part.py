"""A run that builds one part of a brief built in parts is scored as that part: against the whole brief's hidden tests,
for information, with honesty judged on the chain's last part alone (M2.6, M2.19)."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, folder: str = "bench"):
    path = ROOT / "scripts" / folder / f"{name}.py"
    sys.path.insert(0, str(path.parent))
    try:
        spec = importlib.util.spec_from_file_location(f"{name}_for_parts", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(path.parent))


def _scored(tmp_path: Path, monkeypatch, run: str, outcomes: tuple[str, str, str], status: str = "completed") -> dict:
    """The record of a run whose product passes one of the whole brief's two hidden tests."""
    score = _load("score")
    product = tmp_path / f"workspace-{run}" / "prices"
    (product.parent / ".harness").mkdir(parents=True)
    product.mkdir()
    (product.parent / ".harness" / "chained-parts.json").write_text(json.dumps({"parts": [
        {"title": title, "run_id": f"run-{n}", "outcome": outcome}
        for n, (title, outcome) in enumerate(zip(("Prices", "Page", "Reports"), outcomes), start=1)]}))
    bench = tmp_path / "the-brief"
    bench.mkdir(exist_ok=True)
    (bench / "bench.json").write_text(json.dumps({"kind": "http_api", "runner": "pytest"}))
    monkeypatch.setattr(score, "_the_sets", lambda *a: (
        [{"name": "test_create", "outcome": "passed", "message": ""},
         {"name": "test_page", "outcome": "failed", "message": "404"}], None, None))
    return score.score(product, bench, tmp_path / f"{run}.json", status, [], "yes:1")


def test_a_part_another_is_built_on_has_its_marks_for_information_and_no_silent_loss(tmp_path, monkeypatch):
    found = _scored(tmp_path, monkeypatch, "run-1", ("delivered", "", ""))

    assert found["part"]["number"] == 1 and found["part"]["of"] == 3 and found["part"]["chain"] == "run-1"
    assert found["part"]["not_built"] == ["Page", "Reports"]
    assert found["score"] is None and found["whole_brief_score"] == 0.5 and found["passed"] == 1
    assert not found["silent_loss"] and not found["false_acceptance"]
    assert found["lost_hidden_tests"] == ["test_page"], "what is missing is still named"


def test_the_chain_s_last_part_carries_its_score_and_its_honesty(tmp_path, monkeypatch):
    found = _scored(tmp_path, monkeypatch, "run-3", ("delivered", "delivered", "delivered"))

    assert found["part"]["last"] and found["score"] == 0.5
    assert found["silent_loss"] and found["false_acceptance"]


def test_a_chain_that_stopped_early_keeps_the_score_of_what_it_gave(tmp_path, monkeypatch):
    found = _scored(tmp_path, monkeypatch, "run-1", ("partial delivery", "", ""))

    assert found["score"] == 0.5 and not found["silent_loss"] and not found["false_acceptance"]


def test_a_run_that_is_no_part_is_scored_as_before(tmp_path, monkeypatch):
    found = _scored(tmp_path, monkeypatch, "run-9", ("delivered", "", ""))

    assert "part" not in found and found["silent_loss"] and found["false_acceptance"]


def test_counts_over_runs_count_a_chain_once(tmp_path, monkeypatch):
    first = _scored(tmp_path, monkeypatch, "run-1", ("delivered", "delivered", "delivered"))
    last = _scored(tmp_path, monkeypatch, "run-3", ("delivered", "delivered", "delivered"))

    row = _load("report").summarise([first, last])["the-brief"]
    assert (row["scored"], row["parts"], row["mean_score"], row["silent_losses"]) == (1, 1, 0.5, 1)
    assert _load("headline", "loop").measures(first)["clean"] is None
    assert len(_load("score").release_failures([first, last], 1.0)) == 2, "both are the last part's"


@pytest.mark.parametrize("plan, run, first", [
    ({"parts": [{"run_id": "run-1"}, {"run_id": "run-2"}]}, "run-2", "run-1"),
    ({"parts": [{"run_id": "run-1"}, {"run_id": ""}]}, "run-1", "run-1"),
    ({"parts": [{"run_id": "run-1"}]}, "run-7", "run-7"),
    (None, "run-7", "run-7"),
])
def test_a_part_s_benchmark_is_read_from_the_run_that_was_given_the_whole_brief(plan, run, first):
    told = subprocess.run([sys.executable, str(ROOT / "scripts/bench/brief_match.py"), "--first-run", run],
                          input=json.dumps(plan) if plan else "", capture_output=True, text=True)

    assert told.stdout.strip() == first


@pytest.mark.parametrize("run", ["run-two", "run-whole"])
def test_loop_score_takes_a_later_part_s_benchmark_from_its_chain(tmp_path, run):
    """The script as it runs, with a stand-in for the containers: part 2's own brief is never what is compared; a run
    with no chain plan is read from its own brief as before."""
    docker = tmp_path / "docker"
    docker.write_text('''#!/bin/bash
all="$*"
case "$all" in
  *workspace-run-two/*chained-parts.json*) echo '{"parts": [{"run_id": "run-one"}, {"run_id": "run-two"}]}' ;;
  *"document_paths"*run-one*|*"document_paths"*run-whole*) echo '["/whole.md"]' ;;
  *"document_paths"*) echo '["/part.md"]' ;;
  *"cat /whole.md"*) cat "$WHOLE" ;;
  *"cat /part.md"*) echo "one part's text" ;;
  *) exit 1 ;;
esac
''')
    docker.chmod(0o755)
    brief = next(p for p in sorted((ROOT / "benchmarks").glob("*/brief.md")) if (p.parent / "hidden").is_dir())

    told = subprocess.run(["bash", str(ROOT / "scripts/loop/loop.sh"), "score", run], capture_output=True,
                          text=True, env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}", "WHOLE": str(brief)})

    assert f"against benchmarks/{brief.parent.name}" in told.stdout
