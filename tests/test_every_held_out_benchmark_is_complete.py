"""Every held-out benchmark can score a run, and runs for a Measure run only (launch plan L2).

The launch's generalisation criterion is read on briefs the harness was never tuned on, at least three of them written
the way a customer writes (no Interface section). A held-out family missing its hidden or quality tests could not
score such a run; one a learning run could start would be tuned to; one missing from the benchmark table would be
forgotten.
"""

from __future__ import annotations

import json
import re
import subprocess
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BENCHMARKS = ROOT / "benchmarks"


def _spec(bench: Path) -> dict:
    return json.loads((bench / "bench.json").read_text())


HELD_OUT = sorted(p for p in BENCHMARKS.iterdir() if (p / "bench.json").is_file() and _spec(p).get("held_out_since"))
CUSTOMER = [p for p in HELD_OUT if _spec(p).get("customer_brief")]


def _tests_in(folder: Path) -> int:
    python = sum(len(re.findall(r"^def test_", f.read_text(), re.M)) for f in folder.glob("test_*.py"))
    playwright = sum(len(re.findall(r"^test\(", f.read_text(), re.M)) for f in folder.glob("*.spec.mjs"))
    return python + playwright


@pytest.mark.parametrize("bench", HELD_OUT, ids=lambda p: p.name)
def test_a_held_out_benchmark_has_its_brief_tests_and_edges(bench: Path) -> None:
    spec = _spec(bench)

    assert (bench / "brief.md").read_text().strip()
    assert spec["kind"] and spec["runner"]
    assert date.fromisoformat(spec["held_out_since"])
    assert _tests_in(bench / "hidden") or spec.get("tests_from")
    assert _tests_in(bench / "quality") >= 1


@pytest.mark.parametrize("bench", HELD_OUT, ids=lambda p: p.name)
def test_a_held_out_benchmark_is_listed_as_held_out(bench: Path) -> None:
    rows = [line for line in (BENCHMARKS / "README.md").read_text().splitlines() if line.startswith(f"| `{bench.name}`")]

    assert rows and "held out" in rows[0]


@pytest.mark.parametrize("bench", HELD_OUT, ids=lambda p: p.name)
def test_a_learning_run_of_a_held_out_benchmark_is_refused(bench: Path) -> None:
    done = subprocess.run(["bash", str(ROOT / "scripts" / "loop" / "loop.sh"), "bench", bench.name],
                          cwd=ROOT, capture_output=True, text=True, timeout=60)

    assert done.returncode == 2 and f"held out since {_spec(bench)['held_out_since']}" in done.stderr


@pytest.mark.parametrize("bench", CUSTOMER, ids=lambda p: p.name)
def test_a_customer_brief_is_prose_with_its_tests_counted(bench: Path) -> None:
    brief = (bench / "brief.md").read_text()

    assert "## Interface" not in brief and not re.search(r"^\s*\d+\.\s", brief, re.M)
    assert 100 <= len(brief.split()) <= 250
    assert _tests_in(bench / "hidden") == _spec(bench)["tests"]
    assert 4 <= _tests_in(bench / "quality") <= 6
    assert (bench / "NOTES.md").is_file()


def test_at_least_three_customer_briefs_are_held_out() -> None:
    assert len(CUSTOMER) >= 3
