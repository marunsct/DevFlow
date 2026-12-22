"""Runs the program the way its brief says (`split <file>`, `--json`) and reads its balances.

The same file is in `hidden/` and `quality/`. The brief asks for a Node.js command installed with `npm link`, so the
program is what `npm link` would install: the `split` entry of `package.json`'s `bin` (or its only entry), else a
usual entry file (`bin/split.js`, `split.js`, `cli.js`, `index.js`, ...), run with `node` as its own process in a
folder of its own. When the product declares packages and ships none, they are installed first (`npm install
--omit=dev`). A product with no such file fails every test with "rig could not find the program", before any check of
an exit code.

The brief spells the JSON (`{"balances": {name: amount}}`); the readable report is held only to what a reader looks
for in it: every person named, and beside each name the amount of their balance (its sign may be a word, "owes" or
"gets back", so only the amount is read).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

import pytest

PRODUCT = Path(os.environ["PRODUCT_DIR"])
PROGRAM = "split"

_ENTRY_FILES = tuple(f"{folder}{name}{ext}" for folder in ("bin/", "", "src/") for name in (PROGRAM, "cli", "index", "main")
                     for ext in (".js", ".mjs", ".cjs", ""))
_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def _manifest() -> dict:
    try:
        data = json.loads((PRODUCT / "package.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _declared(manifest: dict) -> list[str]:
    found = manifest.get("bin")
    if isinstance(found, str):
        return [found]
    if isinstance(found, dict):
        return ([found[PROGRAM]] if isinstance(found.get(PROGRAM), str) else []) + [
            v for v in found.values() if isinstance(v, str)]
    return []


@lru_cache(maxsize=1)
def entry() -> str:
    """The file `node` runs: what `npm link` would install as `split`, else a usual entry file."""
    manifest = _manifest()
    if manifest.get("dependencies") and not (PRODUCT / "node_modules").is_dir():
        subprocess.run(["npm", "install", "--omit=dev", "--no-audit", "--no-fund"], cwd=PRODUCT, capture_output=True,
                       text=True, timeout=600)
    for candidate in [*_declared(manifest), *_ENTRY_FILES, str(manifest.get("main") or "")]:
        if candidate and (PRODUCT / candidate).is_file():
            return str((PRODUCT / candidate).resolve())
    pytest.fail(f"rig could not find the program: package.json names no bin entry that exists in {PRODUCT}, "
                f"and none of {_ENTRY_FILES[:6]}... is there")


def run(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    program = entry()
    if shutil.which("node") is None:
        pytest.fail("rig could not find node where the tests run")
    done = subprocess.run(["node", program, *args], cwd=cwd, capture_output=True, text=True, timeout=60,
                          env={**os.environ, "NO_COLOR": "1", "FORCE_COLOR": "0"})
    done.stdout, done.stderr = _ANSI.sub("", done.stdout), _ANSI.sub("", done.stderr)
    return done


def write(tmp_path: Path, lines: list[str], name: str = "trip.txt") -> str:
    path = tmp_path / name
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(path)


def balances(tmp_path: Path, lines: list[str]) -> dict[str, float]:
    done = run(write(tmp_path, lines), "--json", cwd=tmp_path)
    assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    found = json.loads(done.stdout)["balances"]
    return {name: float(value) for name, value in found.items()}


def same(found: dict[str, float], expected: dict[str, float]) -> bool:
    """The same people with the same balances, to the cent."""
    return set(found) == set(expected) and all(abs(found[n] - v) < 0.001 for n, v in expected.items())


def a_stack_trace(text: str) -> bool:
    return bool(re.search(r"^\s+at .+:\d+:\d+\)?\s*$", text, re.M)) or "node:internal" in text


def names_the_line(text: str, number: int) -> bool:
    """Whether a message names a line by its number: `line 3`, `Line #3:`, or `trip.txt:3`."""
    return bool(re.search(rf"(?i)\bline\b[^0-9\n]{{0,12}}\b{number}\b", text) or re.search(rf"\.txt:{number}\b", text))


def refused(done: subprocess.CompletedProcess, line: int | None = None) -> bool:
    """A refusal as the brief asks: a non-zero exit, a short message on the error output naming the line, no trace."""
    return (done.returncode != 0 and bool(done.stderr.strip()) and not a_stack_trace(done.stderr + done.stdout)
            and (line is None or names_the_line(done.stderr, line)))
