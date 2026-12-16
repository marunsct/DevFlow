"""A file a stage deleted on purpose is not raised again as a file the plan named and nobody wrote (LF.2258).

Measured on one run: the stack declared a page with browser storage and no server, the sprint plan still named a server
module, and a fix round deleted it as wrong for the product. The planned-files check then raised "the plan names the
module and the workspace has no file of that name" on every attempt that followed - five in a row - though the file was
gone by decision and nothing could write it back without breaking the product. Its text offers "or say in your report why
the plan no longer needs it", and nothing remembered the answer.

What these tests prove: a deletion made through the delete tool is kept in the run's own folder, and the check skips a
planned file that record names; a file never written is still raised. What they do not prove: that the deletion was right.
"""
from __future__ import annotations

from pathlib import Path

from app.analysis import planned_files

PLAN = ["Create index.html with the page and serve.js to serve it locally."]


def _workspace(tmp_path: Path) -> Path:
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "index.html").write_text("<html></html>")
    return tmp_path


def test_a_planned_file_nobody_wrote_is_still_raised(tmp_path):
    root = _workspace(tmp_path)

    said = planned_files.files_the_plan_named_that_are_missing(PLAN, str(root))

    assert len(said) == 1 and "serve.js" in said[0]


def test_a_planned_file_a_stage_deleted_is_not_raised_again(tmp_path):
    root = _workspace(tmp_path)
    planned_files.note_deleted(str(root), "app/serve.js")

    assert planned_files.files_the_plan_named_that_are_missing(PLAN, str(root)) == []


def test_only_the_deleted_file_is_let_go_and_another_missing_one_is_still_raised(tmp_path):
    root = _workspace(tmp_path)
    planned_files.note_deleted(str(root), "app/serve.js")
    plan = [*PLAN, "Also write config.yaml for the settings."]

    said = planned_files.files_the_plan_named_that_are_missing(plan, str(root))

    assert len(said) == 1 and "config.yaml" in said[0]


def test_the_delete_tool_keeps_what_it_deleted(tmp_path):
    from app.tools.repository import delete_approved_artifact

    root = _workspace(tmp_path)
    (root / "app" / "serve.js").write_text("// a server\n")

    delete_approved_artifact(root, "app/serve.js")

    assert planned_files.files_the_plan_named_that_are_missing(PLAN, str(root)) == []


def test_a_ci_workflow_file_the_plan_names_is_found_in_its_dot_folder(tmp_path):
    """The check skipped every dot folder, so a CI file that existed was raised as missing (LF.2259)."""
    root = _workspace(tmp_path)
    (root / ".github" / "workflows").mkdir(parents=True)
    (root / ".github" / "workflows" / "app.yml").write_text("name: ci\n")

    said = planned_files.files_the_plan_named_that_are_missing(["Write .github/workflows/app.yml to run the tests."],
                                                                 str(root))

    assert said == []
