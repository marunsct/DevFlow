"""While reading is withheld and decided file by file, a file's lines run once in a stage visit, across summaries,
and again only once the file has changed since the stage saw it.

Measured on a medium run in parallel mode (LF.1577): a backend builder with thinking off for the stage had its reads
decided file by file (LF.1527), and each was refused only when the conversation the call sent still held it. Every
request was fitted to the model's context, cutting the earlier results, so the same windows of `routes.py`,
`schemas.py` and `conftest.py` counted as never read and ran again: 134 reads run while withheld in one stage, until
it reached its step limit and the run failed. The captured visit here made 31 reads across four fitted requests.

Measured on a parallel run (LF.1851): a database builder edited `main.py`, the backend builder beside it edited the
file twice more, and the database builder's reads of it were refused - also through `head` - while each edit it sent
from its old copy was told to read the file again. Across 250 stored transcripts, 19 refused reads in 11 runs were of
a file another stage had written since the reader last saw it. And (LF.1852): an `ls` refused as withheld three times
was told on the third that it "returned exactly what it returned the 2 previous times": a listing never made.
"""
from __future__ import annotations

import json
import re
from collections import Counter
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

CAPTURED = json.loads((Path(__file__).parent / "captured" / "builder-reads-while-withheld-across-summaries.json")
                      .read_text(encoding="utf-8"))
BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
FROM_DISK = "read from disk"
OFFERED = ("read_file", "grep", "ls", "write_artifact", "edit_artifact", "run_terminal_command")
ROUTES = "task-management-dashboard/task_management_dashboard/routes.py"
MAIN = "svc/app/main.py"
FIRST = "from app.routes import router\n\napp = make_app()\n"
CHANGED = "from app.routes import router\nfrom app.limits import reset_limits\n\napp = make_app()\n"
#: What a fitted request still holds of the visit: its request and its latest search, no read.
SUMMARISED = [
    HumanMessage(content="Build the routes"),
    AIMessage(content="", tool_calls=[{"name": "grep", "id": "g1", "args": {"pattern": "def create_"}}]),
    ToolMessage(content="routes.py:120: def create_item(", tool_call_id="g1", name="grep"),
]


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
    with stage_memory.remembering("a-builder-thread"):
        yield tmp_path
    stage_memory.forget_everything()


@pytest.fixture
def guard(workspace):
    """The builder's answer guard, with no workspace of its own to compare files against."""
    return build_settled_answer_middleware(Answer, "specialist_backend", 40)


def _a_model_call(middlewares, messages=SUMMARISED) -> None:
    for middleware in middlewares:
        middleware.wrap_model_call(_Request(messages=messages, tools=[SimpleNamespace(name=n) for n in OFFERED],
                                            model=None, model_settings={}), lambda request: None)


def _sent(guard, name: str, args: dict) -> ToolMessage:
    call = SimpleNamespace(tool_call={"name": name, "id": "c1", "args": args})
    return guard.wrap_tool_call(call, lambda request: ToolMessage(content=FROM_DISK, tool_call_id="c1"))


def _ran(answer: ToolMessage) -> bool:
    return answer.content == FROM_DISK


def _replayed(guard) -> list[tuple[str, ToolMessage]]:
    answers = []
    for read in CAPTURED["reads"]:
        _a_model_call([guard])
        answers.append((read["args"]["file_path"].rsplit("/", 1)[-1], _sent(guard, read["tool"], read["args"])))
    return answers


def test_the_captured_builder_s_reads_run_each_window_once_across_summaries(guard):
    """Worked out from the captured windows: `routes.py` 0-400, 400-800 and 800-1200 run; `schemas.py` 0-400 and
    200-600; one each of `conftest.py`, `models.py`, `main.py`; `test_routes.py` 0-400 and 400-800. Old code: 31."""
    ran = Counter(name for name, answer in _replayed(guard) if _ran(answer))

    assert ran == {"routes.py": 3, "schemas.py": 2, "test_routes.py": 2, "conftest.py": 1, "models.py": 1,
                   "main.py": 1}


def test_lines_read_before_a_summary_are_refused_by_name_as_already_read(guard):
    _a_model_call([guard])
    _sent(guard, "read_file", {"file_path": ROUTES})
    _a_model_call([guard])

    again = _sent(guard, "read_file", {"file_path": ROUTES, "offset": 260, "limit": 100})

    assert not _ran(again)
    assert ROUTES in again.content and "already read in this stage" in again.content


def test_a_file_written_since_is_read_again(guard):
    _a_model_call([guard])
    _sent(guard, "read_file", {"file_path": ROUTES})
    _sent(guard, "edit_artifact", {"relative_path": ROUTES, "find": "a", "replace": "b"})
    _a_model_call([guard])

    assert _ran(_sent(guard, "read_file", {"file_path": ROUTES}))


def test_one_file_runs_at_most_four_reads_while_withheld(guard):
    ran = 0
    for offset in range(0, 2000, 400):
        _a_model_call([guard])
        ran += _ran(_sent(guard, "read_file", {"file_path": ROUTES, "offset": offset}))

    assert ran == 4


def test_past_sixteen_reads_the_read_tool_is_withheld_whole(guard):
    answers = []
    for number in range(18):
        _a_model_call([guard])
        answers.append(_sent(guard, "read_file", {"file_path": f"pkg/module_{number}.py"}))

    assert [_ran(answer) for answer in answers] == [True] * 16 + [False, False]
    assert "withheld" in answers[-1].content


def test_a_command_that_reads_the_same_lines_again_after_a_summary_is_refused(workspace, guard):
    (workspace / "app").mkdir()
    (workspace / "app" / "routes.py").write_text("".join(f"line {n}\n" for n in range(30)), encoding="utf-8")
    shell = build_shell_read_middleware(str(workspace))
    answers = []
    for _ in range(2):
        _a_model_call([guard, shell])
        call = SimpleNamespace(tool_call={"name": "run_terminal_command", "id": "c1",
                                          "args": {"command": ["sed", "-n", "1,20p", "app/routes.py"]}})
        answers.append(shell.wrap_tool_call(call, lambda request: ToolMessage(content="ran", tool_call_id="c1")))

    assert "line 0" in answers[0].content
    assert "already read in this stage" in answers[1].content


def test_the_refusals_avoid_the_banned_words(guard):
    refusals = [answer.content for _, answer in _replayed(guard) if not _ran(answer)]
    for offset in range(1200, 2000, 400):
        _a_model_call([guard])
        refusals.append(_sent(guard, "read_file", {"file_path": ROUTES, "offset": offset}).content)
    for number in range(20):
        _a_model_call([guard])
        refusals.append(_sent(guard, "read_file", {"file_path": f"pkg/m_{number}.py"}).content)
    said = [re.sub(r"'[^']*'", "", text) for text in refusals]  # the file's own name is the product's

    assert len(set(said)) >= 3 and not [text for text in said if BANNED.search(text)]


# --- A file another stage changed since this one saw it -------------------------------------------------------------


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
    return SUMMARISED


def _read(guard, root: Path, path: str = MAIN) -> ToolMessage:
    call = SimpleNamespace(tool_call={"name": "read_file", "id": "c1", "args": {"file_path": path}})
    return guard.wrap_tool_call(call, _read_tool(root))


def _another_stage_writes(root: Path) -> None:
    (root / MAIN).write_text(CHANGED, encoding="utf-8")


def _guard_of(root: Path):
    return build_settled_answer_middleware(Answer, "specialist_database", 40, str(root))


@pytest.mark.parametrize("conversation", [_holding_the_read, _after_a_summary], ids=["held", "summarised"])
def test_a_file_another_stage_changed_is_read_although_reading_is_decided_file_by_file(workspace, conversation):
    guard = _guard_of(workspace)
    _a_model_call([guard])
    _read(guard, workspace)
    _a_model_call([guard], conversation())
    _another_stage_writes(workspace)

    again = _read(guard, workspace)

    assert "reset_limits" in again.content


@pytest.mark.parametrize("conversation", [_holding_the_read, _after_a_summary], ids=["held", "summarised"])
def test_an_unchanged_file_is_still_refused(workspace, conversation):
    guard = _guard_of(workspace)
    _a_model_call([guard])
    _read(guard, workspace)
    _a_model_call([guard], conversation())

    again = _read(guard, workspace)

    assert again.status == "error" and again.content.startswith("Refusing")


def test_a_changed_file_is_read_once_per_change(workspace):
    guard = _guard_of(workspace)
    _a_model_call([guard])
    _read(guard, workspace)
    _a_model_call([guard])
    _another_stage_writes(workspace)
    _read(guard, workspace)
    _a_model_call([guard])

    assert _read(guard, workspace).status == "error"


def test_a_changed_file_is_read_after_the_read_tool_is_withheld_whole(workspace):
    guard = _guard_of(workspace)
    others = [f"svc/app/m_{number}.py" for number in range(15)]
    for path in others:
        (workspace / path).write_text("value = 1\n", encoding="utf-8")
    for path in [MAIN, *others]:  # sixteen reads while withheld: the read tool goes whole from the next call
        _a_model_call([guard])
        _read(guard, workspace, path)
    _a_model_call([guard])
    _another_stage_writes(workspace)

    assert "reset_limits" in _read(guard, workspace).content


def test_a_command_that_reads_a_changed_file_is_answered_with_its_lines(workspace):
    guard = _guard_of(workspace)
    shell = build_shell_read_middleware(str(workspace))
    _a_model_call([guard])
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
