"""A product whose folder holds a server's leftover socket is scored like any other.

Measured: a service's web server left its control socket inside the project. A socket cannot be copied as a file, so
the scorer stopped before its first hidden test, and a completed run came back with no score at all.
"""
from __future__ import annotations

import importlib.util
import json
import os
import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _score_module():
    spec = importlib.util.spec_from_file_location("bench_score_socket", ROOT / "scripts" / "bench" / "score.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _leave_a_socket_in(folder: Path, monkeypatch) -> None:
    folder.mkdir(parents=True)
    # Bound by its short name: a socket's whole path may hold only about a hundred characters.
    with monkeypatch.context() as here:
        here.chdir(folder)
        with socket.socket(socket.AF_UNIX) as server:
            server.bind("server.ctl")


def test_a_product_with_a_leftover_socket_is_still_scored(tmp_path, monkeypatch):
    score = _score_module()
    monkeypatch.setattr(score, "_python_runner", lambda: Path(sys.executable))
    product = tmp_path / "lib"
    (product / "kit").mkdir(parents=True)
    (product / "kit" / "__init__.py").write_text("ANSWER = 42\n")
    os.symlink("kit", product / "also_kit")
    _leave_a_socket_in(product / "~" / ".server", monkeypatch)
    bench = tmp_path / "socket-bench"
    (bench / "hidden").mkdir(parents=True)
    (bench / "bench.json").write_text(json.dumps({"kind": "library", "runner": "pytest", "module": "kit", "tests": 1}))
    (bench / "hidden" / "test_kit.py").write_text(
        "import also_kit\nimport kit\n\n\ndef test_the_package_answers():\n    assert kit.ANSWER == also_kit.ANSWER == 42\n")

    result = score.score(product, bench, tmp_path / "out.json")

    assert (result["passed"], result["total"]) == (1, 1)
