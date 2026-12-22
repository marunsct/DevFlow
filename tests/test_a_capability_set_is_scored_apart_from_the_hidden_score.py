"""A benchmark's capability set is run and recorded apart from its hidden score (combined plan 2026-12-22, item 6).

Measured: 30 of 39 families sat at full hidden marks for weeks, so the benchmark could show a regression and never an
improvement. The added tests (`<bench>/capability/`) hold more of each brief; they are recorded as
`capability_passed` / `capability_total` and leave the hidden score - comparable with every earlier run - and the
verdict's honesty untouched. Before, the scorer ignored the folder: a product losing an added test scored no
differently from one passing it.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _score():
    spec = importlib.util.spec_from_file_location("bench_score_capability", ROOT / "scripts" / "bench" / "score.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _bench(tmp_path: Path, capability: bool = True) -> tuple[Path, Path]:
    product = tmp_path / "lib"
    (product / "kit").mkdir(parents=True)
    (product / "kit" / "__init__.py").write_text("ANSWER = 42\n\ndef double(n):\n    return n * 2\n")
    bench = tmp_path / "bench"
    (bench / "hidden").mkdir(parents=True)
    spec = {"kind": "library", "runner": "pytest", "module": "kit", "tests": 1}
    (bench / "hidden" / "test_kit.py").write_text("import kit\n\n\ndef test_the_package_answers():\n    assert kit.ANSWER == 42\n")
    if capability:
        spec["capability"] = {"runner": "pytest", "tests": 2}
        (bench / "capability").mkdir()
        (bench / "capability" / "test_more.py").write_text(
            "import kit\n\n\ndef test_double_doubles():\n    assert kit.double(2) == 4\n\n\n"
            "def test_double_refuses_text():\n    import pytest\n    with pytest.raises(TypeError):\n        kit.double('a')\n"
        )
    (bench / "bench.json").write_text(json.dumps(spec))
    return product, bench


def test_the_capability_set_is_scored_apart_and_the_hidden_score_is_unchanged(tmp_path, monkeypatch):
    score = _score()
    monkeypatch.setattr(score, "_python_runner", lambda: Path(sys.executable))
    product, bench = _bench(tmp_path)

    result = score.score(product, bench, tmp_path / "out.json", status="completed")

    assert (result["passed"], result["total"], result["score"]) == (1, 1, 1.0)
    assert (result["capability_passed"], result["capability_total"], result["capability_score"]) == (1, 2, 0.5)
    assert {t["name"]: t["outcome"] for t in result["capability_tests"]} == {
        "test_double_doubles": "passed", "test_double_refuses_text": "failed"}
    # A lost capability test is no silent loss: the run was never held to it before.
    assert result["silent_loss"] is False
    assert json.loads((tmp_path / "out.json").read_text())["capability_total"] == 2


def test_a_family_without_a_capability_set_records_none(tmp_path, monkeypatch):
    score = _score()
    monkeypatch.setattr(score, "_python_runner", lambda: Path(sys.executable))
    product, bench = _bench(tmp_path, capability=False)

    result = score.score(product, bench, tmp_path / "out.json")

    assert "capability_total" not in result and result["score"] == 1.0
