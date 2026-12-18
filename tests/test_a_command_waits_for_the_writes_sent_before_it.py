"""A command sent in one reply after a write runs on the written file, not the one before it.

The tool node runs every call of a reply at the same time. Writes are held to one at a time by the repository's
mutation lock and commands to one at a time per workspace by the sandbox's, but those are two different locks, so a
write and a command of one reply overlapped. Measured over twelve runs: ten replies held a write and a command
together (an edit and the test run meant to check it), and in the samples opened the command's result was logged
before the write's - the tests ran on the file as it was before the edit.

Now the calls that change the workspace keep the reply's order against each other: a command waits for the writes
and commands sent before it, a write for the commands sent before it. Reads, and writes beside writes, still run
together.
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from pathlib import Path

from langchain.agents.middleware.types import ToolCallRequest
from langchain_core.messages import AIMessage, ToolMessage

from app.tools import sandbox

OLD, NEW = "before\n", "after\n"


def _call(name: str, **args) -> dict:
    return {"name": name, "id": uuid.uuid4().hex, "args": args}


def _a_command_that_reads(root: Path, seen: list[str], monkeypatch) -> None:
    """The sandbox's runner, replaced by one that reads the file from the workspace as the command runs."""

    def fake_run(command, repo_root, role_name="general", category="default", extra_env=None,
                 working_directory=None):
        seen.append((Path(repo_root) / "app" / "value.txt").read_text(encoding="utf-8"))
        return {"stdout": seen[-1], "stderr": "", "returncode": "0"}

    monkeypatch.setattr(sandbox.SandboxExecutor, "_run", staticmethod(fake_run))


def _a_slow_write(monkeypatch, seconds: float = 0.5) -> None:
    """The write tool, made slow before its write lands, so a command that does not wait for it reads the old file."""
    import app.tools.agent_toolkit as toolkit

    real = toolkit.write_approved_artifact

    def slow(*args, **kwargs):
        time.sleep(seconds)
        return real(*args, **kwargs)

    monkeypatch.setattr(toolkit, "write_approved_artifact", slow)


def test_a_role_agent_runs_the_command_on_the_file_the_write_left(tmp_path: Path, monkeypatch) -> None:
    from a_role_agent import run_a_role_agent

    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "value.txt").write_text(OLD, encoding="utf-8")
    seen: list[str] = []
    _a_command_that_reads(tmp_path, seen, monkeypatch)
    _a_slow_write(monkeypatch)
    reply = AIMessage(content="", tool_calls=[
        _call("write_artifact", relative_path="app/value.txt", content=NEW),
        _call("run_terminal_command", command=["cat", "app/value.txt"]),
    ])

    from app.tools.agent_toolkit import build_terminal_command_tool

    run_a_role_agent(tmp_path, monkeypatch, [reply], approve=2,
                     extra_tools=[build_terminal_command_tool(str(tmp_path))])

    assert seen == [NEW]


def _run_together(middleware, reply: AIMessage, handler) -> list[ToolMessage]:
    """Every call of `reply` through the middleware at once, as the tool node runs them."""
    results: list[ToolMessage] = []
    threads = [
        threading.Thread(target=lambda call=call: results.append(middleware.wrap_tool_call(
            ToolCallRequest(tool_call=call, tool=None, state={"messages": [reply]}, runtime=None), handler)))
        for call in reply.tool_calls
    ]
    # Started last first, so a call that does not wait for the one before it is the first to run.
    for thread in reversed(threads):
        thread.start()
        time.sleep(0.02)
    for thread in threads:
        thread.join(timeout=10)
    return results


def _recording_handler(log: list[str], guard: threading.Lock, seconds: float = 0.2):
    def handler(request: ToolCallRequest) -> ToolMessage:
        call = request.tool_call
        with guard:
            log.append(f"start {call['name']}")
        time.sleep(seconds)
        with guard:
            log.append(f"end {call['name']}")
        return ToolMessage(content=json.dumps({"ok": True}), tool_call_id=call["id"], name=call["name"])

    return handler


def test_a_write_waits_for_a_command_sent_before_it() -> None:
    from app.agents.reply_order import build_reply_order_middleware

    log: list[str] = []
    reply = AIMessage(content="", tool_calls=[
        _call("run_terminal_command", command=["make"]),
        _call("edit_artifact", relative_path="a.txt", find="x", replace="y"),
    ])

    _run_together(build_reply_order_middleware(), reply, _recording_handler(log, threading.Lock()))

    assert log == ["start run_terminal_command", "end run_terminal_command", "start edit_artifact",
                   "end edit_artifact"]


def test_reads_and_writes_beside_each_other_still_run_together() -> None:
    from app.agents.reply_order import build_reply_order_middleware

    log: list[str] = []
    reply = AIMessage(content="", tool_calls=[
        _call("read_file", file_path="a.txt"),
        _call("write_artifact", relative_path="b.txt", content="b"),
        _call("grep", pattern="x"),
        _call("write_artifact", relative_path="c.txt", content="c"),
        _call("read_file", file_path="d.txt"),
    ])

    started = time.monotonic()
    _run_together(build_reply_order_middleware(), reply, _recording_handler(log, threading.Lock(), seconds=0.4))
    took = time.monotonic() - started

    # Five calls of 0.4 s each: together they take about one call's time, one after another five times that.
    assert len(log) == 10
    assert all(entry.startswith("start") for entry in log[:5]), log
    assert took < 1.2, took


def test_a_call_that_never_runs_does_not_hold_the_ones_after_it(monkeypatch) -> None:
    """A write refused before it reaches the tool is never seen here; the command after it is not held for good."""
    import app.agents.reply_order as reply_order

    monkeypatch.setattr(reply_order, "NOT_STARTED_AFTER", 0.2)
    log: list[str] = []
    reply = AIMessage(content="", tool_calls=[
        _call("write_artifact", relative_path="a.txt", content="a"),
        _call("run_terminal_command", command=["make"]),
    ])
    middleware = reply_order.build_reply_order_middleware()
    handler = _recording_handler(log, threading.Lock(), seconds=0.0)

    started = time.monotonic()
    middleware.wrap_tool_call(
        ToolCallRequest(tool_call=reply.tool_calls[1], tool=None, state={"messages": [reply]}, runtime=None), handler)

    assert log == ["start run_terminal_command", "end run_terminal_command"]
    assert time.monotonic() - started < 2
