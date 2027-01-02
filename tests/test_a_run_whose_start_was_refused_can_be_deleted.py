"""A run registered and never started leaves nothing behind once it is deleted.

Measured twice in one week of runs: the server refused a start, the run it was for stayed `created`, and deleting it
was refused too, so each retry left one more run and its empty workspace in the list.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

RUN = "run-0000"


class _Store:
    """The run table, holding one run, with its one-step status change."""

    def __init__(self, run):
        self.run, self.deleted = run, False

    def load(self, run_id):
        return self.run if run_id == self.run.run_id else None

    def compare_and_set_status(self, run_id, expected, new_status, **_):
        if self.run.status_in_the_table != expected:
            return False
        self.run.status_in_the_table = new_status
        return True

    def document_in_use(self, path, exclude_run_id):
        return False

    def delete(self, run_id):
        self.deleted = True


@pytest.fixture
def delete(tmp_path, monkeypatch):
    """Delete a run by its status as the request reads it and as the table then holds it."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.server import run_retention, runs
    from app.server.auth import require_operator

    monkeypatch.setenv("WORKFLOW_WORKSPACE_ROOT", str(tmp_path / "workspaces"))
    monkeypatch.setattr(runs, "record_audit", lambda **_: None)
    monkeypatch.setattr(run_retention, "purge_run_records", lambda *_: None)

    async def purge(run_id):
        return None

    def deleted(status: str, in_the_table: str = "") -> tuple[int, _Store]:
        run = SimpleNamespace(run_id=RUN, tenant_id="t", status=status, repo_root="", document_paths=[],
                              status_in_the_table=in_the_table or status)
        store = _Store(run)
        runner = SimpleNamespace(run_store=store, discard_run_threads=lambda record: None)
        app = FastAPI()
        app.include_router(runs.create_runs_router(runner, SimpleNamespace(purge=purge), str(tmp_path), str(tmp_path)))
        app.dependency_overrides[require_operator] = lambda: SimpleNamespace(username="o", role="operator", tenant_id="t")
        return TestClient(app).delete(f"/api/runs/{RUN}").status_code, store

    return deleted


def test_it_is_deleted_with_the_workspace_its_start_made(delete):
    from app.server.workspaces import allocate_workspace

    workspace = allocate_workspace(RUN, None, "t")

    status, store = delete("created")

    assert status == 200 and store.deleted
    assert not workspace.exists()


@pytest.mark.parametrize("status, in_the_table", [("running", "running"), ("created", "running")],
                         ids=["a run that is going", "a run started at the same moment"])
def test_a_run_that_is_going_is_not(delete, status, in_the_table):
    answered, store = delete(status, in_the_table)

    assert answered == 409 and not store.deleted
