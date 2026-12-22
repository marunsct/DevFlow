"""The product's unit tests are run when they are written, and a file that does not load goes back to its writer
(LF.2349, behind `UNIT_TESTS_RUN_WHEN_WRITTEN`).

Measured over 7 days: 24 of 294 runs ended "exhausted remediation attempts; every acceptance test due passes and only
the unit tests fail"; about 8 of 27 such runs opened with a unit test file that did not even build or load. The unit
tests were drafted and first run in a remediation round, after the product had moved away from them.

The workspaces here are real files and the project's unit command really runs (this interpreter's pytest, in the
project's folder); the sandbox adapter and the builders' model calls (`_run_gated_agent`) are the edges stubbed.
"""
from __future__ import annotations

import json
import os
import re
import runpy
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from langgraph.checkpoint.memory import MemorySaver

from app.agents.specialists import SpecialistOutput
from app.agents.technical_lead import MilestonePlanOutput, SpecialistTask
from app.graph import workflow
from app.stacks import contract, pack_named

PROJECT = "notes-api"
BACKEND = "specialist_backend_0"
TESTING = "specialist_testing_1"
PRODUCT_FILE = f"{PROJECT}/notes_api/main.py"
TEST_FILE = f"{PROJECT}/tests/test_main.py"

PRODUCT = '''\
def create_app():
    return {"notes": []}


def add_note(app, text):
    app["notes"].append(text)
    return len(app["notes"])
'''

#: Drafted against a name the product does not have: the file cannot be imported, so none of its tests run.
DOES_NOT_LOAD = '''\
from notes_api.main import add, create_app


def test_adds_a_note():
    assert add(create_app(), "a") == 1


def test_starts_empty():
    assert create_app()["notes"] == []
'''

LOADS = DOES_NOT_LOAD.replace("import add,", "import add_note as add,")

#: Loads, and one assertion fails against the product as built.
FAILS = LOADS.replace('== 1', '== 2')

#: The product raises in its own code before any assertion is reached.
RAISES_IN_THE_PRODUCT = PRODUCT.replace('    app["notes"].append(text)\n',
                                        '    app["notes"].append(text)\n    raise KeyError("store")\n')

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd=root, check=True,
                   capture_output=True)


def a_workspace(root: Path, *, tests: str = DOES_NOT_LOAD, product: str = PRODUCT) -> Path:
    """A product as drafting left it, with the unit test file the testing work order drafted."""
    contract.write(root, pack_named("python-http-api"), PROJECT, "Notes")
    (root / ".project-directory").write_text(f"{PROJECT}\n")
    package = root / PROJECT / "notes_api"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text("")
    (root / PRODUCT_FILE).write_text(product)
    (root / PROJECT / "tests").mkdir()
    (root / TEST_FILE).write_text(tests)
    (root / ".gitignore").write_text("test-results/\n.harness/\n__pycache__/\n")
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "drafted")
    return root


def a_plan() -> MilestonePlanOutput:
    return MilestonePlanOutput(delegated_tasks=[
        SpecialistTask(specialist_role="backend", task_description="The notes service", files=[PRODUCT_FILE]),
        SpecialistTask(specialist_role="testing", task_description="Unit tests of the notes service",
                       files=[TEST_FILE]),
    ])


def drafted(root: Path, **more) -> dict:
    """The state after drafting wrote every work order's files."""
    return {
        "repository": SimpleNamespace(root_path=str(root)),
        "milestone_plan": a_plan(),
        "drafted_for_plan": True,
        "current_sprint_index": 0,
        "specialist_outputs": {BACKEND: SpecialistOutput(changed_files=[PRODUCT_FILE]),
                               TESTING: SpecialistOutput(changed_files=[TEST_FILE], tests=[TEST_FILE])},
        "specialist_task_index": 2,
        **more,
    }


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


@pytest.fixture()
def builders(monkeypatch):
    """The builders' model calls stubbed: each request is recorded by stage, and the testing work order's writer, sent
    back, writes the file `rewrites` holds."""
    handed: dict[str, str] = {}
    rewrites: dict[str, str] = {}

    def gated(state, config, *, stage_name, initial_request, output_key, **kwargs):
        handed[stage_name] = initial_request["messages"][-1]["content"]
        root = Path(state["repository"].root_path)
        for path, content in rewrites.items():
            (root / path).write_text(content)
        return {output_key: SpecialistOutput(changed_files=list(rewrites)), "stage": kwargs.get("next_stage")}

    monkeypatch.setenv("DELIVERY_MODE", "fast")
    monkeypatch.setenv("ENV", "development")
    monkeypatch.setattr("app.stacks.scaffold.sandbox_runner", _the_sandbox)
    monkeypatch.setattr(workflow, "build_specialist_task_request",
                        lambda *a, **k: {"messages": [{"role": "user", "content": "the work order"}]})
    monkeypatch.setattr(workflow, "create_specialist_agent", lambda role, *a, **k: SimpleNamespace(role=role))
    monkeypatch.setattr(workflow, "_run_gated_agent", gated)
    monkeypatch.setattr("app.server.runtime_settings.effective_settings",
                        lambda: SimpleNamespace(execution_mode="linear"))
    return SimpleNamespace(handed=handed, rewrites=rewrites)


@pytest.fixture()
def switched(monkeypatch):
    def to(value: str) -> None:
        monkeypatch.setenv("UNIT_TESTS_RUN_WHEN_WRITTEN", value)
    return to


def dispatch(root: Path, state: dict) -> dict:
    graph = workflow.build_workflow_graph(checkpointer=MemorySaver(), repo_root=str(root))
    return graph.nodes["specialist_dispatch"].bound.invoke(state, {"configurable": {"thread_id": "t"}})


def merged(state: dict, update: dict) -> dict:
    after = {**state, **update}
    for key in ("specialist_outputs", "unfinished_orders"):
        if key in update:
            after[key] = {**(state.get(key) or {}), **update[key]}
    return after


def test_a_drafted_test_file_that_cannot_load_goes_back_to_its_writer_with_what_the_runner_said(
        tmp_path, builders, switched):
    switched("on")
    root = a_workspace(tmp_path)

    update = dispatch(root, drafted(root))

    assert update["stage"] == "specialist_dispatch"
    assert set(update["unfinished_orders"]) == {TESTING}
    note = update["unfinished_orders"][TESTING]
    assert f"`{TEST_FILE}`" in note
    assert "cannot import name 'add' from 'notes_api.main'" in note
    assert (root / TEST_FILE).read_text() == DOES_NOT_LOAD


def test_with_the_switch_off_a_test_file_that_cannot_load_passes_drafting_untouched(tmp_path, builders, switched):
    switched("off")
    root = a_workspace(tmp_path)

    update = dispatch(root, drafted(root))

    assert update["stage"] == "ci_gate" and not update.get("unfinished_orders")
    assert builders.handed == {}


def test_the_writer_is_told_why_and_once_it_loads_the_build_goes_on_to_ci(tmp_path, builders, switched):
    switched("on")
    root = a_workspace(tmp_path)
    state = merged(drafted(root), dispatch(root, drafted(root)))
    builders.rewrites[TEST_FILE] = LOADS

    state = merged(state, dispatch(root, state))  # the testing work order's writer, sent back, corrects its file
    update = dispatch(root, state)

    assert list(builders.handed) == [TESTING]
    assert "cannot import name 'add'" in builders.handed[TESTING]
    assert update["stage"] == "ci_gate" and not update.get("unfinished_orders")


def test_a_file_goes_back_once_an_attempt(tmp_path, builders, switched):
    switched("on")
    root = a_workspace(tmp_path)
    state = merged(drafted(root), dispatch(root, drafted(root)))
    builders.rewrites[TEST_FILE] = DOES_NOT_LOAD.replace("def test_starts_empty", "def test_is_empty")

    state = merged(state, dispatch(root, state))  # its writer changed it, and it still does not load

    assert dispatch(root, state)["stage"] == "ci_gate"


def test_a_test_failing_against_the_product_as_built_goes_to_its_writer_with_its_message(
        tmp_path, builders, switched):
    switched("on")
    root = a_workspace(tmp_path, tests=FAILS)

    update = dispatch(root, drafted(root))

    assert set(update["unfinished_orders"]) == {TESTING}
    note = update["unfinished_orders"][TESTING]
    assert "test_adds_a_note" in note and "assert 1 == 2" in note
    assert "test_starts_empty" not in note


def test_a_failure_raised_in_the_product_s_code_goes_to_the_builder_of_that_file(tmp_path, builders, switched):
    switched("on")
    root = a_workspace(tmp_path, tests=LOADS, product=RAISES_IN_THE_PRODUCT)

    update = dispatch(root, drafted(root))

    assert set(update["unfinished_orders"]) == {BACKEND}
    note = update["unfinished_orders"][BACKEND]
    assert f"`{PRODUCT_FILE}`" in note and "KeyError" in note


def test_tests_passing_at_writing_send_nothing_back(tmp_path, builders, switched):
    switched("on")
    root = a_workspace(tmp_path, tests=LOADS)

    update = dispatch(root, drafted(root))

    assert update["stage"] == "ci_gate" and not update.get("unfinished_orders")


def test_a_unit_test_file_the_compiler_rejects_goes_back_and_a_product_file_it_rejects_sends_nothing(
        tmp_path, switched):
    """A compiled project: the runner wrote no report, and the compiler names the files."""
    from app.graph import unit_tests_at_writing

    switched("on")
    root = a_workspace(tmp_path, tests=LOADS)

    def a_run_with(errors):
        (root / ".harness" / "unit-tests-at-writing.json").unlink(missing_ok=True)
        return unit_tests_at_writing.checked(
            drafted(root), measure=lambda _root: (False, "error: could not compile the tests"),
            compile_errors=lambda: errors)

    sent = a_run_with([{"file": TEST_FILE, "line": 1, "message": "cannot find type `Note` in this scope"}])
    assert set(sent["unfinished_orders"]) == {TESTING}
    assert f"`{TEST_FILE}` line 1: cannot find type `Note` in this scope" in sent["unfinished_orders"][TESTING]

    assert a_run_with([{"file": PRODUCT_FILE, "line": 3, "message": "mismatched types"}]) is None


def test_drift_after_a_rewrite_and_a_file_fixed_at_writing_are_counted_by_the_effects_report(
        tmp_path, builders, switched, monkeypatch):
    switched("on")
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr("app.observability.transcript._run_id_from_config", lambda: "run-at-writing")
    root = a_workspace(tmp_path / "workspace")
    state = merged(drafted(root), dispatch(root, drafted(root)))
    builders.rewrites[TEST_FILE] = LOADS
    state = merged(state, dispatch(root, state))
    dispatch(root, state)  # loads and passes: fixed at writing
    (root / PRODUCT_FILE).write_text(PRODUCT.replace("return len(", "return 1 + len("))  # a later rewrite
    dispatch(root, state)  # a test that passed at writing fails now: drift, and its file is not sent back again

    records = [json.loads(line) for line in
               (tmp_path / "data" / "transcripts" / "run-at-writing.jsonl").read_text().splitlines()]
    effects = runpy.run_path(str(Path(__file__).resolve().parent.parent / "scripts" / "loop" / "effects.py"))["effects"]
    lines = "\n".join(effects(records, ""))

    assert ("   3  LF.2349 unit tests run when written (1 test file(s) checked at writing; 1 did not load, 1 sent back, "
            "1 fixed at writing, 1 test(s) drifted after rewrites)") in lines


def test_what_a_writer_is_told_names_no_banned_word():
    from app.graph import unit_tests_at_writing as at_writing

    texts = [at_writing.LOAD_HEADING, at_writing.LOAD_OPENING, at_writing.LOAD_CLOSING, at_writing.FAIL_HEADING,
             at_writing.FAIL_OPENING, at_writing.FAIL_CLOSING, at_writing.PRODUCT_HEADING,
             at_writing.PRODUCT_OPENING, at_writing.PRODUCT_CLOSING]
    assert not [text for text in texts if BANNED.search(text)]
