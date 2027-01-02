"""A brief built in parts runs its first part, seeds each later part from the last, and says which parts were
delivered (LF.2119, LF.2120; behind `MEDIUM_BRIEF_AS_CHAINED_PARTS`, review 2026-12-09 item 7).

With the switch on, a red brief is cut at intake and the run builds the first part: its brief, its (green) fit and the
plan of the parts. A later part starts from the previous part's delivered product, so that product's green tests are
its regression baseline (the seeded-run contract), and the handover page lists every part with how it ended - a chain
that stops part way says which parts the person has. With the switch off nothing changes.
"""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.graph import chained_parts, run_fit, terminal_state
from chained_briefs import BRIEF, FREEZES, PAGE, RECORDS, answering, never_asked, reply

BANNED = re.compile(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
MEDIUM = (Path(__file__).resolve().parent / "brief_medium.md").read_text()


@pytest.fixture(autouse=True)
def a_measured_model(monkeypatch, tmp_path):
    """The configured model with a measured tier, and this test's own transcripts."""
    monkeypatch.setattr("app.stacks.support_matrix.the_model_and_its_tier", lambda: ("a-model", "standard"))
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))


@pytest.fixture
def switched_on(monkeypatch):
    monkeypatch.setenv("MEDIUM_BRIEF_AS_CHAINED_PARTS", "on")


def _state(root: Path, brief: str = BRIEF, **extra):
    from app.documents import DocumentContent

    document = DocumentContent(source_path="brief.md", source_type="markdown", text=brief, truncated=False)
    return {"document": document, "repository": SimpleNamespace(root_path=str(root)),
            "fit": run_fit.at_the_start(brief), "stage": "product_manager", **extra}


def _intake(state, ask, run_id: str = "run-a"):
    return chained_parts.at_intake(state, None, run_id=run_id, root=state["repository"].root_path, ask=ask)


# --- Intake ---------------------------------------------------------------------------------------------------------

def test_with_the_switch_off_a_red_brief_runs_whole_as_before(tmp_path):
    update = _intake(_state(tmp_path), answering(reply()))

    assert update == {}
    assert chained_parts.read(tmp_path) is None


def test_with_the_switch_on_a_red_brief_cut_runs_its_first_part_as_a_small_run(tmp_path, switched_on):
    update = _intake(_state(tmp_path), answering(reply()))

    assert update["document"].text.startswith("# Records\n")
    assert RECORDS in update["document"].text and PAGE not in update["document"].text
    assert update["fit"]["verdict"] == "green"
    kept = chained_parts.read(tmp_path)
    assert [part["title"] for part in kept["parts"]] == ["Records", "Records page"]
    assert [part["run_id"] for part in kept["parts"]] == ["run-a", ""]


def test_a_cut_refused_leaves_the_brief_whole_and_is_not_asked_again(tmp_path, switched_on):
    state = _state(tmp_path)
    refused = _intake(state, answering("no"))

    assert "document" not in refused and refused["chained_parts"]["why_not"]
    assert _intake({**state, **refused}, never_asked) == {}


def test_a_brief_inside_the_envelope_is_never_cut(tmp_path, switched_on):
    assert _intake(_state(tmp_path, brief=f"# Records\n\n{RECORDS}"), never_asked) == {}


def test_intake_again_on_a_cut_run_builds_its_part_without_asking_again(tmp_path, switched_on):
    """A stage entered again (a retry, a gate answered) reads the plan its workspace keeps."""
    _intake(_state(tmp_path), answering(reply()))

    again = _intake(_state(tmp_path), never_asked)

    assert again["chained_parts"]["this_part"] == 0 and RECORDS in again["document"].text


def test_a_red_brief_whose_cut_is_refused_is_still_stopped_by_the_fit_check(tmp_path, switched_on, monkeypatch):
    """The intake node: the cut comes first, and a brief left whole is held to the fit check as before."""
    from app.graph.nodes.planning import product_manager_node

    monkeypatch.setenv("FIT_CHECK_BLOCKS", "on")
    model = SimpleNamespace(invoke=lambda *args, **kwargs: SimpleNamespace(content="I would not cut it."))
    state = _state(tmp_path, brief=MEDIUM)

    update = product_manager_node(state, {"configurable": {"thread_id": "t"}}, SimpleNamespace(planning_model=model))

    assert update["stage"] == "failed" and "outside the measured envelope" in update["error"]
    assert update["chained_parts"]["why_not"]


def test_a_run_built_with_no_model_of_its_own_still_cuts_a_red_brief(tmp_path, switched_on, monkeypatch):
    """LF.2369: the worker builds a run's graph with no model, so intake had none to ask and every red brief ran whole
    with the switch on ("the cut was not answered"). The cut is asked of the default model every stage builds."""
    from app.graph.nodes import planning

    default = SimpleNamespace(invoke=lambda *args, **kwargs: SimpleNamespace(content=reply()))
    monkeypatch.setattr("app.models.build_default_chat_model", lambda *args, **kwargs: default)
    # The rest of intake writes the product document with a model; only the cut is under test.
    monkeypatch.setattr(planning, "_product_manager", lambda state, config, ctx: {})
    no_model = SimpleNamespace(planning_model=None, judgement_model=None, model=None)

    update = planning.product_manager_node(_state(tmp_path), {"configurable": {"thread_id": "t"}}, no_model)

    assert RECORDS in update["document"].text and PAGE not in update["document"].text
    assert [part["title"] for part in chained_parts.read(tmp_path)["parts"]] == ["Records", "Records page"]


# --- The next part ----------------------------------------------------------------------------------------------------

def _part_one_ended(root: Path, *, delivered: bool, partial: dict | None = None):
    _intake(_state(root), answering(reply()))
    return chained_parts.settle(root, "run-a", delivered=delivered, partial=partial, why="the escalation limit")


def test_after_the_first_part_is_delivered_the_next_starts_from_its_product_with_the_interface_it_froze(
        tmp_path, switched_on):
    plan = _part_one_ended(tmp_path, delivered=True)

    following = chained_parts.next_part(plan)

    assert (following["part"], following["of"]) == (2, 2)
    assert following["start"] == {"source": {"type": "run", "run_id": "run-a"}}
    assert PAGE in following["brief"] and FREEZES in following["brief"]
    assert run_fit.at_the_start(following["brief"])["verdict"] != "red"


@pytest.mark.parametrize("delivered, partial", [(False, {"accepted_sprints": [1]}), (False, None)],
                         ids=["a partial delivery", "not delivered"])
def test_no_part_starts_on_a_part_not_delivered_which_is_built_once_more(tmp_path, switched_on, delivered, partial):
    following = chained_parts.next_part(_part_one_ended(tmp_path, delivered=delivered, partial=partial))

    assert (following["part"], following["start"]) == (1, {}), "the same part, from nothing"


def test_the_next_part_is_a_seeded_run_whose_previous_product_is_held_as_its_baseline(tmp_path, switched_on,
                                                                                        monkeypatch):
    """The start body the API takes seeds the new workspace from the previous part's run (a change-request seed), so
    the regression contract applies to it; the plan rides into the new workspace naming the new run."""
    from app.acceptance import regression_contract
    from app.server.models import StartRunRequest
    from app.server.seeding import seed_workspace

    monkeypatch.setenv("CHANGE_REQUEST_RUNS", "on")
    monkeypatch.setenv("REGRESSION_CONTRACT", "on")  # built in on a host; the suite's environment sets it off
    first = tmp_path / "first"
    (first / "records").mkdir(parents=True)
    (first / "records" / "test_records.py").write_text("def test_a_record_is_kept():\n    assert True\n")
    plan = _part_one_ended(first, delivered=True)
    following = chained_parts.next_part(plan)
    second = tmp_path / "second"
    second.mkdir()

    body = StartRunRequest(**following["start"])
    seed_workspace(second, body.source, resolve_upload=lambda _: None, resolve_run=lambda run_id: first)
    chained_parts.started(second, following["plan"], following["part"], "run-b")

    assert (second / "records" / "test_records.py").is_file()
    assert regression_contract.applies(second)
    assert [part["run_id"] for part in chained_parts.read(second)["parts"]] == ["run-a", "run-b"]
    from app.documents import DocumentContent

    document = DocumentContent(source_path="b.md", source_type="markdown", text=following["brief"], truncated=False)
    on_the_part = chained_parts.at_intake(
        {"document": document, "repository": SimpleNamespace(root_path=str(second))}, None, run_id="run-b",
        root=second, ask=never_asked)
    assert on_the_part["chained_parts"]["this_part"] == 1 and "document" not in on_the_part


@pytest.fixture
def runner(run_store, redis_container, monkeypatch):
    from app.server.events import EventBus
    from app.server.redis_client import reset_clients
    from app.server.runner import WorkflowRunner

    reset_clients()
    monkeypatch.setenv("CHECKPOINTER_TYPE", "memory")
    return WorkflowRunner(EventBus(), run_store=run_store)


@pytest.mark.parametrize("stage, gaps, outcome", [
    ("complete", [], "delivered"),
    ("complete", ["No acceptance suite was locked; the milestone reviews were the only gate."], "not delivered"),
    ("failed", [], "not delivered"),
], ids=["released", "released with a gap that may mean breakage", "failed"])
async def test_a_part_s_run_ending_records_how_its_part_ended(runner, tmp_path, switched_on, stage, gaps, outcome):
    _intake(_state(tmp_path), answering(reply()))
    record = runner.register_run(run_id="run-a", thread_id="thread-a", document_names=["brief.md"],
                                 document_paths=["/tmp/brief.md"], owner="alice", tenant_id="acme")
    record.status, record.repo_root = "running", str(tmp_path)
    runner.run_store.save(record)

    await runner._handle_state(record, SimpleNamespace(invoke=lambda *_: None),
                               {"stage": stage, "completion_gaps": gaps,
                                "error": None if stage == "complete" else "The escalation limit was reached."}, {})

    assert chained_parts.read(tmp_path)["parts"][0]["outcome"] == outcome


# --- What the person is told ------------------------------------------------------------------------------------------

def test_the_handover_lists_every_part_and_says_the_brief_as_a_whole_is_not_delivered(tmp_path, switched_on):
    from app.handover.handover_document import write_for

    plan = _part_one_ended(tmp_path / "first", delivered=True)
    second = tmp_path / "second"
    second.mkdir()
    chained_parts.started(second, chained_parts.next_part(plan)["plan"], 2, "run-b")
    chained_parts.settle(second, "run-b", delivered=False, partial={"accepted_sprints": [1]},
                         why="The escalation limit was reached.")
    terminal_state.mark(second, status="failed", reason="The escalation limit was reached.")

    page = write_for(second)

    assert "## The brief in parts" in page and "1 of 2 parts delivered" in page
    assert "- Part 1, Records (run run-a): delivered" in page
    assert "- Part 2, Records page (run run-b): partial delivery: The escalation limit was reached." in page
    assert "The brief as a whole is not delivered" in page


def test_parts_never_started_say_why():
    plan = {"parts": [{"title": "A", "run_id": "run-a", "outcome": "not delivered", "why": "no answer"},
                      {"title": "B", "run_id": ""}, {"title": "C", "run_id": ""}]}

    lines = chained_parts.said(plan)

    assert "0 of 3 parts delivered" in lines[2]
    assert "- Part 2, B: not started: part 1 was not delivered, and each part is built on the one before it" in lines


def test_a_run_built_whole_has_no_parts_on_its_handover(tmp_path):
    from app.handover.handover_document import write_for

    terminal_state.mark(tmp_path, status="failed", reason="The escalation limit was reached.")

    assert "The brief in parts" not in write_for(tmp_path)


def test_every_line_a_person_or_a_model_reads_avoids_the_banned_words(tmp_path, switched_on):
    plan = _part_one_ended(tmp_path, delivered=True)
    lines = [chained_parts.CUT_SAID, chained_parts.next_part(plan)["brief"],
             *chained_parts.said({**plan, "parts": [*plan["parts"][:1], {"title": "B", "run_id": ""}]})]

    assert all(not BANNED.search(line) for line in lines)
