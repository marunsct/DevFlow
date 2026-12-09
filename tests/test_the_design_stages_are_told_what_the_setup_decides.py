"""Whoever writes or judges the specification is told what the chosen setup has already decided.

Measured on several runs: the review ended on blocking findings about the harness's own files after six revisions each -
a kept start file given signal handlers, a file plan naming a unit runner the setup does not run, a tool added to run
the language. The setup's facts reached the architect's first request and the review, and not the three calls that
write the sections naming those things, nor any revision; and nobody was told the runner, the start or the entry's shape.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.checkpoint.memory import MemorySaver

from app.agents.architecture_reviewer import (
    ArchitectureReviewFinding,
    ArchitectureReviewOutput,
    build_architecture_review_request,
)
from app.agents.principal_architect import TechnicalSpecificationOutput
from app.agents.shared_facts import the_facts_section, what_the_setup_decides
from app.agents.stack_selector import StackSelectorOutput, TechnologyStack
from app.graph import workflow
from app.state import RepositoryContext
from app.stacks import pack_named
from app.stacks.packs import ALL_PACKS

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def _stack(**fields) -> StackSelectorOutput:
    base = dict(language="TypeScript", framework="Hono", frontend_framework="", database="SQLite",
                testing_framework="node:test, Playwright", product_kind="http_api", additional_tools=[])
    return StackSelectorOutput(technology_stack=TechnologyStack(**{**base, **fields}), rationale="As the brief asks.")


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setenv("HONO_NATIVE_TEST_RUNNER", "on")
    (tmp_path / ".project-directory").write_text("notes-api\n")
    (tmp_path / "notes-api").mkdir()
    return {
        "stack_selection": _stack(),
        "document": SimpleNamespace(text="Notes over HTTP."),
        "repository": RepositoryContext(root_path=str(tmp_path), branch="main", commit="abc", status="clean"),
        "product_intake": {"product_name": "Notes"},
        "tools_models": {"plan": "local"},
    }


def _what_the_setup_decides(told: str) -> None:
    assert "node:test for unit tests" in told and "Playwright" in told, "the runners"
    assert "`npm test`" in told and "`npm run test:acceptance`" in told, "the commands"
    assert "no other runner" in told, "nothing else is chosen"
    assert "`notes-api/src/app.ts`" in told and "`createApp`" in told, "the entry"
    assert "no arguments" in told, "how the entry is called"
    assert "no step, signature or behaviour inside" in told, "what the specification leaves alone"
    assert "exec node src/main.ts" in told, "the start"
    assert "no other way" in told, "the start is the only one"


def test_the_architect_is_told_the_runner_the_start_and_the_entry(state):
    told = workflow._the_scaffold_s_layout(state)
    _what_the_setup_decides(told)
    assert not BANNED.search(told)


def test_the_review_is_told_the_same(state):
    told = workflow._the_setup_for_the_review(state)
    _what_the_setup_decides(told)
    assert not BANNED.search(told)


def test_the_review_does_not_reopen_what_the_setup_decides():
    """Measured: told a file was kept, the review asked which side owned it, and offered to make it the product's."""
    text = build_architecture_review_request("spec", "/", "", environment="- Kept: `main`.")["messages"][0]["content"]
    rule = text.split("--- Technical specification")[0]
    assert "the setup decides" in rule and "minor" in rule and "never a choice between" in rule
    assert not BANNED.search(rule)


@pytest.mark.parametrize("pack", ALL_PACKS, ids=lambda pack: pack.name)
def test_every_pack_says_it_from_its_own_data(pack, tmp_path, monkeypatch):
    """No stack's words in the harness: each pack's line is its own, with its own runner and nothing of another's."""
    from app.agents.shared_facts import layout_facts

    with patch("app.stacks.choose_pack", return_value=pack):
        (tmp_path / ".project-directory").write_text("demo\n")
        told = workflow._the_setup_for_the_review({
            "stack_selection": _stack(), "document": SimpleNamespace(text=""),
            "repository": SimpleNamespace(root_path=str(tmp_path)),
        })
    assert pack.stack["testing_framework"] in told
    assert "{{" not in told
    assert ("`createApp`" in told) == ("createApp" in str(dict(pack.required_exports)))
    # 1,300 since the setup's starter files and runtime dependencies were added (a review blocked on "missing wsgi.py"
    # and "gunicorn not declared" that the setup had written); the largest pack measured 1,211. 1,400 since the Rust
    # pack names how its unit tests call the app (deep review 2026-11-18: three Rust specifications planned tests on a
    # test client axum does not have); it measured about 1,350. 1,600 since it says sqlx's compile-time query macros
    # need a database at build time (a Rust run never built on them); it measured about 1,510. 1,750 since it names
    # axum 0.8's body limit and extractor forms (a Rust specification named a `tower::Limit` that does not exist); it
    # measured about 1,690. 2,000 since it says how a rusqlite pragma is set (a Rust specification decided
    # `conn.execute("PRAGMA journal_mode=WAL")`, and every request failed at run time); it measured about 1,890. 2,400
    # since a service's setup states the test server's contract (LF.2109: two medium runs locked a limit the suite
    # could not meet), about 430 characters; it measures about 2,330.
    assert len(told) - len("\n".join(layout_facts(pack, "demo", "demo"))) < 2_400


def test_the_builders_requests_do_not_grow(state, monkeypatch):
    """These are for the stages writing the design: a builder has the pack's guide already."""
    from app.stacks import contract

    monkeypatch.setenv("SHARED_FACTS", "on")
    root = state["repository"].root_path
    with patch.object(contract, "read", return_value={"pack": "node-hono-native-api", "project": "notes-api"}):
        section = the_facts_section(root, built=False)
    assert "Kept by the harness" in section and "no other runner" not in section


class _Writer(BaseChatModel):
    """The deployment's own model, as a run with no judgement model named has: answers any section it is asked for."""

    asked: list = []

    @property
    def _llm_type(self) -> str:
        return "stand-in"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        text = str(messages[-1].content)
        self.asked.append(text)
        if '{"sections"' in text:
            answer = {"sections": ["testing"]}
        else:
            names = re.search(r"Its keys are exactly: ([^.]+)\.", text).group(1).split(", ")
            answer = {name: ["written"] for name in names}
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=json.dumps(answer)))])


CORE = TechnicalSpecificationOutput(
    product_scope="Notes.", component_boundaries=["c"], api_and_event_contracts=["a"], file_plan=["notes-api/src/app.ts: routes"],
    data_flows=[], decisions=[],
)


def _the_stage_runs(state, *, fast: bool):
    """The architect's node as a run reaches it, with no judgement model named. What each model and agent was asked."""
    writer = _Writer()
    writer.asked = []
    agent_requests: list[str] = []

    def gated(_state, _config, *, initial_request, output_key, **_kwargs):
        agent_requests.append(initial_request["messages"][-1]["content"])
        return {output_key: CORE, "stage": "architecture_review"}

    with patch("app.models.build_default_chat_model", return_value=writer), \
         patch("app.graph.workflow.create_principal_architect_agent", return_value=MagicMock()), \
         patch("app.agents.research_brief.research_notes", return_value=""), \
         patch("app.graph.workflow._fast_delivery", return_value=fast), \
         patch("app.graph.workflow._run_gated_agent", side_effect=gated):
        graph = workflow.build_workflow_graph(checkpointer=MemorySaver(), repo_root=state["repository"].root_path)
        graph.nodes["principal_architect"].bound.invoke(state, {"configurable": {"thread_id": "t", "run_id": "r"}})
    return writer.asked, agent_requests


def _sent_back(state) -> dict:
    review = ArchitectureReviewOutput(status="changes_required", findings=[ArchitectureReviewFinding(
        severity="major", description="The testing section is thin.", evidence="testing", required_remediation="More.")])
    return {**state, "technical_specification": CORE, "architecture_review": review,
            "architecture_revision_count": 1, "architecture_review_applied": 0}


def test_the_calls_that_write_the_sections_are_told_it(state):
    """The file plan's core is the architect's; the testing, configuration and deployment sections are these calls'."""
    asked, _ = _the_stage_runs(state, fast=True)
    parts = [text for text in asked if text.startswith("These are sections")]
    assert len(parts) == 3
    for part in parts:
        assert "Kept by the harness" in part
        _what_the_setup_decides(part)


def test_a_revision_made_in_place_is_told_it(state):
    asked, _ = _the_stage_runs(_sent_back(state), fast=True)
    rewrites = [text for text in asked if "--- The sections to rewrite" in text]
    assert rewrites, "the revision ran in place"
    for rewrite in rewrites:
        assert "Kept by the harness" in rewrite
        _what_the_setup_decides(rewrite)


def test_a_revision_by_the_architect_itself_is_told_it(state):
    _, requests = _the_stage_runs(_sent_back(state), fast=False)
    assert len(requests) == 1
    assert "Kept by the harness" in requests[0]
    _what_the_setup_decides(requests[0])


def test_the_module_system_the_setup_s_manifest_declares_is_named():
    """Measured on one run: the first design review blocked a specification for not saying how Node loads ES modules,
    while the setup's own `package.json` already declared `"type": "module"`."""
    lines = what_the_setup_decides(pack_named("browser-javascript"), "todo", None)
    said = next(line for line in lines if "package.json" in line and "module" in line)
    assert '"type": "module"' in said and "ES modules" in said
    assert not [line for line in what_the_setup_decides(pack_named("python-http-api"), "notes", "notes")
                if '"type"' in line]


def test_the_rust_specification_is_told_app_returns_a_plain_router():
    """Measured on one Rust run: the specification gave `pub fn build_router() -> Router<AppState>`, which
    `axum::serve` cannot serve. Two sprint attempts built to it and the technical lead re-planned to it - adding a
    dependency that could not help - while every builder's guide said a plain `Router`. Only the builders had the
    pack's guide."""
    said = " ".join(what_the_setup_decides(pack_named("rust-axum-api"), "notes-api", "notes_api"))
    assert "`pub fn app() -> Router`" in said
    assert "Never `Router<AppState>`" in said and ".with_state(state)" in said
    assert "never apply state themselves" in said  # the caller applying it was the specification's way round it
    assert not BANNED.search(said)
    assert not any("Never `Router<AppState>`" in line
                   for line in what_the_setup_decides(pack_named("go-http-api"), "notes-api", "notes-api"))


def test_a_python_service_s_starter_files_and_dependencies_are_named_as_written_when_the_build_starts():
    """Measured on one run: the design review blocked on "missing wsgi.py" and "gunicorn not declared"; the setup had
    written `wsgi.py` and a requirements file declaring gunicorn, but the review was told only of the kept files, and
    the specification went back twice and escalated. Measured on two more: told the setup "has already written" its
    starter files, the architect read them before the setup had run and was told no such file exists yet."""
    said = "\n".join(what_the_setup_decides(pack_named("python-flask-api"), "notes-api", "notes_api"))
    assert "`notes-api/notes_api/wsgi.py`" in said and "`notes-api/requirements.txt`" in said
    assert "`gunicorn>=23`" in said and "`flask>=3.1`" in said
    assert "pytest" not in said.split("runtime dependencies")[1]  # the development manifest is not runtime
    assert "`notes-api/start.sh`" not in said.split("The setup writes")[1].split(": none")[0]  # kept: said elsewhere
    line = next(x for x in said.splitlines() if "`notes-api/requirements.txt`" in x)
    assert "already" not in line
    assert "when the build starts" in line and "not on disk" in line
    assert not BANNED.search(line)


def test_a_node_service_s_manifest_dependencies_are_named():
    said = "\n".join(what_the_setup_decides(pack_named("node-hono-native-api"), "notes-api", None))
    assert "`hono`" in said and "`notes-api/package.json`" in said
    page = "\n".join(what_the_setup_decides(pack_named("browser-react"), "app", None))
    assert not BANNED.search(page.split("The setup writes")[1])


TEXTKIT_BRIEF = "# Text toolkit\nA small library, used as `import textkit`.\n"


def test_the_design_is_told_the_package_the_brief_names_over_the_directory_s(tmp_path, monkeypatch):
    """Measured on one run: the brief said `import textkit`; the stages were told the setup writes
    `text_toolkit_library/__init__.py` (named from the directory) while the setup wrote `textkit/`. The design review
    called the plan contradictory, the design was escalated, and two rulings sided with the path that was never made."""
    from app.stacks import the_python_package

    assert the_python_package("text-toolkit-library", TEXTKIT_BRIEF) == "textkit"
    assert the_python_package("text-toolkit-library", "# no module named") == "text_toolkit_library"

    (tmp_path / ".project-directory").write_text("text-toolkit-library\n")
    monkeypatch.setattr("app.tools.repository.pinned_project_directory", lambda root: "text-toolkit-library")
    state = {
        "stack_selection": SimpleNamespace(technology_stack=SimpleNamespace(language="Python", framework="",
                                                                            product_kind="library")),
        "document": SimpleNamespace(text=TEXTKIT_BRIEF),
        "repository": SimpleNamespace(root_path=str(tmp_path)),
    }
    facts = "\n".join(workflow._the_scaffold_s_facts(state))
    assert "textkit/" in facts and "text_toolkit_library" not in facts
