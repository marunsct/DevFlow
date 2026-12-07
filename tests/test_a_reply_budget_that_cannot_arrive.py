"""Say a transport cannot carry the reply budget before the run pays for it.

The two numbers were never compared. The harness sizes a reply budget from the
measured generation rate; a proxy in front of the model server caps how long an
origin may take to answer. When the first exceeds the second, every full-length
reply is cut off, retried on a fixed backoff, and cut off again - and nothing
said so until it had happened forty times.

Measured on one run, 2026-09-21: 37 retries at a fixed 120 seconds each,
74 minutes of a 129.6-minute run spent waiting - 57% of the wall clock.

`install()` explains an individual 524 to whoever reads the log. This explains
why they are inevitable, once, to whoever starts the run.
"""

from __future__ import annotations

import pytest

from app.observability.proxy_timeouts import (
    reply_budget_that_cannot_arrive,
)

TUNNEL = "https://factors-friendship-panels-medicare.trycloudflare.com/v1"


def test_a_fixed_origin_timeout_that_cannot_carry_the_budget(monkeypatch):
    monkeypatch.setattr("app.models._tokens_per_second", lambda: 30.0)

    complaint = reply_budget_that_cannot_arrive(TUNNEL)

    assert "trycloudflare.com" in complaint
    assert "100s" in complaint
    # It must quantify what does fit, not merely object.
    assert "3,000 tokens is all that fits" in complaint


def _unreadable():
    raise RuntimeError("settings are away")


@pytest.mark.parametrize("url, rate", [
    ("http://localhost:1234/v1", lambda: 30.0),
    (TUNNEL, lambda: 500.0),
    ("", lambda: 30.0),
    (TUNNEL, _unreadable),
    (TUNNEL, lambda: 0.0),
], ids=["a direct server", "fast enough behind the same proxy", "no url", "a rate that cannot be read",
        "a zero rate"])
def test_nothing_is_said_when_the_budget_fits_or_cannot_be_judged(monkeypatch, url, rate):
    """The complaint is about arithmetic, not the hostname, and it never blocks anything."""
    monkeypatch.setattr("app.models._tokens_per_second", rate)
    assert reply_budget_that_cannot_arrive(url) == ""


@pytest.mark.real_endpoint_probe
def test_the_runner_warns_rather_than_refuses(monkeypatch, caplog):
    """A truncating transport is the operator's trade, made knowingly."""
    import logging
    from types import SimpleNamespace

    from app.server.runner import WorkflowRunner

    monkeypatch.setattr("app.models._tokens_per_second", lambda: 30.0)
    monkeypatch.setattr("app.config.load_settings", lambda environment=None: SimpleNamespace(openai_base_url=TUNNEL))
    # The probe of the server is the network edge: the server is there.
    monkeypatch.setattr("app.models.endpoint_probe.describe_model_endpoint",
                        lambda settings: SimpleNamespace(reachable=True, detail=""))

    with caplog.at_level(logging.WARNING, logger="app.server.runner"):
        WorkflowRunner._require_a_reachable_model(SimpleNamespace())  # does not raise

    assert any("trycloudflare.com" in record.getMessage() for record in caplog.records)
