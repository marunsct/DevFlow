"""A stack that names one runner and a setup that runs the acceptance suite on another.

Measured: a stack recorded "node:test for unit and acceptance tests", the setup ran the acceptance suite on
Playwright, and reviewers raised the difference in three test rounds. No fixer may change the suite or the stack
document, so each dispatch ended with nothing changed.
"""

from __future__ import annotations

import re
from pathlib import Path

from app.stacks import contract, pack_named
from app.stacks.scaffold import scaffold


def _said_to_the_stages(tmp_path: Path) -> str:
    pack = pack_named("node-http-api")

    def run(argv, category, working_directory):
        if category == "test":
            report = pack.unit_report if list(argv) == pack.commands(working_directory)["unit_test"] else pack.acceptance_report
            target = tmp_path / working_directory / report
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("<testsuites><testsuite><testcase name='smoke'/></testsuite></testsuites>")
        return {"returncode": "0", "stdout": "", "stderr": ""}

    scaffold(tmp_path, pack, "demo-app", "Demo App", run=run)
    return contract.describe(tmp_path)


def test_the_stages_are_told_the_acceptance_runner_is_not_the_stack_s_to_choose(tmp_path: Path) -> None:
    said = _said_to_the_stages(tmp_path)

    assert "The acceptance suite runs with `npm run test:acceptance`" in said
    assert "a difference between the two is not a defect" in said


def test_the_runner_line_uses_no_product_word(tmp_path: Path) -> None:
    line = next(line for line in _said_to_the_stages(tmp_path).splitlines() if "The acceptance suite runs" in line)

    assert not re.search(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", line, re.IGNORECASE)
