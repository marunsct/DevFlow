"""What the run workspaces cost, and what it takes to reclaim any of it.

Nothing ages these out. `delete_workspace` is called from exactly one place -
`DELETE /api/runs/{id}` - so a workspace lives as long as the deployment.
Measured on the development deployment: 846 MB across twelve runs of a to-do
list app, most of it `node_modules` and `.agent-home/.npm` that every run
installs again from scratch.

Deleting a workspace destroys the only copy of what a run built, so this
reports by default and needs two separate flags to remove anything.
"""

from __future__ import annotations

import types

import pytest

from app.server import manage


class _Record:
    def __init__(self, status: str) -> None:
        self.status = status


@pytest.fixture
def workspaces(tmp_path, monkeypatch):
    root = tmp_path / "workspaces"
    (root / "default").mkdir(parents=True)

    def make(name: str, size: int, age_days: float) -> None:
        directory = root / "default" / name
        directory.mkdir()
        (directory / "app.js").write_bytes(b"x" * size)
        when = __import__("time").time() - age_days * 86400
        __import__("os").utime(directory, (when, when))

    make("todo-run-11111111-aaaa", 4096, 30)
    make("todo-run-22222222-bbbb", 2048, 30)
    make("todo-run-33333333-cccc", 1024, 0.5)

    # The pre-tenant layout, which is on disk beside the other one: a
    # workspace directly under the root, with subdirectories of its own.
    old = root / "todo-run-44444444-dddd"
    (old / "docs").mkdir(parents=True)
    (old / ".git").mkdir()
    (old / "app.js").write_bytes(b"y" * 8192)
    when = __import__("time").time() - 30 * 86400
    __import__("os").utime(old, (when, when))

    statuses = {
        "run-11111111-aaaa": "completed",
        "run-22222222-bbbb": "running",
        "run-33333333-cccc": "completed",
        "run-44444444-dddd": "completed",
    }
    store = types.SimpleNamespace(
        load=lambda run_id: _Record(statuses[run_id]) if run_id in statuses else None
    )
    monkeypatch.setattr(
        "app.server.run_store.RunStore.shared", staticmethod(lambda: store)
    )
    monkeypatch.setattr("app.server.workspaces.workspace_root", lambda: root)
    return root


def test_it_reports_every_workspace_of_both_layouts_with_its_run_status(workspaces, capsys) -> None:
    """`allocate_workspace` put workspaces directly under the root before tenant
    segments existed. Their `.git` and `docs` were listed in their own right,
    each with a status of "no run", and the real workspace never was."""
    manage.workspaces()
    out = capsys.readouterr().out

    assert "todo-run-11111111-aaaa" in out and "todo-run-44444444-dddd" in out
    assert "completed" in out and "running" in out
    assert "total across 4 workspace(s)" in out
    assert "/docs" not in out and "/.git" not in out and "no run" not in out
    assert "Would delete" not in out, "nothing is offered without an age"


def test_an_age_reports_what_could_go_and_removes_nothing(workspaces, capsys) -> None:
    """The pre-tenant workspace is offered like any other: it never was, because a
    `docs` directory's status read "no run", which is not terminal."""
    manage.workspaces(older_than_days=7)
    out = capsys.readouterr().out

    assert "Would delete todo-run-11111111-aaaa" in out
    assert "Would delete todo-run-44444444-dddd" in out
    assert "Re-run with --delete" in out
    assert (workspaces / "default" / "todo-run-11111111-aaaa").exists()


def test_delete_removes_only_the_finished_and_old(workspaces, capsys) -> None:
    """A run parked for a human decision is still going to be resumed, however old."""
    manage.workspaces(older_than_days=7, delete=True)
    out = capsys.readouterr().out

    assert not (workspaces / "default" / "todo-run-11111111-aaaa").exists()
    assert "Reclaimed" in out
    assert "Kept todo-run-22222222-bbbb" in out
    assert (workspaces / "default" / "todo-run-22222222-bbbb").exists()
    assert (workspaces / "default" / "todo-run-33333333-cccc").exists()


@pytest.mark.parametrize(("argv", "removed"), [
    (["workspaces", "--older-than-days", "14", "--delete"], True),
    (["workspaces"], False),
], ids=["deletes-when-told", "reports-by-default"])
def test_the_cli_reaches_it_and_defaults_to_reporting(workspaces, monkeypatch, capsys, argv, removed) -> None:
    monkeypatch.setattr(manage, "init_db_pool", lambda: None)

    assert manage.main(argv) == 0
    assert (workspaces / "default" / "todo-run-11111111-aaaa").exists() is not removed


def test_a_workspace_that_exists_never_reads_as_empty(workspaces, capsys) -> None:
    """One decimal place prints anything under 50 KB as "0.0 MB", and a column
    of zeroes is what makes an operator stop reading the report."""
    manage.workspaces()
    line = next(
        l for l in capsys.readouterr().out.splitlines() if "todo-run-44444444-dddd" in l
    )

    assert line.strip().startswith("<0.1 MB")
