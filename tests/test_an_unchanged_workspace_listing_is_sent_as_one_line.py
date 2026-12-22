"""An unchanged workspace listing is kept where it was sent and the call ends with one line (the serving review of
2026-12-21, item 4, behind `UNCHANGED_LISTING_AS_ONE_LINE`).

Measured on one model server's request log: the note appended to every call (the listing and the files already read)
averaged 1,460 tokens and was new on each of about 6,200 follow-up calls a day, and each follow-up's request parted
from the one before at the old note. The listing was added to stop repeated listing calls, so the whole listing stays
in every request; only its repeat at the end becomes one line saying it is unchanged and where it is.
"""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.agents.workspace_digest import build_workspace_digest_middleware, listing_once_switch, unchanged_line

NAME = "UNCHANGED_LISTING_AS_ONE_LINE"
BANNED = {"task", "tasks", "to-do", "todo", "button", "click", "checkbox"}


class _Request(SimpleNamespace):
    def override(self, **changes):
        return _Request(**{**self.__dict__, **changes})


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    (tmp_path / "service").mkdir()
    (tmp_path / "service" / "main.py").write_text("def handle(request):\n    return request\n", encoding="utf-8")
    (tmp_path / "service" / "store.py").write_text("ITEMS = []\n", encoding="utf-8")
    return tmp_path


def _read(number: int, path: str) -> list:
    call = {"name": "read_file", "args": {"file_path": path}, "id": f"read-{number}", "type": "tool_call"}
    return [AIMessage(content="", tool_calls=[call]),
            ToolMessage(content="     1\tdef handle(request):\n     2\t    return request", tool_call_id=call["id"])]


def _sent(middleware, messages: list) -> list:
    """The messages the model is sent for a call of this conversation."""
    seen = []
    middleware.wrap_model_call(_Request(messages=list(messages)), lambda request: seen.append(request.messages))
    return seen[0]


def _text(message) -> str:
    return message["content"] if isinstance(message, dict) else message.content


def _listings(messages: list) -> list[int]:
    return [i for i, m in enumerate(messages) if "service/main.py" in _text(m) and "line" in _text(m)
            and "Files already in this conversation" not in _text(m)]


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setenv(NAME, "on")


def test_an_unchanged_listing_stays_where_it_was_sent_and_the_call_ends_with_one_line(workspace, on):
    middleware = build_workspace_digest_middleware(str(workspace))
    first = [HumanMessage(content="Review the service."), *_read(1, "service/main.py")]
    before = _sent(middleware, first)

    after = _sent(middleware, [*first, *_read(2, "service/store.py")])

    listing_at = _listings(before)[0]
    assert after[:listing_at + 1] == before[:listing_at + 1]
    assert _listings(after) == [listing_at]
    assert _text(after[-1]).startswith("The workspace is unchanged since the listing above, given after call 1")
    assert "Files already in this conversation" in _text(after[-1]) and "store.py (call 2" in _text(after[-1])


def test_a_listing_that_changed_is_sent_whole_at_the_end(workspace, on):
    middleware = build_workspace_digest_middleware(str(workspace))
    first = [HumanMessage(content="Build the service."), *_read(1, "service/main.py")]
    _sent(middleware, first)
    (workspace / "service" / "routes.py").write_text("ROUTES = {}\n", encoding="utf-8")

    after = _sent(middleware, [*first, *_read(2, "service/store.py")])

    assert len(_listings(after)) == 1 and "service/routes.py" in _text(after[_listings(after)[0]])
    assert _listings(after)[0] == len(first) + 2
    assert all("unchanged since the listing" not in _text(m) for m in after)


def test_a_conversation_rewritten_before_the_listing_gets_it_whole_at_the_end(workspace, on):
    middleware = build_workspace_digest_middleware(str(workspace))
    first = [HumanMessage(content="Review the service."), *_read(1, "service/main.py")]
    _sent(middleware, first)
    folded = [first[0], first[1], ToolMessage(content="[Folded by the harness]", tool_call_id="read-1")]

    after = _sent(middleware, [*folded, *_read(2, "service/store.py")])

    assert _listings(after) == [len(folded) + 2]
    assert all("unchanged since the listing" not in _text(m) for m in after)


def test_with_the_switch_off_the_call_is_today_s(workspace, monkeypatch):
    conversation = [HumanMessage(content="Review the service."), *_read(1, "service/main.py")]
    monkeypatch.delenv(NAME, raising=False)
    today = _sent(build_workspace_digest_middleware(str(workspace)), conversation)
    today_again = _sent(build_workspace_digest_middleware(str(workspace)), [*conversation, *_read(2, "x")])
    monkeypatch.setenv(NAME, "off")

    middleware = build_workspace_digest_middleware(str(workspace))
    off = _sent(middleware, conversation)
    off_again = _sent(middleware, [*conversation, *_read(2, "x")])

    assert (off, off_again) == (today, today_again)
    assert off[:-1] == conversation and off_again[:-1] == [*conversation, *_read(2, "x")]
    assert "service/main.py" in _text(off_again[-1]) and "Files already in this conversation" in _text(off_again[-1])


def test_the_line_tells_the_model_the_listing_is_unchanged_and_where_it_is():
    line = unchanged_line(4)

    assert "unchanged" in line and "listing above" in line and "after call 4" in line
    assert "no need to list the directories" in line
    assert "before your first call" in unchanged_line(0)


def test_the_new_wording_avoids_the_banned_words():
    for text in (unchanged_line(3), unchanged_line(0), listing_once_switch.explanation):
        assert not set(re.findall(r"[\w-]+", text.lower())) & BANNED, text
