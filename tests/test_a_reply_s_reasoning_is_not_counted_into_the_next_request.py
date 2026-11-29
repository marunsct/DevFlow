"""A reply's reasoning, which no later request carries, is not counted into the next request's size (LF.1720).

Measured live: a re-planning technical lead on a server giving each request 93,184 tokens (room 62,123) replied
with 6,963 and 16,447 output tokens, nearly all reasoning returned apart from the reply's text. The next request
carries only the text, the calls and the last 800 characters of that reasoning, but the summariser's estimate added
every output token: 57,448 and 64,551 against 50,798 and 48,376 real, past the trigger measured past the opening
(about 55,300) and the room's margin. The stage was summarised twice with about 6,000 tokens of room before its
trigger, and after each summary read again the four files it had just read (Program.cs, the store, the unit tests,
the suite's service script).
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from langchain.agents.middleware.types import ModelRequest, ModelResponse
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.models import request_fit, server_profile

SLOT = 93_184
#: The record's reply before the first summary: reported input and output, and its reasoning's length.
INPUT, OUTPUT, REASONING_CHARS = 47_040, 6_963, 25_242


@pytest.fixture
def lead(monkeypatch, tmp_path):
    """The lead's summariser as `role_agent` builds it, on the record's slot and reply reserve."""
    request_fit.forget()
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("MODEL_CONTEXT_WINDOW", "100000")
    monkeypatch.setenv("MODEL_MAX_OUTPUT_TOKENS", "32000")
    for name in ("CTX_SOFT_TRIGGER_RATIO", "CTX_MAX_TOKENS", "SUMMARISE_LATER_WITH_HEADROOM",
                 "REPLY_ROOM_SIZED_PER_ROLE", "FIX_STAGES_STUB_OLD_READS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(server_profile, "current", lambda: SimpleNamespace(slot_context=SLOT))
    monkeypatch.setattr(server_profile, "read_for", lambda: None)
    note = AIMessage(content="## Found\nNone\n## Decided\nNone\n## Changed\nNone\n## Left\nPlan the fix.")
    monkeypatch.setattr("app.agents.role_agent.build_default_chat_model",
                        lambda *a, **k: GenericFakeChatModel(messages=iter([note] * 10)))
    from app.agents.role_agent import _compaction_middleware

    (middleware,) = _compaction_middleware("technical_lead")
    yield middleware
    request_fit.forget()


def _reply(n: int, reported: int, output: int, reasoning: int, paths: list[str]) -> AIMessage:
    kept = {"reasoning_content": ("The failing test reads the list after each refused post. " * 20)[-800:]} \
        if reasoning else {}
    return AIMessage(
        content="", id=f"ai{n}", additional_kwargs=kept,
        tool_calls=[{"id": f"call{n}-{k}", "name": "read_file", "args": {"file_path": p}} for k, p in enumerate(paths)],
        usage_metadata={"input_tokens": reported, "output_tokens": output, "total_tokens": reported + output},
        response_metadata={"model_provider": "genericfakechatmodel", "reasoning_chars": reasoning})


def _results(n: int, sizes: list[int]) -> list[ToolMessage]:
    return [ToolMessage(content=("  1  var x = 1;\n" * (size // 15 + 1))[:size], tool_call_id=f"call{n}-{k}",
                        id=f"tool{n}-{k}") for k, size in enumerate(sizes)]


def _conversation(reasoning: int) -> list:
    """The lead's opening, its reads of the product and the suite, then the record's reply and its two reads."""
    messages: list = [HumanMessage(content="Plan the milestone for this sprint.\n" * 2_000, id="ask")]
    earlier = [(27_013, 668, "/api/src/Program.cs", 4_529), (28_700, 90, "/api/src/Store.cs", 12_426),
               (32_300, 85, "/api/src/Note.cs", 186), (32_400, 70, "/api/src/INoteStore.cs", 272),
               (32_500, 75, "/api/tests/StoreTests.cs", 8_024), (34_800, 113, "/api/acceptance/service.cjs", 3_977),
               (36_000, 80, "/api/playwright.config.js", 2_265), (36_700, 60, "/api/package.json", 267),
               (36_800, 95, "/api/acceptance/notes.spec.js", 12_620)]
    for n, (reported, output, path, size) in enumerate(earlier):
        messages.append(_reply(n, reported, output, 0, [path]))
        messages.extend(_results(n, [size]))
    messages.append(_reply(9, INPUT, OUTPUT, reasoning, ["/api/acceptance/criteria.spec.js", "/api/start.sh"]))
    return [*messages, *_results(9, [12_293, 120])]


def _call(middleware, messages):
    seen: list = []

    def handler(request):
        seen.append(request.messages)
        return ModelResponse(result=[AIMessage(content="done")])

    request = ModelRequest(model=middleware._lc_helper.model, messages=messages, state={"messages": messages}, tools=[])
    result = middleware.wrap_model_call(request, handler)
    command = getattr(result, "command", None)
    return seen[-1], (command.update.get("_summarization_event") if command is not None else None)


def test_a_reply_that_was_mostly_reasoning_leaves_the_next_request_whole_while_it_has_room(lead):
    sent, summarised = _call(lead, _conversation(REASONING_CHARS))

    assert summarised is None, "a request of about 51,000 tokens, under its trigger, was summarised"
    assert "tool0-0" in [getattr(m, "id", None) for m in sent], "the first reads are still in the request"


def test_a_reply_whose_output_is_all_text_still_counts_whole(lead):
    """The same usage with no reasoning returned apart: every output token is in the reply's text, and the next
    request is past the trigger as before."""
    _, summarised = _call(lead, _conversation(0))

    assert summarised is not None


def test_the_reply_counts_as_what_it_puts_in_the_next_request():
    request_fit.forget()

    counted = request_fit.reply_tokens_resent(_reply(1, INPUT, OUTPUT, REASONING_CHARS, ["/api/a.cs"]))

    assert 0 < counted < 500, "800 characters of carried reasoning and one call, not 6,963 tokens"
