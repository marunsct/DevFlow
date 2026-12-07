"""A required parameter the suite always passes and the product never does.

The signature of code that was unit-tested and never wired. Measured on one run: `app-logic.mjs` exported
`addTaskAndPersist(title, description = '', storage)`; the suite called it with a mock `storage` and passed, and
`index.html` called `addTaskAndPersist(title, description)`, so `storage` was `undefined` on every path a user could
reach and the product never wrote a byte. The brief required that entries persist; the suite was green, and both the
security and the milestone review read the same file without mentioning `storage`.
"""

from __future__ import annotations

import pytest

from app.analysis.integration_checks import (
    _argument_counts,
    _namespace_bindings,
    _only_the_code,
    _required_arguments_only_the_tests_supply,
    _source_files,
    _split_at_top_level,
    _without_comments,
)

MODULE = """
export function addTaskAndPersist(title, description = '', storage) {
  storage.setItem('tasks', title + description);
}
export function loadPersistedTasks(storage) {
  return storage.getItem('tasks');
}
"""

SUITE = """
import * as appLogic from './app-logic.mjs';
import { test } from 'node:test';

test('adds', () => {
  const storage = { setItem() {}, getItem() { return null; } };
  appLogic.addTaskAndPersist('New Task', 'desc', storage);
  appLogic.loadPersistedTasks(storage);
});
"""


def _problems(root):
    return _required_arguments_only_the_tests_supply(_source_files(root), root)


def _page(body: str) -> str:
    return (
        "<!doctype html><html><body>\n"
        '<script type="module">\n' + body + "\n</script>\n</body></html>\n"
    )


@pytest.fixture
def site(tmp_path):
    (tmp_path / "app-logic.mjs").write_text(MODULE)
    (tmp_path / "app-logic.test.mjs").write_text(SUITE)
    return tmp_path


def test_the_exact_product_that_shipped_without_storage(site):
    (site / "index.html").write_text(_page("""
    import { addTaskAndPersist, loadPersistedTasks } from './app-logic.mjs';
    loadPersistedTasks();
    addTaskAndPersist('a', 'b');
    """))

    problems = _problems(site)
    assert len(problems) == 2, problems
    joined = "\n".join(problems)
    assert "`storage` parameter has no default" in joined
    # The counts must be exact: they are the evidence.
    assert "calls it with 0 arguments" in joined
    assert "calls it with 2 arguments" in joined
    assert "index.html" in joined


def test_a_product_that_passes_the_argument_is_silent(site):
    (site / "index.html").write_text(_page("""
    import { addTaskAndPersist, loadPersistedTasks } from './app-logic.mjs';
    loadPersistedTasks(localStorage);
    addTaskAndPersist('a', 'b', localStorage);
    """))
    assert _problems(site) == []


def test_a_parameter_with_a_default_is_never_undefined(tmp_path):
    (tmp_path / "app-logic.mjs").write_text(
        "export function save(task, storage = localStorage) {\n"
        "  storage.setItem('t', task);\n}\n"
    )
    (tmp_path / "app-logic.test.mjs").write_text(
        "import * as appLogic from './app-logic.mjs';\n"
        "appLogic.save('x', { setItem() {} });\n"
    )
    (tmp_path / "index.html").write_text(_page(
        "import { save } from './app-logic.mjs';\nsave('x');"
    ))
    assert _problems(tmp_path) == []


def test_it_stays_quiet_when_the_suite_does_not_pass_it_either(tmp_path):
    """The narrowing that keeps this honest.

    If nobody ever supplies the argument, the parameter may simply be
    vestigial. What makes the one run case unambiguous is that the suite
    *does* supply it: the parameter is wanted, it is exercised, and only the
    product forgot it.
    """
    (tmp_path / "app-logic.mjs").write_text(
        "export function save(task, unused) { return task; }\n"
    )
    (tmp_path / "app-logic.test.mjs").write_text(
        "import * as appLogic from './app-logic.mjs';\nappLogic.save('x');\n"
    )
    (tmp_path / "index.html").write_text(_page(
        "import { save } from './app-logic.mjs';\nsave('x');"
    ))
    assert _problems(tmp_path) == []


def test_a_spread_call_concludes_nothing(site):
    """`f(...args)` has no knowable argument count, so it must not be judged."""
    (site / "index.html").write_text(_page("""
    import { addTaskAndPersist, loadPersistedTasks } from './app-logic.mjs';
    const args = ['a', 'b', localStorage];
    loadPersistedTasks(...args);
    addTaskAndPersist(...args);
    """))
    assert _problems(site) == []


def test_a_commented_out_call_is_not_a_call(site):
    (site / "index.html").write_text(_page("""
    import { addTaskAndPersist, loadPersistedTasks } from './app-logic.mjs';
    // loadPersistedTasks();
    loadPersistedTasks(localStorage);
    addTaskAndPersist('a', 'b', localStorage);
    """))
    assert _problems(site) == []


def _count(source: str, name: str) -> list[int]:
    return _argument_counts(_only_the_code(source), name, _namespace_bindings(source), _without_comments(source))


@pytest.mark.parametrize("source, name, counts", [
    # The defect that made this check silent on the measured run: blanked string literals read as one argument.
    ("f('New Task', 'desc', storage);", "f", [3]),
    ("f('a, b', c);", "f", [2]),
    ("f('a)b', c);", "f", [2]),
    (r"f('a\'b, c', d);", "f", [2]),
    ("f();", "f", [0]),
    ("f(g(a, b), c);", "f", [2]),
    ("f({ a: 1, b: 2 }, c);", "f", [2]),
    # `storage.getItem(x)` is not a call of an exported `getItem`; a namespace receiver is.
    ("storage.getItem('t');", "getItem", []),
    ("import * as appLogic from './m.mjs';\nappLogic.getItem('t', s);\n", "getItem", [2]),
    # An unclosed call is skipped rather than half read.
    ("f(a, b", "f", []),
], ids=["blanked-strings", "comma-in-a-string", "bracket-in-a-string", "escaped-quote", "no-arguments", "nested-call",
        "object-literal", "member-call", "namespace-call", "unclosed"])
def test_the_arguments_of_each_call_are_counted(source, name, counts):
    """The counter is the evidence the finding gives."""
    assert _count(source, name) == counts


@pytest.mark.parametrize("text, pieces", [
    # It overcounts by one, and an overcount can only ever make this check quieter, never wrong.
    ("a, b,", 3),
    ("", 0),
    ("   ", 0),
])
def test_a_list_splits_at_its_top_level_commas(text, pieces):
    assert len(_split_at_top_level(text)) == pieces


@pytest.mark.parametrize("binding", [
    "const dl = await import('../data_layer.js');",
    "let dl = await import(\"./data_layer.js\");",
    "const dl = require('../data_layer.js');",
])
def test_a_module_bound_at_run_time_is_a_namespace(binding: str) -> None:
    assert _namespace_bindings(binding) == {"dl"}


def test_a_package_bound_at_run_time_is_not(tmp_path) -> None:
    assert _namespace_bindings("const fs = require('fs');\nconst pw = await import('playwright');") == set()


def test_a_parameter_the_page_never_passes_through_a_runtime_import(tmp_path) -> None:
    """One run's suite loaded its module with `await import(...)` so it could
    mock `localStorage` first, and called `dl.editTask(id, title, description)`.
    The page called `editTask(task.id, newTitle.trim())`: no task description
    could ever be set, the brief asked for one, and both reviews accepted."""
    app = tmp_path / "app"
    (app / "tests").mkdir(parents=True)
    (app / "data_layer.js").write_text(
        "export function editTask(id, title, description) {\n"
        "  tasks[id] = { title, description };\n}\n",
        encoding="utf-8",
    )
    (app / "main.js").write_text(
        "import { editTask } from './data_layer.js';\n"
        "button.addEventListener('click', () => editTask(task.id, newTitle.trim()));\n",
        encoding="utf-8",
    )
    (app / "tests" / "data_layer.test.js").write_text(
        "import { test } from 'node:test';\n"
        "const dl = await import('../data_layer.js');\n"
        "test('edits', () => { dl.editTask('1', 'New title', 'new desc'); });\n",
        encoding="utf-8",
    )

    problems = _required_arguments_only_the_tests_supply(_source_files(tmp_path), tmp_path)

    assert any("editTask" in problem and "`description`" in problem for problem in problems), problems


def test_a_file_s_own_function_of_the_same_name_is_not_the_export(tmp_path) -> None:
    """One run's main.js imported `addTask as stateAddTask` and defined its own
    `addTask(event)`. Its one-argument calls were read as calls of the state
    module's `addTask(state, task)`, reported three times, and "fixed" by giving
    state.js parameters `= undefined` defaults."""
    app = tmp_path / "app"
    (app / "tests").mkdir(parents=True)
    (app / "state.js").write_text("export const addTask = (state, task) => [...state, task];\n", encoding="utf-8")
    (app / "main.js").write_text(
        "import { addTask as stateAddTask } from './state.js';\n"
        "let state = [];\n"
        "function addTask(event) { state = stateAddTask(state, { title: event.target.value }); }\n"
        "form.addEventListener('submit', (e) => addTask(e));\n",
        encoding="utf-8",
    )
    (app / "tests" / "state.test.js").write_text(
        "import { addTask } from '../state.js';\naddTask([], { title: 'x' });\n", encoding="utf-8"
    )

    assert _required_arguments_only_the_tests_supply(_source_files(tmp_path), tmp_path) == []


def test_the_export_called_by_its_alias_is_still_counted(tmp_path) -> None:
    app = tmp_path / "app"
    (app / "tests").mkdir(parents=True)
    (app / "state.js").write_text("export const addTask = (state, task) => [...state, task];\n", encoding="utf-8")
    (app / "main.js").write_text(
        "import { addTask as stateAddTask } from './state.js';\n"
        "button.addEventListener('click', () => stateAddTask(current));\n",
        encoding="utf-8",
    )
    (app / "tests" / "state.test.js").write_text(
        "import { addTask } from '../state.js';\naddTask([], { title: 'x' });\n", encoding="utf-8"
    )

    problems = _required_arguments_only_the_tests_supply(_source_files(tmp_path), tmp_path)

    assert any("`task`" in problem for problem in problems), problems
