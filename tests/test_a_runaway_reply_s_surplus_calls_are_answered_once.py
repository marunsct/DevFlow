"""A runaway reply's surplus calls are answered once and briefly, not each run and answered in full.

Measured on one run: an architecture review's single reply carried 202 calls, 201 of them reads of one 58-line
specification paging `offset` 0, 100, 200 ... 20000. Every one was run and answered with a 438-character pointer,
and the next request grew from about 4,600 to about 139,000 characters. Measured over 222,803 stored replies, sound
ones made at most 37 calls, at most 10 reads of one file and 13 searches of one; those keep working as sent.
"""
from __future__ import annotations

import re

from langchain_core.messages import AIMessage, ToolMessage

from app.agents import edits_together as et
from app.agents.reply_surplus import folded

SPEC_LINES = 58


def _workspace(tmp_path, lines=SPEC_LINES):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "spec.md").write_text("".join(f"line {n}\n" for n in range(1, lines + 1)))
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "main.py").write_text("value = 1\n")
    return tmp_path


def _paging(to, step=100, path="/docs/spec.md"):
    return [{"name": "read_file", "id": f"r{offset}", "type": "tool_call",
             "args": {"file_path": path, **({"offset": offset} if offset else {}), "limit": step}}
            for offset in range(0, to + 1, step)]


def test_a_reply_paging_far_past_a_file_s_end_is_answered_in_a_few_results(tmp_path):
    from workflow_nodes import a_role_agent, an_answer

    root = _workspace(tmp_path)
    runaway = AIMessage(content="", tool_calls=[
        {"name": "ls", "id": "l", "args": {"path": "/app"}, "type": "tool_call"}, *_paging(20000)])

    result, _ = a_role_agent(root, runaway, an_answer())

    results = [m for m in result["messages"] if isinstance(m, ToolMessage) and m.name != "Answer"]
    assert len(results) <= 4, f"201 reads of a 58-line file were answered {len(results)} times"
    assert sum(len(str(m.content)) for m in results) < 4_000
    folded_answer = next(m for m in results if "not run" in str(m.content))
    said = str(folded_answer.content)
    assert "docs/spec.md" in said and "58 lines" in said and "199" in said


def test_the_reply_keeps_only_the_calls_that_run_and_the_one_answered(tmp_path):
    reply = AIMessage(content="", id="m", tool_calls=_paging(20000))

    kept, answer = folded(reply, _workspace(tmp_path))

    # offset 0 is inside the file and runs; offset 100 is the first past its end and runs (it says the length);
    # the third stays only to carry the one answer.
    assert [c["id"] for c in kept.tool_calls] == ["r0", "r100", "r200"]
    assert answer.tool_call_id == "r200" and answer.status == "error"


def test_a_review_paging_a_long_file_inside_its_end_goes_as_sent(tmp_path):
    # Measured: sound reviews paged one long specification up to 10 windows in one reply.
    reply = AIMessage(content="", id="m", tool_calls=_paging(1000))

    assert folded(reply, _workspace(tmp_path, lines=1100)) is None


def test_many_searches_and_edits_of_one_file_go_as_sent(tmp_path):
    # Measured: sound replies made up to 13 searches of one file and 37 edits in one reply.
    reply = AIMessage(content="", id="m", tool_calls=[
        *({"name": "grep", "id": f"g{i}", "args": {"pattern": f"name{i}", "path": "app/main.py"}} for i in range(13)),
        *({"name": "edit_artifact", "id": f"e{i}", "args": {"relative_path": "app/main.py", "find": f"a{i}",
                                                           "replace": f"b{i}"}} for i in range(37)),
    ])

    assert folded(reply, _workspace(tmp_path)) is None


def test_a_reply_s_calls_past_its_bound_are_answered_once(tmp_path):
    reply = AIMessage(content="", id="m", tool_calls=[
        {"name": "read_file", "id": f"r{i}", "args": {"file_path": f"app/missing_{i}.py"}} for i in range(300)])

    kept, answer = folded(reply, _workspace(tmp_path))

    assert 37 < len(kept.tool_calls) < 300
    assert answer.tool_call_id == kept.tool_calls[-1]["id"]


def test_the_middleware_answers_the_surplus_beside_the_reply(tmp_path):
    middleware = et.build_edits_together_middleware(_workspace(tmp_path))

    update = middleware.after_model({"messages": [AIMessage(content="", id="m", tool_calls=_paging(1000))]})

    reply, answer = update["messages"]
    assert len(reply.tool_calls) == 3 and isinstance(answer, ToolMessage)
    assert answer.tool_call_id == reply.tool_calls[-1]["id"]


def test_the_surplus_answer_uses_none_of_the_banned_words(tmp_path):
    _, answer = folded(AIMessage(content="", id="m", tool_calls=_paging(20000)), _workspace(tmp_path))

    assert not re.search(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", str(answer.content), re.I)
