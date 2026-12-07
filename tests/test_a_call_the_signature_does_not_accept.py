"""A test that calls a local function with more arguments than it takes.

JavaScript drops the extra ones in silence. One run wrote

    addTask(storage, 'Active Task', '', false)

against `addTask({ title, description = '' }, storage)`: every argument
landed one place left, and the run's only discoverable suite died three times
on `storage.setItem is not a function`. One run is the quiet version -
`addTask('Completed Task 1', '', true)` against `addTask(title, description)`,
where the `true` was dropped and the assertions about completed tasks ran
against tasks nothing had completed.

Three of the 248 stored workspace scripts trip it and all three are real.
"""

from __future__ import annotations

import pytest

from app.analysis.test_discovery import a_call_the_signature_does_not_accept


def _project(tmp_path, module: str, suite: str, module_name: str = "app.js"):
    (tmp_path / module_name).write_text(module)
    (tmp_path / "app.test.mjs").write_text(suite)
    return a_call_the_signature_does_not_accept("app.test.mjs", suite, tmp_path)


def test_the_call_that_shifted_every_argument_one_place(tmp_path):
    note = _project(
        tmp_path,
        "export function addTask({ title, description = '' }, storage) {}\n",
        "import { addTask } from './app.js';\n"
        "addTask(storage, 'Active Task', '', false);\n",
    )
    assert note is not None
    assert "4 arguments" in note and "takes 2" in note


def test_the_dropped_argument_that_never_throws(tmp_path):
    note = _project(
        tmp_path,
        "function addTask(title, description) {}\nexport { addTask };\n",
        "import { addTask } from './app.js';\n"
        "addTask('Completed Task 1', '', true);\n",
    )
    assert note is not None and "takes 2" in note


IMPORT = "import { addTask } from './app.js';\n"


@pytest.mark.parametrize("module, suite", [
    ("export function addTask(title, description) {}\n", IMPORT + "addTask('a', 'b');\n"),
    # Omitting a trailing argument is ordinary JavaScript, not a mistake.
    ("export function addTask(title, description, storage) {}\n", IMPORT + "addTask('a');\n"),
    ("export function log(prefix, ...rest) {}\n", "import { log } from './app.js';\nlog('a', 1, 2, 3, 4);\n"),
    # Only local modules: a signature this cannot read it says nothing about.
    ("export function addTask(title) {}\n", "import { JSDOM } from 'jsdom';\nnew JSDOM('a', 'b', 'c');\n"),
    # `manager.addTask(a, b, c)` is some other object's method.
    ("export function addTask(title, description) {}\n", IMPORT + "manager.addTask('a', 'b', 'c');\n"),
    # An object literal or a nested call is one argument, not several.
    ("export function addTask(task, storage) {}\n",
     IMPORT + "addTask({ title: 'a', description: 'b' }, makeStore(1, 2));\n"),
    ("export function addTask(title, description) {}\n", IMPORT + "addTask('a, b, c', 'd');\n"),
], ids=["matches", "fewer than declared", "rest parameter", "a package import", "a method of the same name",
        "a comma inside an argument", "a comma inside a string"])
def test_a_call_the_signature_accepts_is_silent(tmp_path, module, suite):
    assert _project(tmp_path, module, suite) is None


@pytest.mark.parametrize("module, suite", [
    ("export const addTask = (title, description) => {};\n", IMPORT + "addTask('a', 'b', true);\n"),
    ("function addTask(title, description) {}\nmodule.exports = { addTask };\n",
     "const { addTask } = require('./app.js');\naddTask('a', 'b', true);\n"),
], ids=["an arrow function", "a require of a local module"])
def test_other_ways_of_declaring_and_importing_are_read_the_same_way(tmp_path, module, suite):
    assert _project(tmp_path, module, suite) is not None


def test_a_file_that_is_not_a_test_is_left_alone(tmp_path):
    (tmp_path / "app.js").write_text("export function addTask(title) {}\n")
    suite = "import { addTask } from './app.js';\naddTask('a', 'b');\n"
    assert a_call_the_signature_does_not_accept("main.js", suite, tmp_path) is None


def test_no_directory_means_no_signature_to_read(tmp_path):
    suite = "import { addTask } from './app.js';\naddTask('a', 'b', 'c');\n"
    assert a_call_the_signature_does_not_accept("app.test.mjs", suite, None) is None


def test_a_module_that_is_not_on_disk_is_not_guessed_at(tmp_path):
    suite = "import { addTask } from './missing.js';\naddTask('a', 'b', 'c');\n"
    (tmp_path / "app.test.mjs").write_text(suite)
    assert (
        a_call_the_signature_does_not_accept("app.test.mjs", suite, tmp_path) is None
    )
