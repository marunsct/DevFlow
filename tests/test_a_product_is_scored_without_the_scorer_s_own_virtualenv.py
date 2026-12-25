"""A product is scored without the scorer's own virtualenv in its environment.

Measured: the scoring container runs with `VIRTUAL_ENV` set to its own virtualenv. A Python service's `start.sh` chose
`${VIRTUAL_ENV:-.venv}/bin/python`, so under the scorer it started the scorer's interpreter, which lacks the product's
framework, and failed on import: 0 of 9 hidden tests for a product that starts in a clean shell and passed its own
locked suite 35/0. A stranger checking the product out starts it with no virtualenv of anyone else's active.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _score_module():
    spec = importlib.util.spec_from_file_location("bench_score_no_foreign_venv", ROOT / "scripts" / "bench" / "score.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_hidden_tests_see_no_virtualenv_of_the_scorer(tmp_path, monkeypatch):
    score = _score_module()
    monkeypatch.setattr(score, "_python_runner", lambda: Path(sys.executable))
    monkeypatch.setenv("VIRTUAL_ENV", str(tmp_path / "the-scorer-s-own-venv"))
    product = tmp_path / "lib"
    (product / "kit").mkdir(parents=True)
    (product / "kit" / "__init__.py").write_text("ANSWER = 42\n")
    bench = tmp_path / "no-foreign-venv-bench"
    (bench / "hidden").mkdir(parents=True)
    (bench / "bench.json").write_text(json.dumps({"kind": "library", "runner": "pytest", "module": "kit", "tests": 1}))
    (bench / "hidden" / "test_kit.py").write_text(
        "import os\n\n\ndef test_no_one_else_s_virtualenv_is_active():\n"
        "    assert os.environ.get('VIRTUAL_ENV') is None\n")

    result = score.score(product, bench, tmp_path / "out.json")

    assert (result["passed"], result["total"]) == (1, 1)
