"""With `UNIT_TESTS_BESIDE_THE_SUITE` on, whoever writes a unit test file is shown the locked suite's tests and asked
only for what they do not reach (Fable review 2026-12-09, S11).

Measured over five delivered products of the small briefs: unit tests were 5 to 35 times the code, and one service's
1,198-line unit test file repeated the status matrix its locked acceptance suite already checked. The writers of unit
tests were never shown the locked suite.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from app.acceptance import suite
from app.acceptance.criteria import number

SWITCH = "UNIT_TESTS_BESIDE_THE_SUITE"
BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
SAID = "Unit tests beside the locked suite"


def _a_locked_suite(root) -> None:
    (root / ".project-directory").write_text("notes\n")
    suite.save_criteria(root, number("# Brief\n## Features\n- Add a note\n- List the notes\n"))
    locked = root / "notes" / "acceptance" / "test_notes.py"
    locked.parent.mkdir(parents=True)
    locked.write_text("def test_ac1_adds_a_note():\n    pass\n\n\ndef test_ac2_lists_the_notes():\n    pass\n")
    suite.lock(root)


def _a_unit_test_draft(root) -> str:
    from app.graph import drafting

    return drafting.draft_request(root, "notes/tests/test_store.py", SimpleNamespace(task_description="Store"),
                                  None, None)


def test_with_it_on_a_unit_test_s_draft_is_shown_the_locked_tests(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(SWITCH, "on")
    _a_locked_suite(tmp_path)

    told = _a_unit_test_draft(tmp_path)

    assert SAID in told
    assert "test_ac1_adds_a_note" in told and "test_ac2_lists_the_notes" in told
    assert "Write unit tests only for behaviour those tests do not reach" in told


def test_a_product_file_s_draft_and_a_draft_with_it_off_are_not(tmp_path, monkeypatch) -> None:
    from app.graph import drafting

    _a_locked_suite(tmp_path)
    monkeypatch.setenv(SWITCH, "on")
    code = drafting.draft_request(tmp_path, "notes/src/store.py", SimpleNamespace(task_description="Store"),
                                  None, None)
    assert SAID not in code

    monkeypatch.setenv(SWITCH, "off")
    assert SAID not in _a_unit_test_draft(tmp_path)


def test_with_no_suite_locked_nothing_is_said(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(SWITCH, "on")
    (tmp_path / ".project-directory").write_text("notes\n")

    assert SAID not in _a_unit_test_draft(tmp_path)


@pytest.mark.parametrize("files, told", [
    (["notes/tests/test_store.py", "notes/src/store.py"], True),
    (["notes/src/store.py"], False),
    # The locked suite's own files are no unit test of the product.
    (["notes/acceptance/test_more.py"], False),
])
def test_a_builder_s_work_order_that_writes_a_unit_test_is_shown_them(tmp_path, monkeypatch, files, told) -> None:
    from app.agents.specialists import build_specialist_task_request

    monkeypatch.setenv(SWITCH, "on")
    _a_locked_suite(tmp_path)
    order = SimpleNamespace(files=files)

    request = build_specialist_task_request("Write the store", ["It stores"], str(tmp_path), work_order=order)

    assert (SAID in request["messages"][0]["content"]) is told


def test_the_names_shown_are_bounded(tmp_path, monkeypatch) -> None:
    from app.agents import unit_tests_beside_the_suite as beside

    monkeypatch.setenv(SWITCH, "on")
    (tmp_path / ".project-directory").write_text("notes\n")
    suite.save_criteria(tmp_path, number("# Brief\n## Features\n- Add a note\n- List the notes\n"))
    locked = tmp_path / "notes" / "acceptance" / "test_many.py"
    locked.parent.mkdir(parents=True)
    locked.write_text("".join(f"def test_ac1_case_{n}():\n    pass\n" for n in range(beside.MOST_NAMES + 7)))
    suite.lock(tmp_path)

    told = beside.section(tmp_path)

    assert f"test_ac1_case_{beside.MOST_NAMES - 1}" in told and f"test_ac1_case_{beside.MOST_NAMES}" not in told
    assert "and 7 more" in told


def test_the_words_said_avoid_the_banned_words() -> None:
    from app.agents.unit_tests_beside_the_suite import RULE

    assert not BANNED.search(RULE)
