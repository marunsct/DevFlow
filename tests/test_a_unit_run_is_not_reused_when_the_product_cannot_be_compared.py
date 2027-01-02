"""A kept unit run stands only for a product known to be the same.

Found by running the tests as the product ships: where git could not say what the product's files were, both
fingerprints were empty and read as equal, so a pass measured before a change stood for the product after it.
"""
from __future__ import annotations

import subprocess
from types import SimpleNamespace

from app import ci
from app.graph.acceptance_nodes import a_repair_left_the_sprint_green

COMMAND = ["run", "unit"]


def test_a_run_is_measured_again_when_git_cannot_say_what_the_product_is(tmp_path, monkeypatch):
    monkeypatch.setenv("MEASURE_ONCE", "on")
    ci.keep_the_unit_run(tmp_path, COMMAND, True, "1 passed")

    assert ci.the_unit_run_kept(tmp_path, COMMAND) is None


def test_a_run_of_an_unchanged_product_still_stands(tmp_path, monkeypatch):
    monkeypatch.setenv("MEASURE_ONCE", "on")
    (tmp_path / "prices.py").write_text("TOTAL = 3\n")
    for command in (["init", "-q"], ["add", "prices.py"],
                    ["-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "first"]):
        subprocess.run(["git", *command], cwd=tmp_path, check=True)
    ci.keep_the_unit_run(tmp_path, COMMAND, True, "1 passed")

    assert (ci.the_unit_run_kept(tmp_path, COMMAND) or {}).get("passed") is True


def test_a_repaired_suite_does_not_settle_the_sprint_on_unit_tests_of_an_unknown_product(tmp_path, monkeypatch):
    monkeypatch.setenv("MEASURE_ONCE", "on")
    ci.keep_the_unit_run(tmp_path, COMMAND, True, "1 passed")
    suite_passed = SimpleNamespace(ran=True, report=SimpleNamespace(tests=[SimpleNamespace(outcome="passed")]))

    assert a_repair_left_the_sprint_green(tmp_path, suite_passed) is False
