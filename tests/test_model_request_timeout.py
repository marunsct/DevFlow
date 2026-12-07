"""One model call cannot wait forever.

The alternative to setting this is not "no timeout" but the OpenAI SDK's
default - `Timeout(connect=5, read=600, write=600, pool=600)` - a value nobody
here chose.

Measured on a local llama.cpp server. Twice a request has wedged: the server
reported `llamacpp:requests_processing 1` with `prompt_tokens_total` AND
`tokens_predicted_total` both frozen across a 25-second sample, while the GPU
sat at 88%. A slow generation still moves those counters; a wedged one moves
neither. One run lost 22 minutes to it in `tools_models`; one run
never produced a single event.

The retry is cheap: on one run the identical request succeeded in 66
seconds once the first attempt was abandoned.

A full-length answer is 13,000 tokens and the slowest model measured makes 33
tokens a second, so no timeout may be under 394 seconds.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from app.models import _request_timeout

#: 13,000 tokens at the slowest measured 33 tokens a second.
A_FULL_ANSWER_ON_THE_SLOWEST_MODEL = 394


def test_it_can_be_raised(monkeypatch) -> None:
    monkeypatch.setenv("MODEL_REQUEST_TIMEOUT_SECONDS", "900")

    assert _request_timeout() == 900.0  # above the derived floor, so honoured


@pytest.mark.parametrize("asked", ["10", "30", "not-a-number"])
def test_it_cannot_be_set_below_what_an_answer_needs(monkeypatch, asked) -> None:
    """A timeout under the longest legitimate call turns real work into
    retries, which is the more expensive mistake; garbage falls back rather than
    raising, since this is read while building a model."""
    monkeypatch.setenv("MODEL_REQUEST_TIMEOUT_SECONDS", asked)

    assert _request_timeout() >= A_FULL_ANSWER_ON_THE_SLOWEST_MODEL


def _timeout_of(model) -> float | None:
    """The client's request timeout, whichever name its library gives it."""
    for name in ("request_timeout", "default_request_timeout", "timeout"):
        if getattr(model, name, None) is not None:
            return float(getattr(model, name))
    return None


@pytest.mark.parametrize("provider,base_url", [
    ("local", "http://gpu:9090/v1"), ("anthropic", ""), ("gemini", ""),
])
def test_every_model_built_here_carries_it(provider, base_url) -> None:
    """Reaching five of six construction sites is the mistake this codebase has
    made four times: the primary and the fallback of every provider."""
    from app.config import load_settings
    from app.models import build_default_chat_model

    settings = replace(
        load_settings({"LLM_PROVIDER": "local", "OPENAI_BASE_URL": base_url or "http://gpu:9090/v1",
                       "OPENAI_API_KEY": "k", "MODEL_NAME": "m"}),
        llm_provider=provider, openai_base_url=base_url, anthropic_api_key="a", google_api_key="g",
        model_name=f"m-{provider}",
    )

    model = build_default_chat_model(settings=settings)

    built = [model.runnable, *model.fallbacks]
    assert len(built) == 2
    assert all(A_FULL_ANSWER_ON_THE_SLOWEST_MODEL <= _timeout_of(part) < 600 for part in built), built


def test_streaming_is_not_enabled_on_the_model() -> None:
    """It is the better fix and it does not work through the agent.

    Setting `streaming` puts `stream: true` in the payload while langchain
    still routes through the non-streaming `_generate`, which is handed an
    `openai.Stream` it cannot read:

        ValueError: Unexpected response type from OpenAI-compatible endpoint.
        Expected a dict or openai.BaseModel, got Stream

    That killed one run on its first model call. It passes when a model
    is built and invoked directly, which is how it reached a deploy; the agent
    invokes a *bound* model and takes a different path. This test exists so
    the next attempt starts from a reproduction through `langchain.agents`.
    """
    from app.models import CompatibleChatOpenAI

    assert CompatibleChatOpenAI.model_fields["streaming"].default is False


def test_a_slower_model_can_be_declared(monkeypatch) -> None:
    """Lowering it only lengthens the timeout, so a wrong value here costs
    patience rather than correctness."""
    from app.models import _request_timeout, _tokens_per_second

    monkeypatch.setenv("MODEL_TOKENS_PER_SECOND", "10")

    assert _tokens_per_second() == 10.0
    assert _request_timeout() >= 1300  # 13,000 tokens at 10 tok/s


@pytest.mark.parametrize("bad", ["0", "-5", "not-a-number"])
def test_a_nonsense_rate_falls_back_rather_than_dividing_by_zero(monkeypatch, bad) -> None:
    """This is read while building a model; an infinite wait is worse than a
    wrong one."""
    from app.models import _tokens_per_second

    monkeypatch.setenv("MODEL_TOKENS_PER_SECOND", bad)

    assert _tokens_per_second() == 30.0
