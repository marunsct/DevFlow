"""A server that answers a forced tool call with "tool_choice must be auto or none" is offered the tool instead.

Measured on a run that sent one stage's calls to a local server: seven calls in half a minute were refused with
400 "tool_choice must be auto or none", none matched the refusals the harness knew (it names thinking or reasoning
mode, or lists string values), so the call was raised and the run failed there. The wording is a refusal of a
forced call too: the call is asked again with the tool offered, and so is every later call to that server.
"""

from __future__ import annotations

import httpx
import openai
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from app import models
from app.models import CompatibleChatOpenAI, refuses_a_forced_tool_while_thinking

TOOL = {"type": "function", "function": {"name": "answer", "parameters": {"type": "object", "properties": {}}}}


def _refusal() -> openai.BadRequestError:
    body = {"error": {"message": "tool_choice must be auto or none", "type": "invalid_request_error", "code": None}}
    request = httpx.Request("POST", "http://server.example/v1/chat/completions")
    return openai.BadRequestError(f"Error code: 400 - {body}", response=httpx.Response(400, request=request), body=body)


def test_the_wording_is_recognised_as_a_refusal_of_a_forced_call():
    assert refuses_a_forced_tool_while_thinking(_refusal())


def test_the_call_is_asked_again_with_the_tool_offered(monkeypatch):
    model = CompatibleChatOpenAI(model="served", base_url="http://server.example/v1", api_key="k", max_retries=0)
    sent: list = []

    def paced(self, messages, stop=None, run_manager=None, **kwargs):
        payload = self._get_request_payload(messages, stop=stop, **kwargs)
        sent.append(payload.get("tool_choice"))
        if payload.get("tool_choice") not in (None, "auto"):
            raise _refusal()
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content="ok"))])

    monkeypatch.setattr(CompatibleChatOpenAI, "_generate_paced", paced)
    monkeypatch.setattr(models, "_NO_FORCED_TOOL_WHILE_THINKING", set())
    bound = model.bind_tools([TOOL], tool_choice="any")

    assert bound.invoke([HumanMessage(content="answer")]).content == "ok"
    assert sent[-1] in (None, "auto")
