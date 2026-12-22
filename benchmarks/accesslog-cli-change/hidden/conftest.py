"""Runs the program the way its brief says (`python -m accesslog <file>`, `--top N`, `--json`) and reads its summary.

The same file is in `hidden/` and `quality/`. The brief spells the JSON's keys, so the tests read them as written; the
readable summary is held only to what a reader looks for in it (each top path on a line with its count, the number of
requests), never to its layout. The program runs as its own process with the scorer's interpreter, the product's
folder and its `src/` on the import path, in a folder of its own. A product with no `accesslog` module fails every
test with "rig could not find the program", before any check of an exit code.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

PRODUCT = Path(os.environ["PRODUCT_DIR"])
MODULE = os.environ.get("BENCH_MODULE") or "accesslog"


def line(path: str, status: int | str = 200, size: int | str = 100, method: str = "GET", host: str = "203.0.113.7",
         when: str = "14/Dec/2026:09:15:02 +0000") -> str:
    """One request in the common log format."""
    return f'{host} - - [{when}] "{method} {path} HTTP/1.1" {status} {size}'


def run(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    path = os.pathsep.join(p for p in (str(PRODUCT), str(PRODUCT / "src"), os.environ.get("PYTHONPATH", "")) if p)
    done = subprocess.run([sys.executable, "-m", MODULE, *args], cwd=cwd, capture_output=True, text=True, timeout=60,
                          env={**os.environ, "PYTHONPATH": path, "NO_COLOR": "1"})
    if re.search(rf"No module named {re.escape(MODULE)}(\.__main__)?\b", done.stderr):
        pytest.fail(f"rig could not find the program: python -m {MODULE} with {PRODUCT} on the path said "
                    f"{done.stderr.strip()[-300:]}")
    return done


def write(tmp_path: Path, lines: list[str] | str, name: str = "access.log") -> str:
    path = tmp_path / name
    path.write_text(lines if isinstance(lines, str) else "\n".join(lines) + "\n", encoding="utf-8")
    return str(path)


def summary(tmp_path: Path, lines: list[str] | str, *options: str) -> dict:
    done = run(write(tmp_path, lines), *options, "--json", cwd=tmp_path)
    assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    found = json.loads(done.stdout)
    assert isinstance(found, dict), done.stdout[:500]
    return found


def top(found: dict) -> list[tuple[str, int]]:
    return [(row["path"], row["count"]) for row in found["top_paths"]]


def a_short_error(done: subprocess.CompletedProcess) -> bool:
    """A refusal as the brief asks: a non-zero exit, a message on the error output, no Python traceback."""
    return done.returncode != 0 and bool(done.stderr.strip()) and "Traceback" not in done.stderr + done.stdout
