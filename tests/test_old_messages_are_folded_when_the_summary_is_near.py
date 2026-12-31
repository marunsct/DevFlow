"""A conversation's old messages are shortened in one rewrite when it nears its summary, not ten at a time from half
the window on (behind `OLD_MESSAGES_FOLDED_WHEN_NEEDED`).

Measured on one model server's request log: 476 follow-up calls a day (7%) rewrote six or more earlier messages and
computed 21,000 tokens each, because the server's cache holds only up to the first rewritten message.
"""
from __future__ import annotations

import json
import re
from itertools import pairwise
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from app.agents import stage_memory
from app.agents.fold_when_needed import NAME, NEAR, when_needed_switch
from app.agents.observation_folding import FOLDED
from app.models import CompatibleChatOpenAI, server_profile

BANNED = {"task", "tasks", "to-do", "todo", "button", "click", "checkbox"}
SERVER = "http://model-server:2001/v1"
#: The old results folded in each of sixty requests before the switch was there.
FOLDED_TODAY = [n for n, calls in ((0, 25), (11, 2), (15, 5), (18, 5), (22, 5), (26, 5), (30, 5), (33, 5), (37, 3))
                for _ in range(calls)]
#: What each call's framing and opening take on the server, beside the conversation.
FRAMING_TOKENS = 8_000


@pytest.fixture(autouse=True)
def _the_deployment(monkeypatch, tmp_path):
    monkeypatch.setattr("app.server.runtime_settings.effective_environment", lambda *a, **k: {
        "LLM_PROVIDER": "local", "OPENAI_BASE_URL": SERVER, "OPENAI_MODEL": "m", "OPENAI_API_KEY": "k"})
    for name in ("MODEL_CONTEXT_WINDOW", "CTX_MAX_TOKENS", "CTX_KEEP_MESSAGES", "FIX_STAGES_STUB_OLD_READS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("OBSERVATION_FOLDING", "on")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("CTX_STORE_ROOT", str(tmp_path / "context"))
    monkeypatch.setenv("RUN_TRANSCRIPT", "on")
    monkeypatch.setattr(server_profile, "_RECORDED", server_profile.ServerProfile(slots=4, slot_context=100_000))
    monkeypatch.setattr(server_profile, "_DESTINATION", (SERVER, "m"))
    monkeypatch.setattr(server_profile, "_TRIED", True)
    stage_memory.forget_everything()
    yield
    stage_memory.forget_everything()


class _Request(SimpleNamespace):
    def override(self, **changes):
        return _Request(**{**self.__dict__, **changes})


def _characters(messages: list) -> int:
    return sum(len(str(m.content)) + len(json.dumps(getattr(m, "tool_calls", None) or "")) for m in messages)


class _Stage:
    """A stage that reads and writes, each request compacted as a stage's is and answered with the usage a server
    would report for it."""

    def __init__(self, monkeypatch, result: int = 6_000) -> None:
        self.monkeypatch, self.result = monkeypatch, result
        self.messages: list = [HumanMessage(content="Build the service.")]
        self.state: dict = {}
        self.summaries = 0
        self.requests: list[list] = []
        self.built_again()

    def built_again(self) -> None:
        from app.agents.role_agent import _compaction_middleware

        model = CompatibleChatOpenAI(model="m", base_url=SERVER, api_key="k", max_retries=0)
        self.compaction = _compaction_middleware("specialist_backend_1", model)[0]
        self.monkeypatch.setattr(type(self.compaction), "_create_summary", self._summary)

    def _summary(self, *_a, **_k) -> str:
        self.summaries += 1
        return "What was done so far."

    def call(self) -> list:
        n = len(self.requests)
        seen: list = []
        answer = self.compaction.wrap_model_call(
            _Request(messages=list(self.messages), system_message=SystemMessage(content="You build."), tools=[],
                     state={"messages": list(self.messages), **self.state}, model=None, runtime=None),
            lambda request: seen.append(request.messages) or SimpleNamespace(result=[]))
        update = getattr(getattr(answer, "command", None), "update", None)
        if update:
            self.state.update(update)
        sent = seen[-1]
        self.requests.append(sent)
        path = f"app/f{n}.py"
        call = ({"id": f"c{n}", "name": "write_artifact",
                 "args": {"relative_path": path, "content": f"{n} written\n" * 300}} if n % 4 == 3
                else {"id": f"c{n}", "name": "read_file", "args": {"file_path": path}})
        tokens = FRAMING_TOKENS + _characters(sent) // 4
        self.messages += [
            AIMessage(content="", tool_calls=[call],
                      usage_metadata={"input_tokens": tokens, "output_tokens": 50, "total_tokens": tokens + 50}),
            ToolMessage(content=f"{n} ".ljust(60 if n % 4 == 3 else self.result, "x"), tool_call_id=f"c{n}",
                        name=call["name"]),
        ]
        return sent

    def run(self, calls: int) -> _Stage:
        for _ in range(calls):
            self.call()
        return self


def _run_until_folded(stage: _Stage) -> None:
    for _ in range(90):
        if any(FOLDED in str(m.content) for m in stage.call()):
            return
    raise AssertionError("nothing was folded in 90 calls")


def _rewrites(requests: list[list]) -> int:
    """The requests that do not begin with the whole request before them."""
    def plain(messages):
        return [(m.type, str(m.content), str(getattr(m, "tool_calls", ""))) for m in messages]

    return sum(plain(after)[:len(before)] != plain(before)
               for before, after in pairwise(requests))


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setenv(NAME, "on")


@pytest.mark.parametrize("result", [2_000, 6_000, 12_000])
def test_a_long_stage_rewrites_its_old_messages_less_often_with_no_more_summaries(monkeypatch, result):
    monkeypatch.setenv(NAME, "off")
    before = _Stage(monkeypatch, result).run(60)
    monkeypatch.setenv(NAME, "on")
    after = _Stage(monkeypatch, result).run(60)

    assert _rewrites(after.requests) < _rewrites(before.requests)
    assert after.summaries <= before.summaries


def test_nothing_is_rewritten_until_the_summary_is_near(monkeypatch, on):
    stage = _Stage(monkeypatch).run(60)
    first = next(i for i, sent in enumerate(stage.requests) if any(FOLDED in str(m.content) for m in sent))

    assert _rewrites(stage.requests[:first]) == 0
    trigger = stage.compaction._lc_helper.trigger[1]
    reached = stage.messages[2 * first - 1].usage_metadata["input_tokens"]
    assert reached > 0.8 * NEAR * trigger


def test_what_was_shortened_stays_so_for_a_stage_built_again(monkeypatch, on):
    """A gated call interrupts the graph and the agent is built anew on resume."""
    with stage_memory.remembering("stage-1"):
        stage = _Stage(monkeypatch)
        _run_until_folded(stage)
        before = stage.requests[-1]
        stage.built_again()
        after = stage.call()

    assert [str(m.content) for m in after[:len(before)]] == [str(m.content) for m in before]


def test_another_conversation_of_the_stage_starts_whole(monkeypatch, on):
    with stage_memory.remembering("stage-1"):
        stage = _Stage(monkeypatch)
        _run_until_folded(stage)
        other = _Stage(monkeypatch)
        other.messages = [HumanMessage(content="Build another service.")]
        other.run(8)

    assert not any(FOLDED in str(m.content) for sent in other.requests for m in sent)


def _folded(sent: list) -> int:
    return sum(FOLDED in str(m.content) for m in sent)


def test_with_the_switch_off_old_messages_are_folded_ten_at_a_time_from_half_the_window(monkeypatch):
    monkeypatch.delenv(NAME, raising=False)

    assert [_folded(sent) for sent in _Stage(monkeypatch).run(60).requests] == FOLDED_TODAY


def test_a_stage_whose_memory_was_lost_is_not_sent_everything_again(monkeypatch, on):
    """Another process may carry the conversation on, and one process forgets its oldest stages."""
    with stage_memory.remembering("stage-1"):
        stage = _Stage(monkeypatch).run(75)
        assert _folded(stage.requests[-1]) > 20
        stage_memory.forget_everything()
        stage.built_again()
        after = stage.call()

    assert _folded(after) > 20 and _characters(after) < 1.1 * _characters(stage.requests[-2])


@pytest.mark.parametrize("again", [False, True], ids=["the call", "the call made again"])
def test_a_rewrite_that_makes_room_is_not_followed_by_a_summary(monkeypatch, on, again):
    """The last reply's reported size still counts what the rewrite took out."""
    from app.models import request_fit

    stage = _Stage(monkeypatch, 4_000).run(40)
    assert _folded(stage.requests[-1]) == 0
    room = request_fit.room_tokens(stage.compaction._reserve(), window=stage.compaction._window)
    last = next(i for i in range(len(stage.messages) - 1, -1, -1) if stage.messages[i].type == "ai")
    tokens = int(room * request_fit.MARGIN)
    stage.messages[last] = stage.messages[last].model_copy(update={
        "usage_metadata": {"input_tokens": tokens, "output_tokens": 50, "total_tokens": tokens + 50}})
    messages = list(stage.messages)
    if again:
        stage.call()
        stage.messages = messages

    assert _folded(stage.call()) > 5
    assert stage.summaries == 0


def test_a_full_slot_shortens_old_messages_whatever_the_trigger_says(monkeypatch, on):
    monkeypatch.setattr("app.models.request_fit.room_tokens", lambda *a, **k: 52_000)
    stage = _Stage(monkeypatch, 4_000)
    _run_until_folded(stage)

    assert stage.messages[-4].usage_metadata["input_tokens"] < 0.95 * 52_000
    assert stage.summaries == 0


def test_the_run_s_transcript_says_a_rewrite_was_held_back(monkeypatch, on, tmp_path):
    from app.observability import switch_firing, transcript

    with transcript.asked_for("specialist_backend_1", "run-n"):
        _Stage(monkeypatch).run(40)

    records = [json.loads(line) for line in (tmp_path / "transcripts" / "run-n.jsonl").read_text().splitlines()]
    acted = [r for r in records if r["kind"] == "old_messages_folded_when_needed"]
    assert len(acted) == 1 and acted[0]["messages"] >= 10
    assert NAME in switch_firing.fired(acted)


def test_the_new_wording_avoids_the_banned_words():
    assert not set(re.findall(r"[\w-]+", when_needed_switch.explanation.lower())) & BANNED
