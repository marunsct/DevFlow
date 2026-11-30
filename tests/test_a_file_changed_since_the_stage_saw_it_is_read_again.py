"""A file changed since the stage last saw it is read again while reading is withheld; a refused call is not a repeat.

Measured on a parallel run (LF.1851): a database builder edited `main.py`, the backend builder beside it edited the
file twice more, and the database builder's reads of it were refused - "withheld at this point of the stage ... Use
what this conversation already holds", also through `head` - while each edit it sent from its old copy was told "the
file changed after you last read it ... Read the file again". Across 250 stored transcripts, 19 refused reads in 11
runs were of a file another stage had written since the reader last saw it.

And (LF.1852): the builder's `ls` of a folder, refused as withheld three times, was told on the third that it
"returned exactly what it returned the 2 previous times ... nothing you asked about has changed": a note about a
listing that was never made.
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import BaseModel

from app.agents import settled_answer, stage_memory
from app.agents.repeated_queries import build_repeated_query_middleware
from app.agents.settled_answer import build_settled_answer_middleware
from app.agents.shell_reads import build_shell_read_middleware
from app.tools import seen_content

MAIN = "svc/app/main.py"
FIRST = "from app.routes import router\n\napp = make_app()\n"
CHANGED = "from app.routes import router\nfrom app.limits import reset_limits\n\napp = make_app()\n"
OFFERED = ("read_file", "grep", "ls", "write_artifact", "edit_artifact", "run_terminal_command")


class Answer(BaseModel):
    changed_files: list[str]


class _Request(SimpleNamespace):
    def override(self, **changes):
        return _Request(**{**self.__dict__, **changes})


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """A builder with thinking off for the rest of its stage (its reads decided file by file), in one stage visit."""
    monkeypatch.setenv("STABLE_TOOLS", "on")
    monkeypatch.setenv("FIRST_REREAD_ANSWERED", "off")
    monkeypatch.setenv("FIX_STAGE_CALL_CAP", "off")
    monkeypatch.setattr(settled_answer, "_thinking_stays_off_for_the_stage", lambda *a, **k: True)
    (tmp_path / "svc" / "app").mkdir(parents=True)
    (tmp_path / MAIN).write_text(FIRST, encoding="utf-8")
    with stage_memory.remembering("a-database-builder-thread"):
        yield tmp_path
    stage_memory.forget_everything()


def _numbered(text: str) -> str:
    return "\n".join(f"{number:>6}\t{line}" for number, line in enumerate(text.splitlines(), 1))


def _read_tool(root: Path):
    """The read tool at the edge: the file's numbered text from disk, its version recorded as seen, as `read_file`
    records it."""
    def read(request):
        path = request.tool_call["args"]["file_path"]
        text = (root / path).read_text(encoding="utf-8")
        seen_content.remember(path, text)
        return ToolMessage(content=_numbered(text), tool_call_id=request.tool_call["id"], name="read_file")
    return read


def _holding_the_read() -> list:
    return [HumanMessage(content="Build the database layer"),
            AIMessage(content="", tool_calls=[{"name": "read_file", "id": "r1", "args": {"file_path": MAIN}}]),
            ToolMessage(content=_numbered(FIRST), tool_call_id="r1", name="read_file")]


def _after_a_summary() -> list:
    """What a fitted request still holds of the visit: its request and its latest search, no read."""
    return [HumanMessage(content="Build the database layer"),
            AIMessage(content="", tool_calls=[{"name": "grep", "id": "g1", "args": {"pattern": "def reset_"}}]),
            ToolMessage(content="svc/app/limits.py:4: def reset_limits(", tool_call_id="g1", name="grep")]


def _a_model_call(middlewares, messages) -> None:
    for middleware in middlewares:
        middleware.wrap_model_call(_Request(messages=messages, tools=[SimpleNamespace(name=n) for n in OFFERED],
                                            model=None, model_settings={}), lambda request: None)


def _read(guard, root: Path, path: str = MAIN) -> ToolMessage:
    call = SimpleNamespace(tool_call={"name": "read_file", "id": "c1", "args": {"file_path": path}})
    return guard.wrap_tool_call(call, _read_tool(root))


def _another_stage_writes(root: Path) -> None:
    (root / MAIN).write_text(CHANGED, encoding="utf-8")


@pytest.mark.parametrize("conversation", [_holding_the_read, _after_a_summary], ids=["held", "summarised"])
def test_a_file_another_stage_changed_is_read_although_reading_is_decided_file_by_file(workspace, conversation):
    guard = build_settled_answer_middleware(Answer, "specialist_database", 40, str(workspace))
    _a_model_call([guard], _after_a_summary())
    _read(guard, workspace)
    _a_model_call([guard], conversation())
    _another_stage_writes(workspace)

    again = _read(guard, workspace)

    assert "reset_limits" in again.content


@pytest.mark.parametrize("conversation", [_holding_the_read, _after_a_summary], ids=["held", "summarised"])
def test_an_unchanged_file_is_still_refused(workspace, conversation):
    guard = build_settled_answer_middleware(Answer, "specialist_database", 40, str(workspace))
    _a_model_call([guard], _after_a_summary())
    _read(guard, workspace)
    _a_model_call([guard], conversation())

    again = _read(guard, workspace)

    assert again.status == "error" and again.content.startswith("Refusing")


def test_a_changed_file_is_read_once_per_change(workspace):
    guard = build_settled_answer_middleware(Answer, "specialist_database", 40, str(workspace))
    _a_model_call([guard], _after_a_summary())
    _read(guard, workspace)
    _a_model_call([guard], _after_a_summary())
    _another_stage_writes(workspace)
    _read(guard, workspace)
    _a_model_call([guard], _after_a_summary())

    assert _read(guard, workspace).status == "error"


def test_a_changed_file_is_read_after_the_read_tool_is_withheld_whole(workspace):
    guard = build_settled_answer_middleware(Answer, "specialist_database", 40, str(workspace))
    others = [f"svc/app/m_{number}.py" for number in range(15)]
    for path in others:
        (workspace / path).write_text("value = 1\n", encoding="utf-8")
    for path in [MAIN, *others]:  # sixteen reads while withheld: the read tool goes whole from the next call
        _a_model_call([guard], _after_a_summary())
        _read(guard, workspace, path)
    _a_model_call([guard], _after_a_summary())
    _another_stage_writes(workspace)

    assert "reset_limits" in _read(guard, workspace).content


def test_a_command_that_reads_a_changed_file_is_answered_with_its_lines(workspace):
    guard = build_settled_answer_middleware(Answer, "specialist_database", 40, str(workspace))
    shell = build_shell_read_middleware(str(workspace))
    _a_model_call([guard], _after_a_summary())
    _read(guard, workspace)
    _a_model_call([guard, shell], _holding_the_read())
    _another_stage_writes(workspace)
    call = SimpleNamespace(tool_call={"name": "run_terminal_command", "id": "c2",
                                      "args": {"command": ["head", "-20", MAIN]}})

    answer = shell.wrap_tool_call(call, lambda request: ToolMessage(content="not answered", tool_call_id="c2"))

    assert "reset_limits" in answer.content


def test_a_listing_refused_three_times_is_not_said_to_have_returned_the_same():
    middleware = build_repeated_query_middleware()
    refusal = ("Refusing: `ls` is withheld at this point of the stage and was not run. Use what this conversation "
               "already holds. The tools you may call now: `edit_artifact`, `write_artifact`.")
    call = SimpleNamespace(tool_call={"name": "ls", "id": "l1", "args": {"path": "svc/alembic"}})

    answers = [middleware.wrap_tool_call(call, lambda request: ToolMessage(content=refusal, tool_call_id="l1",
                                                                           name="ls", status="error"))
               for _ in range(3)]

    assert [answer.content for answer in answers] == [refusal] * 3
