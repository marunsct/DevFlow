"""A scaffold cut short, or whose smoke test failed once, is finished on its next attempt.

Measured, one run each:
- A deploy restarted the worker during the scaffold; the retry found the first attempt's own manifest, took it for a
  seeded codebase ("already has a project manifest; it is built on as it is") and refused, so it could never succeed.
- Started a minute after the worker was recreated, the acceptance smoke test of a pack every other run proves failed
  once; the scaffold was recorded as "left to the agents" and its files stayed with no contract behind them. A later
  tester switched the next sprint's tests off in the runner configuration and nothing put it back. The smoke test now
  gets one retry, as the install already did.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.stacks import contract, pack_named
from app.stacks.scaffold import scaffold

PASSED = "<testsuites><testcase name='smoke'/></testsuites>"
FAILED = "<testsuites><testcase name='smoke'><failure message='no'>no</failure></testcase></testsuites>"


class WorkerStopped(Exception):
    pass


def _runner(root: Path, pack, *, stop_at_install: bool = False, acceptance_failures: int = 0):
    """Every command passes, except: the install stops the worker, or the acceptance smoke fails its first times."""
    left = {"failures": acceptance_failures}

    def run(argv, category, working_directory):
        if category == "install" and stop_at_install:
            raise WorkerStopped
        if category != "test":
            return {"returncode": "0", "stdout": "", "stderr": ""}
        unit = list(argv) == pack.commands(working_directory)["unit_test"]
        target = root / working_directory / (pack.unit_report if unit else pack.acceptance_report)
        target.parent.mkdir(parents=True, exist_ok=True)
        if not unit and left["failures"] > 0:
            left["failures"] -= 1
            target.write_text(FAILED)
            return {"returncode": "1", "stdout": "", "stderr": ""}
        target.write_text(PASSED)
        return {"returncode": "0", "stdout": "", "stderr": ""}

    return run


@pytest.mark.parametrize("name", ["python-http-api", "browser-javascript"])
def test_the_attempt_after_one_cut_short_finishes_the_scaffold(tmp_path: Path, name: str) -> None:
    pack = pack_named(name)
    with pytest.raises(WorkerStopped):
        scaffold(tmp_path, pack, "notes-api", "Notes", run=_runner(tmp_path, pack, stop_at_install=True))

    result = scaffold(tmp_path, pack, "notes-api", "Notes", run=_runner(tmp_path, pack))

    assert result.ok, result.problem
    assert contract.scaffolded(contract.read(tmp_path))


def test_a_seeded_codebase_is_still_built_on_as_it_is(tmp_path: Path) -> None:
    pack = pack_named("python-http-api")
    (tmp_path / "notes-api").mkdir()
    (tmp_path / "notes-api" / "requirements.txt").write_text("flask\n")

    result = scaffold(tmp_path, pack, "notes-api", "Notes", run=_runner(tmp_path, pack))

    assert not result.ok and "built on as it is" in result.problem
    assert (tmp_path / "notes-api" / "requirements.txt").read_text() == "flask\n"


def test_another_pack_s_unfinished_scaffold_is_not_taken_as_this_one_s(tmp_path: Path) -> None:
    other, pack = pack_named("browser-javascript"), pack_named("python-http-api")
    with pytest.raises(WorkerStopped):
        scaffold(tmp_path, other, "notes-api", "Notes", run=_runner(tmp_path, other, stop_at_install=True))
    (tmp_path / "notes-api" / "requirements.txt").write_text("flask\n")

    result = scaffold(tmp_path, pack, "notes-api", "Notes", run=_runner(tmp_path, pack))

    assert not result.ok and "built on as it is" in result.problem


def test_a_smoke_test_that_fails_once_is_tried_again(tmp_path: Path) -> None:
    pack = pack_named("browser-javascript")

    result = scaffold(tmp_path, pack, "notes", "Notes", run=_runner(tmp_path, pack, acceptance_failures=1))

    assert result.ok, result.problem
    assert contract.read(tmp_path) is not None


def test_a_smoke_test_that_fails_twice_is_not_a_scaffold(tmp_path: Path) -> None:
    pack = pack_named("browser-javascript")

    result = scaffold(tmp_path, pack, "notes", "Notes", run=_runner(tmp_path, pack, acceptance_failures=2))

    assert not result.ok
    assert "acceptance smoke test did not pass" in result.problem
    # Recorded as the pack its files came from, proven by nothing: its checks
    # apply, and no file of it is the harness's to keep.
    assert contract.read(tmp_path)["pack"] == pack.name
    assert not contract.scaffolded(contract.read(tmp_path))
    assert contract.kept_paths(tmp_path) == frozenset()
