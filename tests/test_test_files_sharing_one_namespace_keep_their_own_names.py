"""A test file whose language shares top-level names across a folder's test files is told to keep its names its own.

Measured over 20 Go runs (LF.1742): in 5, test files drafted side by side - `store_test.go` and `server_test.go` - each
declared `TestPersistenceAcrossRestart` (or `TestCreateNote` ...) in the one package their folder is, and the first
build did not compile; in 2 more a helper was declared twice. Each draft is written without seeing the others, and
the compiler's repair told each file only its own half of the clash. Python and JavaScript test files are modules of
their own, so they are told nothing.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

from app.graph import drafting
from app.stacks.languages import LANGUAGES, Gap

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
ORDER = SimpleNamespace(task_description="The note store and its unit tests")


def test_a_go_test_file_s_draft_is_told_to_begin_its_names_with_its_own_file_s_name(tmp_path):
    told = drafting.draft_request(tmp_path, "notes-api/store_test.go", ORDER, None, None)

    assert "one package" in told and "`TestStoreCreate`" in told and "declare each name once" in told


def test_a_go_product_file_and_a_test_file_of_a_language_with_names_per_file_are_not_told(tmp_path):
    product = drafting.draft_request(tmp_path, "notes-api/store.go", ORDER, None, None)
    python_test = drafting.draft_request(tmp_path, "items/tests/test_store.py", ORDER, None, None)
    javascript_test = drafting.draft_request(tmp_path, "bookmarks/tests/store.test.js", ORDER, None, None)

    for told in (product, python_test, javascript_test):
        assert "one package" not in told and "its own file's name" not in told


def test_every_language_s_wording_avoids_the_banned_words():
    wording = [row.names_shared_across_test_files for row in LANGUAGES
               if not isinstance(row.names_shared_across_test_files, Gap)]

    assert wording
    for text in wording:
        assert not BANNED.search(text), text
