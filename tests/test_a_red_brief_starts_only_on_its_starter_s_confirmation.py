"""A brief the fit check calls too large (red) starts only on its person's explicit confirmation (owner, 2026-12-04).

Measured before: a red brief got a notice in its preview and its first message, and nothing more. A person who pasted
the medium brief started a run that failed after one to two days, five times in five; a brief that size was neither
stopped nor asked about. Not a block (the person may still run it) and not only a warning: the start is refused until
the person says yes, the refusal says why and what the run is held to, and the yes is kept on the run.
"""
from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
MEDIUM = (ROOT / "tests" / "brief_medium.md").read_text()


def _new_run(client, tmp_path: Path, text: str) -> str:
    brief = tmp_path / "brief.md"
    brief.write_text(text)
    with open(brief, "rb") as handle:
        return client.post("/api/runs", files=[("files", ("brief.md", handle, "text/plain"))]).json()["run_id"]


def test_a_red_brief_started_without_confirmation_is_refused_with_its_reasons_and_budget(client, tmp_path):
    run_id = _new_run(client, tmp_path, MEDIUM)

    answer = client.post(f"/api/runs/{run_id}/start", json={"workspace_label": "red-unconfirmed"})

    assert answer.status_code == 428
    said = answer.json()["detail"]
    assert "PostgreSQL" in said and "accounts" in said, "the refusal names the reasons"
    assert "480 active minutes" in said, "the refusal names the run's budget"
    assert "confirm_large_brief" in said, "the refusal says how to confirm"
    assert client.get(f"/api/runs/{run_id}").json()["status"] == "created"


def test_a_red_brief_starts_on_its_starter_s_confirmation_and_the_run_keeps_it(client, tmp_path):
    from app.server.run_store import RunStore

    run_id = _new_run(client, tmp_path, MEDIUM)

    answer = client.post(f"/api/runs/{run_id}/start",
                         json={"workspace_label": "red-confirmed", "confirm_large_brief": True})

    assert answer.status_code == 202
    kept = RunStore.shared().fit_confirmation(run_id)
    assert (kept["by"], kept["verdict"], kept["budget_minutes"]) == ("testuser", "red", 480)
    assert kept["at"] and any("PostgreSQL" in reason for reason in kept["reasons"])


def test_a_brief_that_is_not_red_starts_without_any_confirmation(client, tmp_path):
    from app.server.run_store import RunStore

    run_id = _new_run(client, tmp_path, "A product that keeps a list of names.")

    assert client.post(f"/api/runs/{run_id}/start", json={"workspace_label": "not-red"}).status_code == 202
    assert RunStore.shared().fit_confirmation(run_id) == {}


@pytest.mark.parametrize("brief, needed", [(MEDIUM, True), ("A product that keeps a list of names.", False)],
                         ids=["red", "not red"])
def test_the_preview_says_whether_the_start_will_ask_for_confirmation(client, brief, needed):
    assert client.post("/api/runs/preview", json={"brief": brief}).json()["fit"]["needs_confirmation"] is needed


def test_the_run_s_first_message_says_whose_confirmation_it_started_on():
    from app.server.runner import WorkflowRunner

    published = []

    class Bus:
        async def next_sequence(self, run_id):  # noqa: ARG002
            return 1

        async def publish(self, run_id, event):  # noqa: ARG002
            published.append(event)

    class Store:
        def fit_confirmation(self, run_id):  # noqa: ARG002
            return {"by": "ayako", "at": "2026-12-04T03:00:00+00:00", "verdict": "red"}

    fit = asyncio.run(WorkflowRunner._say_how_the_brief_fits(
        SimpleNamespace(event_bus=Bus(), run_store=Store()), SimpleNamespace(run_id="r", current_stage=""),
        SimpleNamespace(text=MEDIUM)))

    assert fit["confirmed"]["by"] == "ayako"
    assert "ayako" in published[0].message
