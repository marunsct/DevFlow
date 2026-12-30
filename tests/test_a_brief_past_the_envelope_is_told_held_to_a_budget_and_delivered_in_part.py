"""A brief past the measured envelope is told so, a run is held to a whole-run budget, and a run that stops after
accepted sprints delivers what they proved (launch plan L3).

Measured in the launch reviews of 2026-12-02: the medium brief (17 criteria, accounts, a page, a database server, no
interface section) got no notice before its runs - `support_matrix` read only the language and the model's tier - and
failed 5 of 5, each after one to two days; one ran 257 active minutes in its third sprint with no whole-run bound. Two
of them ended "failed" after accepted sprints (two sprints and 9 of 13 criteria passing; 4 of 17 proven), and the
person received nothing: the last accepted sprint's commit existed, but nothing offered it or said what it proved.
"""
from __future__ import annotations

import asyncio
import io
import json
import re
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.graph import partial_delivery, run_fit, terminal_state

ROOT = Path(__file__).resolve().parents[1]
MEDIUM = (ROOT / "tests" / "brief_medium.md").read_text()
NOTES_API = (ROOT / "benchmarks" / "notes-api" / "brief.md").read_text()
TASKS_API = (ROOT / "benchmarks" / "tasks-api" / "brief.md").read_text()
BANNED = re.compile(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
NOTICE = "This brief is larger than the measured envelope; expect a partial delivery"


def _brief(criteria: int, *, interface: bool = True) -> str:
    listed = "".join(f"- The service keeps record number {n} when asked\n" for n in range(1, criteria + 1))
    section = "\n## Interface\nJSON over HTTP: `GET /records` answers 200 with the records.\n" if interface else ""
    return f"# Records\n\n## Requirements\n{listed}{section}\n## Technical Constraints\n- Python\n"


# --- The fit at intake ---------------------------------------------------------------------------------------------

def test_the_medium_brief_is_red_with_the_notice_and_its_reasons():
    fit = run_fit.assess(MEDIUM, tier="standard")

    assert fit["verdict"] == "red" and fit["budget_minutes"] == 480
    assert NOTICE in fit["notice"]
    assert any("interface section" in r for r in fit["reasons"])
    assert any("PostgreSQL" in r for r in fit["reasons"])
    assert any("accounts" in r for r in fit["reasons"])


@pytest.mark.parametrize("brief", [NOTES_API, TASKS_API], ids=["notes-api", "tasks-api"])
def test_a_measured_small_brief_is_green_with_no_notice(brief):
    fit = run_fit.assess(brief, tier="standard")

    assert (fit["verdict"], fit["budget_minutes"], fit["notice"], fit["reasons"]) == ("green", 240, "", [])


def test_a_brief_that_says_it_needs_no_accounts_is_not_read_as_asking_for_them():
    brief = TASKS_API.replace("Python", "Python\n- A page in the browser shows the list") + "\n2. **No authentication required**\n"
    brief = re.sub(r"(?im)^.*(sign|password|token|account).*$", "", brief)

    assert run_fit.assess(brief, tier="standard")["measures"]["page_service_accounts"] is False


@pytest.mark.parametrize("criteria, interface, verdict", [
    (21, True, "green"), (22, True, "amber"), (30, True, "amber"), (31, True, "red"), (10, False, "amber"),
    (25, False, "red"),
])
def test_the_criteria_count_and_the_interface_section_place_a_brief_in_the_envelope(criteria, interface, verdict):
    assert run_fit.assess(_brief(criteria, interface=interface), tier="standard")["verdict"] == verdict


@pytest.mark.parametrize("sprints, verdict, budget", [(2, "green", 240), (3, "amber", 360), (4, "red", 480)])
def test_the_sprints_the_plan_has_move_the_fit_and_its_budget(sprints, verdict, budget):
    fit = run_fit.with_the_plan(run_fit.assess(NOTES_API, tier="standard"), sprints)

    assert (fit["verdict"], fit["budget_minutes"]) == (verdict, budget)


def test_the_run_s_first_message_is_the_notice_for_a_red_brief():
    from app.server.runner import WorkflowRunner

    published = []

    class Bus:
        async def next_sequence(self, run_id):  # noqa: ARG002
            return 1

        async def publish(self, run_id, event):  # noqa: ARG002
            published.append(event)

    fit = asyncio.run(WorkflowRunner._say_how_the_brief_fits(
        SimpleNamespace(event_bus=Bus()), SimpleNamespace(run_id="r", current_stage=""), SimpleNamespace(text=MEDIUM)))

    assert fit["verdict"] == "red"
    assert len(published) == 1 and NOTICE in published[0].message
    assert published[0].metadata["kind"] == "run_fit"


def test_the_preview_shows_the_fit_before_the_run_starts(client):
    medium = client.post("/api/runs/preview", json={"brief": MEDIUM}).json()
    small = client.post("/api/runs/preview", json={"brief": NOTES_API}).json()

    assert medium["fit"]["verdict"] == "red" and NOTICE in medium["fit"]["notice"]
    assert small["fit"]["verdict"] == "green" and small["fit"]["budget_minutes"] == 240


def test_a_red_brief_stops_before_any_work_only_with_fit_check_blocks_on(monkeypatch, tmp_path):
    from app.graph.nodes.planning import product_manager_node

    state = {"document": SimpleNamespace(text=MEDIUM), "repository": SimpleNamespace(root_path=str(tmp_path)),
             "fit": run_fit.assess(MEDIUM, tier="standard"), "stage": "product_manager"}
    monkeypatch.setenv("FIT_CHECK_BLOCKS", "on")

    update = product_manager_node(state, {"configurable": {"thread_id": "t"}}, SimpleNamespace())

    assert update["stage"] == "failed"
    assert "outside the measured envelope" in update["error"] and NOTICE in update["error"]


def test_with_fit_check_blocks_off_a_red_brief_is_not_stopped():
    state = {"document": SimpleNamespace(text=MEDIUM), "fit": run_fit.assess(MEDIUM, tier="standard")}

    assert run_fit.blocks(state) == ""


# --- The whole-run budget at a sprint boundary ---------------------------------------------------------------------

@pytest.fixture
def transcript(monkeypatch, tmp_path):
    """Write this run's transcript from (minutes before now, stage, kind) entries."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr("app.observability.transcript._run_id_from_config", lambda: "r")
    (tmp_path / "data" / "transcripts").mkdir(parents=True)

    def written(entries) -> None:
        now = datetime.now(timezone.utc)
        lines = [json.dumps({"at": (now - timedelta(minutes=ago)).isoformat(), "run_id": "r", "stage": stage,
                             "kind": kind}) for ago, stage, kind in entries]
        (tmp_path / "data" / "transcripts" / "r.jsonl").write_text("\n".join(lines) + "\n")

    return written


def _worked(minutes: int, *, since: int = 0) -> list[tuple[int, str, str]]:
    """A run that worked for `minutes` active minutes, ending `since` minutes ago, a model call every ten."""
    return [(since + minutes - step, "specialist_backend_0", "model_response") for step in range(0, minutes + 1, 10)]


def _a_sprint_accepted(root: Path, **extra):
    plan = SimpleNamespace(sprints=[SimpleNamespace(criteria=[f"AC-{n}"], goal=f"Part {n}", in_scope=[])
                                    for n in (1, 2, 3)])
    return {"repository": SimpleNamespace(root_path=str(root)), "document": SimpleNamespace(text=NOTES_API),
            "sprint_plan": plan, "current_sprint_index": 0, "stage": "sprint_advance",
            "fit": run_fit.assess(NOTES_API, tier="standard"), **extra}


def test_past_its_budget_a_run_starts_no_further_sprint_and_ends_not_deliverable_for_its_budget(tmp_path, transcript):
    from app.graph.nodes.closing import sprint_advance_node

    transcript(_worked(400))
    update = sprint_advance_node(_a_sprint_accepted(tmp_path), {"configurable": {"thread_id": "t"}})

    assert update["stage"] == "failed"
    assert update["error"].startswith("Not deliverable (budget)") and "Sprint 2 of 3 was not started" in update["error"]
    assert update["run_budget_stop"]["next_stage"] == "technical_lead"
    assert update["sprint_attempts"][-1]["status"] == "Completed"


def test_inside_its_budget_the_next_sprint_starts(tmp_path, transcript):
    from app.graph.nodes.closing import sprint_advance_node

    transcript(_worked(200))
    update = sprint_advance_node(_a_sprint_accepted(tmp_path), {"configurable": {"thread_id": "t"}})

    assert update["stage"] == "technical_lead" and update["current_sprint_index"] == 1
    assert "run_budget_stop" not in update


def test_paused_and_resumed_time_is_not_the_run_s(tmp_path, transcript):
    from app.graph.nodes.closing import sprint_advance_node

    # 200 active minutes before a three-hour pause, a resume, and 30 minutes since: 230, inside 240.
    transcript([*_worked(200, since=240), (30, "technical_lead", "resumed"), *_worked(30)])
    update = sprint_advance_node(_a_sprint_accepted(tmp_path), {"configurable": {"thread_id": "t"}})

    assert update["stage"] == "technical_lead"


def test_a_run_a_person_resumed_after_its_budget_stop_is_not_stopped_again(tmp_path, transcript):
    from app.graph.nodes.closing import sprint_advance_node

    transcript(_worked(400))
    state = _a_sprint_accepted(tmp_path, run_budget_stop={"minutes": 250.0, "budget_minutes": 240.0})
    update = sprint_advance_node(state, {"configurable": {"thread_id": "t"}})

    assert update["stage"] == "technical_lead"


def test_a_failed_run_stopped_at_its_budget_has_that_verdict():
    from app.server import runs

    shown = runs._the_verdict(SimpleNamespace(status="failed", completion_gaps=[]), {"run_budget_stop": {"why": "x"}})

    assert shown["verdict"] == "not_deliverable_budget"


# --- Partial delivery ----------------------------------------------------------------------------------------------

@pytest.fixture
def two_sprints_accepted(tmp_path):
    """A workspace whose first two sprints were accepted and committed, and a third that broke a file after."""
    from app.tools.version_control import commit_milestone, initialise_repository

    initialise_repository(tmp_path)
    (tmp_path / "app.py").write_text("print('part one')\n")
    commit_milestone(tmp_path, sprint=1, goal="Part 1")
    (tmp_path / "app.py").write_text("print('part two')\n")
    commit_milestone(tmp_path, sprint=2, goal="Part 2")
    (tmp_path / "app.py").write_text("broken(\n")
    (tmp_path / "half_done.py").write_text("x = 1\n")
    attempts = [{"sprint_index": 0, "status": "Completed", "deferred": [], "scope_cuts": []},
                {"sprint_index": 1, "status": "Completed", "deferred": [], "scope_cuts": [{"id": "AC-3", "why": "x"}]},
                {"sprint_index": 2, "status": "Failed"}]
    plan = SimpleNamespace(sprints=[SimpleNamespace(criteria=["AC-1", "AC-2"]), SimpleNamespace(criteria=["AC-3", "AC-4"]),
                                    SimpleNamespace(criteria=["AC-5"])])
    document = SimpleNamespace(text="# Items\n## Requirements\n" + "".join(f"- Behaviour {n}\n" for n in range(1, 6)))
    return {"repository": SimpleNamespace(root_path=str(tmp_path)), "document": document, "sprint_plan": plan,
            "sprint_attempts": attempts, "current_sprint_index": 2, "fit": run_fit.assess(MEDIUM, tier="standard"),
            "error": "The escalation limit was reached."}


def test_a_failed_run_after_accepted_sprints_names_what_they_proved_and_the_notice(two_sprints_accepted):
    from app.graph.nodes.closing import failed_node

    update = failed_node(two_sprints_accepted, {"configurable": {"thread_id": "t"}})

    partial = update["partial_delivery"]
    assert partial["accepted_sprints"] == [1, 2] and partial["tag"] == "sprint-2" and partial["commit"]
    assert partial["proven"] == ["AC-1", "AC-2", "AC-4"] and partial["not_proven"] == ["AC-3", "AC-5"]
    assert update["error"].startswith("The escalation limit was reached.")
    assert "PARTIAL DELIVERY: 3 of 5 criteria proven" in update["error"] and NOTICE in update["error"]


def test_a_failed_run_with_no_accepted_sprint_delivers_nothing_in_part(two_sprints_accepted):
    from app.graph.nodes.closing import failed_node

    state = {**two_sprints_accepted, "sprint_attempts": [{"sprint_index": 0, "status": "Failed"}]}
    update = failed_node(state, {"configurable": {"thread_id": "t"}})

    assert "partial_delivery" not in update and "PARTIAL" not in update.get("error", "")


def test_the_download_of_a_partial_delivery_is_the_last_accepted_sprint_with_the_partial_marker(two_sprints_accepted):
    from app.graph.nodes.closing import failed_node
    from app.sprint import product_archive

    root = Path(two_sprints_accepted["repository"].root_path)
    update = failed_node(two_sprints_accepted, {"configurable": {"thread_id": "t"}})
    terminal_state.mark(root, status="failed", reason=update["error"], fit=update["fit"],
                        partial=update["partial_delivery"])

    holds = product_archive.what_it_holds(root, finished=False)
    archive = zipfile.ZipFile(io.BytesIO(product_archive.build(root, "run-x", at_commit=holds["commit"])))

    assert (holds["version"], holds["criteria_passed"], holds["criteria_total"]) == ("accepted", 3, 5)
    assert archive.read("run-x/app.py").decode() == "print('part two')\n"
    assert "run-x/half_done.py" not in archive.namelist()
    handover = archive.read("run-x/HANDOVER.md").decode()
    assert "## PARTIAL DELIVERY" in handover and "last accepted sprint" in handover
    assert "Not proven:" in handover and "- AC-5" in handover and NOTICE in handover


def test_every_new_line_a_person_reads_avoids_the_banned_words(two_sprints_accepted):
    from app.graph.nodes.closing import failed_node

    fit = run_fit.assess(MEDIUM, tier="standard")
    partial = failed_node(two_sprints_accepted, {"configurable": {"thread_id": "t"}})["partial_delivery"]
    lines = [run_fit.NOTICE, run_fit.BLOCKED_SAID, run_fit.BUDGET_SAID, run_fit.opening_line(fit),
             run_fit.opening_line(run_fit.assess(_brief(25), tier="standard")), partial_delivery.said(partial),
             *run_fit.with_the_plan(fit, 5)["reasons"]]

    assert all(line and not BANNED.search(line) for line in lines)


def test_a_resume_after_a_budget_stop_starts_the_next_sprint_where_it_starts(tmp_path, transcript, monkeypatch):
    """Where the suite is written a sprint at a time a sprint starts at its own tests, not at its lead."""
    from langgraph.checkpoint.memory import MemorySaver

    from app.graph import acceptance_nodes
    from app.graph.checkpointing import build_serializer
    from app.graph.workflow import build_workflow_graph, resume_failed_run

    from app.agents.scrum_master import SprintDefinition, SprintPlanOutput
    from app.documents import DocumentContent
    from app.state import RepositoryContext

    monkeypatch.setattr(acceptance_nodes, "before_the_lead", lambda state: "sprint_acceptance")
    transcript(_worked(400))
    graph = build_workflow_graph(model="fake-model", checkpointer=MemorySaver(serde=build_serializer()))
    state = _a_sprint_accepted(
        tmp_path,
        repository=RepositoryContext(root_path=str(tmp_path), branch="main", commit="abc", status="clean"),
        document=DocumentContent(source_path="brief.md", source_type="markdown", text=NOTES_API, truncated=False),
        sprint_plan=SprintPlanOutput(sprints=[SprintDefinition(goal=f"Part {n}", user_value="v", criteria=[f"AC-{n}"])
                                              for n in (1, 2, 3)]))
    stopped = graph.invoke(state, {"configurable": {"thread_id": "t"}})

    class Resumed:
        """The compiled graph, with the resumed invoke read back instead of run (it would call the model)."""

        def __getattr__(self, name):
            return getattr(graph, name)

        def invoke(self, value, config):  # noqa: ARG002
            return graph.get_state(config).values

    resumed = resume_failed_run(Resumed(), "t")

    assert stopped["stage"] == "failed" and stopped["run_budget_stop"]["next_stage"] == "sprint_acceptance"
    assert resumed["stage"] == "sprint_acceptance" and resumed["current_sprint_index"] == 1


# --- the best attempt when it holds what the accepted sprint passed (LF.2401) ---------------------------------------

ACCEPTED_PASSED = ["[AC-1] one", "[AC-2] two", "[AC-4] four"]


def _a_best_attempt(state, passing: list[str]) -> str:
    """Sprint 2's passes kept as it was accepted, and a best attempt of sprint 3 passing `passing`; its commit."""
    from app import ci
    from app.graph import accepted_sprints, best_attempt

    root = Path(state["repository"].root_path)
    (root / "app.py").write_text("print('part three, nearly')\n")
    commit = ci.commit(root, "Best attempt so far")
    (root / "app.py").write_text("broken(\n")
    (root / ".harness").mkdir(exist_ok=True)
    (root / accepted_sprints.FILE).write_text(json.dumps({"2": {"passed": ACCEPTED_PASSED, "commit": "x"}}))
    (root / best_attempt._FILE).write_text(json.dumps({  # noqa: SLF001 - the record as `note` writes it
        "passed": len(passing), "tests": len(passing) + 1, "commit": commit, "passing": passing,
        "criteria": ["AC-1", "AC-2", "AC-4", "AC-5"]}))
    return commit


def test_a_stop_delivers_the_best_attempt_that_passes_every_test_the_accepted_sprint_passed(two_sprints_accepted):
    from app.graph.nodes.closing import failed_node
    from app.sprint import product_archive

    root = Path(two_sprints_accepted["repository"].root_path)
    best = _a_best_attempt(two_sprints_accepted, [*ACCEPTED_PASSED, "[AC-5] five"])

    update = failed_node(two_sprints_accepted, {"configurable": {"thread_id": "t"}})
    partial = update["partial_delivery"]
    terminal_state.mark(root, status="failed", reason=update["error"], fit=update["fit"], partial=partial)
    holds = product_archive.what_it_holds(root, finished=False)
    archive = zipfile.ZipFile(io.BytesIO(product_archive.build(root, "run-x", at_commit=holds["commit"])))

    assert (partial.get("version"), partial["commit"], partial["tag"]) == ("best", best, "")
    assert partial["proven"] == ["AC-1", "AC-2", "AC-4", "AC-5"] and partial["not_proven"] == ["AC-3"]
    assert "best attempt" in update["error"] and "passes every acceptance test sprint 2's" in update["error"]
    assert (holds["version"], holds["commit"], holds["tests_passed"]) == ("best", best, 4)
    assert archive.read("run-x/app.py").decode() == "print('part three, nearly')\n"
    handover = archive.read("run-x/HANDOVER.md").decode()
    assert "at its best attempt" in handover and "Proven by the accepted sprints and the best attempt:" in handover
    assert not BANNED.search(partial_delivery.said(partial))


def test_a_best_attempt_that_lost_one_accepted_test_is_not_delivered(two_sprints_accepted):
    from app.graph.nodes.closing import failed_node

    _a_best_attempt(two_sprints_accepted, ["[AC-1] one", "[AC-2] two", "[AC-5] five", "[AC-5] six"])

    partial = failed_node(two_sprints_accepted, {"configurable": {"thread_id": "t"}})["partial_delivery"]

    assert "version" not in partial and partial["tag"] == "sprint-2"
    assert partial["proven"] == ["AC-1", "AC-2", "AC-4"]
