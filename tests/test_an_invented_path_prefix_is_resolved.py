"""A read whose only fault is an invented path prefix is served, not refused.

The lookup always found the file and said where it is, then returned an error, and the stage spent a model call
re-asking with the path it had just been handed. Measured on one run: `technical_lead` asked for
`/home/user/workspace/task-manager/package.json`, `/home/user/task-manager/style.css` and two more - four reads,
four errors, each naming the real path. Resolved only when the answer cannot be wrong: exactly one file carries that
name, and the path asked for ends with the workspace path.
"""

from __future__ import annotations

import pytest

from app.agents.workspace_backend import WorkspaceBackend
from app.tools.repository import RepositoryToolError, read_text_file


@pytest.fixture
def workspace(tmp_path):
    (tmp_path / "task-manager").mkdir()
    (tmp_path / "task-manager" / "app.js").write_text("export const a = 1;\n")
    (tmp_path / "task-manager" / "Gemfile").write_text("gem 'x'\n")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "plan.md").write_text("# plan\n")
    (tmp_path / "Makefile").write_text("all:\n")
    return tmp_path


def _read(root, asked):
    return WorkspaceBackend(str(root), virtual_mode=True).read(asked)


@pytest.mark.parametrize("asked, holds", [
    ("/home/user/workspace/task-manager/app.js", "export const a = 1;"),
    ("/home/user/task-manager/app.js", "export const a = 1;"),
    ("/workspace/task-manager/app.js", "export const a = 1;"),
    ("/some/deep/host/path/task-manager/app.js", "export const a = 1;"),
    ("/home/user/workspace/docs/plan.md", "# plan"),
    ("/home/user/workspace/task-manager/Gemfile", "gem 'x'"),
])
def test_a_read_under_an_invented_prefix_is_served_the_file(workspace, asked, holds):
    read = _read(workspace, asked)

    assert not read.error
    assert holds in str(read.file_data)


@pytest.mark.parametrize("asked", [
    pytest.param("/app.js", id="a bare name, which may mean a root file not written yet"),
    pytest.param("/somewhere/else/app.js", id="a path that disagrees about the directory"),
    pytest.param("/somewhere/else/Makefile", id="a root file asked for under a deeper path"),
    pytest.param("/home/user/task-manager", id="a directory"),
    pytest.param("/home/user/nope.js", id="a file that is nowhere"),
])
def test_a_read_the_name_alone_cannot_place_is_not_guessed(workspace, asked):
    read = _read(workspace, asked)

    assert read.error and not read.file_data


def test_a_name_two_files_carry_is_not_guessed_and_both_are_named(workspace):
    (workspace / "second").mkdir()
    (workspace / "second" / "app.js").write_text("x\n")

    read = _read(workspace, "/home/user/task-manager/app.js")

    assert not read.file_data
    assert "/second/app.js" in read.error and "/task-manager/app.js" in read.error


def test_a_file_outside_the_workspace_is_never_reached(workspace, tmp_path):
    outside = tmp_path.parent / "outside-secret.js"
    outside.write_text("secret\n")

    read = _read(workspace, str(outside))

    assert read.error and "secret" not in str(read.file_data)


class TestTheHarnessesOwnRecordsAreNotCandidates:
    """`.harness/` is the harness's, invisible to the stages. One run's technical lead asked for the locked acceptance
    spec under `/home/user/`; the harness keeps a private copy of it under `.harness/`, so two files carried the name,
    the request was refused as ambiguous four times, and each refusal offered the copy."""

    @pytest.fixture
    def with_a_private_copy(self, workspace):
        spec = workspace / "task-manager" / "acceptance" / "flow.spec.js"
        spec.parent.mkdir()
        spec.write_text("test('[AC-1] adds', async () => {});\n")
        copy = workspace / ".harness" / "acceptance-snapshot" / "task-manager" / "acceptance" / "flow.spec.js"
        copy.parent.mkdir(parents=True)
        copy.write_text(spec.read_text())
        return workspace

    def test_the_invented_prefix_still_resolves_to_the_spec(self, with_a_private_copy):
        read = _read(with_a_private_copy, "/home/user/task-manager/acceptance/flow.spec.js")

        assert not read.error and "[AC-1] adds" in str(read.file_data)

    def test_a_miss_never_offers_the_copy(self, with_a_private_copy):
        read = _read(with_a_private_copy, "/elsewhere/flow.spec.js")

        assert "/task-manager/acceptance/flow.spec.js" in read.error and ".harness" not in read.error

    def test_the_other_read_tool_never_offers_it_either(self, with_a_private_copy):
        with pytest.raises(RepositoryToolError) as refused:
            read_text_file(str(with_a_private_copy), "elsewhere/flow.spec.js")

        assert "task-manager/acceptance/flow.spec.js" in str(refused.value)
        assert ".harness" not in str(refused.value)
