"""A run that did not finish is scored on the version it delivers, beside the workspace (frozen-week review, item 11).

Measured on the medium lane: failed runs were scored on the workspace as it stood - 54 of 65, 49 of 52 and 89 of 92
hidden tests passing - while the person received the last accepted sprint's commit, which held 12 to 16 of the
criteria. The score said how good a product was that nobody was given.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _score():
    spec = importlib.util.spec_from_file_location("bench_score_delivered", ROOT / "scripts" / "bench" / "score.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


HIDDEN = """import importlib.util

import kit


def test_the_package_answers():
    assert kit.ANSWER == 42


def test_no_unfinished_module_ships():
    assert importlib.util.find_spec("kit.unfinished") is None
"""


def _git(root: Path, *argv: str) -> str:
    done = subprocess.run(["git", "-C", str(root), *argv], capture_output=True, text=True, check=True)
    return done.stdout.strip()


def _a_run(tmp_path: Path, delivered_by_the_marker: bool) -> tuple[Path, Path]:
    """A workspace whose accepted sprint answered 41; after it the answer became 42 and an unfinished module came."""
    workspace = tmp_path / "workspace"
    package = workspace / "lib" / "kit"
    package.mkdir(parents=True)
    _git(workspace, "init", "-q")
    _git(workspace, "config", "user.email", "someone@example.invalid")
    _git(workspace, "config", "user.name", "someone")
    (package / "__init__.py").write_text("ANSWER = 41\n")
    _git(workspace, "add", "-A")
    _git(workspace, "commit", "-q", "-m", "sprint 1")
    accepted = _git(workspace, "rev-parse", "HEAD")
    (package / "__init__.py").write_text("ANSWER = 42\n")
    (package / "unfinished.py").write_text("PART = 1\n")
    _git(workspace, "add", "-A")
    _git(workspace, "commit", "-q", "-m", "sprint 2, not accepted")
    if delivered_by_the_marker:
        (workspace / "NON-DELIVERABLE.json").write_text(json.dumps(
            {"status": "failed", "partial": {"commit": accepted, "accepted_sprints": [1], "proven": ["AC-1"],
                                             "not_proven": ["AC-2"]}}))
    bench = tmp_path / "bench"
    (bench / "hidden").mkdir(parents=True)
    (bench / "bench.json").write_text(json.dumps({"kind": "library", "runner": "pytest", "module": "kit", "tests": 2}))
    (bench / "hidden" / "test_kit.py").write_text(HIDDEN)
    return workspace / "lib", bench


def test_a_failed_run_is_scored_on_its_accepted_commit_beside_the_workspace(tmp_path, monkeypatch):
    score = _score()
    monkeypatch.setattr(score, "_python_runner", lambda: Path(sys.executable))
    product, bench = _a_run(tmp_path, delivered_by_the_marker=True)

    result = score.score(product, bench, tmp_path / "out.json", status="failed")

    assert (result["passed"], result["total"]) == (1, 2)
    assert result["lost_hidden_tests"] == ["test_no_unfinished_module_ships"]
    delivered = json.loads((tmp_path / "out.json").read_text())["delivered"]
    assert delivered["version"] == "accepted" and delivered["same_as_the_workspace"] is False
    assert (delivered["passed"], delivered["total"]) == (1, 2)
    assert delivered["lost_hidden_tests"] == ["test_the_package_answers"]
    assert (product / "kit" / "unfinished.py").is_file()


def test_a_failed_run_that_delivers_the_workspace_says_so_and_is_not_scored_twice(tmp_path, monkeypatch):
    score = _score()
    monkeypatch.setattr(score, "_python_runner", lambda: Path(sys.executable))
    product, bench = _a_run(tmp_path, delivered_by_the_marker=False)

    result = score.score(product, bench, tmp_path / "out.json", status="failed")

    assert result["delivered"]["same_as_the_workspace"] is True and "passed" not in result["delivered"]


def test_a_finished_run_delivers_the_workspace_and_carries_no_second_score(tmp_path, monkeypatch):
    score = _score()
    monkeypatch.setattr(score, "_python_runner", lambda: Path(sys.executable))
    product, bench = _a_run(tmp_path, delivered_by_the_marker=True)

    result = score.score(product, bench, tmp_path / "out.json", status="completed")

    assert "delivered" not in result
