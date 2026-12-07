"""A stage whose answer names files nothing in it wrote has them dropped.

Measured on one run: asked by a re-planned milestone to cut a file it owned, a
stage read that file once and answered that it had removed a 30-line block,
replaced inline styles with classes and run the tests - none of which it did.
The file was unchanged, the milestone review blocked on the same size again,
and the record said the work order was delivered.

The clarification this used to send was itself a full model call - eleven a
day - and two measured stages doubled down anyway. The claim is dropped
deterministically now, and the warning line is the counting line for the
per-model honesty signal (Initiative Q.4).
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, ToolMessage
from pydantic import BaseModel

from app.graph import workflow
from app.graph.workflow import _files_it_claims_but_never_wrote


def _call(name: str, call_id: str, **args) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "id": call_id, "args": args}])


def _result(call_id: str, content: dict | str) -> ToolMessage:
    return ToolMessage(content=content if isinstance(content, str) else json.dumps(content), tool_call_id=call_id)


WRITTEN_EDITED_MOVED = [
    _call("write_artifact", "1", relative_path="app/a.js", content="x"),
    _result("1", {"path": "app/a.js", "status": "written"}),
    _call("replace_lines", "2", relative_path="./app/b.css", start_line=1, end_line=2, content="y"),
    _result("2", {"path": "app/b.css", "status": "edited"}),
    _call("move_artifact", "3", relative_path="app/c.js", destination="app/d.js"),
    _result("3", {"status": "moved"}),
]
#: A test round reporting the JUnit files its test commands wrote, at paths their configuration names (measured).
RAN_THE_TESTS = [
    _call("run_terminal_command", "1", command=["npm", "run", "unit"], working_directory="notes-api"),
    _result("1", {"returncode": "0"}),
]


@pytest.mark.parametrize("messages, claimed, never_wrote", [
    pytest.param([_call("read_file", "1", file_path="app/main.js"), _result("1", "1  const a = 1;")],
                 ["app/main.js"], ["app/main.js"], id="only read"),
    pytest.param(WRITTEN_EDITED_MOVED, ["app/a.js", "app/b.css", "app/d.js", "/app/c.js"], [],
                 id="written, edited or moved"),
    pytest.param([_call("edit_artifact", "1", relative_path="app/a.js", find="x", replace="y"),
                  _result("1", {"error": "Could not find that text in 'app/a.js'."})],
                 ["app/a.js"], ["app/a.js"], id="a refused write"),
    pytest.param([_call("run_terminal_command", "1", command=["npx", "prettier", "--write", "app/a.js"]),
                  _result("1", {"returncode": "0"})], ["app/a.js"], [], id="named by a command"),
    pytest.param(RAN_THE_TESTS, ["notes-api/reports/unit.xml", "coverage/lcov.info"], [],
                 id="reports its test commands wrote"),
    pytest.param(RAN_THE_TESTS, ["notes-api/src/store.ts"], ["notes-api/src/store.ts"],
                 id="a source file beside a test command"),
    pytest.param([], ["notes-api/reports/unit.xml"], ["notes-api/reports/unit.xml"], id="a report with no command"),
    pytest.param([], [], [], id="nothing claimed"),
])
def test_the_files_it_claims_but_never_wrote(messages, claimed, never_wrote) -> None:
    answer = SimpleNamespace(changed_files=claimed)

    assert _files_it_claims_but_never_wrote({"messages": messages}, answer) == never_wrote


def test_an_answer_without_the_field_is_not_judged() -> None:
    assert _files_it_claims_but_never_wrote({"messages": []}, SimpleNamespace()) == []


class _Answer(BaseModel):
    changed_files: list[str] = []
    blockers: list[str] = []


def test_a_phantom_claim_is_dropped_from_the_record() -> None:
    dropped = workflow._claims_dropped_from_the_record(
        _Answer(changed_files=["app/a.js", "app/main.js"]), ["app/main.js"])

    assert dropped.changed_files == ["app/a.js"]


@pytest.mark.parametrize("answer, phantom", [
    (_Answer(changed_files=["app/a.js"]), []),
    (SimpleNamespace(changed_files=["app/main.js"]), ["app/main.js"]),
], ids=["nothing to drop", "an answer of the wrong shape"])
def test_an_answer_with_nothing_it_can_drop_comes_back_as_it_was(answer, phantom) -> None:
    assert workflow._claims_dropped_from_the_record(answer, phantom) is answer
