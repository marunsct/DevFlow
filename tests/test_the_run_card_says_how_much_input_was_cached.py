"""The run card says how many of a run's input tokens the server had cached, and never a zero the server did not say."""

from __future__ import annotations

import pytest
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, LLMResult

from app.observability.cost_tracker import CostTrackingCallbackHandler, cost_from_transcript, forget_run, run_cost
from app.server.models import RunCostSummary

RUN = "run-cached-card"


def _reply(tokens_in: int, details: dict | None) -> LLMResult:
    usage = {"input_tokens": tokens_in, "output_tokens": 10, "total_tokens": tokens_in + 10}
    if details is not None:
        usage["input_token_details"] = details
    return LLMResult(generations=[[ChatGeneration(message=AIMessage(content="ok", usage_metadata=usage))]])


@pytest.fixture
def handler(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("RUN_TRANSCRIPT", "true")
    forget_run(RUN)
    yield CostTrackingCallbackHandler(RUN, provider="local", model="coder")
    forget_run(RUN)


def _shown() -> tuple[int, int]:
    """What the API sends the card: cached tokens, and how many calls reported any figure."""
    summary = RunCostSummary(**run_cost(RUN).summary())
    return summary.cached_tokens, summary.cache_reported_requests


def test_replies_that_report_cached_tokens_raise_the_run_s_cached_count(handler):
    handler.on_llm_end(_reply(1000, {"cache_read": 700}))
    handler.on_llm_end(_reply(2000, {"cache_read": 1500}))

    assert _shown() == (2200, 2)


@pytest.mark.parametrize("details", [None, {}])
def test_a_reply_that_says_nothing_of_a_cache_is_not_counted_as_zero_cached(handler, details):
    handler.on_llm_end(_reply(1000, details))

    assert _shown() == (0, 0)
    assert run_cost(RUN).prompt_tokens == 1000


def test_a_cache_that_was_reported_and_not_hit_is_a_reported_zero(handler):
    handler.on_llm_end(_reply(1000, {"cache_read": 0}))

    assert _shown() == (0, 1)


def test_an_unstreamed_reply_s_cached_tokens_are_counted(handler):
    usage = {"prompt_tokens": 1000, "completion_tokens": 10, "total_tokens": 1010,
             "prompt_tokens_details": {"cached_tokens": 640}}
    handler.on_llm_end(LLMResult(generations=[], llm_output={"token_usage": usage}))

    assert _shown() == (640, 1)


def _record(tokens_in: int, **more) -> None:
    from app.observability import transcript

    transcript.record(RUN, "drafting", "model_response",
                      usage={"input_tokens": tokens_in, "output_tokens": 10, "total_tokens": tokens_in + 10, **more})


def test_a_total_rebuilt_from_the_transcript_keeps_the_cached_count_and_reads_older_lines(handler):
    _record(1000, input_token_details={"cache_read": 400})
    _record(1000)  # a line of before the server reported its cache

    total = cost_from_transcript(RUN, "local", "coder")

    assert (total.cached_tokens, total.cache_reported_requests, total.successful_requests) == (400, 1, 2)


def test_a_restarted_worker_carries_the_cached_count_on(handler):
    _record(1000, input_token_details={"cache_read": 400})
    forget_run(RUN)  # a new process holds nothing of the run

    CostTrackingCallbackHandler(RUN, provider="local", model="coder").on_llm_end(_reply(1000, {"cache_read": 600}))

    assert _shown() == (1000, 2)


def test_a_cost_record_kept_before_the_cached_count_still_loads():
    kept = {"estimated_cost_usd": 0.0, "total_tokens": 1010, "prompt_tokens": 1000, "completion_tokens": 10,
            "successful_requests": 1, "priced_requests": 1, "unpriced_requests": 0, "fully_priced": True,
            "prices_as_of": "2026-10"}

    assert RunCostSummary(**kept).cache_reported_requests == 0
