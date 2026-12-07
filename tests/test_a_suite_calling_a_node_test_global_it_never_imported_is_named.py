"""A suite calling `test`/`describe`/`it` under `node --test` without importing them is named, at the write and at review.

Jest, Vitest and Mocha inject them as globals; `node --test` does not - they are exports of `node:test`, and a file
that calls one without importing it throws on the first case. Verified in the worker image on Node 20.20.2:

    ReferenceError: describe is not defined
    # pass 0   # fail 1

It cost two runs a round each. One run's test round "fixed" it by moving every case inside a default export; another
renamed `app.test.mjs` to `app.test.js` and got `ReferenceError: test is not defined`. The write-time note
(`a_suite_calling_a_global_node_does_not_define`) and the review's cross-file check must give the same answer.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.analysis.integration_checks import _severity_of
from app.analysis.integration_checks import _suites_calling_a_global_node_does_not_define as at_review
from app.analysis.test_discovery import a_suite_calling_a_global_node_does_not_define as at_the_write

DESCRIBE = (
    "import assert from 'node:assert';\n"
    "import { addTask } from './app.js';\n"
    "describe('addTask', () => {\n"
    "  it('returns a task', () => { assert.ok(addTask('a')); });\n"
    "});\n"
)
TEST = "import assert from 'node:assert';\ntest('x', () => { assert.ok(1); });\n"
PLAIN = json.dumps({"name": "p"})


def _both(tmp_path: Path, suite: str, content: str, **others: str) -> tuple[list[str], str | None]:
    """What the review and the write each say of `suite` in a project holding `others` (`__` spells a dot)."""
    project = tmp_path / "app"
    project.mkdir(parents=True)
    written = []
    for name, body in {**others, suite: content}.items():
        path = project / name.replace("__", ".")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
        written.append(path)
    return at_review(written, project), at_the_write(suite, content, project)


@pytest.mark.parametrize("content, name", [(DESCRIBE, "describe"), (TEST, "test")])
def test_a_suite_that_imports_none_of_them_is_named_with_the_import_to_add_and_blocks(tmp_path, content, name):
    from_review, from_write = _both(tmp_path, "app.test.mjs", content, package__json=PLAIN)

    assert len(from_review) == 1
    for said in (from_review[0], from_write or ""):
        assert f"ReferenceError: {name} is not defined" in said
        assert f"import {{ {name} }} from 'node:test';" in said
    # The suite cannot run at all; a reviewer must not wave it through as untidy.
    assert _severity_of(from_review[0]) == "BREAKS"


OWN_HARNESS = (
    "import { InMemoryTaskRepository } from './TaskRepository.js';\n"
    "function test(name, fn) {\n  try { fn(); } catch (e) { console.error(name, e); }\n}\n"
    "test('it works', () => {});\n"
)


@pytest.mark.parametrize("suite, content, others", [
    ("app.test.mjs", "import { describe, it } from 'node:test';\n" + DESCRIBE, {"package__json": PLAIN}),
    ("app.test.cjs", "const { test } = require('node:test');\ntest('x', () => {});\n", {"package__json": PLAIN}),
    *[("app.test.js", TEST, {"package__json": json.dumps({"devDependencies": {runner: "^1"}})})
      for runner in ("jest", "vitest", "mocha", "jasmine")],
    ("app.test.mjs", DESCRIBE, {"vitest__config__js": "export default {};\n"}),
    ("app.test.js", TEST, {"package__json": PLAIN, "jest__config__js": "module.exports = {};"}),
    # The manifest declaring the runner sits a level above the suite: looking only beside it reported three
    # working files as broken.
    ("src/sprint2.test.js", DESCRIBE, {"package__json": json.dumps({"devDependencies": {"vitest": "^1"}})}),
    # Not a test file, or a file bringing its own harness: nothing is missing and nothing throws.
    ("main.js", DESCRIBE, {"package__json": PLAIN}),
    ("app.js", "function test() {}\ntest();\n", {"package__json": PLAIN}),
    ("app.test.mjs", "function describe(name, fn) { fn(); }\n" + DESCRIBE, {"package__json": PLAIN}),
    ("app.test.mjs", OWN_HARNESS, {"package__json": PLAIN}),
    ("app.test.mjs", "const test = (n, f) => f();\ntest('x', () => {});\n", {"package__json": PLAIN}),
])
def test_a_suite_that_has_them_is_left_alone_by_both_readings(tmp_path, suite, content, others):
    assert _both(tmp_path, suite, content, **others) == ([], None)


def test_the_two_readings_of_a_suite_global_agree(tmp_path):
    """Named by both, and silent together once the import is there (they share their patterns by import)."""
    named = _both(tmp_path / "a", "app.test.mjs", DESCRIBE, app__js="export function addTask(t) { return t; }\n")
    silent = _both(tmp_path / "b", "app.test.mjs", "import { describe, it } from 'node:test';\n" + DESCRIBE,
                   app__js="export function addTask(t) { return t; }\n")

    assert bool(named[0]) and named[1] is not None
    assert silent == ([], None)
