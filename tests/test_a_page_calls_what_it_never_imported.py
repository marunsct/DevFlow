"""A module script calling a name its own module exports but never imports.

An inline `<script type="module">` is a module. An identifier it neither
imports nor declares is not a global lookup that might work: it is a
`ReferenceError` on the line that reaches it.

Found on one run of 2026-09-20, against `tests/brief_low.md`. The page
imported six names from `./app-logic.mjs` and then called five different ones -
`addTaskAndPersist`, `toggleTaskAndPersist`, `deleteTaskAndPersist`,
`loadPersistedTasks` and `getFilteredTasksFromState` - every one of them an
export of that same module, none of them in the clause. Four of the six it did
import were never used. `init()` calls `loadPersistedTasks()` on
`DOMContentLoaded`, so the page threw on load and no control in it ever worked.

The suite could not see it: it reaches `app-logic.mjs` directly through
`import * as appLogic`, so every pure function passed, and that run wrote no
browser test at all. The page is the only place the wiring exists.

Both reviewers did catch this one - the security review graded it `critical`
and the milestone review `Blocking`, with the corrected import clause written
out in full. The check earns its place by being deterministic rather than by
being the only thing that looks: it fires when the file is written instead of
at the end of a sprint, and a reviewer is a model, which is how one run's
missing viewport tag passed a security review and five milestone reviews.
"""

from __future__ import annotations

import pytest

from app.analysis.integration_checks import (
    _called_without_being_imported,
    _source_files,
)

MODULE = """
export function addTask(title) { return { title }; }
export function addTaskAndPersist(title, storage) { storage.setItem('t', title); }
export function loadPersistedTasks(storage) { return storage.getItem('t'); }
export function setRenderCallback(fn) { return fn; }
"""


def _problems(root):
    return _called_without_being_imported(_source_files(root), root)


def _page(body: str) -> str:
    return (
        "<!doctype html><html><head><title>t</title></head><body>\n"
        '<script type="module">\n' + body + "\n</script>\n"
        "</body></html>\n"
    )


@pytest.fixture
def site(tmp_path):
    (tmp_path / "app-logic.mjs").write_text(MODULE)
    return tmp_path


def test_the_exact_page_that_shipped_broken(site):
    """One run's shape: imports one set of names, calls another."""
    (site / "index.html").write_text(_page("""
    import { addTask, setRenderCallback } from './app-logic.mjs';

    function init() {
      loadPersistedTasks();
    }
    document.addEventListener('DOMContentLoaded', init);
    form.addEventListener('submit', () => addTaskAndPersist('x'));
    """))

    problems = _problems(site)
    assert len(problems) == 1
    reported = problems[0]
    assert "addTaskAndPersist" in reported
    assert "loadPersistedTasks" in reported
    # The name the *first* failure raises, so the message matches the console.
    # `loadPersistedTasks()` is called from `init`, which is written above the
    # submit handler, so it is the one the browser reaches first - not the
    # alphabetically first, which is what an earlier version reported.
    assert "ReferenceError: loadPersistedTasks is not defined" in reported
    # It must point at the fix, which is already on disk.
    assert "app-logic.mjs" in reported


@pytest.mark.parametrize("body", [
    pytest.param("""
    import { addTaskAndPersist, loadPersistedTasks } from './app-logic.mjs';
    loadPersistedTasks();
    addTaskAndPersist('x');
    """, id="imports-what-it-calls"),
    # `as` binds the name on the right, and that is the one being called.
    pytest.param("""
    import { addTaskAndPersist as add } from './app-logic.mjs';
    add('x');
    """, id="renamed-import"),
    # `appLogic.addTaskAndPersist(...)` is a member call, never a bare name.
    pytest.param("""
    import * as appLogic from './app-logic.mjs';
    appLogic.addTaskAndPersist('x');
    """, id="namespace-import"),
    # The narrowness that keeps the check honest: a bare call to something the module does not export may be a
    # browser global or a name from another script; only the case whose fix is already on disk is reported.
    pytest.param("""
    import { addTask } from './app-logic.mjs';
    fetch('/x');
    structuredClone({});
    requestAnimationFrame(() => addTask('y'));
    """, id="name-the-module-does-not-export"),
    # Shadowing an export is legal; the page defines its own and calls that.
    pytest.param("""
    import { addTask } from './app-logic.mjs';
    function loadPersistedTasks() { return []; }
    const setRenderCallback = (fn) => fn;
    loadPersistedTasks();
    setRenderCallback(() => addTask('x'));
    """, id="locally-declared"),
    pytest.param("""
    import { addTask } from './app-logic.mjs';
    // loadPersistedTasks();
    /* addTaskAndPersist('x'); */
    addTask('x');
    """, id="call-in-a-comment"),
    # Nothing to compare against, so nothing can be said.
    pytest.param("""
    loadPersistedTasks();
    """, id="no-relative-import"),
    pytest.param("""
    import { addTask } from './not-written-yet.mjs';
    loadPersistedTasks();
    """, id="missing-module-file"),
    # `if (`, `for (`, `catch (` must not read as bare calls.
    pytest.param("""
    import { addTask } from './app-logic.mjs';
    if (true) { for (let i = 0; i < 1; i++) { try { addTask('x'); } catch (e) {} } }
    switch (1) { case 1: break; }
    """, id="keywords-with-a-parenthesis"),
])
def test_a_page_whose_every_call_is_bound_or_unknown_is_silent(site, body):
    (site / "index.html").write_text(_page(body))
    assert _problems(site) == []


def test_the_line_it_names_is_the_line_that_throws(site):
    """The message points at a line a reader can open, not a guess.

    Execution order is not knowable from the text, and alphabetical order is
    not execution order. What *is* knowable is where in the file the first of
    these calls is written, so that is what the message reports.
    """
    (site / "index.html").write_text(
        "<!doctype html>\n"          # line 1
        "<html><body>\n"             # line 2
        '<script type="module">\n'   # line 3
        "import { addTask } from './app-logic.mjs';\n"   # line 4
        "setRenderCallback(() => {});\n"                 # line 5  <- first
        "loadPersistedTasks();\n"                        # line 6
        "</script>\n</body></html>\n"
    )

    reported = _problems(site)[0]
    assert "line 5 throws `ReferenceError: setRenderCallback is not defined`" in reported
