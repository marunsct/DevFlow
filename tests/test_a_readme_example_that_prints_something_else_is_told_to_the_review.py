"""The README's worked examples are run before the milestone review, and one that prints something else is told to it.

Measured on a delivered command-line tool that passed every hidden test: its README showed wrong balances for the
brief's own sample, its repair made a new wrong figure, and no one had run the command it prints.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys

import pytest

from app.acceptance import readme_examples
from app.stacks import contract, pack_named
from app.tools.version_control import initialise_repository

PROGRAM = """
import pathlib, sys
total = sum(int(n) for n in pathlib.Path(sys.argv[1]).read_text().split())
pathlib.Path("last-run.txt").write_text(str(total))
print(f"total:  {total}")
"""
FENCE = "```"


def _readme(command: str, shows: str) -> str:
    return f"# Tally\n\n## Example\n\n{FENCE}sh\n{command}\n{FENCE}\n\nprints:\n\n{FENCE}\n{shows}\n{FENCE}\n"


@pytest.fixture
def product(tmp_path):
    package = tmp_path / "tally" / "tally"
    package.mkdir(parents=True)
    (package / "__main__.py").write_text(PROGRAM)
    (tmp_path / "tally" / "sample.txt").write_text("40 2\n")
    contract.write(tmp_path, pack_named("python-cli"), "tally", "Tally", "tally")
    initialise_repository(tmp_path)
    return tmp_path


def _told(root, readme: str) -> str:
    (root / "tally" / "README.md").write_text(readme)

    def runner(argv, category, where):
        local = [sys.executable, *argv[1:]] if os.path.basename(argv[0]).startswith("python") else argv
        done = subprocess.run(local, cwd=root / where, capture_output=True, text=True, timeout=60)
        return {"returncode": str(done.returncode), "stdout": done.stdout, "stderr": done.stderr}

    return readme_examples.told_to_the_review(root, runner)


@pytest.mark.parametrize("readme", [
    _readme("tally sample.txt", "total: 57"),
    _readme("python -m tally sample.txt", "total: 57"),
    f"# Tally\n\n{FENCE}console\n$ tally sample.txt\ntotal: 57\n$ tally other.txt\ntotal: 1\n{FENCE}\n",
])
def test_an_example_that_prints_something_else_is_told_with_both_texts(product, readme):
    told = _told(product, readme)

    assert "42" in told and "total: 57" in told and "sample.txt" in told and "other.txt" not in told


def test_what_the_example_wrote_is_put_back(product):
    _told(product, _readme("tally sample.txt", "total: 57"))

    assert not (product / "tally" / "last-run.txt").exists()


@pytest.mark.parametrize("readme", [
    _readme("tally sample.txt", "total: 42"),
    _readme("tally missing.txt", "total: 57"),
    _readme("tally sample.txt | sort", "total: 57"),
    _readme("tally sample.txt", "total: ..."),
    _readme("make total", "total: 57"),
    _readme("tally", "total: 57"),
])
def test_an_example_that_holds_or_cannot_be_run_as_written_says_nothing(product, readme):
    assert _told(product, readme) == ""


def test_the_milestone_review_is_given_what_differs(product, monkeypatch):
    from unittest.mock import MagicMock

    from app.acceptance import suite
    from workflow_nodes import a_milestone_review, a_milestone_verdict

    (product / "tally" / "README.md").write_text(_readme("tally sample.txt", "total: 57"))
    asked: list[str] = []

    def reviewed(state, config, *, initial_request, **kwargs):
        asked.append(initial_request["messages"][-1]["content"])
        return {"__milestone_review__": a_milestone_verdict("accepted")}

    # The sandbox's answer to the README's command.
    monkeypatch.setattr(suite, "_sandbox_runner", lambda root: MagicMock(
        return_value={"returncode": "0", "stdout": "total: 42\n", "stderr": ""}))
    a_milestone_review(product, None, patches={"app.graph.workflow._run_gated_agent": reviewed})

    assert readme_examples.TOLD in asked[0] and "total: 42" in asked[0]


def test_the_words_it_adds_hold_none_of_the_banned_ones():
    assert not re.search(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", readme_examples.TOLD, re.I)
