"""A file the sprint's scope names and no work order lists is named back to the lead, and only a real one.

Measured on three runs:
- the scope named `src/app.ts` ("complete Hono app with all six endpoints") and no work order listed it; the check
  passed it as a file that already existed, and the first draft passed 2 of 18 criteria against the scaffold's stub;
- a lead plan was sent back twice - about 30 minutes - for "process.env, server.js, store.js", with `server.ts` and
  `store.ts` in its work orders;
- every sprint's scope named `technical_specification.md`, which lives in the workspace's `docs/`; the plan was sent
  back three times each sprint.
"""
from __future__ import annotations

from types import SimpleNamespace

from app.analysis.integration_checks import files_named_in
from app.analysis.work_orders import _files_the_sprint_names_and_nobody_is_given
from app.stacks import contract, pack_named

SCOPE = "- src/app.ts — complete Hono app with all six endpoints, validation, error handling\n- src/storage.ts — persistence"
TASKS = [SimpleNamespace(files=["notes-api/src/storage.ts"])]


def _scaffolded(tmp_path):
    pack = pack_named("node-hono-native-api")
    contract.write(tmp_path, pack, "notes-api", "Notes")
    for relative, text in pack.render("notes-api", "Notes", None).items():
        target = tmp_path / "notes-api" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)
    return tmp_path


def test_the_scaffold_s_stub_entrypoint_is_named_as_nobody_s(tmp_path):
    root = _scaffolded(tmp_path)
    assert _files_the_sprint_names_and_nobody_is_given(SCOPE, TASKS, root, "notes-api") == ["app.ts"]


def test_a_built_entrypoint_is_not(tmp_path):
    root = _scaffolded(tmp_path)
    (root / "notes-api" / "src" / "app.ts").write_text("export function createApp() { /* built */ }\n")
    assert _files_the_sprint_names_and_nobody_is_given(SCOPE, TASKS, root, "notes-api") == []


def test_an_environment_reference_or_a_call_is_not_a_file():
    named = files_named_in("Reads PORT from process.env; calls config.json() once; ships .env.example and app.ts", {"env", "ts"})

    assert "process.env" not in named and "config.json" not in named
    assert "app.ts" in named


def test_the_compiled_name_of_a_planned_source_file_is_that_file(tmp_path):
    tasks = [SimpleNamespace(files=["notes-api/src/server.ts", "notes-api/src/store.ts"])]
    scope = "server.js boots the app from store.js; routes.ts serves it; process.env holds PORT"

    assert _files_the_sprint_names_and_nobody_is_given(scope, tasks, tmp_path, "notes-api") == ["routes.ts"]


def test_a_document_in_the_workspace_docs_folder_exists(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technical_specification.md").write_text("# spec\n")
    (tmp_path / "notes-api" / "src").mkdir(parents=True)
    (tmp_path / "notes-api" / "src" / "app.ts").write_text("export {};\n")
    tasks = [SimpleNamespace(files=["notes-api/src/app.ts"])]

    named = _files_the_sprint_names_and_nobody_is_given(
        "Change src/app.ts as the technical_specification.md says", tasks, tmp_path, "notes-api")

    assert named == []
