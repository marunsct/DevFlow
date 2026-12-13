"""A scored record says when its run started, the harness commit it started on, and its model.

Root-cause review 2026-12-12 (item T2): a scored record had no date of its own, so the two months had to be dated from
transcript file times, and its file time moves whenever a run is rescored; nor did it name the harness version. The
score now takes the run's start from its record and the commits from its transcript's provenance entries; each is
None when unknown, so an old or partial record stays readable.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

SCORE = Path(__file__).resolve().parents[1] / "scripts" / "bench" / "score.py"


def _score_module():
    spec = importlib.util.spec_from_file_location("bench_score_run", SCORE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _transcript(tmp_path: Path, *entries: dict) -> Path:
    path = tmp_path / "run.jsonl"
    path.write_text("".join(json.dumps(entry) + "\n" for entry in entries), encoding="utf-8")
    return path


def test_the_record_names_the_start_in_utc_and_the_commit_the_run_started_on(tmp_path):
    transcript = _transcript(
        tmp_path,
        {"kind": "provenance", "harness_commit": "aaa111"},
        {"kind": "tool_result", "content": json.dumps({"kind": "provenance", "harness_commit": "zzz999"})},
        {"kind": "model_request"},
        {"kind": "provenance", "harness_commit": "aaa111"},
    )

    found = _score_module().the_run("2026-12-01T09:30:00+09:00", transcript)

    assert found == {"started_at": "2026-12-01T00:30:00+00:00", "harness_sha": "aaa111", "mixed_versions": False}


def test_a_run_a_deploy_reached_is_on_mixed_versions_and_named_by_its_first_commit(tmp_path):
    transcript = _transcript(
        tmp_path,
        {"kind": "provenance", "harness_commit": "aaa111"},
        {"kind": "provenance", "harness_commit": "bbb222"},
    )

    found = _score_module().the_run("2026-12-01T00:30:00", transcript)

    assert found == {"started_at": "2026-12-01T00:30:00+00:00", "harness_sha": "aaa111", "mixed_versions": True}


def test_with_no_start_and_no_transcript_every_field_is_none(tmp_path):
    found = _score_module().the_run("", tmp_path / "missing.jsonl")

    assert found == {"started_at": None, "harness_sha": None, "mixed_versions": None}
