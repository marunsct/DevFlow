"""A score's test runs keep their temporary files in its own work folder, and a product's virtualenv made for another
Python version is rebuilt (LF.2409).

Measured on a service: its capability set scored 0/6 with a pytest internal error and no report, and 6/6 when scored
again alone; two scores had run at once, and every pytest run of one user shares `/tmp/pytest-of-<user>`, which each
run prunes as it starts. And the scorer kept a product's `.venv` whenever its `python` ran `pass`: a 3.12 virtualenv
linked to a newer interpreter does, and then imports none of its packages.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _score_module():
    spec = importlib.util.spec_from_file_location("bench_score_own_folders", ROOT / "scripts" / "bench" / "score.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _a_library(tmp_path: Path, test: str) -> tuple[Path, Path]:
    product = tmp_path / "lib"
    (product / "kit").mkdir(parents=True)
    (product / "kit" / "__init__.py").write_text("ANSWER = 42\n")
    bench = tmp_path / "own-folders-bench"
    (bench / "hidden").mkdir(parents=True)
    (bench / "bench.json").write_text(json.dumps({"kind": "library", "runner": "pytest", "module": "kit", "tests": 1}))
    (bench / "hidden" / "test_kit.py").write_text(test)
    return product, bench


def test_a_hidden_test_s_temporary_folder_is_inside_its_own_score_s_work_folder(tmp_path, monkeypatch):
    score = _score_module()
    monkeypatch.setattr(score, "_python_runner", lambda: Path(sys.executable))
    product, bench = _a_library(tmp_path, (
        "import os\nfrom pathlib import Path\n\n\ndef test_its_temporary_folder_is_this_score_s(tmp_path):\n"
        "    assert Path(os.environ['PRODUCT_DIR']).parent in tmp_path.parents\n"))

    result = score.score(product, bench, tmp_path / "out.json")

    assert (result["passed"], result["total"]) == (1, 1), result["tests"]


def test_a_virtualenv_made_for_another_python_version_is_rebuilt(tmp_path, monkeypatch):
    score = _score_module()
    monkeypatch.setattr(score, "_python_runner", lambda: Path(sys.executable))
    product, bench = _a_library(tmp_path, "def test_it_scores():\n    assert True\n")
    venv = product / ".venv"
    (venv / "bin").mkdir(parents=True)
    (venv / "bin" / "python").symlink_to(sys.executable)
    other = f"{sys.version_info[0]}.{sys.version_info[1] + 1}"
    (venv / "pyvenv.cfg").write_text(f"home = /usr/bin\nversion = {other}.0\n")

    result = score.score(product, bench, tmp_path / "out.json")

    assert any("rebuilt from its requirements" in note for note in result["notes"]), result["notes"]


def test_a_virtualenv_of_this_python_version_is_kept(tmp_path, monkeypatch):
    score = _score_module()
    monkeypatch.setattr(score, "_python_runner", lambda: Path(sys.executable))
    product, bench = _a_library(tmp_path, "def test_it_scores():\n    assert True\n")
    venv = product / ".venv"
    (venv / "bin").mkdir(parents=True)
    (venv / "bin" / "python").symlink_to(sys.executable)
    (venv / "pyvenv.cfg").write_text(f"home = /usr/bin\nversion = {sys.version_info[0]}.{sys.version_info[1]}.0\n")

    result = score.score(product, bench, tmp_path / "out.json")

    assert not any("rebuilt" in note for note in result["notes"]), result["notes"]
