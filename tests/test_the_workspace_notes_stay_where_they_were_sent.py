"""The notes that end a stage's calls stay where they were first sent, and a later call adds only what changed
(behind `NOTES_KEPT_IN_PLACE`).

Measured on one model server's request log: the notes averaged 1,460 tokens and were computed again on each of about
6,200 follow-up calls a day, because the next request holds the model's reply where the notes stood.
"""
from __future__ import annotations

import re
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.agents import notes_in_place, stage_memory
from app.agents.notes_in_place import (
    CALLS_BETWEEN,
    CHANGES_COME_BELOW,
    LISTING_UPDATE,
    NOW_BUILT,
    THE_REST_STANDS,
    THIS_IS_REFERENCE,
    entries,
    kept_in_place_switch,
    known_note,
)
from app.agents.project_memory import build_project_memory_middleware
from app.agents.workspace_digest import build_workspace_digest_middleware

NAME = "NOTES_KEPT_IN_PLACE"
BANNED = {"task", "tasks", "to-do", "todo", "button", "click", "checkbox"}


class _Request(SimpleNamespace):
    def override(self, **changes):
        return _Request(**{**self.__dict__, **changes})


@pytest.fixture
def workspace(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.setenv("PROJECT_MEMORY", "on")
    (tmp_path / "service").mkdir()
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technical_specification.md").write_text("# Specification\n\nServe requests.\n", encoding="utf-8")
    for name in ("main", "store", "routes", "auth", "config"):
        (tmp_path / "service" / f"{name}.py").write_text(
            f'"""The {name} part."""\n\n\ndef {name}_of(value):\n    return value\n', encoding="utf-8")
    return tmp_path


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setenv(NAME, "on")


class _Stage:
    """A stage's calls through the listing and the project memory, as the agent nests them; `calls` anew each time
    the graph resumes would build both again, so a test may replace them."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.built_again()

    def built_again(self) -> None:
        self.digest = build_workspace_digest_middleware(str(self.root))
        self.memory = build_project_memory_middleware(str(self.root))

    def sent(self, messages: list) -> list:
        seen = []
        self.digest.wrap_model_call(
            _Request(messages=list(messages), model=None, tools=[], system_message=None),
            lambda request: self.memory.wrap_model_call(request, lambda r: seen.append(r.messages)))
        return seen[0]


def _step(number: int, name: str = "read_file", result: str = "     1\tcode", **args) -> list:
    call = {"name": name, "args": args, "id": f"call-{number}", "type": "tool_call"}
    return [AIMessage(content="", tool_calls=[call]), ToolMessage(content=result, tool_call_id=call["id"], name=name)]


def _plain(messages: list) -> list[tuple[str, str]]:
    """Each message as the server is sent it: who says it and what."""
    out = []
    for m in messages:
        if isinstance(m, dict):
            out.append((m["role"], m["content"]))
        else:
            out.append(({"human": "user", "ai": "assistant"}.get(m.type, m.type),
                        f"{m.content}{getattr(m, 'tool_calls', '')}"))
    return out


def _texts(messages: list) -> list[str]:
    return [text for _, text in _plain(messages)]


def _a_stage_s_requests(root: Path, calls: int = 24) -> list[list[tuple[str, str]]]:
    """The requests of a stage that reads and, every third call, writes a file."""
    stage, conversation, requests = _Stage(root), [HumanMessage(content="Build the service.")], []
    for n in range(1, calls + 1):
        requests.append(_plain(stage.sent(conversation)))
        if n % 3 == 0:
            (root / "service" / f"part_{n}.py").write_text("X = 1\n" * n, encoding="utf-8")
            conversation += _step(n, "write_artifact", "wrote it", relative_path=f"service/part_{n}.py", content="X")
        else:
            conversation += _step(n, file_path=f"service/{('main', 'store')[n % 2]}.py")
    return requests


def test_each_request_begins_with_the_whole_request_before_it(workspace, on):
    requests = _a_stage_s_requests(workspace)

    for before, after in pairwise(requests):
        assert after[:len(before)] == before


def test_with_the_switch_off_the_requests_are_today_s_and_share_only_the_conversation(workspace, monkeypatch):
    monkeypatch.setenv(NAME, "off")
    off = _a_stage_s_requests(workspace)

    assert all(after[:len(before)] != before for before, after in pairwise(off))
    assert all("Files already in this conversation" in request[-1][1] or "[Project memory update]" in request[-1][1]
               for request in off[1:])


def test_a_write_adds_only_the_entry_it_changed(workspace, on):
    stage = _Stage(workspace)
    first = [HumanMessage(content="Build the service."), *_step(1, file_path="service/main.py")]
    stage.sent(first)
    (workspace / "service" / "main.py").write_text("A = 1\nB = 2\n", encoding="utf-8")
    (workspace / "service" / "auth.py").unlink()

    after = _texts(stage.sent([*first, *_step(2, "write_artifact", "wrote it", relative_path="service/main.py")]))

    update = next(text for text in after if text.startswith(LISTING_UPDATE))
    assert "service/main.py (2 lines)" in update and "No longer there: service/auth.py" in update
    assert "store.py" not in update and update.endswith(THE_REST_STANDS)
    assert sum(CHANGES_COME_BELOW in text for text in after) == 1


def test_the_project_memory_s_update_names_only_what_changed_after_the_last_one(workspace, on):
    stage = _Stage(workspace)
    conversation = [HumanMessage(content="Build the service."), *_step(1, file_path="service/main.py")]
    stage.sent(conversation)
    for number, name in ((2, "main"), (3, "store")):
        (workspace / "service" / f"{name}.py").write_text("A = 1\nB = 2\n", encoding="utf-8")
        conversation += _step(number, "write_artifact", "wrote it", relative_path=f"service/{name}.py")
        sent = _texts(stage.sent(conversation))

    updates = [text for text in sent if text.startswith("[Project memory update]")]
    assert len(updates) == 2
    assert "service/main.py" in updates[0] and "service/main.py" not in updates[1] and "service/store.py" in updates[1]


def test_what_the_conversation_holds_is_said_again_only_after_some_calls(workspace, on):
    said = [n for n, request in enumerate(_a_stage_s_requests(workspace), start=1)
            if f"What you did after call {n - 1} stands below" in "".join(text for _, text in request[-3:])]

    assert said == [CALLS_BETWEEN * k + 1 for k in range(1, 24 // CALLS_BETWEEN) if CALLS_BETWEEN * k < 24]
    assert known_note(lambda after: "Files", CALLS_BETWEEN - 1)(None) is None


def test_the_second_time_it_names_only_what_came_or_changed_since(workspace, on):
    stage, conversation = _Stage(workspace), [HumanMessage(content="Build the service.")]
    paths = {1: "auth", 2: "main", CALLS_BETWEEN + 2: "routes"}
    for n in range(1, 2 * CALLS_BETWEEN + 1):
        stage.sent(conversation)
        if n == CALLS_BETWEEN + 3:
            conversation += _step(n, "edit_file", "edited", file_path="service/main.py")
        else:
            conversation += _step(n, file_path=f"service/{paths.get(n, 'store')}.py")

    held = [text for text in _texts(stage.sent(conversation)) if text.startswith("Files already in this conversation")]

    assert len(held) == 2 and "auth.py" in held[0]
    assert "auth.py" not in held[1] and "routes.py" in held[1]
    assert f"main.py (call 2; changed by your write at call {CALLS_BETWEEN + 3})" in held[1].replace("; lines 1–1", "")


def test_a_conversation_rewritten_before_a_note_is_told_everything_again(workspace, on):
    stage = _Stage(workspace)
    first = [HumanMessage(content="Build the service."), *_step(1, file_path="service/main.py")]
    stage.sent(first)
    (workspace / "service" / "main.py").write_text("A = 1\n", encoding="utf-8")
    stage.sent([*first, *_step(2, file_path="service/store.py")])
    folded = [first[0], first[1], ToolMessage(content="[Folded by the harness]", tool_call_id="call-1")]

    after = _texts(stage.sent([*folded, *_step(2, file_path="service/store.py")]))

    assert CHANGES_COME_BELOW in after[-2] and "service/main.py (1 lines)" in after[-2]
    assert after[-1].startswith("[Project memory update]") and "service/main.py" in after[-1]
    assert sum(CHANGES_COME_BELOW in text for text in after) == 1


def test_no_note_comes_between_a_call_and_its_result(workspace, on):
    stage = _Stage(workspace)
    call, result = _step(1, file_path="service/main.py")
    stage.sent([HumanMessage(content="Build."), call])

    after = _plain(stage.sent([HumanMessage(content="Build."), call, result]))

    assert [who for who, _ in after] == ["user", "assistant", "tool", "user"]


def test_a_call_made_again_is_sent_the_same_notes(workspace, on):
    stage = _Stage(workspace)
    conversation = [HumanMessage(content="Build the service."), *_step(1, file_path="service/main.py")]

    assert _plain(stage.sent(conversation)) == _plain(stage.sent(conversation))


def test_the_notes_outlive_the_middleware_of_a_running_stage(workspace, on):
    """A gated call interrupts the graph and the agent is built anew on resume."""
    stage_memory.forget_everything()
    stage = _Stage(workspace)
    conversation = [HumanMessage(content="Build the service.")]
    with stage_memory.remembering("stage-1"):
        before = _plain(stage.sent(conversation))
        stage.built_again()
        after = _plain(stage.sent([*conversation, *_step(1, file_path="service/main.py")]))
    stage_memory.forget_everything()

    assert after[:len(before)] == before


def test_notes_that_would_fill_the_conversation_start_over_as_one(workspace, on, monkeypatch):
    monkeypatch.setattr(notes_in_place, "MOST_ADDED_CHARACTERS", 700)

    requests = _a_stage_s_requests(workspace)

    assert max(sum(text.startswith(LISTING_UPDATE) for _, text in request) for request in requests) < 5
    assert "service/part_21.py" in "".join(text for _, text in requests[-1])


def test_once_reading_is_withheld_the_changes_are_shown_from_the_memory_on(workspace, on, monkeypatch):
    stage = _Stage(workspace)
    conversation = [HumanMessage(content="Build the service."), *_step(1, file_path="service/main.py")]
    stage.sent(conversation)
    (workspace / "service" / "main.py").write_text("FIRST_EDIT = 1\n", encoding="utf-8")
    conversation += _step(2, "write_artifact", "wrote it", relative_path="service/main.py")
    stage.sent(conversation)
    monkeypatch.setattr("app.agents.project_memory._the_read_tool_is_withheld", lambda: True)

    after = _texts(stage.sent([*conversation, *_step(3, file_path="service/store.py")]))

    assert "reading is withheld; this is what changed" in after[-1] and "+FIRST_EDIT = 1" in after[-1]


def test_reading_withheld_on_and_off_tells_one_change_once_each_way(workspace, on, monkeypatch):
    stage, withheld = _Stage(workspace), [False]
    monkeypatch.setattr("app.agents.project_memory._the_read_tool_is_withheld", lambda: withheld[0])
    conversation = [HumanMessage(content="Build the service.")]
    stage.sent(conversation)
    (workspace / "service" / "main.py").write_text("FIRST_EDIT = 1\n", encoding="utf-8")
    for n in range(1, 7):
        withheld[0] = n % 2 == 0
        conversation += _step(n, file_path="service/store.py")
        sent = _texts(stage.sent(conversation))

    assert sum(text.startswith("[Project memory update]") for text in sent) == 2


def test_a_model_call_that_fails_is_made_once(workspace, on):
    calls = []

    def fails(request):
        calls.append(request)
        raise RuntimeError("the server is away")

    with pytest.raises(RuntimeError):
        _Stage(workspace).digest.wrap_model_call(_Request(messages=[HumanMessage(content="Build.")]), fails)

    assert len(calls) == 1


def test_the_opening_s_line_of_held_files_says_where_the_updates_stand(workspace, on, monkeypatch):
    from app.agents.project_memory import files_held_line

    line = files_held_line(["service/main.py"])

    assert "[Project memory update]" in line and "at the end of a request" not in line
    monkeypatch.setenv(NAME, "off")
    assert "A note at the end of a request names any changed since" in files_held_line(["service/main.py"])


def test_a_directory_pinned_later_and_the_first_code_are_told(tmp_path, on, monkeypatch):
    monkeypatch.setenv("PROJECT_MEMORY", "off")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "plan.md").write_text("# Plan\n", encoding="utf-8")
    stage, conversation = _Stage(tmp_path), [HumanMessage(content="Build it.")]
    assert "No application code has been written yet" in _texts(stage.sent(conversation))[-1]

    monkeypatch.setattr("app.tools.repository.pinned_project_directory", lambda root: "shop")
    conversation += _step(1, file_path="docs/plan.md")
    pinned = _texts(stage.sent(conversation))[-1]
    (tmp_path / "shop").mkdir()
    (tmp_path / "shop" / "main.py").write_text("A = 1\n", encoding="utf-8")
    conversation += _step(2, "write_artifact", "wrote it", relative_path="shop/main.py")
    built = _texts(stage.sent(conversation))[-1]

    assert pinned.startswith(LISTING_UPDATE) and "project directory is 'shop/'" in pinned and NOW_BUILT not in pinned
    assert "shop/main.py (1 lines)" in built and NOW_BUILT in built


def test_past_the_listing_s_length_nothing_is_said_of_files_it_no_longer_names(tmp_path, on, monkeypatch):
    from app.agents.workspace_digest import MAX_FILES

    monkeypatch.setenv("PROJECT_MEMORY", "off")
    for n in range(MAX_FILES):
        (tmp_path / f"m{n:03}.py").write_text("A = 1\n", encoding="utf-8")
    stage, conversation = _Stage(tmp_path), [HumanMessage(content="Build it.")]
    stage.sent(conversation)
    (tmp_path / "m000a.py").write_text("A = 1\n", encoding="utf-8")
    (tmp_path / f"m{MAX_FILES - 1:03}.py").write_text("A = 1\n" * 9, encoding="utf-8")

    update = _texts(stage.sent([*conversation, *_step(1, file_path="m001.py")]))[-1]

    assert "m000a.py" in update and "No longer there" not in update
    assert THE_REST_STANDS not in update and update.endswith(THIS_IS_REFERENCE)


def test_a_record_the_workflow_writes_is_not_named_when_it_changes_later(workspace, on):
    stage, conversation = _Stage(workspace), [HumanMessage(content="Build the service.")]
    stage.sent(conversation)
    for n, text in ((1, "# Review\n"), (2, "# Review\n\nMore.\n")):
        (workspace / "docs" / "architecture_review.md").write_text(text, encoding="utf-8")
        conversation += _step(n, file_path="service/store.py")
        sent = _texts(stage.sent(conversation))

    assert not any(text.startswith("[Project memory update]") for text in sent)


def test_an_entry_is_a_file_with_the_lines_under_it():
    listing = ("The workspace:\n  a/b.py (12 lines): f\n      what it is for\n      f(x)\n"
               "  data.bin (a binary file, not text - a compiled program; no tool reads it)\n  big.sql (large)\n"
               "  This run's project directory is 'a/'. Every application file goes inside it.\nRead what you need.")

    found = entries(listing)

    assert list(found) == ["a/b.py", "data.bin", "big.sql"]
    assert found["a/b.py"] == "  a/b.py (12 lines): f\n      what it is for\n      f(x)"


def test_the_new_wording_avoids_the_banned_words():
    from app.agents.workspace_digest import _KEPT_HEADER

    for text in (LISTING_UPDATE, THE_REST_STANDS, CHANGES_COME_BELOW, _KEPT_HEADER, kept_in_place_switch.explanation,
                 NOW_BUILT, THIS_IS_REFERENCE, known_note(lambda after: "Files", 99)(None)[0],
                 known_note(lambda after: "Files", 99)(9)[0]):
        assert not set(re.findall(r"[\w-]+", text.lower())) & BANNED, text
