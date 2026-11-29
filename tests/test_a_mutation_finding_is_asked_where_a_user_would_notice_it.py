"""Mutation findings go first to the changes a user would notice, and the score with the unit tests is on the suite
score's own base (LF.1723-1725).

Measured over 60 benchmark results: of 34 `true`/`false` swaps no test noticed in products whose suite drives no
browser, 1 was a behaviour a user would notice (the rest framework flags, I/O failure checks, type-only lines); of 79
operator changes, 11 were. In-run, 12 of 34 findings were such swaps and none was a user's behaviour. And the
benchmark's `score_with_unit_tests` divided by every change tried and counted one that broke everything as caught:
one run read 0.917 with the unit tests beside 0.5 for the suite over its 2 conclusive changes of 12.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.acceptance import mutation_guided

ROOT = Path(__file__).resolve().parents[1]


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _product(tmp_path, monkeypatch, source: str) -> Path:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "calc.py").write_text(source, encoding="utf-8")
    monkeypatch.setattr(
        "app.stacks.contract.the_pack",
        lambda root: (SimpleNamespace(kind="python_service", kept_files=[]), {"project": ""}),
    )
    return tmp_path


def test_comparisons_are_asked_about_before_any_true_or_false_swap(tmp_path, monkeypatch):
    source = "".join(f"def f{i}(a, b):\n    strict = True\n    return a > b\n" for i in range(6))
    product = _product(tmp_path, monkeypatch, source)

    survivors = mutation_guided.probe(product, ["src/calc.py"], count=6, run_unit=lambda: True)

    assert [s["original"] for s in survivors] == [">", ">", ">"]
    assert (product / "src" / "calc.py").read_text(encoding="utf-8") == source


def test_a_swap_is_still_tried_when_the_file_has_too_few_comparisons(tmp_path, monkeypatch):
    product = _product(tmp_path, monkeypatch, "def f(a, b):\n    strict = True\n    loud = False\n    return a > b\n")

    survivors = mutation_guided.probe(product, ["src/calc.py"], count=3, run_unit=lambda: True)

    assert [s["original"] for s in survivors] == [">", "True", "False"]


def test_the_score_with_the_unit_tests_rests_on_the_conclusive_changes():
    mutate = _load(ROOT / "scripts" / "bench" / "mutate.py", "bench_mutate_lf1723")
    broke = {"caught": True, "everything_failed": True, "unit_tests_turned_red": ["u1"]}
    unit_only = {"caught": False, "everything_failed": False, "unit_tests_turned_red": ["u2"]}
    missed = {"caught": False, "everything_failed": False, "unit_tests_turned_red": []}

    result = mutate.scored([broke, unit_only, missed])

    assert (result["score"], result["score_with_unit_tests"]) == (0.0, 0.5)
    assert result["base_with_unit_tests"] == "0.5 over 2 conclusive change(s) of 3 tried"


@pytest.mark.parametrize("stored_with_unit", [0.917, None])
def test_the_ledger_keeps_the_score_with_the_unit_tests_on_the_same_base(tmp_path, stored_with_unit):
    ledger = _load(ROOT / "scripts" / "loop" / "kpi_ledger.py", "kpi_ledger_lf1724")
    changes = [{"caught": True, "everything_failed": True}] * 10 + [
        {"caught": True, "everything_failed": False, "unit_tests_turned_red": []},
        {"caught": False, "everything_failed": False, "unit_tests_turned_red": ["u1"]},
    ]
    (tmp_path / "mutation").mkdir()
    (tmp_path / "mutation" / "r.json").write_text(json.dumps(
        {"score": 0.5, "tried": 12, "inconclusive": 10, "score_with_unit_tests": stored_with_unit, "mutants": changes}))

    row = ledger.with_the_scores({"run": "r"}, tmp_path)

    assert row["mutation_score_with_unit_tests"] == 1.0
    assert ledger.mutation_base(row).endswith("(with the unit tests 1)")
