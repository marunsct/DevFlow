"""A command's last run speaks of the product it ran on, and of no later one (LF.2613, LF.2614).

Measured on a product that passed every hidden test: its type check failed, a fix repaired the configuration, nobody
ran the check again, and the milestone review read the old failure as the present state. The release printed it as a
known defect. The commands here are real ones, run in the sandbox on a small product.
"""
from __future__ import annotations

import re
import subprocess
from types import SimpleNamespace

import pytest

from app import completion_verdict, delivery_notes
from app.graph import measured_again, open_findings_at_release
from app.graph.workflow import _findings_the_command_record_contradicts
from app.tools.sandbox import HOW_TO_READ_NOT_RUN_SINCE, NOT_RUN_SINCE, SandboxExecutor, read_execution_ledger, summarise_executions

CHECK = ["python3", "scripts/check.py"]
#: Passes once the product says so; `writes` also changes a file of the product.
SCRIPT = ("import pathlib, sys\nok = pathlib.Path('config.ini').read_text().startswith('good')\n"
          "if 'writes' in sys.argv:\n    pathlib.Path('config.ini').write_text('good, by the check')\n"
          "    pathlib.Path('left.ini').write_text('x')\nsys.exit(0 if ok else 2)\n")
FINDING = ("The project-wide check fails and the README tells a reader to run it. The command record's current standing "
           "for `python3 scripts/check.py` is exit 2, while the build passes.")


@pytest.fixture
def product(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ALLOW_COMMAND_EXECUTION", "true")
    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "in-container")
    root = tmp_path / "product"
    (root / "scripts").mkdir(parents=True)
    (root / "scripts/check.py").write_text(SCRIPT)
    (root / "config.ini").write_text("bad")
    (root / "README.md").write_text("# Product\n")
    git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-qm", "built"], check=True)
    return root


def _run(root, command=CHECK) -> None:
    SandboxExecutor.execute(command, repo_root=str(root), role_name="testing_specialist")


def _release_line(root, finding=FINDING) -> str:
    state = {"current_sprint_index": 0, "sprint_attempts": [], "sprint_reviews": [],
             "sprint_findings": [{"description": finding, "severity": "major", "source": "milestone", "round": 1}]}
    (line,) = open_findings_at_release.at_release(state, root)
    return line


def _reviewed(root, finding=FINDING) -> SimpleNamespace:
    """The finding as the milestone review's check against the command record leaves it."""
    def made(**fields):
        return SimpleNamespace(**fields, model_copy=lambda update: made(**{**fields, **update}))

    return _findings_the_command_record_contradicts(
        made(findings=[made(severity="major", description=finding)]), str(root)).findings[0]


@pytest.mark.parametrize("before, after, outcome", [("bad", "good", "exit 2"), ("good", "bad", "OK")],
                         ids=["a failure", "a pass"])
def test_a_command_not_run_since_the_product_changed_is_not_said_to_stand_now(product, before, after, outcome):
    (product / "config.ini").write_text(before)
    _run(product)
    (product / "config.ini").write_text(after)

    standing, _, earlier = summarise_executions(str(product)).partition(NOT_RUN_SINCE)

    line = f"- python3 scripts/check.py -> {outcome}"
    assert line in earlier and line not in standing.partition("stands now")[2]
    assert HOW_TO_READ_NOT_RUN_SINCE in earlier


@pytest.mark.parametrize("change", [{}, {"README.md": "# Product\n\nRun it.\n"}], ids=["nothing", "a document"])
def test_a_command_run_on_the_product_as_it_is_stands_as_before(product, change):
    _run(product)
    for name, text in change.items():
        (product / name).write_text(text)

    said = summarise_executions(str(product))

    assert "- python3 scripts/check.py -> exit 2" in said.partition("stands now")[2] and NOT_RUN_SINCE not in said


def test_the_words_a_reviewer_reads_name_no_product_s_own_things():
    assert not re.search(r"\b(?:tasks?|to-?do|button|click|checkbox)\b", f"{NOT_RUN_SINCE} {HOW_TO_READ_NOT_RUN_SINCE}", re.I)


def test_at_release_a_failure_since_repaired_is_answered_by_running_it(product):
    _run(product)
    (product / "config.ini").write_text("good")

    line = _release_line(product)

    assert line.startswith(completion_verdict.ANSWERED_BY_A_RUN) and FINDING in line
    assert completion_verdict.verdict([line]) == completion_verdict.DELIVERED
    assert line in delivery_notes.all_notes_page([line]).split(f"## {completion_verdict.SAID_EARLIER}")[1]


@pytest.mark.parametrize("changed", [True, False], ids=["still failing after a change", "nothing changed"])
def test_a_command_that_truly_fails_on_what_ships_is_a_known_defect(product, changed):
    _run(product)
    if changed:
        (product / "config.ini").write_text("bad in another way")

    assert completion_verdict.verdict([_release_line(product)]) == completion_verdict.DELIVERED_WITH_KNOWN_DEFECTS


def test_a_command_that_may_not_be_run_again_is_said_not_to_be_checked(product):
    command = ["python3", "scripts/check.py", "deploy"]
    _run(product, command)
    (product / "config.ini").write_text("good")

    line = _release_line(product, "The check fails: `python3 scripts/check.py deploy` exits 2.")

    assert line.startswith(completion_verdict.SAID_EARLIER) and "was not run again" in line
    assert len(read_execution_ledger(str(product))) == 1


def test_a_command_that_changes_the_product_leaves_it_as_it_was_and_settles_nothing(product):
    command = ["python3", "scripts/check.py", "writes"]
    _run(product, command)
    (product / "left.ini").unlink()
    (product / "config.ini").write_text("bad again")

    line = _release_line(product, "The check fails: `python3 scripts/check.py writes` exits 2.")

    assert (product / "config.ini").read_text() == "bad again" and not (product / "left.ini").exists()
    assert line.startswith(completion_verdict.SAID_EARLIER)


def test_at_most_three_commands_are_run_again_and_each_once(product):
    commands = [[*CHECK, f"--part{n}"] for n in range(5)]
    for command in commands:
        _run(product, command)
    (product / "config.ini").write_text("good")
    finding = "The checks fail: " + ", ".join(f"`{' '.join(c)}`" for c in commands) + " exit 2."

    lines = {_release_line(product, finding) for _ in range(2)}

    assert len(read_execution_ledger(str(product))) == 5 + 3
    assert [line.startswith(completion_verdict.SAID_EARLIER) for line in lines] == [True]


def test_the_review_s_finding_is_settled_before_it_sends_the_sprint_back(product):
    _run(product)
    (product / "config.ini").write_text("good")

    assert _reviewed(product).severity == "minor"


def test_a_pass_on_an_earlier_product_answers_no_finding_on_this_one(product):
    (product / "config.ini").write_text("good")
    _run(product)
    (product / "config.ini").write_text("bad")

    assert _reviewed(product, "`python3 scripts/check.py` fails.").severity == "major"


def test_a_command_run_again_is_not_the_sprint_s_own_test_run(product):
    from app.agents.sprint_summary import last_test_run

    suite = {"category": "test", "tests": 9, "passed": 8, "failed": 1, "returncode": 1}
    again = {"category": "test", "tests": 1, "passed": 1, "failed": 0, "returncode": 0, "measured_again": True}

    assert last_test_run([suite, again]) == suite


@pytest.mark.parametrize("finding", [
    "Renaming a record loses its notes. `npm run check` fails too.",
    "No test covers the delete path; `npm run check` failed once.",
    "The check fails on a fresh checkout: `npm run check` exits 1.",
    "`npm run check` fails intermittently.",
    "The check fails: `npm run check -- --all` exits 1.",
    "`npm run check` covers only half of the product.",
], ids=["another defect first", "a gap in the tests", "only on a fresh checkout", "only sometimes", "a longer command",
        "no failure"])
def test_a_finding_about_something_else_rests_on_no_command(finding):
    assert measured_again.rests_on(finding, ["npm run check"]) == []


def test_a_product_whose_files_could_not_be_listed_before_the_run_keeps_them_all(product, monkeypatch):
    """A listing that fails once (a busy repository) must not make every file look written by the command."""
    from app.acceptance import unstable

    _run(product)
    (product / "config.ini").write_text("good")
    real, asked = unstable.the_files, []

    def sometimes(root):
        asked.append(root)
        return None if len(asked) in (2, 3) else real(root)

    monkeypatch.setattr(unstable, "the_files", sometimes)
    measured_again.measure(product, [FINDING])

    assert sorted(real(product)) == ["README.md", "config.ini", "scripts/check.py"]
