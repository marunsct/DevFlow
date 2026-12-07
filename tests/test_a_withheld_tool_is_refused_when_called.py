"""A call to a tool the model call withheld is refused, not run, and the refusal names what is left.

Measured: a planning stage on a 1-bit model sent one withheld query 23 times; each ran. A per-role audit over 30 runs
found 57 refusals of withheld tools in 18 runs; each said only "the tools you were offered", and stages called another
withheld tool next.

With `STABLE_TOOLS` on (plan PX.2) a withheld tool stays on the list and is refused when called: tools are rendered
into the system prompt, so a list that changes inside a stage makes the server prefill the conversation again - the
first break behind 30-31% of uncached input on two gate runs (PX.1). Off, the list narrows as before.
"""
from __future__ import annotations

import os
import re
from types import SimpleNamespace
from unittest import mock

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import BaseModel

from app.agents.settled_answer import IDENTICAL_ANSWERS_BEFORE_WITHHOLDING_THE_TOOL, build_settled_answer_middleware

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
SAME = "[This `glob` returned exactly what it returned the 3 previous times you ran it in this stage.]"


class Plan(BaseModel):
    goal: str


class _Request:
    def __init__(self, messages, tools):
        self.messages, self.tools = messages, tools

    def override(self, **changes):
        return _Request(changes.get("messages", self.messages), changes.get("tools", self.tools))


def _repeated_glob() -> list:
    messages: list = [HumanMessage(content="plan")]
    for n in range(IDENTICAL_ANSWERS_BEFORE_WITHHOLDING_THE_TOOL):
        messages.append(AIMessage(content="", id=f"a{n}", tool_calls=[{"name": "glob", "args": {"pattern": "*"}, "id": f"c{n}"}]))
        messages.append(ToolMessage(content=SAME, tool_call_id=f"c{n}"))
    return messages


def _sent(switch):
    tools = [SimpleNamespace(name=name) for name in ("glob", "ls", "read_file")]
    middleware = build_settled_answer_middleware(Plan, "scrum_master", 120)
    sent = []
    with mock.patch.dict(os.environ, {"STABLE_TOOLS": switch}):
        middleware.wrap_model_call(_Request(_repeated_glob(), tools), lambda r: sent.append(r))
    return middleware, sent[0]


def _call(middleware, name):
    return middleware.wrap_tool_call(SimpleNamespace(tool_call={"name": name, "args": {}, "id": "x"}), lambda r: "ran")


@pytest.mark.parametrize("switch", ["on", "off"])
def test_a_withheld_tool_is_refused_and_an_offered_one_runs(switch):
    middleware, _ = _sent(switch)

    refused = _call(middleware, "glob")

    assert isinstance(refused, ToolMessage) and "was not run" in refused.content
    assert not BANNED.search(refused.content)
    assert _call(middleware, "ls") == "ran"


def test_on_the_list_is_unchanged_and_the_call_is_told_the_tool_is_refused():
    _, sent = _sent("on")
    assert [tool.name for tool in sent.tools] == ["glob", "ls", "read_file"]
    told = sent.messages[-1]["content"]
    assert "`glob`" in told and "refused if called" in told and not BANNED.search(told)


def test_off_the_list_narrows_as_before():
    _, sent = _sent("off")
    assert "glob" not in [tool.name for tool in sent.tools]


def test_nothing_is_refused_when_nothing_was_withheld():
    middleware = build_settled_answer_middleware(Plan, "scrum_master", 120)
    middleware.wrap_model_call(_Request([HumanMessage(content="plan")], [SimpleNamespace(name="glob")]), lambda r: r)
    assert _call(middleware, "glob") == "ran"


def test_a_withheld_tool_stays_refused_when_the_agent_is_built_again_to_resume_a_pause():
    """A call that needs approval pauses the graph and the agent is built afresh to run it, with no model
    call first: a withheld write ran after its pause."""
    from app.agents import stage_memory
    from app.agents.settled_answer import _NOTHING_NEW, _REFUSED

    tools = [SimpleNamespace(name=name) for name in ("glob", "ls")]
    with stage_memory.remembering("run-x:scrum_master"):
        first = build_settled_answer_middleware(Plan, "scrum_master", 120)
        first.wrap_model_call(_Request(_repeated_glob(), tools), lambda r: r)
        refused = _call(build_settled_answer_middleware(Plan, "scrum_master", 120), "glob")
    assert isinstance(refused, ToolMessage), "the rebuilt agent still refuses it"
    assert _REFUSED.search(refused.content) and _NOTHING_NEW.search(refused.content), "counted as refused and as nothing new"


def test_on_a_spent_research_share_leaves_its_tools_listed(monkeypatch):
    from app.tools import research

    monkeypatch.setattr(research, "spent", lambda kind: True)
    tools = [SimpleNamespace(name=name) for tools in research._TOOL_OF.values() for name in tools] + [SimpleNamespace(name="ls")]
    middleware = research.build_research_share_middleware()
    for switch, kept in (("on", len(tools)), ("off", 1)):
        sent = []
        with mock.patch.dict(os.environ, {"STABLE_TOOLS": switch}):
            middleware.wrap_model_call(_Request([HumanMessage(content="x")], tools), lambda r: sent.append(r))
        assert len(sent[0].tools) == kept


def test_a_stage_whose_reading_was_done_for_it_is_refused_a_lookup_its_tools_stay_listed_for():
    """Held listed under the switch, the research tools of an architect whose research was done ran up to
    their whole shares; they had not been offered at all."""
    from app.tools import research

    with research.researched(True):
        refusal = research.over_its_share("documentation")
    assert refusal and "done for it" in refusal
    assert not BANNED.search(refusal)


def _refusal(withheld, offered=None):
    middleware = build_settled_answer_middleware(Plan, "defect_fix_1_0", 60)
    middleware._set_withheld(withheld, offered)
    request = SimpleNamespace(tool_call={"name": sorted(withheld)[0], "id": "c1", "args": {"file_path": "a.py"}})
    return str(middleware.wrap_tool_call(request, lambda r: "ran").content)


def test_the_refusal_names_the_tools_still_left():
    said = _refusal({"read_file", "ls"}, {"read_file", "ls", "edit_artifact", "run_terminal_command"})
    assert "is withheld at this point of the stage and was not run" in said, "the stall guards still read it"
    assert "The tools you may call now: `edit_artifact`, `run_terminal_command`." in said
    assert not BANNED.search(said)


def test_with_none_left_it_says_to_answer():
    assert "No tool is left to you: return your structured response now." in _refusal({"read_file"}, {"read_file"})


def test_with_what_is_left_unrecorded_the_refusal_says_so_plainly():
    said = _refusal({"ls"})
    assert "Use the tools you were offered on this call." in said and "No tool is left" not in said
