"""A product that reads its data folder once, as a module loads, is named to the fixer of its failing unit tests (LF.1728).

Measured on a full-stack Express run: the store read `DATA_DIR` in a statement at its module's top level and loaded
its records there. Both unit test files set a fresh folder themselves - one before each test, one on a line above its
imports, which ES modules load first - and neither reached the store. The first fixer found the cause; its change was
reverted for an unrelated break, the next attempt (a tests-only rewrite) was never told, and 28 unit tests shipped
failing. Two of three other runs' stores on the stack read the folder the same way.

So the fixer of failing unit tests, in the agent loop and in a rewrite, is shown the product's lines that read the data
folder as a module loads and the failing tests' files that set it; the Express guides say where to read it, and how
`express.json()` hands a route a body it cannot use (LF.1729: the same run's no-body request answered 500).
"""

from __future__ import annotations

import re
import runpy
from pathlib import Path

import pytest

from app.stacks import contract, pack_named

import the_fix_stage

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
CAPTURED = Path(__file__).parent / "captured"
EFFECTS = Path(__file__).resolve().parent.parent / "scripts" / "loop" / "effects.py"
HEADING = "The product reads its data folder once, when a module is first loaded"

#: The run's store, cut to what bears on it.
STORE_READ_AS_IT_LOADS = """import fs from 'node:fs';
import path from 'node:path';

let bookmarks = [];
let DATA_DIR = process.env.DATA_DIR;

export function loadBookmarks() {
  if (!DATA_DIR) throw new Error('DATA_DIR environment variable must be set');
  bookmarks = JSON.parse(fs.readFileSync(path.join(DATA_DIR, 'bookmarks.json'), 'utf-8'));
  return bookmarks;
}

loadBookmarks();
"""

STORE_READ_WHEN_OPENED = """import fs from 'node:fs';
import path from 'node:path';

export function loadBookmarks() {
  const dataDir = process.env.DATA_DIR || 'data';
  return JSON.parse(fs.readFileSync(path.join(dataDir, 'bookmarks.json'), 'utf-8'));
}
"""

ROUTES_TEST = """import { describe, it, beforeEach } from 'node:test';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { call } from './http.js';
import { createApp } from '../src/app.js';

beforeEach(() => {
  process.env.DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'data-'));
});
"""

STORAGE_TEST = """import { describe, it } from 'node:test';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const TEST_DATA_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'bookmarks-test-'));
process.env.DATA_DIR = TEST_DATA_DIR;

import { loadBookmarks } from '../src/storage.js';
"""


def _workspace(root: Path, store: str = STORE_READ_AS_IT_LOADS) -> Path:
    contract.write(root, pack_named("fullstack-node"), "bookmarks", "Bookmarks")
    for path, text in {"bookmarks/src/storage.js": store, "bookmarks/src/app.js": "export function createApp() {}\n",
                       "bookmarks/tests/routes.test.js": ROUTES_TEST,
                       "bookmarks/tests/storage.test.js": STORAGE_TEST}.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    return root


def _defect():
    """The run's defect: both test files failed as the store threw while they imported it."""
    description = (CAPTURED / "unit-failure-node-esm-a-module-throws-as-it-is-imported.txt").read_text(encoding="utf-8")
    return the_fix_stage.a_defect(description, expected_behavior="Every unit test passes.",
                                  actual_behavior="The unit test command exits non-zero.", affected_files=[],
                                  owner="backend")


def _shown(text: str) -> str:
    assert HEADING in text
    return text.split(HEADING, 1)[1]


def test_the_agent_loop_s_fixer_is_shown_the_line_that_reads_the_folder_and_the_tests_that_set_it(tmp_path):
    root = _workspace(tmp_path)

    _, seen = the_fix_stage.run(root, the_fix_stage.a_state(root, _defect()))

    [request] = seen.requests
    shown = _shown(request)
    assert "`bookmarks/src/storage.js` line 5" in shown and "let DATA_DIR = process.env.DATA_DIR;" in shown
    assert "`bookmarks/tests/routes.test.js`" in shown and "`bookmarks/tests/storage.test.js`" in shown
    assert "when the app is built, or at each read and write" in shown
    assert not BANNED.search(shown), shown


def test_a_rewrite_of_the_failing_unit_tests_is_shown_it_too(tmp_path):
    """The run's second attempt was a whole-file rewrite of the tests, held to test files."""
    root = _workspace(tmp_path)

    _, seen = the_fix_stage.run(root, the_fix_stage.a_state(root, _defect()), fast=True)
    assert seen.rewrites
    assert "`bookmarks/src/storage.js` line 5" in _shown(seen.rewrites[0]["kept"])


def test_a_store_that_reads_its_folder_when_it_opens_is_given_no_such_section(tmp_path):
    from app.analysis import setting_read_at_load

    root = _workspace(tmp_path, STORE_READ_WHEN_OPENED)

    assert setting_read_at_load.for_a_fixer(root, _defect()) == ""


def test_failing_tests_that_never_set_the_folder_are_given_no_such_section(tmp_path):
    from app.analysis import setting_read_at_load

    root = _workspace(tmp_path)
    for name in ("routes.test.js", "storage.test.js"):
        (root / "bookmarks/tests" / name).write_text("import { it } from 'node:test';\nit('adds', () => {});\n")

    assert setting_read_at_load.for_a_fixer(root, _defect()) == ""


@pytest.mark.parametrize("path, line", [
    ("store.js", "let DATA_DIR = process.env.DATA_DIR;"),
    ("store.mjs", "const dir = process.env.DATA_DIR || 'data';"),
    ("db.ts", "export const DB_PATH = join(process.env.DATA_DIR ?? 'data', 'app.db');"),
    ("store.py", 'DATA_DIR = os.environ.get("DATA_DIR", "data")'),
    ("store.py", 'DATA_PATH: Path = Path(os.getenv("DATA_DIR", "data"))'),
    ("store.go", 'var dataDir = os.Getenv("DATA_DIR")'),
    ("store.rb", 'DATA_DIR = ENV.fetch("DATA_DIR", "data")'),
    ("store.php", "$dataDir = getenv('DATA_DIR') ?: 'data';"),
    ("store.php", "define('DATA_DIR', getenv('DATA_DIR'));"),
], ids=["js-let", "js-const", "ts-export", "python-environ", "python-annotated", "go", "ruby", "php", "php-define"])
def test_a_read_of_the_folder_at_a_module_s_top_level_is_read_in_each_language(path, line):
    from app.analysis.setting_read_at_load import reads_at_load

    assert reads_at_load(path, f"// head\n{line}\n") == [(2, line)]


@pytest.mark.parametrize("path, source", [
    ("store.js", "export function open() {\n  const dir = process.env.DATA_DIR;\n}\n"),
    ("store.js", "// let DATA_DIR = process.env.DATA_DIR;\n"),
    ("store.js", "const port = process.env.PORT;\n"),
    ("store.py", 'def open_store():\n    return os.environ["DATA_DIR"]\n'),
    ("Store.java", 'private static final String DIR = System.getenv("DATA_DIR");\n'),
], ids=["inside-a-function", "a-comment", "another-setting", "python-function", "a-language-not-read"])
def test_a_read_inside_a_function_or_of_another_setting_is_not_one(path, source):
    from app.analysis.setting_read_at_load import reads_at_load

    assert reads_at_load(path, source) == []


def test_the_effects_report_counts_a_fixer_shown_the_folder_read_as_a_module_loads(tmp_path):
    from app.analysis import setting_read_at_load

    shown = setting_read_at_load.for_a_fixer(_workspace(tmp_path), _defect())
    record = {"kind": "model_request", "messages": [{"role": "user", "content": "the fix request" + shown}]}

    lines = "\n".join(runpy.run_path(str(EFFECTS))["effects"]([record], ""))

    assert "   1  LF.1728 unit tests shown that the product reads their data folder" in lines


@pytest.mark.parametrize("pack", ["fullstack-node", "node-http-api"])
def test_an_express_builder_is_told_where_to_read_the_data_folder_and_what_a_body_may_be(pack):
    guide = pack_named(pack).guide

    assert "Read `DATA_DIR` where the store opens its file" in guide
    assert "keep no records only in a module's variables" in guide
    # LF.1729: no JSON leaves `request.body` undefined; a body that does not parse reaches the error handlers at 400.
    assert "`request.body` is `undefined` when a request carries no JSON" in guide
    assert "an error whose `status` is 400" in guide and "never answered with 500" in guide


def test_a_node_test_file_s_writer_is_told_a_fresh_folder_per_test_reaches_only_a_store_that_reads_it_when_opened():
    from app.stacks.languages import LANGUAGES

    [javascript] = [row for row in LANGUAGES if row.name == "javascript"]

    assert "beforeEach" in javascript.fresh_store and "static `import` is loaded before" in javascript.fresh_store


def test_what_the_fixer_and_the_builders_read_avoids_the_banned_words(tmp_path):
    from app.analysis import setting_read_at_load
    from app.stacks.languages import LANGUAGES
    from app.stacks.packs import node_http_api

    texts = [setting_read_at_load.for_a_fixer(_workspace(tmp_path), _defect()),
             node_http_api.READS_ITS_DATA_FOLDER_WHEN_OPENED, node_http_api.A_BODY_EXPRESS_REFUSES,
             *(row.fresh_store for row in LANGUAGES if isinstance(row.fresh_store, str))]

    assert texts[0]
    for text in texts:
        assert not BANNED.search(text), text
