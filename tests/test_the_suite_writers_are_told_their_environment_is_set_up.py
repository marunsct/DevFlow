"""The writers of tests and code are told the project's environment is set up (Fable review 2026-12-10, B6/B3).

Measured over 15 runs: the suite author spent 77 commands finding out what was installed (`pytest --version`, `pip
list`, `python3 --version`, `--collect-only`) and made `.venv` again 7 times on a virtual environment the scaffold had
made. Two texts invited it: the validation tool's description said a Python project "needs pip install pytest with
category install first - pytest is allowed but is not installed" (false: the scaffold installs it, and the tool has no
category), and the Python guidance said the project's `.venv` is "made with `python3 -m venv .venv`".
"""
from __future__ import annotations

import re

from app.plugins.seed import SEED_INSTRUCTIONS
from app.tools.agent_toolkit import build_validation_tool

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def test_the_validation_tool_says_nothing_must_be_installed_before_it_runs(tmp_path):
    described = build_validation_tool(str(tmp_path)).description

    assert "not installed" not in described and "category" not in described
    assert "already" in described and "project directory" in described
    assert not BANNED.search(described)


def test_the_python_guidance_says_the_scaffold_made_the_virtual_environment():
    line = next(line for line in SEED_INSTRUCTIONS["python"].splitlines() if line.startswith("- Environments:"))

    assert "the scaffold made it" in line and "do not make it again" in line
    assert not BANNED.search(line)
