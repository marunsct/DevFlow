"""A unit test of a module's DOM-free functions is not told to become a browser test.

One run's `logic.test.mjs` imported `createTask`, `editTask` and two
serialisers from an `app.js` whose render path uses `document`. None of those
four touches the DOM, and the tests passed; but every edit to the file came back
with "You MUST write a browser-based test using Playwright", beside a Playwright
suite the project already had. The note looked at the module, not at what the
test took from it.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.analysis.test_discovery import a_test_that_needs_a_dom

APP = """\
export function createTask(title, description = '') {
  return { id: String(Date.now()), title: title.trim(), description, completed: false };
}

export function editTask(tasks, id, title) {
  return tasks.map((t) => (t.id === id ? { ...t, title } : t));
}

export const serialize = (tasks) => JSON.stringify(tasks);

export function renderTasks(tasks) {
  const list = document.getElementById('task-list');
  list.replaceChildren(...tasks.map((t) => { const li = document.createElement('li'); li.textContent = t.title; return li; }));
}

export function addTask(tasks, title) {
  const next = [...tasks, createTask(title)];
  renderTasks(next);
  return next;
}

export function init() {
  renderTasks([]);
}

export function heading() { const s = '}'; if (s) { s.trim(); } return document.title; }

if (typeof document !== 'undefined') { init(); }
"""


def _note(tmp_path: Path, imports: str) -> str | None:
    (tmp_path / "app.js").write_text(APP, encoding="utf-8")
    (tmp_path / "tests").mkdir()
    test = f"import {{ test }} from 'node:test';\n{imports}\ntest('x', () => {{}});\n"
    return a_test_that_needs_a_dom("tests/logic.test.mjs", test, tmp_path / "tests")


@pytest.mark.parametrize("imports", [
    "import { createTask, editTask, serialize } from '../app.js';",  # the regression
    "import { createTask as make } from '../app.js';",
    "import { JSDOM } from 'jsdom';\nimport { renderTasks } from '../app.js';",  # the test provides a DOM
], ids=["the-run-s-imports", "an-aliased-import", "a-test-that-provides-a-dom"])
def test_a_test_of_functions_that_never_reach_the_dom_is_not_flagged(tmp_path, imports):
    assert _note(tmp_path, imports) is None


@pytest.mark.parametrize("imports", [
    "import { renderTasks } from '../app.js';",
    # `addTask` never names `document`; the render it calls does.
    "import { addTask } from '../app.js';",
    "import * as app from '../app.js';",
    # Unknown is not safe; the old behaviour stands.
    "import { Store } from '../app.js';",
    # Braces inside strings and nested blocks do not end a function's body early.
    "import { heading } from '../app.js';",
], ids=["uses-the-dom", "reaches-it-through-another", "a-namespace-import", "not-a-readable-function",
        "dom-after-a-brace-in-a-string"])
def test_a_test_of_a_function_that_reaches_the_dom_is_still_flagged(tmp_path, imports):
    assert "document" in _note(tmp_path, imports)
