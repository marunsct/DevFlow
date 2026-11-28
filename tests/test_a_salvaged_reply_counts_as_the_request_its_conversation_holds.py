"""A reply salvaged from its own reasoning counts as the request its conversation holds, not both calls (LF.1700).

Measured live: a re-planning technical lead on a server giving each request 93,184 tokens (32,000 held for the reply)
had a request of about 42,000 tokens; its reply was cut off at the cap while reasoning and salvaged - the request sent
again with the kept reasoning after it. The two calls' usage was summed onto the answer (88,548 input tokens), every
trigger that reads the last reply's usage took that for the next request, and the stage was summarised at the next
call with 15,000 tokens of room left: 5 of its 8 summaries came straight after a salvaged reply, each dropping the
files it had just read, which it read again. Over 14 runs 22 of 112 summaries came straight after one.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from langchain.agents.middleware.types import ModelRequest, ModelResponse
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from app.models import reply_salvage, request_fit, server_profile

SLOT = 93_184
#: The record's salvaged reply: the cut-off call, and the call that answered from its reasoning.
CUT = {"input_tokens": 42_000, "output_tokens": 4_093, "total_tokens": 46_093}
ANSWER_PROMPT, ANSWER_OUTPUT = 46_455, 140
REASONING = "The ids drift because notes from earlier files persist in one database. " * 300


@pytest.fixture
def stage(monkeypatch, tmp_path):
    """A stage's summariser as `role_agent` builds it, on the record's slot and reply reserve, with salvage on."""
    request_fit.forget()
    reply_salvage.forget()
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("MODEL_CONTEXT_WINDOW", "100000")
    monkeypatch.setenv("MODEL_MAX_OUTPUT_TOKENS", "32000")
    monkeypatch.setenv("REPLY_SALVAGE", "on")
    for name in ("CTX_SOFT_TRIGGER_RATIO", "CTX_MAX_TOKENS", "SUMMARISE_LATER_WITH_HEADROOM",
                 "REPLY_ROOM_SIZED_PER_ROLE", "FIX_STAGES_STUB_OLD_READS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(server_profile, "current", lambda: SimpleNamespace(slot_context=SLOT))
    monkeypatch.setattr(server_profile, "read_for", lambda: None)
    note = AIMessage(content="## Found\nNone\n## Decided\nNone\n## Changed\nNone\n## Left\nPlan the fix.")
    monkeypatch.setattr("app.agents.role_agent.build_default_chat_model",
                        lambda *a, **k: GenericFakeChatModel(messages=iter([note] * 10)))
    reply_salvage.keep("local-model", reply_salvage.Support(shape="reasoning_field", tools=True, continuation=True,
                                                            model="local-model"))
    from app.agents.role_agent import _compaction_middleware

    (middleware,) = _compaction_middleware("technical_lead")
    yield middleware
    request_fit.forget()
    reply_salvage.forget()


class _Server:
    def create(self, **payload):
        return {"choices": [{"finish_reason": "tool_calls", "message": {"role": "assistant", "content":
                "The suite shares one database; reading the last spec file.", "tool_calls": None}}],
                "usage": {"prompt_tokens": ANSWER_PROMPT, "completion_tokens": ANSWER_OUTPUT,
                          "total_tokens": ANSWER_PROMPT + ANSWER_OUTPUT}}


def _model():
    def result_of(response):
        usage = response["usage"]
        return ChatResult(generations=[ChatGeneration(
            message=AIMessage(
                content=response["choices"][0]["message"]["content"],
                tool_calls=[{"id": "call-s", "name": "read_file", "args": {"file_path": "/api/acceptance/c.spec.js"}}],
                usage_metadata={"input_tokens": usage["prompt_tokens"], "output_tokens": usage["completion_tokens"],
                                "total_tokens": usage["total_tokens"]},
                response_metadata={"model_provider": "genericfakechatmodel"}),
            generation_info={"finish_reason": "tool_calls"})])

    return SimpleNamespace(
        model_name="local-model", openai_api_base="http://server/v1", client=_Server(), max_tokens=32_000,
        request_timeout=1800, _served_by=lambda: ("http://server/v1", "local-model"),
        _get_request_payload=lambda messages, stop=None, **kw: {"model": "local-model", "messages": [
            {"role": "user", "content": "Plan the sprint."}], "max_completion_tokens": 32_000, **kw},
        _create_chat_result=result_of,
    )


def _salvaged() -> ChatResult:
    """The record's cut-off reply, salvaged from its reasoning."""
    cut = ChatResult(generations=[ChatGeneration(
        message=AIMessage(content="", usage_metadata=dict(CUT),
                          response_metadata={"model_provider": "genericfakechatmodel"}),
        generation_info={"finish_reason": "length"})])
    reply_salvage.remember_reasoning(REASONING)
    return reply_salvage.salvaged(_model(), [HumanMessage(content="Plan the sprint.")], cut)


#: The lead's calls before the salvaged one, from the record: (reported input, reported output, each result's size).
EARLIER = [(33_602, 63, [460]), (33_800, 56, [460]), (33_991, 110, [25, 16]), (34_133, 65, [121]),
           (34_239, 80, [16]), (34_517, 84, [3_281]), (35_317, 195, [15_906, 4_126, 4_565]),
           (41_246, 275, [2_257])]


def _conversation(answer: AIMessage) -> list:
    """The lead's opening and its reads up to 41,246 reported tokens, then the salvaged reply and its read."""
    messages: list = [HumanMessage(content="Plan the milestone for this sprint.\n" * 3_000, id="ask")]
    for n, (reported, output, sizes) in enumerate(EARLIER):
        messages.append(AIMessage(
            content="Reading what the suite runs.", id=f"ai{n}",
            tool_calls=[{"id": f"call{n}-{k}", "name": "read_file", "args": {"file_path": f"/api/f{n}-{k}.go"}}
                        for k in range(len(sizes))],
            usage_metadata={"input_tokens": reported, "output_tokens": output, "total_tokens": reported + output},
            response_metadata={"model_provider": "genericfakechatmodel"}))
        messages.extend(ToolMessage(content=("x = 1\n" * (size // 6 + 1))[:size], tool_call_id=f"call{n}-{k}",
                                    id=f"tool{n}-{k}") for k, size in enumerate(sizes))
    answer.id = "salvaged"
    return [*messages, answer, ToolMessage(content="y = 2\n" * 1_300, tool_call_id="call-s", id="read-after")]


def _call(middleware, messages):
    seen: list = []

    def handler(request):
        seen.append(request.messages)
        return ModelResponse(result=[AIMessage(content="done")])

    request = ModelRequest(model=middleware._lc_helper.model, messages=messages, state={"messages": messages}, tools=[])
    result = middleware.wrap_model_call(request, handler)
    command = getattr(result, "command", None)
    return seen[-1], (command.update.get("_summarization_event") if command is not None else None)


def test_the_read_after_a_salvaged_reply_is_sent_whole_while_its_request_has_room(stage):
    answer = _salvaged().generations[0].message
    messages = _conversation(answer)

    sent, summarised = _call(stage, messages)

    assert summarised is None, "a request of about 45,000 tokens in a 62,123-token room was summarised"
    assert [m.id for m in sent[-2:]] == ["salvaged", "read-after"]
    assert "tool0-0" in [m.id for m in sent], "the reads before the salvaged reply are still in the request"


def test_a_salvaged_reply_still_records_what_both_its_calls_spent(stage, tmp_path):
    from app.observability.transcript import build_transcript_callback

    result = _salvaged()
    build_transcript_callback("run-salvage", "technical_lead").on_llm_end(
        SimpleNamespace(generations=[result.generations], llm_output=None))

    [line] = [json.loads(row) for row in (tmp_path / "transcripts" / "run-salvage.jsonl").read_text().splitlines()
              if '"model_response"' in row]
    assert line["usage"]["input_tokens"] == 88_455
    assert line["usage"]["output_tokens"] == 4_233
