"""A deliberate change the locked suite does not notice gets a test added to the suite, before its last lock
(combined plan 12-22, item 2, LF.2347, behind `LOCKED_SUITE_STRENGTHENED_BEFORE_LOCK`).

Measured over 1,165 runs: the locked suite noticed about 0.64 of the deliberate changes and the figure never moved,
because the suite is locked before the code exists and no stage may add to it (`mutation_guided` sends a survivor to the
unit tests instead). Here the suite's writer may only add tests, and a test is kept only if it passes on the product,
fails with the change, and quotes the brief or the interface contract.

A real workspace and a real suite run (pytest, through `suite.run`); only the sandbox and the model are stubbed.
"""
from __future__ import annotations

import os
import subprocess
import sys

import pytest

from app.acceptance import mutation, suite
from app.acceptance import strengthened_before_lock as step
from app.acceptance.criteria import Criterion
from app.stacks import contract, pack_named

BRIEF = (
    "Calc greets people and tells adults apart.\n"
    "- The greeting is Hello, followed by the name.\n"
    "- A person counts as an adult from their 18th birthday.\n"
)
PRODUCT = 'def label(name):\n    return "Hello, " + name\n\n\ndef is_adult(age):\n    return age >= 18\n'
LOCKED = "from calc.rules import label\n\n\ndef test_ac1_greets_by_name():\n    assert label(\"Ana\") == \"Hello, Ana\"\n"
ADDED = "acceptance/test_rules_strengthened.py"
HOLDS = (
    "from calc.rules import is_adult\n\n\n"
    "# The brief: \"A person counts as an adult from their 18th birthday.\"\n"
    "def test_ac2_an_adult_from_18():\n    assert is_adult(18) is True\n    assert is_adult(17) is False\n"
)


def _runner_in(root):
    """The sandbox's part, for the workspace at `root`: the pack's suite command, run here with this interpreter."""

    def run(argv, category, working_directory):
        if category != "test":
            return {"stdout": "", "stderr": "", "returncode": "0"}
        done = subprocess.run(
            [sys.executable, "-m", "pytest", "acceptance", "-q", "-p", "no:cacheprovider",
             "--junitxml=test-results/acceptance.xml"],
            cwd=root / working_directory, capture_output=True, text=True, timeout=120,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )
        return {"stdout": done.stdout, "stderr": done.stderr, "returncode": str(done.returncode)}

    return run


@pytest.fixture()
def workspace(tmp_path, monkeypatch):
    monkeypatch.setenv(step.NAME, "on")
    pack = pack_named("python-library")
    contract.write(tmp_path, pack, "calc", "Calc")
    project = tmp_path / "calc"
    rendered = pack.render("calc", "Calc", None)
    for relative in ("pytest.ini", "calc/__init__.py"):
        (project / relative).parent.mkdir(parents=True, exist_ok=True)
        (project / relative).write_text(rendered[relative])
    (project / "calc" / "rules.py").write_text(PRODUCT)
    (project / "acceptance").mkdir()
    (project / "acceptance" / "test_rules.py").write_text(LOCKED)
    contract.installed(tmp_path, lambda *a: {"returncode": "0"})
    suite.save_criteria(tmp_path, [Criterion("AC-1", "The greeting is Hello and the name.", "brief"),
                                   Criterion("AC-2", "An adult from 18.", "brief")])
    suite.lock(tmp_path)
    return tmp_path


def _run(root):
    return lambda: suite.run(root, runner=_runner_in(root), save=False)


def _writes(root, *texts):
    """The suite's writer, stubbed at the model's edge: round N writes the Nth text (None writes nothing)."""
    asked: list[str] = []

    def ask(request, round_):
        asked.append(request)
        text = texts[round_ - 1] if round_ <= len(texts) else None
        if text is not None:
            (root / "calc" / ADDED).write_text(text)

    return ask, asked


def test_a_change_no_locked_test_notices_gets_a_quoted_test_added_to_the_locked_suite(workspace):
    probe = _run(workspace)
    assert len(mutation.what_the_suite_does_not_notice(workspace, run=probe)) == 1  # `>=` made `<`: unnoticed
    ask, _ = _writes(workspace, HOLDS)

    record = step.strengthen(workspace, brief=BRIEF, ask=ask, run=probe)

    assert mutation.what_the_suite_does_not_notice(workspace, run=probe) == []
    assert suite.is_as_last_locked(workspace) and (workspace / "calc" / ADDED).is_file()
    assert suite.restore(workspace) == []
    assert (record["changes_tried"], record["offered"], record["kept"]) == (1, 1, 1)
    assert (record["score_before"], record["score_after"]) == (0.0, 1.0)


def test_only_a_test_that_passes_notices_a_change_and_quotes_the_brief_is_kept(workspace):
    offered = (
        "from calc.rules import is_adult, label\n\n\n"
        "# \"A person counts as an adult from their 18th birthday.\"\n"
        "def test_ac2_adult_at_18():\n    assert is_adult(18) is True\n\n\n"
        "# \"An adult is anyone who is over twenty one years old.\"\n"
        "def test_ac2_adult_quoting_a_rule_the_brief_never_states():\n    assert is_adult(18)\n\n\n"
        "# \"The greeting is Hello, followed by the name.\"\n"
        "def test_ac1_greeting_the_product_does_not_give():\n    assert label(\"Ana\") == \"Hi, Ana\"\n\n\n"
        "# \"The greeting is Hello, followed by the name.\"\n"
        "def test_ac1_greeting_that_notices_no_change():\n    assert label(\"Bo\") == \"Hello, Bo\"\n"
    )
    locked_file = workspace / "calc" / "acceptance" / "test_rules.py"

    scratch = workspace / "calc" / "acceptance" / "try_the_product.py"

    def ask(request, round_):
        (workspace / "calc" / ADDED).write_text(offered)
        locked_file.write_text(LOCKED + "\n\ndef test_ac1_loosened():\n    assert True\n")
        scratch.write_text("from calc.rules import is_adult\nprint(is_adult(18))\n")  # a try-out left behind

    record = step.strengthen(workspace, brief=BRIEF, ask=ask, run=_run(workspace))

    assert record["kept"] == 1 and record["offered"] == 4
    assert record["refused"] == {"quotes_nothing": 1, "fails_on_the_product": 1, "notices_no_change": 1,
                                 "changed_a_locked_file": 1}
    assert locked_file.read_text() == LOCKED and not scratch.exists()
    assert mutation.passing(_run(workspace)()) == {"test_ac1_greets_by_name", "test_ac2_adult_at_18"}


def test_a_round_that_keeps_nothing_is_followed_by_one_told_why(workspace):
    unquoted = "from calc.rules import is_adult\n\n\ndef test_ac2_adult_unquoted():\n    assert is_adult(18)\n"
    ask, asked = _writes(workspace, unquoted, HOLDS)

    record = step.strengthen(workspace, brief=BRIEF, ask=ask, run=_run(workspace))

    assert [one["kept"] for one in record["rounds"]] == [0, 1]
    assert "test_ac2_adult_unquoted" in asked[1] and "quotes no sentence of the brief" in asked[1]
    assert record["score_after"] == 1.0


def test_a_visit_cut_off_is_undone_before_its_round_is_asked_again(workspace):
    def paused(request, round_):
        (workspace / "calc" / ADDED).write_text("def test_half_written(:\n")
        raise step.StillVisiting({"stage": "awaiting_approval:strengthen_locked_suite_1"})

    with pytest.raises(step.StillVisiting):
        step.strengthen(workspace, brief=BRIEF, ask=paused, run=_run(workspace))
    ask, _ = _writes(workspace, None)

    record = step.strengthen(workspace, brief=BRIEF, ask=ask, run=_run(workspace))

    assert not (workspace / "calc" / ADDED).exists() and suite.is_as_last_locked(workspace)
    assert record["kept"] == 0 and record["status"] == "done"


def test_with_the_switch_off_the_run_goes_straight_to_the_release(workspace, monkeypatch):
    from types import SimpleNamespace

    from app.graph import suite_strengthened

    suite.run(workspace, runner=_runner_in(workspace))  # a saved measurement, passing in full
    state = {"repository": SimpleNamespace(root_path=str(workspace))}
    assert suite_strengthened.wanted(state) is True
    monkeypatch.setenv(step.NAME, "off")
    assert suite_strengthened.wanted(state) is False


@pytest.mark.parametrize(("text", "quotes"), [
    ("# The brief: \"A person counts as an adult from their 18th birthday.\"", True),
    ("// counts as an adult from their 18th", True),  # six words of the sentence running on
    ("# an adult from 18", False),  # four words of a longer sentence
    ("# A person is grown up once they turn eighteen.", False),  # the rule restated, not quoted
    ("# \"Every adult must be over 21.\"", False),  # a sentence the brief does not hold
    ("# GET /people/{id} -> 404", True),  # a whole contract line of fewer than six words
    ("# GET /people", False),  # part of a short line
])
def test_a_quote_is_words_of_one_brief_sentence_or_contract_line_running_on(text, quotes):
    sources = step.sources(BRIEF, ["AC-3 GET /people/{id} -> 404"])
    assert bool(step.quoted(text, sources)) is quotes


def test_a_test_s_text_ends_where_its_own_block_closes(tmp_path):
    text = ('import { test, expect } from "@playwright/test";\n'
            'test.describe("adults", () => {\n'
            '  // "A person counts as an adult from their 18th birthday."\n'
            '  test("[AC-2] an adult at 18", async () => {\n'
            '    expect(1).toBe(1);\n'
            '  });\n'
            '});\n')
    (tmp_path / "a.spec.ts").write_text(text)

    [found] = step.tests_added(tmp_path, "a.spec.ts")

    first, last = found.lines
    assert text.splitlines()[first].strip().startswith('// "A person') and text.splitlines()[last] == "  });"


def test_a_quote_at_the_head_of_a_file_holds_each_of_its_tests(tmp_path):
    """Seen in an offline trial: the writer quoted the contract and the brief, word for word and wrapped over lines,
    in the module docstring of the file it added, not beside each test."""
    (tmp_path / "test_adults.py").write_text(
        '"""Held to the brief, word for word:\n\n    "A person counts as an adult\n     from their 18th birthday."\n"""\n'
        "from calc.rules import is_adult\n\n\n"
        "def test_ac2_adult_at_18():\n    assert is_adult(18)\n\n\n"
        "def test_ac2_child_at_17():\n    assert not is_adult(17)\n")

    found = step.tests_added(tmp_path, "test_adults.py")

    assert [bool(step.quoted(test.text, step.sources(BRIEF))) for test in found] == [True, True]


BANNED = ("task", "tasks", "to-do", "todo", "button", "click", "checkbox")


def test_the_writer_is_told_to_add_quoted_tests_only_in_plain_words():
    import re

    text = step.request_text(1, [{"file": "calc/calc/rules.py", "line": 6, "column": 15, "original": ">=",
                                  "replacement": "<", "text": "    return age >= 18"}],
                             brief="", contract=[], criteria=[], suite_files=["calc/acceptance/test_rules.py"])

    assert "Add new test files only" in text and "quotes, word for word" in text
    assert "`calc/calc/rules.py` line 6: `>=` made `<`" in text
    assert not [word for word in BANNED if re.search(rf"(?<![\w-]){re.escape(word)}(?![\w-])", text, re.I)]


def test_the_offline_step_strengthens_copies_and_leaves_the_stored_product_as_it_was(workspace, monkeypatch,
                                                                                      tmp_path_factory):
    import importlib.util
    import json
    from pathlib import Path

    from app.stacks import scaffold

    monkeypatch.setattr(scaffold, "sandbox_runner", lambda root: _runner_in(Path(root)))  # the sandbox, stubbed
    script = Path(__file__).resolve().parents[1] / "scripts" / "bench" / "strengthen_offline.py"
    spec = importlib.util.spec_from_file_location("strengthen_offline", script)
    offline = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(offline)
    monkeypatch.setattr(offline, "_the_writer", lambda copy: lambda text, round_: (copy / "calc" / ADDED).write_text(HOLDS))
    stored = {p.relative_to(workspace): p.read_bytes() for p in workspace.rglob("*") if p.is_file()}
    io = tmp_path_factory.mktemp("io")
    (io / "brief.md").write_text(BRIEF)

    offline.main([str(workspace), str(io / "brief.md"), str(io / "result.json")])

    result = json.loads((io / "result.json").read_text())
    assert (result["step"]["kept"], result["step"]["score_before"], result["step"]["score_after"]) == (1, 0.0, 1.0)
    assert {p.relative_to(workspace): p.read_bytes() for p in workspace.rglob("*") if p.is_file()} == stored
    assert not list(workspace.parent.glob(f".strengthen-*-{workspace.name}-*"))


def test_the_stage_strengthens_the_suite_then_hands_on_to_the_release(workspace, monkeypatch):
    from pathlib import Path
    from types import SimpleNamespace

    from app.agents import specialists
    from app.graph import suite_strengthened, workflow
    from app.stacks import scaffold

    monkeypatch.setattr(scaffold, "sandbox_runner", lambda root: _runner_in(Path(root)))  # the sandbox, stubbed
    monkeypatch.setattr(specialists, "create_specialist_agent", lambda *a, **k: object())

    def the_writer(state, config, *, stage_name, agent, initial_request, output_key, next_stage):  # the model's edge
        (workspace / "calc" / ADDED).write_text(HOLDS)
        return {output_key: SimpleNamespace(blockers=[]), "pending_decision": None}

    monkeypatch.setattr(workflow, "_run_gated_agent", the_writer)
    suite.run(workspace, runner=_runner_in(workspace))  # the measurement the release would read: green
    state = {"repository": SimpleNamespace(root_path=str(workspace)), "document": SimpleNamespace(text=BRIEF),
             "stage": "release"}
    ctx = SimpleNamespace(model=None, judgement_model=None, checkpointer=None, repo_root=str(workspace),
                          allow_subdirectories=True)

    update = suite_strengthened.strengthen_locked_suite_node(state, {"configurable": {"thread_id": "t"}}, ctx)

    assert update["stage"] == "release"
    assert mutation.what_the_suite_does_not_notice(workspace, run=_run(workspace)) == []
    assert suite_strengthened.wanted(state) is False


def test_a_strengthening_that_keeps_tests_is_read_as_the_switch_firing(workspace, monkeypatch, tmp_path_factory):
    """Measured on a sealed shakedown run: the step kept 2 added tests, and the run's switch record still read
    `LOCKED_SUITE_STRENGTHENED_BEFORE_LOCK` as never fired - its transcript record was never written. An arm that
    reads as never acting is judged on nothing in the frozen week."""
    import json

    from app.observability import transcript
    from app.observability.switch_firing import fired

    data = tmp_path_factory.mktemp("data")
    monkeypatch.setenv("DATA_DIR", str(data))
    monkeypatch.setenv("RUN_TRANSCRIPT", "true")
    ask, _ = _writes(workspace, HOLDS)

    with transcript.asked_for("strengthen_locked_suite", "run-strengthened"):
        step.strengthen(workspace, brief=BRIEF, ask=ask, run=_run(workspace))

    path = data / "transcripts" / "run-strengthened.jsonl"
    records = [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []
    assert "LOCKED_SUITE_STRENGTHENED_BEFORE_LOCK" in fired(records)


def test_a_strengthening_that_keeps_nothing_is_not_read_as_the_switch_firing(workspace, monkeypatch, tmp_path_factory):
    """Measured on the shakedown: a suite that already noticed every change got no test added, and the run's switch
    record still listed the arm as fired. Fired means it changed the suite; a step that added nothing only reached it."""
    import json

    from app.observability import transcript
    from app.observability.switch_firing import fired

    data = tmp_path_factory.mktemp("data")
    monkeypatch.setenv("DATA_DIR", str(data))
    monkeypatch.setenv("RUN_TRANSCRIPT", "true")
    ask, _ = _writes(workspace)  # the writer writes nothing in every round

    with transcript.asked_for("strengthen_locked_suite", "run-nothing-kept"):
        record = step.strengthen(workspace, brief=BRIEF, ask=ask, run=_run(workspace))

    path = data / "transcripts" / "run-nothing-kept.jsonl"
    records = [json.loads(line) for line in path.read_text().splitlines()] if path.is_file() else []
    assert record["kept"] == 0
    assert any(one.get("kind") == "suite_strengthened" for one in records)
    assert "LOCKED_SUITE_STRENGTHENED_BEFORE_LOCK" not in fired(records)
