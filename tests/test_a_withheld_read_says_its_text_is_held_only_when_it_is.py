"""A read refused while reading is withheld, and the stall notice, say a file's text is held only when it is (LF.1861).

Measured over 54 runs: the whole-tool refusal "is withheld at this point of the stage ... Use what this conversation
already holds" answered 221 reads with a known answer, and for 101 of them (46%) the request held neither the lines nor
the file - a summary had taken them out, or the stage had never read the file. And a stage stalled on refused reads
was told "the files are in the project memory at the start of this conversation" when they were not.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import BaseModel

from app.agents import stage_memory
from app.agents.project_memory import HELD_POINTER
from app.agents.settled_answer import build_settled_answer_middleware
from app.agents.shell_reads import build_shell_read_middleware

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
FROM_DISK = "read from disk"
OFFERED = ("read_file", "grep", "ls", "write_artifact", "edit_artifact", "run_terminal_command")
MODELS = "app/models.py"
ROUTES = "app/routes.py"


class Answer(BaseModel):
    changed_files: list[str]


class _Request(SimpleNamespace):
    def override(self, **changes):
        return _Request(**{**self.__dict__, **changes})


def _with_only_the_answer_left() -> list:
    """A writing stage with all six of its calls spent; its conversation holds one read of `app/models.py`. Only here
    is a read of lines the request does not hold refused (LF.2040): with more left, it runs."""
    messages: list = [HumanMessage(content="Build the routes"),
                      AIMessage(content="", tool_calls=[{"name": "read_file", "id": "m1",
                                                         "args": {"file_path": MODELS}}]),
                      ToolMessage(content="     1\tclass Item:\n     2\t    pass\n", tool_call_id="m1",
                                  name="read_file")]
    for number in range(5):
        messages.append(AIMessage(content="", tool_calls=[{"name": "ls", "id": f"l{number}", "args": {"path": f"d{number}"}}]))
        messages.append(ToolMessage(content=f"d{number}/a.py", tool_call_id=f"l{number}", name="ls"))
    return messages


@pytest.fixture
def a_stage_with_reading_withheld(monkeypatch):
    monkeypatch.setenv("STABLE_TOOLS", "on")
    monkeypatch.setenv("FIRST_REREAD_ANSWERED", "off")
    monkeypatch.setenv("FIX_STAGE_CALL_CAP", "off")
    guard = build_settled_answer_middleware(Answer, "specialist_backend", 6)
    with stage_memory.remembering("a-stage-thread"):
        guard.wrap_model_call(_Request(messages=_with_only_the_answer_left(),
                                       tools=[SimpleNamespace(name=n) for n in OFFERED], model=None,
                                       model_settings={}), lambda request: None)
        yield guard
    stage_memory.forget_everything()


def _read(guard, path: str) -> str:
    call = SimpleNamespace(tool_call={"name": "read_file", "id": "r1", "args": {"file_path": path}})
    return str(guard.wrap_tool_call(call, lambda request: ToolMessage(content=FROM_DISK, tool_call_id="r1")).content)


def test_a_file_the_conversation_does_not_hold_is_not_said_to_be_held(a_stage_with_reading_withheld):
    refused = _read(a_stage_with_reading_withheld, ROUTES)

    assert refused != FROM_DISK
    assert ROUTES in refused and "does not hold" in refused and "already holds" not in refused


def test_a_file_the_conversation_holds_is_said_to_be_there(a_stage_with_reading_withheld):
    refused = _read(a_stage_with_reading_withheld, MODELS)

    assert refused != FROM_DISK
    assert MODELS in refused and "in this conversation" in refused and "does not hold" not in refused


def _stalled(results: list[str]) -> list:
    """A writing stage's conversation whose last tool results were `results`, each from a read of a different file."""
    messages: list = [HumanMessage(content="Fix the failing check")]
    for number, content in enumerate(results):
        messages.append(AIMessage(content="", tool_calls=[{"name": "read_file", "id": f"s{number}",
                                                           "args": {"file_path": f"app/m{number}.py"}}]))
        messages.append(ToolMessage(content=content, tool_call_id=f"s{number}", name="read_file"))
    return messages


#: Five reads refused as already read: nothing new, so the stage is stalled and keeps only its writers and commands.
ALREADY_READ = [f"Refusing to read 'app/m{n}.py' again: these lines were already read in this stage while reading "
                "was withheld, and the file has not been written since." for n in range(5)]


def _stalled_on(results: list[str]) -> str:
    """The correction a writing stage is sent after its last tool results were `results`."""
    sent = []
    build_settled_answer_middleware(Answer, "specialist_backend", 40).wrap_model_call(
        _Request(messages=_stalled(results), tools=[SimpleNamespace(name=n) for n in OFFERED], model=None,
                 model_settings={}),
        lambda request: sent.append(request))
    return str(sent[-1].messages[-1]["content"])


def test_a_command_that_only_reads_a_file_the_conversation_holds_is_said_to_be_there(tmp_path, monkeypatch):
    """Stalled, the stage keeps its commands and reading is withheld whole: a command reading lines the conversation
    holds is refused and says where they are (a file it does not hold is read, LF.2040)."""
    monkeypatch.setenv("STABLE_TOOLS", "on")
    monkeypatch.setenv("FIX_STAGE_CALL_CAP", "off")
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "routes.py").write_text("def create():\n    pass\n", encoding="utf-8")
    shell = build_shell_read_middleware(str(tmp_path))
    call = SimpleNamespace(tool_call={"name": "run_terminal_command", "id": "c1",
                                      "args": {"command": ["cat", ROUTES]}})
    with stage_memory.remembering("a-stalled-thread"):
        held = [AIMessage(content="", tool_calls=[{"name": "read_file", "id": "h1", "args": {"file_path": ROUTES}}]),
                ToolMessage(content="     1\tdef create():\n     2\t    pass\n", tool_call_id="h1", name="read_file")]
        stalled = _stalled(ALREADY_READ)
        request = _Request(messages=[stalled[0], *held, *stalled[1:]], tools=[SimpleNamespace(name=n) for n in OFFERED],
                           model=None, model_settings={})
        build_settled_answer_middleware(Answer, "specialist_backend", 40).wrap_model_call(request, lambda r: None)
        shell.wrap_model_call(request, lambda r: None)

        refused = str(shell.wrap_tool_call(call, lambda r: ToolMessage(content="ran", tool_call_id="c1")).content)
    stage_memory.forget_everything()

    assert refused != "ran"
    assert ROUTES in refused and "in this conversation" in refused and "does not hold" not in refused


def test_a_stall_on_reads_the_memory_does_not_hold_does_not_name_the_memory(monkeypatch):
    monkeypatch.setenv("FIX_STAGE_CALL_CAP", "off")

    notice = _stalled_on(ALREADY_READ)

    assert "Reading is done for this stage" in notice and "project memory" not in notice


def test_a_stall_on_reads_the_memory_holds_names_the_memory(monkeypatch):
    monkeypatch.setenv("FIX_STAGE_CALL_CAP", "off")

    notice = _stalled_on([f"`app/m{n}.py` {HELD_POINTER}, whole and as it is now." for n in range(2)])

    assert "project memory" in notice


def test_the_new_wording_avoids_the_banned_words(monkeypatch, a_stage_with_reading_withheld):
    monkeypatch.setenv("FIX_STAGE_CALL_CAP", "off")
    said = [_read(a_stage_with_reading_withheld, ROUTES), _read(a_stage_with_reading_withheld, MODELS),
            _stalled_on(ALREADY_READ)]

    assert not [text for text in said if BANNED.search(re.sub(r"'[^']*'|`[^`]*`", "", text))]
