"""A helper's model calls carry a `prompt_cache_key` that stays the same from one to the next, and that no two calls
running at the same time share (LF.2456).

A fan-out part's key ended in a random value and a graph node's one-shot call sent none, so on a server that keeps its
prompt cache by key no helper's request reused the opening of the one before it; and a helper called inside an agent's
stage went out under the agent's key and took the place of its conversation. The session header a balancer spreads calls
by is as it was: a value of its own for every part and one-shot call (LF.1576).
"""
from __future__ import annotations

import json
import threading
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from langchain_core.messages import HumanMessage

from app import models
from app.models import session_header
from app.observability.direct_calls import config_for_this_run, mapped_in_this_context
from app.observability.log_context import _TASK_RUN
from app.observability.transcript import asked_for

HEADER = "X-Olla-Session-ID"
LOCAL = "http://gpu:9090/v1"


class _Server:
    """A model server that keeps each request's text, key and session, and can hold calls until `at_once` are in it."""

    def __init__(self, address: str = LOCAL, at_once: int = 1) -> None:
        self.seen: list[dict] = []
        self.together = threading.Barrier(at_once)
        self.model = models.CompatibleChatOpenAI(
            model="m", base_url=address, api_key="k", max_retries=0,
            http_client=httpx.Client(transport=httpx.MockTransport(self._answer)))

    def _answer(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        self.seen.append({"text": body["messages"][-1]["content"], "key": body.get("prompt_cache_key"),
                          "session": request.headers.get(HEADER)})
        self.together.wait(timeout=20)
        return httpx.Response(200, json={
            "id": "x", "object": "chat.completion", "created": 0, "model": "m",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}]})

    def ask(self, text: str, helper: str = "rewritten_fixes") -> None:
        self.model.invoke([HumanMessage(content=text)], **config_for_this_run("defect_fix", helper))

    def keys(self) -> list[str | None]:
        return [request["key"] for request in self.seen]


@pytest.fixture(autouse=True)
def _a_run(tmp_path, monkeypatch):
    monkeypatch.setenv("MODEL_CALL_GATE_DIR", str(tmp_path))
    for name in ("MODEL_SESSION_HEADER", "MODEL_SESSION_SCOPE", "OPENAI_ENDPOINT_KIND", "MODEL_CACHE_HINTS"):
        monkeypatch.delenv(name, raising=False)
    token = _TASK_RUN.set("run-one")
    yield
    _TASK_RUN.reset(token)
    assert session_header._PLACES == {}, "every place taken was given back"


def test_one_shot_calls_of_one_helper_share_a_key_and_no_session():
    server = _Server()
    server.ask("first file")
    server.ask("second file")
    server.ask("where is it", helper="localisation")

    assert server.keys() == ["run-one:rewritten_fixes:0"] * 2 + ["run-one:localisation:0"]
    sessions = [request["session"] for request in server.seen]
    assert len(set(sessions)) == 3 and all(session.startswith("run-one:") for session in sessions)


def test_a_call_is_named_by_the_module_that_makes_it_unless_it_names_itself():
    token = _TASK_RUN.set("run-one")
    try:
        assert config_for_this_run("x")["config"]["metadata"]["app_helper"] == __name__.rsplit(".", 1)[-1]
        assert config_for_this_run("x", "diagnosis")["config"]["metadata"]["app_helper"] == "diagnosis"
    finally:
        _TASK_RUN.reset(token)


@pytest.mark.parametrize("stage", ["", "defect_fix_2_3"], ids=["a graph node's", "inside a stage"])
def test_parts_running_together_have_keys_of_their_own_and_the_next_fan_out_takes_them_again(stage):
    server = _Server(at_once=3)
    with asked_for(stage, "run-one"):
        for wave in ("first", "second"):
            with ThreadPoolExecutor(max_workers=3) as pool:
                mapped_in_this_context(pool, lambda n: server.ask(f"{wave} {n}"), [1, 2, 3])

    owner = f"run-one:{stage}" if stage else "run-one"
    expected = {f"{owner}:rewritten_fixes:{place}" for place in range(3)}
    assert set(server.keys()[:3]) == set(server.keys()[3:]) == expected
    assert len({request["session"] for request in server.seen}) == 6


def test_a_part_s_later_calls_keep_its_key_while_its_siblings_run():
    server = _Server(at_once=2)

    def a_part(number: int) -> None:
        server.ask(f"part {number}")
        server.ask(f"part {number}, again")

    with ThreadPoolExecutor(max_workers=2) as pool:
        mapped_in_this_context(pool, a_part, [1, 2])

    by_part = {n: {r["key"] for r in server.seen if r["text"].startswith(f"part {n}")} for n in (1, 2)}
    assert all(len(keys) == 1 for keys in by_part.values()) and by_part[1] != by_part[2]


def test_parts_of_a_fan_out_inside_a_part_share_no_key_with_it_or_its_siblings():
    server = _Server(at_once=4)

    def outer(number: int) -> None:
        with ThreadPoolExecutor(max_workers=2) as inner:
            mapped_in_this_context(inner, lambda n: server.ask(f"{number}.{n}"), [1, 2])

    with ThreadPoolExecutor(max_workers=2) as pool:
        mapped_in_this_context(pool, outer, [1, 2])

    assert len(set(server.keys())) == 4


def test_two_calls_a_part_makes_at_the_same_time_share_no_key():
    import contextvars

    server = _Server(at_once=2)

    def a_part(_: int) -> None:
        with ThreadPoolExecutor(max_workers=2) as plain:
            asked = [plain.submit(contextvars.copy_context().run, server.ask, f"side {n}") for n in (1, 2)]
            [one.result() for one in asked]

    with ThreadPoolExecutor(max_workers=1) as pool:
        mapped_in_this_context(pool, a_part, [1])

    assert len(set(server.keys())) == 2


def test_a_part_or_a_call_that_fails_gives_its_place_back(monkeypatch):
    server = _Server()

    def fails(_: int) -> None:
        raise ValueError("no")

    with ThreadPoolExecutor(max_workers=1) as pool, pytest.raises(ValueError):
        mapped_in_this_context(pool, fails, [1])
    with monkeypatch.context() as patched, pytest.raises(ValueError):
        patched.setattr(models.CompatibleChatOpenAI, "_generate_once", lambda self, *a, **k: fails(1))
        server.ask("refused")
    server.ask("next")

    assert server.keys() == ["run-one:rewritten_fixes:0"]


def test_a_helper_inside_an_agent_s_stage_has_its_own_key_and_the_agent_keeps_its_conversation():
    server = _Server()
    with asked_for("specialist_backend_1", "run-one"):
        server.model.invoke([HumanMessage(content="the agent's turn")])
        server.ask("a question", helper="ask_specification")
        server.model.invoke([HumanMessage(content="the agent's next turn")])

    agent = "run-one:specialist_backend_1"
    assert server.keys() == [agent, f"{agent}:ask_specification:0", agent]
    assert {request["session"] for request in server.seen} == {agent}, "the header is the agent's, as documented"


def test_a_call_that_names_no_helper_and_no_stage_sends_no_key():
    server = _Server()
    server.model.invoke([HumanMessage(content="measure")])

    assert server.keys() == [None]


def test_a_hosted_server_is_given_the_helper_s_key_where_one_is_known():
    server = _Server("https://api.example-host.com/v1")
    server.ask("first")
    server.model.invoke([HumanMessage(content="no helper named")])

    assert server.keys() == ["run-one:rewritten_fixes:0", "run-one"]


def test_a_session_for_each_request_leaves_the_key_the_helper_s(monkeypatch):
    monkeypatch.setenv("MODEL_SESSION_SCOPE", "request")
    server = _Server()
    server.ask("first")
    server.ask("second")

    assert server.keys() == ["run-one:rewritten_fixes:0"] * 2


def test_a_long_run_and_stage_leave_the_helper_and_its_place_in_a_bounded_key():
    server = _Server()
    with asked_for("s" * 400, "run-one"):
        server.ask("first", helper="h h" * 40)

    key = server.keys()[0]
    assert len(key) <= 200 and key.startswith("run-one:sss") and key.endswith(":0") and " " not in key


def test_a_place_that_cannot_be_taken_costs_the_call_nothing(monkeypatch):
    def broken(*_: object) -> None:
        raise RuntimeError("no place")

    server = _Server()
    monkeypatch.setattr(session_header, "_a_place_in", broken)
    server.ask("first")

    assert server.keys() == [None]


def test_the_metadata_of_the_graph_around_a_call_is_kept(monkeypatch):
    monkeypatch.setattr("langgraph.config.get_config", lambda: {"metadata": {"langgraph_node": "fixes"},
                                                                "configurable": {"app_run_id": "run-one"}})

    assert config_for_this_run("defect_fix", "diagnosis")["config"]["metadata"] == {
        "langgraph_node": "fixes", "app_helper": "diagnosis"}


def test_a_hosted_api_is_sent_no_key_it_may_find_too_long():
    """A host that refuses a long key refuses the call, and every later call of the run then goes out with no key."""
    server = _Server("https://api.example-host.com/v1")
    run = _TASK_RUN.set("0f8c2f0a-6f0e-4c55-9b7e-1d6f5a2b3c4d")
    try:
        with asked_for("principal_architect", "0f8c2f0a-6f0e-4c55-9b7e-1d6f5a2b3c4d"):
            server.ask("first", helper="specification_revision")
            server.ask("second", helper="specification_revision")
            server.ask("other", helper="specification_meaning")
    finally:
        _TASK_RUN.reset(run)

    first, second, other = server.keys()
    assert first == second != other and first.startswith("0f8c2f0a-6f0e-4c55-9b7e-1d6f5a2b3c4d:")
    assert all(len(key) <= 64 for key in server.keys())
