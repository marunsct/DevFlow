"""The CI file leaves out, by name and with its reason, a locked test a dispute ruled wrong; the release names it.

Measured on two delivered products: a locked test deferred because the test itself was wrong (it cannot pass whatever
is built) was still run by the generated CI command, so the CI run was red on the first push.
"""
from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from app import completion_verdict
from app.acceptance import suite
from app.stacks import pack_named, release
from app.stacks.scaffold import scaffold

RULED_WRONG = "its locked test cannot pass whatever is built, and the dispute judged it wrong"
SUITE = (
    "def test_ac1_counts_words():\n    assert True\n\n\n"
    "def test_ac2_sorts_words():\n    assert False, 'asks for what no product can do'\n"
)


def _runner(root: Path, pack):
    def run(argv, category, working_directory):
        commands = pack.commands(working_directory)
        if category == "test":
            unit = list(argv) == commands["unit_test"]
            target = root / working_directory / (pack.unit_report if unit else pack.acceptance_report)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("<testsuites><testcase name='smoke'/></testsuites>")
        return {"returncode": "0", "stdout": "", "stderr": ""}

    return run


def _a_library_with_a_test_ruled_wrong(root: Path, why: str = RULED_WRONG) -> None:
    pack = pack_named("python-library")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    assert scaffold(root, pack, "words", "Words", run=_runner(root, pack)).ok
    (root / "words" / "acceptance" / "test_words.py").write_text(SUITE)
    suite.defer(root, {"AC-2": why})
    suite.record_judged_unpassable(root, {"AC-2": ["test_ac2_sorts_words"]})


def _argv(run_line: str) -> list[str]:
    """The argv of a CI `- run:` line, its command a YAML double-quoted scalar."""
    return shlex.split(json.loads(re.search(r"- run: (\".*\")", run_line).group(1)))


def _acceptance_step(root: Path) -> list[str]:
    workflow = (root / ".github" / "workflows" / "words.yml").read_text()
    return [_argv(line) for line in workflow.splitlines() if "- run:" in line and "acceptance" in line][-1]


def test_the_ci_file_leaves_out_the_test_ruled_wrong_says_why_and_the_release_names_it(tmp_path):
    _a_library_with_a_test_ruled_wrong(tmp_path)

    outcome = release.write(tmp_path)

    workflow = (tmp_path / ".github" / "workflows" / "words.yml").read_text()
    step = _acceptance_step(tmp_path)
    assert step[-2:] == ["-k", "not test_ac2_sorts_words"]
    comment = [line for line in workflow.splitlines() if line.strip().startswith("#") and "test_ac2_sorts_words" in line]
    assert comment and "AC-2" in comment[0] and "wrong" in comment[0]
    assert len(outcome.ci_notes) == 1
    assert "test_ac2_sorts_words" in outcome.ci_notes[0] and "AC-2" in outcome.ci_notes[0]


def test_the_note_of_a_test_left_out_of_the_ci_file_does_not_hold_the_product(tmp_path):
    _a_library_with_a_test_ruled_wrong(tmp_path)

    notes = release.write(tmp_path).ci_notes

    may_not_work, to_know = completion_verdict.split(notes)
    assert may_not_work == [] and to_know == notes


def test_a_test_the_product_could_not_be_made_to_pass_stays_in_the_ci_file(tmp_path):
    _a_library_with_a_test_ruled_wrong(tmp_path, why="could not be made to pass after three re-plans")

    outcome = release.write(tmp_path)

    assert "-k" not in _acceptance_step(tmp_path)
    assert outcome.ci_notes == []


def test_the_command_left_out_runs_every_other_test_and_passes(tmp_path):
    """pytest itself reads the command: the test ruled wrong is not run, the other one is."""
    pack = pack_named("python-library")
    (tmp_path / "acceptance").mkdir()
    (tmp_path / "acceptance" / "test_words.py").write_text(SUITE)
    command = list(pack.commands("words")["acceptance_test"])
    steps, left_out = release.the_acceptance_steps(pack, command, {"test_ac2_sorts_words": "AC-2"})
    argv = _argv(steps[-1])
    argv = [sys.executable if part.endswith("python") else part for part in argv]
    argv = [part for part in argv if not part.startswith("--junitxml")]

    ran = subprocess.run([*argv, "-p", "no:cacheprovider"], cwd=tmp_path, capture_output=True, text=True, timeout=120)

    assert left_out == ["test_ac2_sorts_words"]
    assert ran.returncode == 0, ran.stdout[-2000:]
    assert "1 passed, 1 deselected" in ran.stdout


@pytest.mark.parametrize(("name", "title", "flag"), [
    ("node-http-api", "[AC-2] sorts (words) by count", "--grep-invert"),
    ("go-cli", "TestAC2SortsWords", "-skip"),
])
def test_another_runner_leaves_it_out_by_its_own_flag_matching_only_that_test(name, title, flag):
    pack = pack_named(name)
    command = list(pack.commands("words")["acceptance_test"])

    steps, left_out = release.the_acceptance_steps(pack, command, {title: "AC-2"})

    argv = _argv(steps[-1])
    pattern = argv[-1].strip("/")
    assert left_out == [title]
    assert argv[-2] == flag
    assert re.search(pattern, title) and not re.search(pattern, "[AC-1] counts words TestAC1CountsWords")
