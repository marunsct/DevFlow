"""A library laid out as `src/<package>` is scored on its package, not as a collection failure.

Measured: a library built with its package under `src/` (installed editable into its own virtualenv, the layout the
Python packaging guides recommend) passed all 29 of its locked tests, then scored 0 of 1 hidden and 0 of 1 quality:
both sets failed to collect on `import <package>`, because the scorer put only the project root on the import path.
The scorer reported a silent loss for a product it never imported.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _score():
    spec = importlib.util.spec_from_file_location("bench_score_src_layout", ROOT / "scripts" / "bench" / "score.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _scored(tmp_path, monkeypatch, package_home: str) -> dict:
    score = _score()
    product = tmp_path / "lib"
    (product / package_home / "kit").mkdir(parents=True)
    (product / package_home / "kit" / "__init__.py").write_text("ANSWER = 42\n")
    bench = tmp_path / "bench"
    (bench / "hidden").mkdir(parents=True)
    (bench / "bench.json").write_text(json.dumps({"kind": "library", "runner": "pytest", "module": "kit", "tests": 1}))
    (bench / "hidden" / "test_kit.py").write_text("import kit\n\n\ndef test_the_package_answers():\n    assert kit.ANSWER == 42\n")
    monkeypatch.setattr(score, "_python_runner", lambda: Path(sys.executable))
    return score.score(product, bench, tmp_path / "out.json")


def test_a_library_under_src_is_imported_and_its_hidden_test_passes(tmp_path, monkeypatch):
    result = _scored(tmp_path, monkeypatch, "src")
    assert (result["passed"], result["total"]) == (1, 1)


def test_a_library_at_the_project_root_is_still_imported(tmp_path, monkeypatch):
    result = _scored(tmp_path, monkeypatch, ".")
    assert (result["passed"], result["total"]) == (1, 1)


def test_two_scores_of_one_family_in_the_same_second_each_get_their_own_work_folder(tmp_path, monkeypatch):
    """Measured: two scores of the same family started in one second shared `/tmp/bench-work/<family>-<second>`, and
    the second failed with FileExistsError copying the product in."""
    monkeypatch.setattr("time.time", lambda: 1_700_000_000.0)
    first = _scored(tmp_path / "one", monkeypatch, ".")
    second = _scored(tmp_path / "two", monkeypatch, ".")
    assert [(r["passed"], r["total"]) for r in (first, second)] == [(1, 1), (1, 1)]
