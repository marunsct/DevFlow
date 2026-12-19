"""A runner setting written under a name the runner does not read is named when no report is written.

Measured on one run: the browser runner's configuration set `reporters`, which it does not read, so no report was
written. Five rounds were told where the report was missing and, inside a long paragraph about every runner, the right
form; they moved the report and read the runner's own source, and the run failed with the setting unchanged.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.acceptance import suite

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def _a_suite(root: Path, config: str, *, named: str = "acceptance/playwright.config.mjs") -> None:
    project = root / "app"
    (project / "acceptance").mkdir(parents=True)
    command = ["npx", "playwright", "test", "--config", named] if named else ["npx", "playwright", "test"]
    (project / "acceptance" / "run.json").write_text(json.dumps({"command": command, "report": "out/junit.xml"}))
    (project / (named or "playwright.config.ts")).write_text(config)
    (root / ".project-directory").write_text("app\n")


def _a_run_that_leaves_no_report(root: Path) -> str:
    result = suite.run(root, runner=lambda argv, category, where: {"returncode": "1", "stdout": "3 passed"}, save=False)
    assert not result.ran
    return result.problem


@pytest.mark.parametrize("named", ["acceptance/playwright.config.mjs", ""], ids=["named by the command", "found"])
def test_the_configuration_file_and_both_names_are_given(tmp_path, named):
    _a_suite(tmp_path, "export default {\n  reporters: [['junit', { outputFile: 'out/junit.xml' }]],\n};\n",
             named=named)

    problem = _a_run_that_leaves_no_report(tmp_path)

    shown = named or "playwright.config.ts"
    assert f"`{shown}` sets `reporters`, which it does not read: it reads `reporter`" in problem
    assert not BANNED.search(problem.split("which it does not read")[0][-200:])


@pytest.mark.parametrize("config", [
    "export default {\n  reporter: [['junit', { outputFile: 'out/junit.xml' }]],\n};\n",
    "// reporters: junit writes the report\nexport default { reporter: 'junit' };\n",
    "/*\n reporters: the old name\n*/\nexport default {};\n",
], ids=["the right name", "named in a line comment", "named in a block comment"])
def test_a_configuration_that_does_not_set_the_wrong_name_is_not_accused(tmp_path, config):
    _a_suite(tmp_path, config)

    assert "does not read: it reads" not in _a_run_that_leaves_no_report(tmp_path)
