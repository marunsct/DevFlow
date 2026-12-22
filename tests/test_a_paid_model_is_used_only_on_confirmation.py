"""A run spends money on a paid (hosted) model only on its starter's explicit confirmation (combined plan item 11).

Found in the 12-22 deep review: the new-run form ticked the hosted frontier model by default, and one unconfirmed
click spent a hosted run's whole credit. The API now asks for the same yes as the form, so a script that leaves the
frontier choice out cannot spend by accident, while the operator loop's local start (`use_frontier_model: false`)
starts exactly as before.
"""

from __future__ import annotations

import pytest

from app.models import frontier_check

HOSTED_FRONTIER = {"JUDGEMENT_MODEL": "claude-x", "JUDGEMENT_PROVIDER": "anthropic", "JUDGEMENT_API_KEY": "k"}


@pytest.fixture
def hosted_frontier(monkeypatch):
    for name, value in HOSTED_FRONTIER.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("MAX_RUN_COST_USD", "")
    # Configured and answering: no listing is asked of a real provider.
    monkeypatch.setattr(frontier_check, "check_frontier", lambda *a, **k: {"problem": None})


def _new_run(client, tmp_path) -> str:
    brief = tmp_path / "brief.md"
    brief.write_text("A product that keeps a list of names.")
    with open(brief, "rb") as handle:
        return client.post("/api/runs", files=[("files", ("brief.md", handle, "text/plain"))]).json()["run_id"]


@pytest.mark.parametrize("asked", [{"use_frontier_model": True}, {}], ids=["asked for", "left unsaid"])
def test_a_start_on_a_hosted_frontier_model_without_confirmation_is_refused(client, tmp_path, hosted_frontier, asked):
    run_id = _new_run(client, tmp_path)

    refused = client.post(f"/api/runs/{run_id}/start", json={"workspace_label": "paid-unconfirmed", **asked})

    assert refused.status_code == 428
    said = refused.json()["detail"]
    assert "claude-x" in said and "anthropic" in said, "the refusal names the paid model"
    assert "No spending ceiling" in said, "the refusal says what bounds the spend"
    assert "confirm_paid_model" in said and "use_frontier_model: false" in said, "and how to go on"
    assert client.get(f"/api/runs/{run_id}").json()["status"] == "created"


def test_the_refusal_names_the_spending_ceiling_when_one_is_set(client, tmp_path, hosted_frontier, monkeypatch):
    monkeypatch.setenv("MAX_RUN_COST_USD", "8")
    run_id = _new_run(client, tmp_path)

    refused = client.post(f"/api/runs/{run_id}/start", json={"use_frontier_model": True})

    assert refused.status_code == 428 and "$8.00" in refused.json()["detail"]


def test_a_confirmed_start_on_a_hosted_frontier_model_starts(client, tmp_path, hosted_frontier):
    run_id = _new_run(client, tmp_path)

    started = client.post(f"/api/runs/{run_id}/start",
                          json={"workspace_label": "paid-confirmed", "use_frontier_model": True, "confirm_paid_model": True})

    assert started.status_code == 202


def test_the_operator_loop_s_local_start_needs_no_confirmation(client, tmp_path, hosted_frontier):
    run_id = _new_run(client, tmp_path)

    # The body `loop.sh start` sends with FRONTIER unset or false.
    started = client.post(f"/api/runs/{run_id}/start", json={"auto_approve": True, "use_frontier_model": False})

    assert started.status_code == 202


def test_a_hosted_build_model_override_needs_confirmation_too(client, tmp_path, monkeypatch):
    run_id = _new_run(client, tmp_path)

    refused = client.post(f"/api/runs/{run_id}/start",
                          json={"use_frontier_model": False, "llm_provider": "anthropic", "model_name": "claude-x"})

    assert refused.status_code == 428 and "build model on anthropic" in refused.json()["detail"]


def test_a_frontier_model_on_the_owner_s_own_server_is_not_paid(client, tmp_path, monkeypatch):
    monkeypatch.setenv("JUDGEMENT_MODEL", "big")
    monkeypatch.setenv("JUDGEMENT_BASE_URL", "http://host.docker.internal:9000/v1")
    monkeypatch.setattr(frontier_check, "check_frontier", lambda *a, **k: {"problem": None})
    run_id = _new_run(client, tmp_path)

    assert client.post(f"/api/runs/{run_id}/start", json={"use_frontier_model": True}).status_code == 202


def test_the_start_form_is_told_whether_the_frontier_model_is_paid_and_the_ceiling(client, hosted_frontier, monkeypatch):
    monkeypatch.setenv("MAX_RUN_COST_USD", "95")

    status = client.get("/api/settings/frontier/status").json()

    assert (status["paid"], status["ceiling_usd"]) == (True, 95.0)


def test_a_clone_of_a_local_only_run_stays_local_when_started_with_nothing_said(client, tmp_path, hosted_frontier):
    source = _new_run(client, tmp_path)
    assert client.post(f"/api/runs/{source}/start", json={"use_frontier_model": False}).status_code == 202
    clone = client.post(f"/api/runs/{source}/clone").json()["run_id"]

    # The run page's Start sends an empty body; before, it turned the clone into a paid run.
    assert client.post(f"/api/runs/{clone}/start", json={}).status_code == 202
    assert client.get(f"/api/runs/{clone}").json()["use_frontier_model"] is False


@pytest.mark.parametrize("provider, address, paid", [
    ("anthropic", "", True),
    ("openai", "", True),
    ("openai", "http://192.168.1.20:8080/v1", False),
    ("local", "", False),
    ("local", "http://host.docker.internal:4001/v1", False),
    ("local", "https://api.example.com/v1", True),
], ids=["hosted provider", "openai's own API", "openai-compatible on the LAN", "local default", "local on the host",
        "local name on a public address"])
def test_paid_is_told_from_the_provider_and_its_address(provider, address, paid):
    from app.models.paid_models import is_paid

    assert is_paid(provider, address, {}) is paid
