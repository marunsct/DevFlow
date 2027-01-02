"""Two checks that sent back a sound suite of a change to an existing project.

Measured on a change request: ten regression tests of behaviour the change must leave alone were reported as passing
before the product exists, and a filter tested through a helper (`params={"done": ...}`) as a contract line no test calls.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.acceptance import contract_coverage, suite


def _result(passed: int, failed: int):
    tests = [SimpleNamespace(name=f"p{n}", outcome="passed") for n in range(passed)]
    tests += [SimpleNamespace(name=f"f{n}", outcome="failed") for n in range(failed)]
    return SimpleNamespace(ran=True, report=SimpleNamespace(tests=tests))


def test_regression_tests_passing_before_a_change_are_no_finding():
    assert suite.tests_that_pass_before_the_product(_result(10, 31), True, on_an_existing_project=True) == []


def test_a_suite_passing_whole_before_a_change_asks_nothing_of_it():
    assert suite.tests_that_pass_before_the_product(_result(41, 0), True, on_an_existing_project=True)


def test_a_new_product_s_passing_tests_are_still_named():
    assert suite.tests_that_pass_before_the_product(_result(10, 31), True)


@pytest.mark.parametrize(("call", "missing"), [
    ('client.get(f"{base}/items", params={"done": state})', []),
    ('client.get(f"{base}/items?done=true")', []),
    ('client.get(f"{base}/items")', ["AC-3 GET /items?done=true -> 200"]),
])
def test_a_filter_is_called_however_its_query_is_written(tmp_path, monkeypatch, call, missing):
    written = tmp_path / "test_items.py"
    written.write_text(f'def test_ac3(client, base):\n    assert {call}.status_code == 200\n')
    monkeypatch.setattr(suite, "suite_files", lambda root: [written])
    lines = ["AC-1 GET /items -> 200", "AC-3 GET /items?done=true -> 200"]
    assert contract_coverage.lines_with_no_test(tmp_path, lines) == missing
