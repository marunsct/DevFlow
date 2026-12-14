"""The held-out customer briefs' tests pass their reference and fail each wrong reference (launch plan L2).

Their tests find the routes, keys and controls the brief leaves open by the most tolerant means, so a test could be
so tolerant that it passes a wrong product, or so strict that it fails a right one. The reference proves the second
does not happen; the mutants (`mutants.json`: a refused write saved all the same, totals that keep a deleted record,
a missing file that is no error, ...) prove the first. The browser family needs Playwright, which the suite does not
have: there only its mutants are proven to build from the reference as it is (scored with `scripts/bench/score.py`).
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BENCHMARKS = ROOT / "benchmarks"
PYTEST_FAMILIES = ("expenses-api", "csvsum-cli")

pytest.importorskip("httpx")

_spec = importlib.util.spec_from_file_location("bench_mutants", ROOT / "scripts" / "bench" / "mutants.py")
mutants = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mutants)


def _outcomes(product: Path, bench: Path, work: Path) -> dict[str, str]:
    """Test name -> passed/failed, for the hidden and the quality set run against `product` as the scorer runs them."""
    spec = json.loads((bench / "bench.json").read_text())
    found: dict[str, str] = {}
    for part in ("hidden", "quality"):
        tests = work / part
        shutil.copytree(bench / part, tests)
        data = work / f"{part}-data"
        data.mkdir()
        report = work / f"{part}.xml"
        subprocess.run(
            [sys.executable, "-m", "pytest", str(tests), "-q", "-p", "no:cacheprovider", f"--junitxml={report}",
             "--rootdir", str(tests), "-c", os.devnull, "-o", "addopts="],
            env={**os.environ, "PRODUCT_DIR": str(product), "DATA_DIR": str(data),
                 "BENCH_MODULE": str(spec.get("module", ""))},
            capture_output=True, text=True, timeout=300, cwd=work,
        )
        for case in ET.parse(report).getroot().iter("testcase"):
            failed = any(child.tag in {"failure", "error"} for child in case)
            found[case.get("name")] = "failed" if failed else "passed"
    return found


@pytest.mark.parametrize("name", PYTEST_FAMILIES)
def test_the_reference_passes_every_hidden_and_quality_test(name, tmp_path):
    bench = BENCHMARKS / name

    outcomes = _outcomes(bench / "reference", bench, tmp_path)

    assert len(outcomes) == json.loads((bench / "bench.json").read_text())["tests"] + 6
    assert {test for test, outcome in outcomes.items() if outcome != "passed"} == set()


_EXPENSES_IN_CENTS = {
    "name": "answers-in-cents-under-cents-keys",
    "edits": [
        {"file": "server.py",
         "old": 'out["amount"] = float(Decimal(expense["cents"]) / 100)',
         "new": 'out["amount_cents"] = expense["cents"]'},
        {"file": "server.py",
         "old": 'if path == "/totals":',
         "new": 'if path == "/expenses/totals":'},
        {"file": "server.py",
         "old": "return self._send(200, {c: float(Decimal(t) / 100) for c, t in totals.items()})",
         "new": 'rows = [{"category": c, "total_cents": t} for c, t in totals.items()]\n'
                '                return self._send(200, sorted(rows, key=lambda r: -r["total_cents"]))'},
    ],
}


def test_an_expenses_product_answering_cents_under_cents_keys_passes_every_test(tmp_path):
    """A product that took `amount` in euros but answered its records and totals in integer cents under `*_cents`
    keys scored 0/10 and 0/6: the rig read no total of the probe expense, so it found no totals at all."""
    bench = BENCHMARKS / "expenses-api"
    product = mutants.build(bench, _EXPENSES_IN_CENTS, tmp_path / "product")

    outcomes = _outcomes(product, bench, tmp_path)

    assert len(outcomes) == 16
    assert {test for test, outcome in outcomes.items() if outcome != "passed"} == set()


@pytest.mark.parametrize(
    "name, mutant",
    [(name, m) for name in PYTEST_FAMILIES for m in mutants.mutants_of(BENCHMARKS / name)],
    ids=lambda value: value["name"] if isinstance(value, dict) else value,
)
def test_a_wrong_reference_fails_the_tests_that_hold_the_brief_to_it(name, mutant, tmp_path):
    bench = BENCHMARKS / name
    product = mutants.build(bench, mutant, tmp_path / "product")

    outcomes = _outcomes(product, bench, tmp_path)

    assert {test: outcomes.get(test) for test in mutant["caught_by"]} == {test: "failed" for test in mutant["caught_by"]}


@pytest.mark.parametrize("name", [p.name for p in BENCHMARKS.iterdir() if (p / "mutants.json").is_file()])
def test_every_wrong_reference_builds_from_the_reference_and_names_tests_that_exist(name, tmp_path):
    bench = BENCHMARKS / name
    names = set()
    for part in ("hidden", "quality"):
        for path in [*(bench / part).glob("test_*.py"), *(bench / part).glob("*.spec.mjs")]:
            text = path.read_text()
            names |= {line.split("(")[0][4:] for line in text.splitlines() if line.startswith("def test_")}
            names |= {line.split("'")[1] for line in text.splitlines() if line.startswith("test('")}

    built = [mutants.build(bench, m, tmp_path / m["name"]) for m in mutants.mutants_of(bench)]

    assert len(built) >= 3
    assert all(set(m["caught_by"]) <= names for m in mutants.mutants_of(bench))
