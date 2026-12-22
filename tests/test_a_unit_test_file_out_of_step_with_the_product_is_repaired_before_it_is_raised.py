"""A failing unit test file beside a green locked suite is rewritten on its own before it is raised (LF.2338, behind
`UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE`).

Measured over 7 days: 24 of 294 runs ended "exhausted remediation attempts; every acceptance test due passes and only
the unit tests fail"; all passed every hidden test, 22 were not delivered, and their median wall time was about 135
minutes against about 92. The unit tests were out of step with the product as later rewrites built it - a test file
calling the app's factory with an argument the built one does not take (67 failures), a type that does not exist, a
file that did not compile - and each such fault spent the sprint's counted fix attempts.

The workspaces here are real files; the model (its reply) and the sandbox (the project's unit command, run here with
this interpreter's pytest) are the edges stubbed.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import MemorySaver

from app.stacks import contract, pack_named

PROJECT = "notes-api"

PRODUCT = '''\
def create_app():
    """The app as it is built: it takes no store."""
    return {"notes": []}


def add(app, text):
    app["notes"].append(text)
    return len(app["notes"])
'''

#: Drafted before a rewrite of the product took the factory's store away: two tests call it with one.
OUT_OF_STEP = '''\
from notes_api.main import add, create_app


def test_starts_empty():
    app = create_app({})
    assert app["notes"] == []


def test_adds_a_note():
    app = create_app({})
    assert add(app, "a") == 1


def test_adds_a_second_note():
    app = create_app()
    add(app, "a")
    assert add(app, "b") == 2
'''

IN_STEP = OUT_OF_STEP.replace("create_app({})", "create_app()")

#: The failing tests repaired, and the one that passed broken.
BREAKS_A_PASSING_TEST = IN_STEP.replace('assert add(app, "b") == 2', 'assert add(app, "b") == 3')

OTHER = '''\
from notes_api.main import create_app


def test_the_app_holds_notes():
    assert "notes" in create_app()
'''

#: The product raises from its own code, before any assertion: the product's fault, not the test's.
RAISES_IN_THE_PRODUCT = '''\
def create_app():
    return {"notes": _load()}


def _load():
    raise KeyError("notes")


def add(app, text):
    app["notes"].append(text)
    return len(app["notes"])
'''

BANNED = re.compile(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True,
                   env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@t"})


def _a_workspace(root: Path, *, tests: str = OUT_OF_STEP, product: str = PRODUCT) -> Path:
    """A built product with its unit tests, as the drafting left them, committed; the test file's path."""
    contract.write(root, pack_named("python-http-api"), PROJECT, "Notes")
    (root / ".project-directory").write_text(f"{PROJECT}\n")
    package = root / PROJECT / "notes_api"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("")
    (package / "main.py").write_text(product)
    (root / PROJECT / "tests").mkdir()
    (root / PROJECT / "tests" / "test_other.py").write_text(OTHER)
    test_file = root / PROJECT / "tests" / "test_main.py"
    test_file.write_text(tests)
    (root / ".gitignore").write_text("test-results/\n.harness/\n__pycache__/\n")
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "built")
    return test_file


def _the_sandbox(root):
    """The project's commands run here: its unit command with this interpreter, in the project's folder."""
    def run(command, purpose, project):
        argv = [sys.executable if str(part).endswith("bin/python") else str(part) for part in command]
        done = subprocess.run([*argv, "-p", "no:cacheprovider"], cwd=Path(root) / project, capture_output=True,
                              text=True, timeout=120,
                              env={**os.environ, "PYTHONPATH": str(Path(root) / project),
                                   "PYTHONDONTWRITEBYTECODE": "1"})
        return {"returncode": done.returncode, "stdout": done.stdout, "stderr": done.stderr}
    return run


class _Model:
    """The model: it answers every rewrite with `reply` as the whole file, and keeps what it was asked."""

    def __init__(self, reply: str) -> None:
        self.reply, self.asked = reply, []

    def invoke(self, messages, **_):
        self.asked.append("\n".join(str(m.content) for m in messages))
        return AIMessage(content=f"```python\n{self.reply}```")


@pytest.fixture
def switched(monkeypatch):
    monkeypatch.setenv("ENV", "development")
    monkeypatch.setattr("app.stacks.scaffold.sandbox_runner", _the_sandbox)
    monkeypatch.setenv("UNIT_TEST_QUARANTINE", "off")

    def to(value: str) -> None:
        monkeypatch.setenv("UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE", value)
    return to


def _a_round_beside_a_green_suite(root: Path, model) -> dict:
    """The test round, its locked suite passing every criterion that is due; the round's update."""
    from app.agents.specialists import SpecialistOutput
    from app.graph.workflow import build_workflow_graph

    state = {
        "repository": SimpleNamespace(root_path=str(root)),
        "milestone_plan": SimpleNamespace(selected_sprint_goal="Notes", milestone_scope=[], delegated_tasks=[]),
        "test_round": 1, "specialist_outputs": {}, "review_defects": [], "current_sprint_index": 0,
    }
    with patch("app.graph.acceptance_nodes.acceptance_for_round", return_value=("", [])), \
         patch("app.graph.acceptance_nodes.reopen_the_suite_for", return_value=None), \
         patch("app.graph.acceptance_nodes.beyond_repair", return_value=[]), \
         patch("app.graph.acceptance_nodes._failing_due", return_value=([], "acceptance")), \
         patch("app.graph.acceptance_nodes.suite.is_locked", return_value=True), \
         patch("app.graph.acceptance_nodes.suite.last_result", return_value={"ran": True, "passed": 6, "failed": 0}), \
         patch("app.agents.specialists.what_the_files_already_prove", return_value=[]), \
         patch("app.graph.acceptance_nodes.interface_defects", return_value=[]), \
         patch("app.graph.acceptance_nodes.pack_contract_defects", return_value=[]), \
         patch("app.graph.acceptance_nodes.failing_due_defects", return_value=[]), \
         patch("app.graph.workflow.create_specialist_agent", return_value=None), \
         patch("app.graph.workflow._run_gated_agent", return_value={"__test_result__": SpecialistOutput()}):
        graph = build_workflow_graph(model, checkpointer=MemorySaver(), repo_root=str(root))
        return graph.nodes["test_and_triage"].bound.invoke(state, {"configurable": {"thread_id": "t", "run_id": "r"}})


def _the_unit_tests_fail_defects(update: dict) -> list:
    from app.graph.workflow import UNIT_TESTS_FAIL

    return [d for d in update["remediation"].defects if d.description.startswith(UNIT_TESTS_FAIL)]


def test_a_test_file_out_of_step_with_the_built_product_is_repaired_and_spends_no_attempt(tmp_path, switched):
    switched("on")
    test_file = _a_workspace(tmp_path)

    update = _a_round_beside_a_green_suite(tmp_path, _Model(IN_STEP))

    assert _the_unit_tests_fail_defects(update) == []
    assert update["remediation"].attempt == 0
    assert update.get("stage") != "defect_remediation"
    assert test_file.read_text() == IN_STEP


def test_with_the_switch_off_the_failing_unit_tests_are_raised_as_before(tmp_path, switched):
    switched("off")
    test_file = _a_workspace(tmp_path)

    update = _a_round_beside_a_green_suite(tmp_path, _Model(IN_STEP))

    assert len(_the_unit_tests_fail_defects(update)) == 1
    assert test_file.read_text() == OUT_OF_STEP


def _repaired(root: Path, model):
    from app.graph import unit_tests_repaired
    from app.graph.workflow import _run_unit_tests_procedurally

    passed, output = _run_unit_tests_procedurally(str(root))
    assert passed is False
    return unit_tests_repaired.repaired(root, model=model, output=output,
                                        measure=lambda: _run_unit_tests_procedurally(str(root)))


def test_the_rewrite_is_shown_the_product_file_the_test_uses_as_it_is_built(tmp_path, switched):
    switched("on")
    _a_workspace(tmp_path)
    model = _Model(IN_STEP)

    _repaired(tmp_path, model)

    (asked,) = model.asked
    assert "def create_app():" in asked and '"""The app as it is built: it takes no store."""' in asked
    assert "create_app() takes 0 positional arguments but 1 was given" in asked


def test_a_failure_raised_in_the_product_s_code_is_left_to_be_raised_and_no_test_file_is_rewritten(tmp_path, switched):
    switched("on")
    test_file = _a_workspace(tmp_path, tests=IN_STEP, product=RAISES_IN_THE_PRODUCT)
    before = test_file.read_bytes()

    result = _repaired(tmp_path, _Model(IN_STEP.replace("def test_starts_empty", "def test_renamed")))

    assert result is None
    assert test_file.read_bytes() == before


@pytest.mark.parametrize("reply", [
    BREAKS_A_PASSING_TEST,
    # One failing test repaired, the other cut out of the file.
    IN_STEP.split("\n\ndef test_adds_a_note")[0] + "\n\n\ndef test_adds_a_second_note():\n    app = create_app()\n"
    "    add(app, \"a\")\n    assert add(app, \"b\") == 2\n",
], ids=["a-passing-test-broken", "a-test-dropped"])
def test_a_rewrite_that_breaks_a_passing_test_or_drops_one_is_put_back_byte_for_byte(tmp_path, switched, reply):
    switched("on")
    test_file = _a_workspace(tmp_path)
    before = test_file.read_bytes()

    passed, _ = _repaired(tmp_path, _Model(reply))

    assert passed is False
    assert test_file.read_bytes() == before


def test_the_instruction_the_rewrite_is_given_names_no_banned_word():
    from app.graph.unit_tests_repaired import the_defect

    for held in (3, 0):
        defect = the_defect("tests/test_main.py", "TypeError", {"app/main.py": "x = 1\n"}, failing=2, held=held)

        said = " ".join([defect.description, defect.expected_behavior, defect.actual_behavior])
        assert not BANNED.search(said), BANNED.search(said)


# --- whether a rewrite stays, from what the runner reported before and after it ---------------------------------------

A, B, C, X = "t › a", "t › b", "t › c", "other › x"


@pytest.mark.parametrize("trial, kept", [
    (dict(before={A: "failed", B: "failed", X: "passed"}, after={A: "passed", B: "passed", X: "passed"},
          in_the_file_before={A, B}, in_the_file_after={A, B}), True),
    (dict(before={A: "failed", B: "failed", X: "passed"}, after={A: "passed", B: "passed", X: "passed"},
          in_the_file_before={A, B}, in_the_file_after={A, B}, product_changed=["app/main.py"]), False),
    (dict(before={A: "failed", B: "failed", X: "passed"}, after={A: "passed", B: "passed", X: "failed"},
          in_the_file_before={A, B}, in_the_file_after={A, B}), False),
    (dict(before={A: "failed", B: "failed", C: "passed"}, after={A: "passed", C: "passed"},
          in_the_file_before={A, B, C}, in_the_file_after={A, C}), False),
    (dict(before={A: "failed", B: "failed"}, after={A: "failed", B: "failed"},
          in_the_file_before={A, B}, in_the_file_after={A, B}), False),
    (dict(before={A: "failed"}, after=None, in_the_file_before={A}, in_the_file_after=set()), False),
    # A file that did not compile: no count before; it must now run a passing test and keep most of its lines.
    (dict(before={}, after={A: "passed", B: "failed"}, in_the_file_before=set(), in_the_file_after={A, B},
          text_before="a\nb\nc\nd\n", text_after="a\nb\nc\n"), True),
    (dict(before={}, after={A: "passed"}, in_the_file_before=set(), in_the_file_after={A},
          text_before="a\nb\nc\nd\ne\n", text_after="a\n"), False),
    (dict(before={}, after={A: "failed"}, in_the_file_before=set(), in_the_file_after={A},
          text_before="a\n", text_after="a\n"), False),
], ids=["repaired", "a-product-file-changed", "a-passing-test-broken", "a-test-dropped", "no-fewer-failures",
        "no-report-after", "uncompiled-now-runs", "uncompiled-cut-down", "uncompiled-still-failing"])
def test_a_rewrite_stays_only_when_it_changed_no_product_file_broke_no_test_dropped_none_and_failed_less(trial, kept):
    from app.graph.unit_tests_repaired import Trial, keeps

    assert keeps(Trial(**trial))[0] is kept


def test_a_failure_on_the_product_s_side_rewrites_no_file():
    from app.graph.unit_tests_repaired import files_to_repair

    assert files_to_repair({"tests/test_a.py": ["a"]}, on_the_product_s_side="raised in app/main.py")[0] == []
    assert files_to_repair({"tests/test_a.py": ["a"]})[0] == ["tests/test_a.py"]
