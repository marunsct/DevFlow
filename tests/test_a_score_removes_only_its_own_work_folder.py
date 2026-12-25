"""A score removes its own work folder and no other score's.

Measured: two scores ran at once in the worker. The first to finish removed the whole shared `/tmp/bench-work` (and
`/tmp/bench-src`), while the other score's hidden tests were still running in a folder under it. Pytest then failed on
`os.chdir` into the missing folder, so a completed run with a green locked suite came back unscored.
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = Path("/tmp/bench-work")


def _score_module():
    spec = importlib.util.spec_from_file_location("bench_score_own_folder", ROOT / "scripts" / "bench" / "score.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _a_library_bench(tmp_path: Path) -> tuple[Path, Path]:
    product = tmp_path / "lib"
    (product / "kit").mkdir(parents=True)
    (product / "kit" / "__init__.py").write_text("ANSWER = 42\n")
    bench = tmp_path / "own-folder-bench"
    (bench / "hidden").mkdir(parents=True)
    (bench / "bench.json").write_text(json.dumps({"kind": "library", "runner": "pytest", "module": "kit", "tests": 1}))
    (bench / "hidden" / "test_kit.py").write_text("import kit\n\n\ndef test_the_package_answers():\n    assert kit.ANSWER == 42\n")
    return product, bench


def test_a_finished_score_leaves_no_work_folder_and_another_scores_folder_survives(tmp_path, monkeypatch):
    score = _score_module()
    monkeypatch.setattr(score, "_python_runner", lambda: Path(sys.executable))
    product, bench = _a_library_bench(tmp_path)
    WORK.mkdir(parents=True, exist_ok=True)
    another = WORK / "another-score-still-running"
    (another / "hidden").mkdir(parents=True, exist_ok=True)
    try:
        result = score.score(product, bench, tmp_path / "out.json")
        left = sorted(p.name for p in WORK.glob(f"{bench.name}-*"))
        survived = (another / "hidden").is_dir()
    finally:
        shutil.rmtree(another, ignore_errors=True)
        for stray in WORK.glob(f"{bench.name}-*"):
            shutil.rmtree(stray, ignore_errors=True)

    assert (result["passed"], result["total"]) == (1, 1)
    assert left == []
    assert survived
