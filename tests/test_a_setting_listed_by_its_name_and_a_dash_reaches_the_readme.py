"""A specification's Configuration bullet that opens with the setting's name and a dash is a setting.

Measured on three releases (handoff 0.875 each): the specification wrote `- DATA_DIR - the directory holding the
file; defaulting to "data"`, no line used the word "variable", so none was read; a later sentence ("the product reads
no environment variable other than DATA_DIR") was read in its place with that sentence as the meaning, the row was
judged garbled and left out, and the README named no setting at all.
"""
from __future__ import annotations

from app.stacks import release_docs

SPEC = """# Spec

## Configuration
- DATA_DIR — the directory holding the SQLite file; read by app/db.py at startup and defaulting to "data" when unset.
- PORT — the TCP port the service listens on; consumed by start.sh.
- HOST - used only by start.sh as the bind address.
- No secret, key or credential variable exists: the product reads no environment variable other than DATA_DIR.

## Next
"""


def _read(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technical_specification.md").write_text(SPEC, encoding="utf-8")
    return {name: (default, meaning) for name, default, meaning in release_docs._the_configuration(tmp_path)}


def test_each_setting_named_first_with_a_dash_is_read_with_its_own_words(tmp_path):
    found = _read(tmp_path)
    assert set(found) == {"DATA_DIR", "PORT", "HOST"}
    assert found["DATA_DIR"] == ("data", "the directory holding the SQLite file")
    assert found["PORT"][1] == "the TCP port the service listens on"


def test_a_sentence_about_what_is_not_read_is_no_setting(tmp_path):
    assert "No" not in _read(tmp_path)
