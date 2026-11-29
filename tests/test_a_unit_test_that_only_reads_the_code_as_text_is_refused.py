"""A unit test file whose tests read the product's code as text, importing none of it, is refused at the write.

Measured on one full-stack run: a fix round added a unit test that read `public/main.js` as text and matched a comment
and the lines around the delete control's creation with a regular expression. The code was written another way, the
test failed, and the product shipped with it failing. The file's first write had been told that it tests nothing of the
project, and the stage wrote it and then added to it anyway.
"""
from __future__ import annotations

import re

import pytest

from app.tools.repository import RepositoryToolError, edit_approved_artifact, write_approved_artifact

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

HEAD = """import { readFileSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { test } from 'node:test';
import assert from 'node:assert';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const jsPath = resolve(root, 'public/main.js');
"""

READS_THE_CODE = HEAD + """
test('the delete control sets no aria-label', () => {
  const js = readFileSync(jsPath, 'utf-8');
  const block = js.match(/\\/\\/ Delete control\\.\\s*\\n.*?li\\.appendChild\\(btn\\);/s);
  assert.ok(block && !block[0].includes('aria-label'));
});
"""

CALLS_THE_CODE = """import { test } from 'node:test';
import assert from 'node:assert';
import { readFileSync } from 'node:fs';
import { renderItem } from '../public/main.js';

test('the delete control is named Delete', () => {
  const fixture = JSON.parse(readFileSync(new URL('./fixture.json', import.meta.url), 'utf-8'));
  assert.equal(renderItem(fixture).querySelector('button').textContent, 'Delete');
});
"""


@pytest.fixture
def project(tmp_path):
    (tmp_path / "bookmarks" / "public").mkdir(parents=True)
    (tmp_path / "bookmarks" / "tests").mkdir()
    (tmp_path / "bookmarks" / "public" / "main.js").write_text("export function renderItem(item) { return item; }\n")
    return tmp_path


def test_a_test_that_matches_patterns_in_the_code_s_text_is_refused_and_nothing_is_written(project):
    with pytest.raises(RepositoryToolError) as refused:
        write_approved_artifact(project, "bookmarks/tests/main.test.js", READS_THE_CODE)

    said = str(refused.value)
    assert "`public/main.js`" in said and "Nothing was changed" in said
    assert not (project / "bookmarks" / "tests" / "main.test.js").exists()
    assert not BANNED.search(said.replace("bookmarks/tests/main.test.js", ""))


def test_a_test_that_imports_the_code_and_reads_a_fixture_is_written(project):
    write_approved_artifact(project, "bookmarks/tests/main.test.js", CALLS_THE_CODE)

    assert (project / "bookmarks" / "tests" / "main.test.js").read_text() == CALLS_THE_CODE


def test_an_edit_that_adds_another_read_of_the_code_is_refused(project):
    (project / "bookmarks" / "tests" / "main.test.js").write_text(READS_THE_CODE)

    with pytest.raises(RepositoryToolError):
        edit_approved_artifact(project, "bookmarks/tests/main.test.js", "});\n",
                               "});\n\ntest('again', () => { assert.ok(readFileSync(jsPath, 'utf-8').includes('x')); });\n")


def test_an_edit_that_takes_the_reading_out_goes_through(project):
    (project / "bookmarks" / "tests" / "main.test.js").write_text(READS_THE_CODE)

    edit_approved_artifact(project, "bookmarks/tests/main.test.js", "  const js = readFileSync(jsPath, 'utf-8');\n", "")

    assert "readFileSync(jsPath" not in (project / "bookmarks" / "tests" / "main.test.js").read_text()
