"""Tests for the workspace delete tool and the loop that made it necessary.

On one run the UI specialist held a write tool and no delete tool, and was
told scratch files must not be kept. It obeyed the only way it could: it wrote
`_selfdestruct.mjs` to unlink a probe, then `_finalclean.mjs` to unlink that,
then `_cleanup_selfdestruct2.mjs`, for roughly fifty approval gates, because a
Node process cannot unlink its own running file. These tests pin the capability
that ends the regress and the instructions that point at it.
"""

from __future__ import annotations


from pathlib import Path

import pytest

from app.agents.role_agent import _WRITING_RULES, describe_tool_call
from app.tools.agent_toolkit import build_artifact_delete_tool
from app.tools.repository import RepositoryToolError, delete_approved_artifact, move_approved_artifact


@pytest.fixture
def repo_root(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    (root / "project").mkdir(parents=True)
    (root / "project/probe.mjs").write_text("console.log('hi')\n", encoding="utf-8")
    (root / "project/index.html").write_text("<!doctype html>\n", encoding="utf-8")
    (root / ".env").write_text("SECRET=1\n", encoding="utf-8")
    return root


def test_a_scratch_file_is_removed_in_one_call(repo_root: Path) -> None:
    result = delete_approved_artifact(repo_root, "project/probe.mjs")

    assert result["deleted"] == "project/probe.mjs"
    assert not (repo_root / "project/probe.mjs").exists()
    # Nothing else in the folder is touched.
    assert (repo_root / "project/index.html").exists()


def test_the_model_s_leading_slash_means_the_workspace_root(repo_root: Path) -> None:
    delete_approved_artifact(repo_root, "/project/probe.mjs")

    assert not (repo_root / "project/probe.mjs").exists()


def test_deleting_outside_the_workspace_is_refused(repo_root: Path) -> None:
    outside = repo_root.parent / "outside.txt"
    outside.write_text("keep me", encoding="utf-8")

    with pytest.raises(RepositoryToolError):
        delete_approved_artifact(repo_root, "../outside.txt")

    assert outside.exists()


def test_a_directory_cannot_be_deleted(repo_root: Path) -> None:
    with pytest.raises(RepositoryToolError, match="directory"):
        delete_approved_artifact(repo_root, "project")

    assert (repo_root / "project").is_dir()


def test_credential_material_cannot_be_deleted(repo_root: Path) -> None:
    with pytest.raises(RepositoryToolError, match="credential"):
        delete_approved_artifact(repo_root, ".env")

    assert (repo_root / ".env").exists()


def test_a_missing_file_says_so_instead_of_failing_silently(repo_root: Path) -> None:
    with pytest.raises(RepositoryToolError, match="does not exist"):
        delete_approved_artifact(repo_root, "project/never-existed.mjs")


def test_the_tool_returns_an_error_rather_than_crashing_the_run(repo_root: Path) -> None:
    tool = build_artifact_delete_tool(str(repo_root))

    result = tool.invoke({"relative_path": "project/never-existed.mjs"})

    assert "error" in result


def test_the_reviewer_is_shown_which_file_would_be_removed() -> None:
    """A deletion has no command; describing it as one hides the only fact
    the reviewer needs."""
    describe = describe_tool_call("/workspace", "ui_ux_specialist", "sprint_1", "delete_artifact")

    description = describe({"args": {"relative_path": "project/_selfdestruct.mjs"}}, None, None)

    assert "project/_selfdestruct.mjs" in description
    assert "Command: None" not in description


def _normalised(text: str) -> str:
    """Prompt text wraps; assertions about its wording must not depend on where."""
    return " ".join(text.split())


def test_writing_agents_are_told_a_tool_for_every_file_operation_and_not_to_script_a_cleanup() -> None:
    """An agent that cannot find the tool reports it missing and stops; one
    with no delete tool wrote cleanup scripts for fifty approval gates."""
    rules = _normalised(_WRITING_RULES)

    for operation in ("list", "search", "read all", "read part", "create",
                      "replace", "change", "cut", "remove", "relocate",
                      "change lines"):
        assert operation in rules, operation
    assert {"delete_artifact", "move_artifact", "replace_lines"} <= set(rules.replace("`", " ").split())
    assert "NEVER write a script whose purpose is to delete another script" in rules


# --- the invariant, not the instance --------------------------------------


def test_a_role_that_writes_gets_every_mutation_tool_and_a_reader_none(tmp_path, monkeypatch) -> None:
    """So a mutation tool cannot reach some roles and not others."""
    from workflow_nodes import a_role_agent, offered_tools

    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    mutation = {"write_artifact", "edit_artifact", "delete_artifact", "move_artifact"}

    _, writer = a_role_agent(tmp_path)
    _, reader = a_role_agent(tmp_path, name="scrum_master", can_write=False)

    assert mutation <= offered_tools(writer)
    assert not mutation & offered_tools(reader)


def test_every_mutation_tool_is_gated() -> None:
    """Whatever `writing_tools` hands out must stop at the approval interrupt."""
    from app.agents.role_agent import _interrupt_config, writing_tools

    tools = writing_tools("/workspace")
    config = _interrupt_config(tools, "/workspace", "ui_ux_specialist", "sprint_1")

    assert {tool.name for tool in tools} <= set(config)


def test_a_deletion_cannot_be_edited_into_a_different_file() -> None:
    """Approving the removal of one file must not execute the removal of another."""
    from app.agents.role_agent import _interrupt_config, writing_tools

    config = _interrupt_config(writing_tools("/workspace"), "/workspace", "ui", "s1")

    assert config["delete_artifact"]["allowed_decisions"] == ["approve", "reject"]


def test_the_refusal_of_an_inline_script_no_longer_asks_for_litter() -> None:
    """`node -e` is refused, and the refusal is where the loop started: it told
    the agent to put the code in a file and said nothing about removing it.
    Then it said "remove it with `delete_artifact`", which a few stages did;
    now it names the file the way the harness's sweep recognises, so nothing
    is left whether the stage remembers or not."""
    import pytest as _pytest

    from app.tools.sandbox import CommandNotAllowed, validate_command

    with _pytest.raises(CommandNotAllowed) as caught:
        validate_command(["node", "-e", "console.log(1)"], role_name="ui_ux_specialist")

    message = " ".join(str(caught.value).split())
    assert "`tmp-<what it checks>`" in message and "harness removes" in message


@pytest.mark.parametrize("lose_it", [
    lambda root, pin: delete_approved_artifact(root, pin),
    lambda root, pin: move_approved_artifact(root, pin, "project/pin.txt"),
], ids=["deleted", "moved"])
def test_the_project_pin_can_be_neither_deleted_nor_moved(repo_root: Path, lose_it) -> None:
    """It looks like dotfile clutter and is the one thing every stage shares.

    Losing it does not fail loudly - it makes the next stage build the
    application a second time in a second directory, which is what the pin was
    added to prevent after one run produced three copies of one app.
    """
    from app.tools.repository import PROJECT_MARKER

    (repo_root / PROJECT_MARKER).write_text("project\n", encoding="utf-8")

    with pytest.raises(RepositoryToolError, match="which directory this project lives in"):
        lose_it(repo_root, PROJECT_MARKER)

    assert (repo_root / PROJECT_MARKER).exists()


# --- the complete matrix --------------------------------------------------


def test_relocating_a_file_keeps_its_exact_bytes(repo_root: Path) -> None:
    """The alternative - rewrite at the new path, delete the old - regenerates
    content that was already approved, and can come back different."""
    original = (repo_root / "project/index.html").read_text(encoding="utf-8")

    result = move_approved_artifact(repo_root, "project/index.html", "project/web/index.html")

    assert result["moved"] == "project/index.html"
    assert result["to"] == "project/web/index.html"
    assert (repo_root / "project/web/index.html").read_text(encoding="utf-8") == original
    assert not (repo_root / "project/index.html").exists()


def test_a_move_will_not_silently_overwrite(repo_root: Path) -> None:
    """Overwriting here is a delete nobody was shown."""
    keep = repo_root / "project/probe.mjs"

    with pytest.raises(RepositoryToolError, match="already exists"):
        move_approved_artifact(repo_root, "project/index.html", "project/probe.mjs")

    assert keep.exists()


def test_a_move_cannot_carry_a_file_out_of_the_workspace(repo_root: Path) -> None:
    with pytest.raises(RepositoryToolError):
        move_approved_artifact(repo_root, "project/index.html", "../escaped.html")

    assert (repo_root / "project/index.html").exists()
    assert not (repo_root.parent / "escaped.html").exists()


def test_every_file_operation_has_a_tool() -> None:
    """Create, read, change, cut, remove, relocate.

    The gap that mattered was remove: an agent with create-but-not-remove
    improvises, and the improvisation is another file. Pinning the whole set
    means the next gap is a failing test rather than a fifty-gate loop.
    """
    from app.agents.role_agent import _WORKSPACE_READ_TOOLS, writing_tools

    mutating = {tool.name for tool in writing_tools("/workspace")}

    # `replace_lines` only with `LINE_EDITS=on`: it failed 62% of calls on weak models.
    assert mutating == {
        "write_artifact", "edit_artifact",
        "delete_artifact", "move_artifact",
    }
    assert {"ls", "read_file", "glob", "grep"} <= set(_WORKSPACE_READ_TOOLS)


# --- a test is evidence, not clutter --------------------------------------


def test_a_test_file_cannot_be_deleted_and_the_refusal_names_the_way_out(tmp_path) -> None:
    """The delete tool was added to end a cleanup loop. Without this guard it
    also hands an agent a way to throw away the proof the product works.

    Measured on one run: the test round wrote four suites, ran them - 27
    assertions passing against the real application - then deleted three of
    them as "temporary helper scripts". On another, a stage holding a throwaway
    `debug.test.mjs` asked to delete it five times in a row, was refused each
    time with "give it a name that is not a test name", and the repeat guard
    failed the run: the refusal must name the two steps that work.
    """
    from app.tools.repository import PROJECT_MARKER

    (tmp_path / "todo-app").mkdir()
    (tmp_path / PROJECT_MARKER).write_text("todo-app\n", encoding="utf-8")
    (tmp_path / "todo-app/debug.test.mjs").write_text("test('adds', () => { assert.ok(add()); });\n", encoding="utf-8")

    with pytest.raises(RepositoryToolError, match="tests are part of what this run delivers") as refusal:
        delete_approved_artifact(str(tmp_path), "todo-app/debug.test.mjs")

    assert (tmp_path / "todo-app/debug.test.mjs").exists()
    message = " ".join(str(refusal.value).split())
    assert "move_artifact" in message and "todo-app/debug.mjs" in message and "delete_artifact" in message
    assert "refused the same way" in message


def test_the_route_the_refusal_names_actually_works(tmp_path):
    """Advice that does not work is worse than none: `move_artifact` accepts a
    test name as its source, and `delete_artifact` accepts the renamed file."""
    from app.tools.repository import PROJECT_MARKER

    (tmp_path / "todo-app").mkdir()
    (tmp_path / PROJECT_MARKER).write_text("todo-app\n", encoding="utf-8")
    (tmp_path / "todo-app/debug.test.mjs").write_text("probe\n", encoding="utf-8")

    move_approved_artifact(str(tmp_path), "todo-app/debug.test.mjs", "todo-app/debug.mjs")
    deleted = delete_approved_artifact(str(tmp_path), "todo-app/debug.mjs")

    assert deleted["status"] == "deleted"
    assert not (tmp_path / "todo-app/debug.mjs").exists()


@pytest.mark.parametrize(("path", "kind"), [
    ("tests/logic.js", "test"),
    ("project/test-contract.js", "test"),
    ("project/a.test.js", "test"),
    # The delete guard once read a too-narrow pattern, so a `.mjs` suite was deletable.
    ("a.test.mjs", "test"),
    ("a.test.cjs", "test"),
    ("test-contract.mjs", "test"),
    # `test_*.py` and `*_test.py` once counted against the line budget as product code.
    ("tests/test_storage.py", "test"),
    ("app/storage_test.py", "test"),
    ("pkg/handler_test.go", "test"),
    ("src/test/java/AppTest.java", "test"),
    ("spec/models/user_spec.rb", "test"),
    ("tests/Unit/AppTest.php", "test"),
    ("project/verify-css.js", "application"),
    ("_selfdestruct.mjs", "application"),
    ("project/latest-news.js", "application"),
    ("project/main.go", "application"),
    ("src/main.rs", "application"),
    ("conftest.py", "config"),
    ("Cargo.lock", "vendored"),
])
def test_the_delete_guard_and_the_line_budget_share_one_idea_of_a_test(path: str, kind: str) -> None:
    """One definition answers both callers: what may not be deleted is what does not count as product code."""
    from app.analysis.file_kinds import classify_file, is_application
    from app.tools.repository import looks_like_a_test

    assert classify_file(path) == kind
    assert looks_like_a_test(path) is (kind == "test")
    assert is_application(path) is (kind == "application")
