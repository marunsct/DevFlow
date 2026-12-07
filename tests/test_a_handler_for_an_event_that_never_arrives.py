"""Event delegation for an event that does not bubble is dead code.

Delegation works because the event travels from the child up to the container.
`blur`, `focus`, `mouseenter` and `mouseleave` do not bubble, so a delegated
handler for one of them is never called - and nothing throws, no test fails, and
the feature is simply absent.

Measured on one run, which failed at the milestone revision limit. Its
`task-manager/app.js` line 151 held

    listContainer.addEventListener('blur', e => { ... e.target ... })

for inline editing, and the milestone reviewer found it:

    [blocking] correctness: The blur-based save for inline editing is still
    broken ... the `blur` event does not bubble in the DOM event flow. When a user
    clicks outside or tabs away from the inline edit input, the blur fires on the
    input element itself and never reaches `listContainer`, so the handler never
    executes and changes are silently lost.

Three revisions later the run stopped. The reviewer read it correctly; nothing in
the harness could.

Run against all 77 stored workspaces this finds exactly that one occurrence and
nothing else.
"""

from __future__ import annotations

import pytest

from app.analysis.integration_checks import (
    _a_delegated_handler_for_an_event_that_does_not_bubble as _delegated,
    _severity_of,
    _source_files,
)

#: One run's shape, reduced.
THE_DEAD_HANDLER = """export function init() {
  const listContainer = document.getElementById('task-list');
  listContainer.addEventListener('blur', e => {
    const li = e.target.closest('li');
    if (li) { save(li); }
  });
}
"""


@pytest.fixture
def a_project(tmp_path):
    def _build(script: str, name: str = "app.js"):
        project = tmp_path / "app"
        project.mkdir(exist_ok=True)
        (project / name).write_text(script)
        return tmp_path

    return _build


def test_the_measured_dead_handler_is_reported_with_its_line_container_and_both_fixes(a_project):
    root = a_project(THE_DEAD_HANDLER)

    problems = _delegated(_source_files(root), root)

    assert len(problems) == 1, problems
    for fact in ("`blur` does not bubble", "line 3", "`listContainer`", "Use `focusout`",
                 "attach the `blur` handler to the element itself"):
        assert fact in problems[0], fact


def test_a_delegated_handler_for_an_event_that_does_not_bubble_blocks():
    """A handler that never runs is a feature that does not work."""
    from app.analysis.integration_checks import _CHECKS, _floor_of

    entry = next(e for e in _CHECKS if "do not bubble" in e[0])

    assert _floor_of(entry) == "BREAKS"


class TestEveryEventThatDoesNotBubble:
    @pytest.mark.parametrize(
        "event,instead",
        [("blur", "focusout"), ("focus", "focusin"),
         ("mouseenter", "mouseover"), ("mouseleave", "mouseout")],
    )
    def test_each_one_is_caught_with_its_replacement(self, a_project, event, instead):
        root = a_project(
            "const box = document.getElementById('box');\n"
            f"box.addEventListener('{event}', e => {{ e.target.closest('li'); }});\n"
        )

        problems = _delegated(_source_files(root), root)

        assert len(problems) == 1
        assert f"`{event}` does not bubble" in problems[0]
        assert f"Use `{instead}`" in problems[0]


@pytest.mark.parametrize("script, name", [
    # A `blur` on the input itself is correct and common.
    ("const input = document.createElement('input');\n"
     "input.addEventListener('blur', () => { save(input.value); });\n", "app.js"),
    # `click` bubbles, so delegation is exactly right.
    ("list.addEventListener('click', e => { e.target.closest('li'); });\n", "app.js"),
    # `focusout` is the fix.
    ("list.addEventListener('focusout', e => { e.target.closest('li'); });\n", "app.js"),
    # A suite may dispatch a non-bubbling event deliberately.
    ("list.addEventListener('blur', e => { e.target.closest('li'); });\n", "app.test.mjs"),
    # The window stops at the next listener, so a later `.target` does not implicate an earlier handler.
    ("input.addEventListener('blur', () => { save(); });\n"
     "list.addEventListener('click', e => { e.target.closest('li'); });\n", "app.js"),
], ids=["not-delegated", "bubbling-event", "focusout", "test-file", "next-listener"])
def test_what_must_stay_silent(a_project, script, name):
    root = a_project(script, name=name)

    assert _delegated(_source_files(root), root) == []


def test_a_workspace_with_no_scripts_is_silent(tmp_path):
    assert _delegated([], tmp_path) == []


class TestASuiteRegisteredTwice:
    """Both copies run, so the count every gate reads is inflated.

    One run's `app.test.mjs` declares `describe('editTask', ...)` at lines
    167 and 245; its reviewer found it. Sweeping the stored workspaces found a
    second nobody reported: one run's `todo-app/app.test.mjs` registers
    `filterTasks` at lines 401 and 527.
    """

    def _problems(self, tmp_path, source, name="app.test.mjs"):
        from app.analysis.integration_checks import _a_suite_registered_twice

        project = tmp_path / "app"
        project.mkdir(exist_ok=True)
        (project / name).write_text(source)
        return _a_suite_registered_twice(_source_files(tmp_path), tmp_path)

    @pytest.mark.parametrize("source, name, facts", [
        ("describe('createTask', () => { it('a', () => {}); });\n"
         "describe('editTask', () => { it('b', () => {}); });\n"
         "describe('editTask', () => { it('c', () => {}); });\n",
         "app.test.mjs", ["`editTask` 2 times", "case count every gate in this pipeline reads is inflated"]),
        # `\s*` matched the preceding newline and every number came out low.
        ("\n\ndescribe('editTask', () => {});\n\ndescribe('editTask', () => {});\n", "app.test.mjs", ["lines 3, 5"]),
        ("describe('outer', () => {\n  describe('inner', () => {});\n});\ndescribe('inner', () => {});\n",
         "app.test.mjs", ["`inner` 2 times"]),
        ("test.describe('editing', () => {});\ntest.describe('editing', () => {});\n", "app.spec.ts",
         ["`editing` 2 times"]),
        ("describe('x', () => {});\n" * 3, "app.test.mjs", ["`x` 3 times", "lines 1, 2, 3"]),
    ], ids=["repeated", "real-line-numbers", "indented", "playwright", "three-copies"])
    def test_a_repeated_suite_is_reported(self, tmp_path, source, name, facts):
        problems = self._problems(tmp_path, source, name)

        assert len(problems) == 1, problems
        for fact in facts:
            assert fact in problems[0], fact

    @pytest.mark.parametrize("source, name", [
        ("describe('createTask', () => {});\ndescribe('editTask', () => {});\ndescribe('deleteTask', () => {});\n",
         "app.test.mjs"),
        # Three suites `filterTasks('all')`, ... were read as `filterTasks(` three times, and a milestone revision
        # went on renaming them.
        ("describe('filterTasks', () => {\n"
         "  describe(\"filterTasks('all')\", () => {});\n"
         "  describe(\"filterTasks('active')\", () => {});\n"
         "  describe(\"filterTasks('completed')\", () => {});\n"
         "});\n", "app.test.mjs"),
        ("describe('filterTasks(\\'all\\')', () => {});\ndescribe('filterTasks(\\'active\\')', () => {});\n",
         "app.test.mjs"),
        ("describe('x', () => {});\ndescribe('x', () => {});\n", "app.js"),
    ], ids=["distinct", "other-quote-inside", "escaped-quote", "product-file"])
    def test_what_is_not_a_repeated_suite_is_silent(self, tmp_path, source, name):
        assert self._problems(tmp_path, source, name) == []
