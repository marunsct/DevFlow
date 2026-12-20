"""A setting's leading sentence that only says what kind of setting it is, is not its description.

Measured on one release (hidden 8/8): the specification wrote `- PORT - environment variable, required, no default.
String naming an integer ...`; the description was cut at the word "default", and the README's table said
"environment variable, required, no".
"""
from __future__ import annotations

from app.stacks import release_docs

SPEC = """# Spec

## Configuration
- `PORT` — environment variable, required, no default. String naming an integer between 1 and 65535; it is the port the app binds on.
- `DATA_DIR` — environment variable, required, no default. A directory path under which the records are kept; created if absent.
- `HOST` — the interface it binds; defaulting to 127.0.0.1.

## Next
"""


def _found(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technical_specification.md").write_text(SPEC, encoding="utf-8")
    return {name: (default, meaning) for name, default, meaning in release_docs._the_configuration(tmp_path)}


def test_the_description_follows_the_kind_sentence(tmp_path):
    found = _found(tmp_path)

    assert found["PORT"][1] == "String naming an integer between 1 and 65535"
    assert found["DATA_DIR"][1] == "A directory path under which the records are kept"


def test_a_description_that_is_no_kind_sentence_is_kept_whole(tmp_path):
    assert _found(tmp_path)["HOST"] == ("127.0.0.1", "the interface it binds")
