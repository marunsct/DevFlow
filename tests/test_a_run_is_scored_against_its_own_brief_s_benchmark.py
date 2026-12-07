"""A run is scored against, and filed under, the benchmark whose brief it was started from, not the last one started.

Measured with two ports running different families:
- `loop.sh score` took the benchmark from the brief last started, scored a web-todo product against the full-stack
  benchmark's hidden tests, and the hidden tests could not even start it.
- `loop.sh kpi` read the family the same way, and four of the last eight ledger rows were filed under the wrong
  family, so every comparison with "runs of the same family" compared different products.
"""
from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _script(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


brief_match = _script("brief_match", ROOT / "scripts" / "bench" / "brief_match.py")
kpi_ledger = _script("kpi_ledger_family", ROOT / "scripts" / "loop" / "kpi_ledger.py")


def _benchmarks(tmp_path):
    for name, text in (("web-todo", "# Todo\nA list of things to do.\n"),
                       ("fullstack-bookmarks-py", "# Bookmarks\nA web app for saving links.\n")):
        (tmp_path / name / "hidden").mkdir(parents=True)
        (tmp_path / name / "brief.md").write_text(text)
    return tmp_path


def test_the_benchmark_whose_brief_the_run_was_started_from(tmp_path):
    root = _benchmarks(tmp_path)
    assert brief_match.benchmark_of("# Todo\r\nA list of things to do.", root) == "web-todo"
    assert brief_match.benchmark_of("# Bookmarks\nA web app for saving links.", root) == "fullstack-bookmarks-py"


def test_a_brief_no_benchmark_holds_names_none(tmp_path):
    assert brief_match.benchmark_of("# Something else entirely", _benchmarks(tmp_path)) == ""


def test_the_real_benchmarks_name_themselves():
    for brief in sorted((ROOT / "benchmarks").glob("*/brief.md")):
        if (brief.parent / "hidden").is_dir():
            assert brief_match.benchmark_of(brief.read_text(), ROOT / "benchmarks") == brief.parent.name


@pytest.mark.parametrize("scores, family", [({"run-a.json": {"benchmark": "tasks-api", "score": 1.0}}, "tasks-api"),
                                             ({}, "notes-api")],
                         ids=["the scored family wins over the brief started last", "an unscored run keeps its own"])
def test_a_run_is_filed_under_the_family_it_was_scored_against(tmp_path, monkeypatch, scores, family):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "data" / "bench").mkdir(parents=True)
    for name, score in scores.items():
        (tmp_path / "data" / "bench" / name).write_text(json.dumps(score))
    kpis = tmp_path / "run-a.json"
    kpis.write_text(json.dumps({"run": "run-a", "wall_minutes": 60}))

    kpi_ledger.main(str(kpis), str(tmp_path / "ledger.csv"), "notes-api")

    (row,) = list(csv.DictReader((tmp_path / "ledger.csv").open()))
    assert row["benchmark"] == family
