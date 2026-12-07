"""The stranded-suite note belongs to test files and to nothing else.

`_the_test_command_will_not_run_this` fires on every write, and told the
application file, the stylesheet and the manifest that "this one's assertions
never execute" and to "Add it to the script".

Counted across the twelve stored transcripts plus one run: it fired 215
times on files that are not tests and 41 times on files that are. `app.js`
alone was told 83 times - and doing what it said would put the application
file into `node --test`. Four firings in five were false, in every run.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.tools.repository import _the_test_command_will_not_run_this


MANIFEST = '{"name":"p","scripts":{"test":"node --test app.test.mjs"}}'


@pytest.fixture
def project(tmp_path: Path) -> Path:
    (tmp_path / "package.json").write_text(MANIFEST, encoding="utf-8")
    return tmp_path


def test_a_stranded_suite_is_still_told(project: Path) -> None:
    (project / "store.test.mjs").write_text("import {test} from 'node:test';", encoding="utf-8")

    note = _the_test_command_will_not_run_this(project / "store.test.mjs")

    assert "will not reach 'store.test.mjs'" in note


@pytest.mark.parametrize("name, content", [
    ("app.js", "export function addEntry() {}"),  # 83 of the false firings were this file
    ("package.json", MANIFEST),
    ("styles.css", ":root { --bg: #fff; }"),
    ("index.html", "<!doctype html>"),
    ("app.test.mjs", "import {test} from 'node:test';"),  # in the command, so nothing is stranded
])
def test_a_file_that_is_not_a_stranded_suite_is_not_told(project: Path, name: str, content: str) -> None:
    (project / name).write_text(content, encoding="utf-8")

    assert _the_test_command_will_not_run_this(project / name) == ""
