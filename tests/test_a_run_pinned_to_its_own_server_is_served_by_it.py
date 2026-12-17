"""A run pinned to a self-hosted server is served by that server, whatever hosted provider the settings name.

Measured on 2026-11-03: the settings named a hosted provider, and a run pinned to a local server kept that provider
with the local address, so its calls would have gone to the hosted API under its key, asking for the local model.
"""
from __future__ import annotations

import pytest

from app.models.model_pin import snapshot_for

LOCAL = "http://host.docker.internal:8888/v1"


@pytest.mark.parametrize("hosted", ["anthropic", "gemini"])
def test_a_pin_to_a_local_server_is_served_locally(hosted):
    pinned = snapshot_for({"LLM_PROVIDER": hosted, "OPENAI_BASE_URL": "", "OPENAI_MODEL": "a-hosted-model"},
                          LOCAL, "local-model")
    assert pinned["LLM_PROVIDER"] == "local"
    assert pinned["OPENAI_BASE_URL"] == LOCAL and pinned["OPENAI_MODEL"] == "local-model"


@pytest.mark.parametrize("provider, server, model", [
    ("anthropic", None, "another-hosted-model"),
    ("anthropic", "https://gateway.example/v1", None),
    ("local", LOCAL, None),
], ids=["a pin naming no server", "a pin to a hosted server", "a local provider"])
def test_a_pin_that_moves_no_provider_keeps_it(provider, server, model):
    settings = {"LLM_PROVIDER": provider, "OPENAI_BASE_URL": "", "OPENAI_MODEL": "a-hosted-model"}
    assert snapshot_for(settings, server, model)["LLM_PROVIDER"] == provider


def test_a_pin_to_another_server_takes_that_server_s_saved_limits_not_the_settings_model_s(monkeypatch):
    from app.models import model_pin

    saved = [{"openai_base_url": LOCAL, "model_name": "local-model", "model_context_window": 182000,
              "model_max_output_tokens": 35000}]
    monkeypatch.setattr("app.server.model_profiles.list_profiles", lambda target=None: saved)
    hosted = {"LLM_PROVIDER": "anthropic", "OPENAI_BASE_URL": "", "OPENAI_MODEL": "a-hosted-model",
              "MODEL_CONTEXT_WINDOW": "662144", "MODEL_MAX_OUTPUT_TOKENS": "50000"}
    pinned = model_pin.snapshot_for(hosted, LOCAL, "local-model")
    assert (pinned["MODEL_CONTEXT_WINDOW"], pinned["MODEL_MAX_OUTPUT_TOKENS"]) == ("182000", "35000")

    unknown = model_pin.snapshot_for(hosted, LOCAL, "a-model-never-saved")
    assert "MODEL_CONTEXT_WINDOW" not in unknown and "MODEL_MAX_OUTPUT_TOKENS" not in unknown


def test_a_pin_to_the_settings_own_model_keeps_its_limits(monkeypatch):
    from app.models import model_pin

    monkeypatch.setattr("app.server.model_profiles.list_profiles", lambda target=None: [])
    same = {"LLM_PROVIDER": "local", "OPENAI_BASE_URL": LOCAL, "OPENAI_MODEL": "m", "MODEL_CONTEXT_WINDOW": "182000"}
    assert model_pin.snapshot_for(same, LOCAL, "m")["MODEL_CONTEXT_WINDOW"] == "182000"


HOSTED = "https://api.hosted.example"


def test_a_pin_to_a_hosted_api_s_saved_model_takes_that_profile_s_provider(monkeypatch):
    """Measured: a run moved from a hosted model to a self-hosted one could not be pinned back to the hosted model
    while the settings named the self-hosted server - the pin kept the provider "local", so the run's client would
    have spoken the self-hosted protocol to the hosted address."""
    from app.models import model_pin

    saved = [{"llm_provider": "anthropic", "openai_base_url": HOSTED, "model_name": "a-hosted-model",
              "model_context_window": 500000, "model_max_output_tokens": 96000}]
    monkeypatch.setattr("app.server.model_profiles.list_profiles", lambda target=None: saved)
    local = {"LLM_PROVIDER": "local", "OPENAI_BASE_URL": LOCAL, "OPENAI_MODEL": "local-model",
             "MODEL_CONTEXT_WINDOW": "170000", "MODEL_MAX_OUTPUT_TOKENS": "32000"}

    pinned = model_pin.snapshot_for(local, HOSTED, "a-hosted-model")

    assert pinned["LLM_PROVIDER"] == "anthropic"
    assert (pinned["OPENAI_BASE_URL"], pinned["OPENAI_MODEL"]) == (HOSTED, "a-hosted-model")
    assert (pinned["MODEL_CONTEXT_WINDOW"], pinned["MODEL_MAX_OUTPUT_TOKENS"]) == ("500000", "96000")


def test_a_saved_profile_naming_a_hosted_provider_for_a_local_server_does_not_send_it_to_the_hosted_api(monkeypatch):
    from app.models import model_pin

    saved = [{"llm_provider": "anthropic", "openai_base_url": LOCAL, "model_name": "local-model"}]
    monkeypatch.setattr("app.server.model_profiles.list_profiles", lambda target=None: saved)
    hosted = {"LLM_PROVIDER": "anthropic", "OPENAI_BASE_URL": "", "OPENAI_MODEL": "a-hosted-model"}

    assert model_pin.snapshot_for(hosted, LOCAL, "local-model")["LLM_PROVIDER"] == "local"
