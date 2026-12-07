"""After a stage's first call, the workspace digest is a status line, not a brief.

The digest is appended as the final message of every model call. That position
is right for the prefix cache - everything before it is unchanged from call to
call - but the last message is the one a model answers, and it ended "Read the
files you actually need." After a tool result, that is an instruction to read.

It was obeyed. On one run `specialist_backend_1` wrote `app.js` at 06:26:02
and then opened seven of its next nine turns as though arriving for the first
time - "Both files already exist from a prior run. Let me read ... and verify" -
re-issuing the same `read_file` pair, `wc -l`, `node --check` and `grep
innerHTML` while its history grew from 32 messages to 51. Across the twelve runs
before it, 20 to 49% of every `read_file` came back as content the stage
already had.

Nothing here is about any language: the digest lists whatever the workspace
holds.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.agents.workspace_digest import build_workspace_digest_middleware, render_workspace_digest


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    (tmp_path / "task-manager").mkdir()
    (tmp_path / "task-manager" / "app.js").write_text(
        "export function addTask(t) {\n  return t;\n}\n", encoding="utf-8"
    )
    (tmp_path / "task-manager" / "package.json").write_text('{"name": "x"}\n', encoding="utf-8")
    return tmp_path


class _Request:
    def __init__(self, messages: list) -> None:
        self.messages = messages

    def override(self, **changes):
        return _Request(changes.get("messages", self.messages))


def _last_message(messages: list, repo: Path) -> str:
    seen = {}

    def handler(final):
        seen["messages"] = final.messages
        return SimpleNamespace(result=[])

    build_workspace_digest_middleware(str(repo)).wrap_model_call(_Request(messages), handler)
    last = seen["messages"][-1]
    return " ".join((last["content"] if isinstance(last, dict) else last.content).split())


#: The production shape once a stage has acted: task, reply, tool result.
AFTER_A_TOOL_RESULT = [
    HumanMessage(content="Create app.js."),
    AIMessage(content="", tool_calls=[{"name": "read_file", "args": {"file_path": "a"}, "id": "c1"}]),
    ToolMessage(content="@@ lines 1-3 of 3 @@ ...", tool_call_id="c1"),
]
AS_DICTS = [{"role": "user", "content": "Create app.js."}, {"role": "assistant", "content": "ok"}]


@pytest.mark.parametrize("opening", [
    [HumanMessage(content="Create app.js.")],
    # A restart can put several messages in front of a stage that has done nothing.
    [HumanMessage(content="What the last attempt found..."), HumanMessage(content="Create app.js.")],
], ids=["the-request-alone", "a-carried-summary-first"])
def test_the_opening_call_still_says_to_read_what_you_need(workspace: Path, opening) -> None:
    """Before the model has done anything, orienting it is the point."""
    assert "Read the files you actually need" in _last_message(opening, workspace)


@pytest.mark.parametrize("acted", [AFTER_A_TOOL_RESULT, AS_DICTS], ids=["messages", "dicts"])
def test_a_later_call_s_digest_is_a_status_line_and_the_last_message(workspace: Path, acted) -> None:
    """The regression: the instruction to read was obeyed. It also ended "carry on from where you left off", and one
    run's test round answered "I'll continue from where I left off" after every tool result; and one stage, seeing
    "(36 lines)" under "the same listing as before" after an edit that kept the length, read the file six more times.
    It stays the last message: earlier, it would change the prompt prefix and lose the server's prefix cache."""
    last = _last_message(acted, workspace)

    assert last.startswith("The workspace as it stands now")
    assert "Read the files you actually need" not in last
    assert "not a new request" in last and "attached automatically to every call" in last
    assert "left off" not in last and "carry on" not in last
    assert "nothing was interrupted" in last and "the conversation above it is unbroken" in last
    assert "the same listing as before" not in last
    assert "names and line counts, not contents" in last
    assert "an edit that kept a file's length leaves its entry looking the same" in last


def test_a_later_call_s_digest_shows_what_was_just_written(workspace: Path) -> None:
    """The reason it is sent on every call at all."""
    (workspace / "task-manager" / "app.test.js").write_text("test\n", encoding="utf-8")

    assert "app.test.js" in _last_message(AFTER_A_TOOL_RESULT, workspace)


def test_both_forms_carry_the_same_files(workspace: Path) -> None:
    opening = render_workspace_digest(workspace)
    refresh = render_workspace_digest(workspace, refresh=True)

    for name in ("task-manager/app.js", "task-manager/package.json"):
        assert name in opening and name in refresh
