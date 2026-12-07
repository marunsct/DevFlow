"""A data file the product writes in its data directory is not a file a work order must be given, on any stack.

Measured on one run: the sprint's scope named `notes.json`, which the specification says the service reads from
DATA_DIR and writes there, and the plan was sent back for a file no work order can write. The rule then needed a
pack's data-directory variable, so a stack with no pack was sent back for its `notes.json` - ~35 resends since 11-01
(harness review HR2.P.6). A seed file the specification's file plan lists is still flagged.
"""
from __future__ import annotations

from types import SimpleNamespace

from app.agents.technical_lead import MilestonePlanOutput, SpecialistTask
from app.analysis import work_orders
from app.stacks import contract, pack_named

SPEC = "- Load Notes Flow: On startup, persistence.loadNotes(dataDir) reads notes.json from DATA_DIR."


def _project(tmp_path, spec=SPEC):
    contract.write(tmp_path, pack_named("node-hono-native-api"), "notes-api", "Notes")
    (tmp_path / "notes-api" / "src").mkdir(parents=True)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technical_specification.md").write_text(spec)
    return tmp_path


TASKS = [SimpleNamespace(files=["notes-api/src/app.ts"])]


def test_the_product_s_data_file_is_left_and_a_source_file_is_still_named(tmp_path):
    root = _project(tmp_path)
    scope = "Persist notes to notes.json and add src/persistence.ts for the store."
    named = work_orders._files_the_sprint_names_and_nobody_is_given(scope, TASKS, root, "notes-api")
    assert named == ["persistence.ts"]


def test_a_json_file_never_named_beside_the_data_directory_is_still_named(tmp_path):
    root = _project(tmp_path, spec="The service reads its settings from config.json at start.")
    named = work_orders._files_the_sprint_names_and_nobody_is_given("Write config.json.", TASKS, root, "notes-api")
    assert named == ["config.json"]


# --- a stack with no pack ----------------------------------------------------------------------------------------

PACK_LESS_SPEC = """# Technical specification

## File Plan
- notes/notes_api/app.py: the service
- notes/seed/fixtures.json: the seed records the product ships with

## Configuration
- variable: DATA_DIR; default: data/
"""


def _plan() -> MilestonePlanOutput:
    return MilestonePlanOutput(selected_sprint_goal="Notes", delegated_tasks=[SpecialistTask(
        specialist_role="backend", title="Service", task_description="Build it.", files=["notes/notes_api/app.py"],
        test_cases=["given a note, when added, then it is listed"])])


def _workspace(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technical_specification.md").write_text(PACK_LESS_SPEC)
    return tmp_path


def test_a_pack_less_scope_naming_the_data_file_gets_no_problem(tmp_path) -> None:
    root = _workspace(tmp_path)
    missing = work_orders._files_the_sprint_names_and_nobody_is_given(
        "The service writes notes.json under DATA_DIR and serves `app.py`.", _plan().delegated_tasks, root, "notes")
    assert "notes.json" not in missing


def test_a_seed_file_the_file_plan_lists_is_still_flagged(tmp_path) -> None:
    root = _workspace(tmp_path)
    missing = work_orders._files_the_sprint_names_and_nobody_is_given(
        "Load the seed from fixtures.json at start.", _plan().delegated_tasks, root, "notes")
    assert "fixtures.json" in missing
