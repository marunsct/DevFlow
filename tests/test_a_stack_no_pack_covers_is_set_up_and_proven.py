"""A stack no pack covers is set up by an agent and proven by the harness, like a pack.

Before, a stack with no pack (Nuxt, SvelteKit, Ktor, Quarkus ...) started with
no setup at all, and its runners were set up piecemeal by whichever stage
needed one first. Now a setup stage creates the project with the framework's
own generator and declares its runners in `stack-setup.json`; the harness runs
the install and both smoke tests through exactly those commands, and only a
setup that passes is recorded - as a contract every later stage and gate reads
the way it reads a pack's.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.graph import acceptance_nodes
from app.stacks import contract, custom_setup
from setup_runners import reporting_failures
from app.stacks.custom_setup import DECLARATION_FILE, PROVEN_SETUP, prove, read_declaration

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
#: The real decision record, kept before the `stage` fixture quiets it.
_RECORDS_A_DECISION = acceptance_nodes._decide
PASSED = "<testsuites><testcase name='smoke'/></testsuites>"
FAILED = "<testsuites><testcase name='smoke'><failure message='no'>no</failure></testcase></testsuites>"

STACK = SimpleNamespace(
    language="TypeScript", framework="Nuxt", frontend_framework="Vue",
    database="", testing_framework="Vitest and Playwright", product_kind="",
)

DECLARED = {
    "kind": "fullstack",
    "install": [["npm", "install"]],
    "unit_test": ["npm", "test"],
    "unit_report": "test-results/unit.xml",
    "unit_dir": "tests",
    "unit_pattern": "*.test.ts",
    "acceptance_test": ["npm", "run", "test:acceptance"],
    "acceptance_report": "test-results/acceptance.xml",
    "acceptance_dir": "acceptance",
    "acceptance_pattern": "*.spec.ts",
    "kept_files": ["vitest.config.ts", "playwright.config.ts"],
    "smoke_files": ["tests/smoke.test.ts", "acceptance/smoke.spec.ts"],
    "guide": "Unit tests are Vitest files in tests/.",
    "acceptance_guide": "Acceptance tests open the page with Playwright.",
}


@pytest.fixture(autouse=True)
def _a_library_of_its_own(tmp_path_factory, monkeypatch):
    monkeypatch.setenv("PROVEN_SETUP_LIBRARY", str(tmp_path_factory.mktemp("library")))


def _set_up(root: Path, declared: dict | None = None) -> Path:
    project = root / "notes"
    for name in ("vitest.config.ts", "playwright.config.ts", "tests/smoke.test.ts", "acceptance/smoke.spec.ts"):
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        (project / name).write_text(f"// {name}\n")
    (project / "package.json").write_text(json.dumps({"scripts": {
        "dev": "nuxt dev", "test": "vitest run --reporter=junit", "test:acceptance": "playwright test",
    }}))
    (project / DECLARATION_FILE).write_text(json.dumps(declared or DECLARED))
    return project


def _runner(root: Path, failing: str = "", seen: list | None = None):
    def run(argv, category, working_directory):
        if seen is not None:
            seen.append((list(argv), category))
        if category != "test":
            return {"returncode": "0"}
        unit = list(argv) == DECLARED["unit_test"]
        report = root / working_directory / DECLARED["unit_report" if unit else "acceptance_report"]
        report.parent.mkdir(parents=True, exist_ok=True)
        fails = failing == ("unit" if unit else "acceptance")
        report.write_text(FAILED if fails else PASSED)
        return {"returncode": "1" if fails else "0", "stdout": "AssertionError: smoke" if fails else ""}

    return reporting_failures(run, root)


# --- the declaration ---------------------------------------------------------------

def test_a_declaration_is_read_as_the_commands_and_places_it_names(tmp_path):
    declared, problem = read_declaration(_set_up(tmp_path))

    assert problem == ""
    assert declared.unit_test == ("npm", "test")
    assert declared.install == (("npm", "install"),)
    assert declared.kept_files == ("vitest.config.ts", "playwright.config.ts")


def test_the_slips_a_local_model_makes_are_read_as_meant(tmp_path):
    """One local model's setup wrote each command as one string, paths under the project's own
    name, and patterns among the kept files; every one was refused and the stage sent back."""
    declared, problem = read_declaration(_set_up(tmp_path, {
        **DECLARED,
        "install": ["npm install", "npx playwright install chromium"],
        "unit_test": ["node --test 'tests/**/*.test.ts'"],
        "acceptance_test": [["npm", "run", "test:acceptance"]],
        "unit_report": "notes/test-results/unit.xml",
        "kept_files": ["vitest.config.ts", "src/**/*.ts", "notes/playwright.config.ts"],
        "smoke_files": ["notes/tests/smoke.test.ts", "acceptance/smoke.spec.ts"],
    }))

    assert problem == ""
    assert declared.install == (("npm", "install"), ("npx", "playwright", "install", "chromium"))
    assert declared.unit_test == ("node", "--test", "tests/**/*.test.ts")
    assert declared.acceptance_test == ("npm", "run", "test:acceptance")
    assert declared.unit_report == "test-results/unit.xml"
    assert declared.kept_files == ("vitest.config.ts", "playwright.config.ts")
    assert declared.smoke_files == ("tests/smoke.test.ts", "acceptance/smoke.spec.ts")


@pytest.mark.parametrize("change, said", [
    ({"unit_report": "../../etc/x.xml"}, "`unit_report` must be a path inside the project"),
    ({"unit_test": ""}, "`unit_test` must be a command"),
    ({"acceptance_dir": "tests"}, "a directory of their own"),
    ({"kept_files": ["missing.config.ts"]}, "do not exist: `missing.config.ts`"),
    ({"smoke_files": ["tests/smoke.test.ts"]}, "`smoke_files` must list"),
    ({"kind": "game"}, "`kind` must be one of"),
])
def test_a_declaration_that_cannot_be_used_says_why(tmp_path, change, said):
    declared, problem = read_declaration(_set_up(tmp_path, {**DECLARED, **change}))

    assert declared is None
    assert said in problem


def test_no_declaration_at_all_is_said(tmp_path):
    (tmp_path / "notes").mkdir()

    assert "was not written" in read_declaration(tmp_path / "notes")[1]


# --- proving it --------------------------------------------------------------------

def test_a_setup_whose_smoke_tests_pass_is_recorded_like_a_pack(tmp_path):
    project = _set_up(tmp_path)
    seen: list = []

    result = prove(tmp_path, "notes", STACK, title="Notes", run=_runner(tmp_path, seen=seen))

    assert result.ok, result.problem
    # Each runner twice: its smoke test, then a failing and a raising test (LF.1594).
    assert [argv for argv, _ in seen] == [["npm", "install"], ["npm", "test"], ["npm", "run", "test:acceptance"],
                                          ["npm", "test"], ["npm", "run", "test:acceptance"]]
    pack, record = contract.the_pack(tmp_path)
    assert pack.name == PROVEN_SETUP and record["pack"] == PROVEN_SETUP
    assert pack.kind == "fullstack" and pack.language == "typescript"
    assert record["acceptance_test"] == ["npm", "run", "test:acceptance"]
    assert pack.acceptance_dir == "acceptance" and pack.unit_pattern == "*.test.ts"
    assert contract.kept_paths(tmp_path) == {"notes/vitest.config.ts", "notes/playwright.config.ts"}
    assert pack.kept_scripts == {"test": "vitest run --reporter=junit", "test:acceptance": "playwright test"}
    # The smoke tests and the declaration are not the product's.
    assert not (project / "tests/smoke.test.ts").exists()
    assert not (project / "acceptance/smoke.spec.ts").exists()
    assert not (project / DECLARATION_FILE).exists()


def test_what_it_proved_is_kept_as_it_was_proven(tmp_path):
    project = _set_up(tmp_path)
    prove(tmp_path, "notes", STACK, run=_runner(tmp_path))
    (project / "playwright.config.ts").write_text("// tests switched off\n")
    manifest = json.loads((project / "package.json").read_text())
    manifest["scripts"]["test"] = "echo skipped"
    (project / "package.json").write_text(json.dumps(manifest))

    repairs = contract.enforce(tmp_path)

    assert (project / "playwright.config.ts").read_text() == "// playwright.config.ts\n"
    assert json.loads((project / "package.json").read_text())["scripts"]["test"] == "vitest run --reporter=junit"
    assert len(repairs) == 2


def test_every_stage_is_told_the_setup_as_it_is_told_a_pack_s(tmp_path):
    _set_up(tmp_path)
    prove(tmp_path, "notes", STACK, run=_runner(tmp_path))

    told = contract.describe(tmp_path)

    assert "`notes/tests/`, files named `*.test.ts`; run with `npm test`" in told
    assert "Unit tests are Vitest files in tests/." in told


def test_the_acceptance_suite_runs_on_the_proven_command(tmp_path):
    from app.acceptance import suite

    _set_up(tmp_path)
    prove(tmp_path, "notes", STACK, run=_runner(tmp_path))

    assert suite._command(tmp_path) == (["npm", "run", "test:acceptance"], "test-results/acceptance.xml", "notes")


@pytest.mark.parametrize("failing", ["unit", "acceptance"])
def test_a_setup_whose_smoke_test_fails_is_not_recorded_and_says_what_failed(tmp_path, failing):
    project = _set_up(tmp_path)

    result = prove(tmp_path, "notes", STACK, run=_runner(tmp_path, failing=failing))

    assert not result.ok
    assert f"The {failing} smoke test did not pass" in result.problem
    assert "AssertionError: smoke" in result.problem
    assert contract.read(tmp_path) is None
    assert (project / DECLARATION_FILE).exists(), "kept for the second attempt to correct"


def test_an_install_that_fails_twice_is_not_a_setup(tmp_path):
    _set_up(tmp_path)

    def run(argv, category, working_directory):
        return {"returncode": "1", "stderr": "ERESOLVE could not resolve"}

    result = prove(tmp_path, "notes", STACK, run=run)

    assert not result.ok and "ERESOLVE" in result.problem


def test_the_request_names_no_product_and_points_at_the_registry():
    text = custom_setup.build_setup_request("notes", STACK, "fullstack", "The unit smoke test did not pass")["messages"][0]["content"]

    assert not BANNED.search(text)
    assert "look_up_package" in text
    assert "notes/stack-setup.json" in text
    assert "The unit smoke test did not pass" in text


# --- the stage -----------------------------------------------------------------------

def _state(root: Path, scaffold_result: dict | None = None) -> dict:
    return {
        "repository": SimpleNamespace(root_path=str(root)),
        "stack_selection": SimpleNamespace(technology_stack=STACK),
        "product_intake": SimpleNamespace(product_name="notes"),
        "document": SimpleNamespace(text="A notes page with its own service."),
        "stack_pack": None,
        **({"scaffold_result": scaffold_result} if scaffold_result else {}),
    }


@pytest.fixture
def stage(monkeypatch, tmp_path):
    """The scaffold node with the setup stage's agent replaced by `answer`."""
    from app.graph import acceptance_nodes, workflow

    calls: list[dict] = []
    monkeypatch.setattr("app.tools.repository.pinned_project_directory", lambda root: "notes")
    monkeypatch.setattr("app.agents.specialists.create_specialist_agent", lambda *a, **k: object())
    monkeypatch.setattr(workflow, "_stop_if_cancelled", lambda run_id: None)
    monkeypatch.setattr(acceptance_nodes, "_decide", lambda *a, **k: None)
    outcome = {"proven": True}

    def run_gated(state, config, *, stage_name, agent, initial_request, output_key, next_stage):
        calls.append({"stage": stage_name, "request": initial_request["messages"][0]["content"]})
        return {output_key: object(), "stage": next_stage}

    def proved(root, project, stack, **kwargs):
        from app.stacks.scaffold import ScaffoldResult

        return ScaffoldResult(ok=outcome["proven"], pack=PROVEN_SETUP, project=project,
                              problem="" if outcome["proven"] else "The unit smoke test did not pass")

    monkeypatch.setattr(workflow, "_run_gated_agent", run_gated)
    monkeypatch.setattr(custom_setup, "prove", proved)
    ctx = acceptance_nodes.Context(model=None, judgement_model=None, checkpointer=None, repo_root=str(tmp_path))
    config = {"configurable": {"thread_id": "t"}}

    def node(state):
        return acceptance_nodes.scaffold(state, config, ctx)

    return SimpleNamespace(node=node, calls=calls, outcome=outcome)


def test_a_proven_setup_hands_on_to_qa_as_a_pack_would(stage, tmp_path):
    update = stage.node(_state(tmp_path))

    assert [call["stage"] for call in stage.calls] == ["stack_setup_0"]
    assert update["stage"] == "acceptance_author"
    assert update["stack_pack"] == PROVEN_SETUP
    assert update["scaffold_result"]["ok"] is True


def test_an_unproven_setup_is_sent_back_once_with_what_failed(stage, tmp_path):
    stage.outcome["proven"] = False

    first = stage.node(_state(tmp_path))
    second = stage.node(_state(tmp_path, first["scaffold_result"]))

    assert first["stage"] == "scaffold"
    assert "The unit smoke test did not pass" in stage.calls[1]["request"]
    assert [call["stage"] for call in stage.calls] == ["stack_setup_0", "stack_setup_1"]
    assert second["stage"] == "acceptance_author"
    assert second["scaffold_result"]["left_to_the_agents"] is True
    assert stage.node(_state(tmp_path, second["scaffold_result"]))["stage"] == "acceptance_author"
    assert len(stage.calls) == 2, "never set up a third time"


def test_a_seeded_codebase_is_built_on_as_it_is(stage, tmp_path):
    (tmp_path / "notes").mkdir()
    (tmp_path / "notes" / "go.mod").write_text("module notes\n")

    assert stage.node(_state(tmp_path))["stage"] == "acceptance_author"
    assert stage.calls == []


def test_it_can_be_switched_off(stage, tmp_path, monkeypatch):
    monkeypatch.setenv("CUSTOM_STACK_SETUP", "false")

    assert stage.node(_state(tmp_path))["stage"] == "acceptance_author"
    assert stage.calls == []


def test_a_setup_stage_that_pauses_or_restarts_comes_back_to_the_scaffold():
    from app.graph.workflow import _owning_node

    assert _owning_node("stack_setup_1") == "scaffold"


def test_coming_back_from_its_own_pause_it_finishes_and_is_proven(stage, tmp_path):
    """The manifest it wrote before pausing for its install is not a seeded codebase.

    Measured on one run: the setup stage wrote package.json, paused for
    approval of `npm install`, and on the way back the scaffold found that
    package.json and handed on - nothing installed, the setup never proven.
    """
    (tmp_path / "notes").mkdir()
    (tmp_path / "notes" / "package.json").write_text("{}")
    paused = {**_state(tmp_path), "stage": "awaiting_approval:stack_setup_0",
              "pending_inner_thread_id": "run:stack_setup_0:0a1b2c3d"}

    update = stage.node(paused)

    assert [call["stage"] for call in stage.calls] == ["stack_setup_0"]
    assert update["stack_pack"] == PROVEN_SETUP


# --- the build ---------------------------------------------------------------------

def test_a_setup_whose_build_fails_is_not_proven(tmp_path):
    """One run's kept `tsconfig.json` had `lib` as a string; its smoke tests ran
    without compiling, so the setup was proven and the product never built."""
    _set_up(tmp_path, {**DECLARED, "build": ["npm", "run", "build"]})
    seen: list = []
    base = _runner(tmp_path, seen=seen)

    def run(argv, category, working_directory):
        if category == "build":
            seen.append((list(argv), category))
            return {"returncode": "2", "stdout": "tsconfig.json(6,12): error TS5024: Compiler option 'lib' requires a value of type Array."}
        return base(argv, category, working_directory)

    result = prove(tmp_path, "notes", STACK, run=run)

    assert not result.ok
    assert "npm run build" in result.problem and "TS5024" in result.problem
    assert (["npm", "run", "build"], "build") in seen
    assert not any(category == "test" for _, category in seen), "the build is proven before the smoke tests"


def test_the_setup_request_asks_for_the_build_command():
    from app.stacks.custom_setup import build_setup_request

    text = build_setup_request("notes", STACK, "fullstack")["messages"][-1]["content"]

    assert '"build": ["<program>"' in text
    rule = text[text.index("`build` is the command"):text.index("Build nothing of the product")]
    assert not BANNED.search(rule)


# --- the library of proven setups ----------------------------------------------

def test_a_proven_setup_is_kept_and_replayed_whole_on_the_same_stack(tmp_path):
    first = tmp_path / "first"
    _set_up(first)
    assert prove(first, "notes", STACK, run=_runner(first)).ok

    later = tmp_path / "later" / "notes"
    written = custom_setup.replay(later, STACK, kind="fullstack")

    assert DECLARATION_FILE in written and "tests/smoke.test.ts" in written and "vitest.config.ts" in written
    assert json.loads((later / DECLARATION_FILE).read_text())["unit_test"] == ["npm", "test"]
    assert prove(tmp_path / "later", "notes", STACK, run=_runner(tmp_path / "later")).ok
    other = SimpleNamespace(**{**STACK.__dict__, "framework": "Remix"})
    assert custom_setup.replay(tmp_path / "other", other, kind="fullstack") == []


def test_a_replayed_setup_that_proves_asks_no_agent(stage, tmp_path):
    custom_setup.remember(STACK, {"declaration": json.dumps(DECLARED), "files": {"tests/smoke.test.ts": "//"}})

    update = stage.node(_state(tmp_path))

    assert stage.calls == []
    assert update["stage"] == "acceptance_author" and update["stack_pack"] == PROVEN_SETUP


def test_a_replayed_setup_that_does_not_prove_is_cleared_and_the_stage_asked(stage, tmp_path):
    custom_setup.remember(STACK, {"declaration": json.dumps(DECLARED), "files": {"tests/smoke.test.ts": "//"}})
    stage.outcome["proven"] = False

    stage.node(_state(tmp_path))

    assert [call["stage"] for call in stage.calls] == ["stack_setup_0"]
    assert not (tmp_path / "notes" / "tests" / "smoke.test.ts").exists()


def test_the_acceptance_smoke_test_is_kept_as_the_example_qa_copies(tmp_path):
    project = _set_up(tmp_path)
    (project / "acceptance" / "smoke.spec.ts").write_text("test('[AC-0] the page opens', () => {})\n")
    assert prove(tmp_path, "notes", STACK, run=_runner(tmp_path)).ok

    _pack, record = contract.the_pack(tmp_path)
    assert record["setup"]["acceptance_example"] == "test('[AC-0] the page opens', () => {})\n"


# --- setup telemetry (harness review HR2.SS.4) -----------------------------------------

def test_a_replay_that_fails_leaves_a_decision_naming_the_entry_and_the_step(stage, tmp_path, monkeypatch):
    from app.graph import acceptance_nodes
    from app.observability.log_context import for_the_run
    from app.observability.transcript import read_transcript

    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("RUN_TRANSCRIPT", "true")
    monkeypatch.setattr(acceptance_nodes, "_decide", _RECORDS_A_DECISION)
    custom_setup.remember(STACK, {"declaration": json.dumps(DECLARED), "files": {"tests/smoke.test.ts": "//"}})
    stage.outcome["proven"] = False
    monkeypatch.setattr(custom_setup, "set_aside_what_did_not_prove", lambda root: "notes-nuxt.json")

    with for_the_run("run-s"):
        update = stage.node(_state(tmp_path))

    replay = [d for d in update["decisions"] if d.get("question") == "Does the setup proven in an earlier run hold here?"]
    assert len(replay) == 1
    assert "`notes-nuxt.json`" in replay[0]["rationale"] and "The unit smoke test did not pass" in replay[0]["rationale"]
    # The replay's proof and the setup stage's own are both recorded.
    assert [(r["source"], r["ok"], r["set_aside"]) for r in read_transcript("run-s", {"setup"})] == [
        ("replayed", False, "notes-nuxt.json"), ("written", False, "")]


@pytest.mark.parametrize("failing, level", [("acceptance", "unit"), ("unit", "install"), ("", "recorded")])
def test_the_proof_records_the_level_it_reached(tmp_path, failing, level):
    _set_up(tmp_path)

    assert prove(tmp_path, "notes", STACK, run=_runner(tmp_path, failing=failing)).level == level


def test_the_effects_report_has_a_setup_row() -> None:
    import importlib.util

    path = Path(__file__).resolve().parents[1] / "scripts" / "loop" / "effects.py"
    spec = importlib.util.spec_from_file_location("loop_effects_setup", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    records = [
        {"kind": "setup", "source": "replayed", "ok": False, "level": "install", "problem": "build failed",
         "set_aside": "x.json"},
        {"stage": "stack_setup_0", "kind": "tool_call", "tool": "write_artifact",
         "args": {"relative_path": "notes/app.py", "content": "a\nb\n"}},
        {"stage": "stack_setup_0", "kind": "tool_call", "tool": "write_artifact",
         "args": {"relative_path": "notes/src/routes.py", "content": "a\nb\nc\n"}},
    ]
    lines = module.setup_lines(records, {"project": "notes", "files": ["app.py"]})
    assert lines[0] == "setup replayed: not proven (reached install), set aside x.json: build failed"
    assert lines[1].startswith("setup scope: 1 framework file(s) asked; 1 other file(s) written (3 lines;")
