"""A read of lines the request does not hold runs while reading is withheld whole, unless only the answer is left
(LF.2040).

Measured over 60 finished runs (external review verification 2026-12-04): reading was withheld whole 142 times, and 86
of those refusals (61%) were of lines the request did not hold - a summary had taken them out, or the file was never
read. 60 of the 86 left the stage only the tools that change a file; the next call was an edit or a write 29 times and
no call at all 36 times. The refusal said truthfully that the text was not held (LF.1861), but the stage still changed
files it could not read. Such a read now runs, inside the bounds the visit already has (4 reads of one file, 16 in a
visit), and a read of lines the request holds is still refused, saying where they are.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import BaseModel

from app.agents import settled_answer, stage_memory
from app.agents.settled_answer import build_settled_answer_middleware, withheld_now

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
FROM_DISK = "read from disk"
OFFERED = ("read_file", "grep", "ls", "write_artifact", "edit_artifact", "delete_artifact", "run_terminal_command")
HELD = "app/routes.py"
NOT_HELD = "app/models.py"


class Answer(BaseModel):
    changed_files: list[str]


class _Request(SimpleNamespace):
    def override(self, **changes):
        return _Request(**{**self.__dict__, **changes})


def _after_a_summary(calls_before: int) -> list:
    """A fix stage's conversation after a summary that carried `calls_before` calls: it read `HELD` and edited
    another file."""
    return [
        HumanMessage(content="Summary of the work so far: the defect is in the routes.",
                     additional_kwargs={"harness_calls_before": calls_before}),
        AIMessage(content="", tool_calls=[{"name": "read_file", "id": "h1", "args": {"file_path": HELD}}]),
        ToolMessage(content="     1\tfrom app import models\n     2\troutes = []", tool_call_id="h1", name="read_file"),
        AIMessage(content="", tool_calls=[{"name": "edit_artifact", "id": "e1",
                                           "args": {"file_path": "app/views.py", "old": "[]", "new": "[1]"}}]),
        ToolMessage(content="Edited app/views.py", tool_call_id="e1", name="edit_artifact"),
    ]


def _stalled() -> list:
    """A stage whose last five results gave it nothing new: reading is withheld whole, its writers kept."""
    messages: list = [HumanMessage(content="Fix the failing check")]
    for number in range(5):
        messages.append(AIMessage(content="", tool_calls=[{"name": "grep", "id": f"g{number}",
                                                           "args": {"pattern": f"name{number}"}}]))
        messages.append(ToolMessage(content="grep returned exactly what it returned before", tool_call_id=f"g{number}",
                                    name="grep"))
    return messages


@pytest.fixture
def stage(monkeypatch, tmp_path):
    monkeypatch.setenv("STABLE_TOOLS", "on")
    monkeypatch.setenv("FIRST_REREAD_ANSWERED", "off")
    monkeypatch.setenv("FIX_STAGE_CALL_CAP", "off")
    monkeypatch.setenv("REREAD_AFTER_A_SUMMARY", "off")
    monkeypatch.setattr(settled_answer, "_thinking_stays_off_for_the_stage", lambda *a, **k: False)
    guard = build_settled_answer_middleware(Answer, "defect_fix", 40, repo_root=str(tmp_path))
    with stage_memory.remembering("a-fixer-thread"):
        yield guard
    stage_memory.forget_everything()


def _a_call(guard, messages: list) -> None:
    guard.wrap_model_call(_Request(messages=messages, tools=[SimpleNamespace(name=n) for n in OFFERED], model=None,
                                   model_settings={}), lambda request: None)


def _read(guard, path: str, offset: int = 0, call_id: str = "r1") -> ToolMessage:
    args = {"file_path": path, **({"offset": offset, "limit": 200} if offset else {})}
    call = SimpleNamespace(tool_call={"name": "read_file", "id": call_id, "args": args})
    return guard.wrap_tool_call(call, lambda request: ToolMessage(content=FROM_DISK, tool_call_id=call_id))


def test_on_a_writing_stage_s_last_calls_a_read_of_a_file_not_held_runs(stage):
    """The captured sequence: a fix stage, a summary, only the writing tools left, a read of a file never held."""
    _a_call(stage, _after_a_summary(calls_before=36))
    assert "read_file" in withheld_now() and "write_artifact" not in withheld_now()

    answer = _read(stage, NOT_HELD)

    assert answer.content == FROM_DISK and answer.status != "error"


def test_a_read_of_lines_the_conversation_holds_is_still_refused_and_says_where(stage):
    _a_call(stage, _after_a_summary(calls_before=36))

    answer = _read(stage, HELD)

    assert answer.status == "error" and answer.content != FROM_DISK
    assert HELD in answer.content and "are in this conversation" in answer.content


def test_the_fifth_read_of_one_file_is_refused_and_asks_for_the_answer_or_the_blockers(stage):
    _a_call(stage, _after_a_summary(calls_before=36))

    answers = [_read(stage, NOT_HELD, offset=200 * n + 1, call_id=f"r{n}") for n in range(5)]

    assert [answer.content == FROM_DISK for answer in answers] == [True] * 4 + [False]
    assert NOT_HELD in answers[-1].content and "`blockers`" in answers[-1].content
    assert not BANNED.search(re.sub(r"'[^']*'", "", answers[-1].content))


def test_the_seventeenth_read_of_a_visit_is_refused_and_asks_for_the_answer_or_the_blockers(stage):
    _a_call(stage, _after_a_summary(calls_before=36))

    answers = [_read(stage, f"app/part_{n}.py", call_id=f"r{n}") for n in range(17)]

    assert [answer.content == FROM_DISK for answer in answers] == [True] * 16 + [False]
    assert "structured response" in answers[-1].content and "`blockers`" in answers[-1].content


def test_with_only_the_answer_left_a_read_of_a_file_not_held_is_still_refused(stage):
    _a_call(stage, _after_a_summary(calls_before=38))

    answer = _read(stage, NOT_HELD)

    assert answer.status == "error" and answer.content != FROM_DISK
    assert "does not hold the lines" in answer.content


def test_a_read_that_ran_while_stalled_does_not_keep_the_stage_stalled(stage):
    """A refusal of a read withheld whole counts as nothing new, so refused reads of files never held kept a stage
    stalled call after call; a read that runs is new, and the stage's looking tools come back."""
    messages = _stalled()
    _a_call(stage, messages)
    assert {"read_file", "grep"} <= withheld_now()
    answer = _read(stage, NOT_HELD, call_id="n1")

    _a_call(stage, [*messages, AIMessage(content="", tool_calls=[{"name": "read_file", "id": "n1",
                                                                     "args": {"file_path": NOT_HELD}}]), answer])

    assert "grep" not in withheld_now()


def test_a_command_that_only_reads_a_file_not_held_is_answered_as_a_read_while_stalled(stage, tmp_path):
    from app.agents.shell_reads import build_shell_read_middleware

    (tmp_path / "app").mkdir()
    (tmp_path / NOT_HELD).write_text("class Note:\n    title = ''\n")
    _a_call(stage, _stalled())
    assert "read_file" in withheld_now() and "run_terminal_command" not in withheld_now()
    shell = build_shell_read_middleware(str(tmp_path))
    call = SimpleNamespace(tool_call={"name": "run_terminal_command", "id": "c1", "args": {"command": ["cat", NOT_HELD]}})

    answer = shell.wrap_tool_call(call, lambda request: ToolMessage(content="ran the command", tool_call_id="c1"))

    assert "class Note:" in answer.content and answer.status != "error"
