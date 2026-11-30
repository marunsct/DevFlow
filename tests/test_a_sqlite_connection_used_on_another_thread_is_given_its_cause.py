"""A Python service whose sqlite3 connection is used on another thread is told why, and what to change.

Measured on one FastAPI run: the connection opened in a `yield` dependency was used by the route and closed after the
reply on other worker threads; creates sent at once answered 500 and a commit after `yield` was lost. The first fixer
added a lock, which changed nothing, and later fixes were reverted for a unit test pinning the old connect call.
"""
from __future__ import annotations

import re

from app.agents.specialists import ReportedDefect
from app.plugins.seed import SEED_INSTRUCTIONS
from app.stacks import contract, pack_named
from app.stacks.known_errors import KNOWN_CAUSE, with_known_causes
from app.stacks.packs import _python

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
SAID = ("the server printed: sqlite3.ProgrammingError: SQLite objects created in a thread can only be used in that "
        "same thread. The object was created in thread id 140584702772928 and this is thread id 140584605968064.")


def test_a_defect_carrying_the_error_is_given_the_connection_rule(tmp_path):
    contract.write(tmp_path, pack_named("python-http-api"), "notes-api", "Notes")

    (defect,) = with_known_causes(tmp_path, [ReportedDefect(
        description="Writes made at the same moment are not each kept: " + SAID, severity="major",
        reproduction_steps="16 creates at once", expected_behavior="each kept", actual_behavior=SAID,
        affected_files=[], owner="backend")])

    assert KNOWN_CAUSE in defect.actual_behavior
    assert "check_same_thread=False" in defect.actual_behavior and "A lock does not help" in defect.actual_behavior


def test_fastapi_products_are_told_a_yield_dependency_s_connection_crosses_threads():
    text = SEED_INSTRUCTIONS["fastapi"]
    assert "check_same_thread=False" in text and "worker threads that need not be the same" in text


def test_the_added_words_use_none_of_the_banned_ones():
    assert not BANNED.search(_python.PYTHON_KNOWN_ERRORS["can only be used in that same thread"])
    assert not BANNED.search(SEED_INSTRUCTIONS["fastapi"])
