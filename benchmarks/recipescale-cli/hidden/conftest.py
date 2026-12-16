"""Runs the program the way its brief says (`python -m recipescale <file> --serves M`, `--json`) and reads the recipe.

The same file is in `hidden/` and `quality/`. The brief spells the output exactly (`serves M`, then every ingredient
line in order, only the leading quantity changed) and the JSON's keys, so the tests compare lines as written, ignoring
only spaces at the end of a printed line and empty lines after the last one. The program runs as its own process with
the scorer's interpreter, the product's folder and its `src/` on the import path, in a folder of its own. A product
with no `recipescale` module fails every test with "rig could not find the program", before any check of an exit code.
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
MODULE = os.environ.get("BENCH_MODULE") or "recipescale"


def run(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    path = os.pathsep.join(p for p in (str(PRODUCT), str(PRODUCT / "src"), os.environ.get("PYTHONPATH", "")) if p)
    done = subprocess.run([sys.executable, "-m", MODULE, *args], cwd=cwd, capture_output=True, text=True, timeout=60,
                          env={**os.environ, "PYTHONPATH": path, "NO_COLOR": "1"})
    if re.search(rf"No module named {re.escape(MODULE)}(\.__main__)?\b", done.stderr):
        pytest.fail(f"rig could not find the program: python -m {MODULE} with {PRODUCT} on the path said "
                    f"{done.stderr.strip()[-300:]}")
    return done


def write(tmp_path: Path, lines: list[str], name: str = "recipe.txt") -> str:
    path = tmp_path / name
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(path)


def scaled(tmp_path: Path, lines: list[str], serves: int | str) -> list[str]:
    """The printed recipe, line by line."""
    done = run(write(tmp_path, lines), "--serves", str(serves), cwd=tmp_path)
    assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    printed = [text.rstrip() for text in done.stdout.splitlines()]
    while printed and not printed[-1]:
        printed.pop()
    return printed


def scaled_json(tmp_path: Path, lines: list[str], serves: int | str) -> dict:
    done = run(write(tmp_path, lines), "--serves", str(serves), "--json", cwd=tmp_path)
    assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    found = json.loads(done.stdout)
    assert isinstance(found, dict), done.stdout[:500]
    return found


def a_short_error(done: subprocess.CompletedProcess) -> bool:
    """A refusal as the brief asks: a non-zero exit, a message on the error output, no Python traceback."""
    return done.returncode != 0 and bool(done.stderr.strip()) and "Traceback" not in done.stderr + done.stdout
