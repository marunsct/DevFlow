"""A handler waiting on the product's own event, which nothing sends, is reported.

Measured on one completed run: `app.js` listened for `taskEdited`, "dispatched from ui.js double-click" by its
comment. `ui.js` dispatched nothing, so there was no way to edit in a product whose brief says users can; every suite
passed and the last review accepted it.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.analysis.integration_checks import _a_listener_for_an_event_nothing_dispatches

APP = """\
import { editTask } from './model.js';

document.getElementById('task-list').addEventListener('click', e => {});

// Listen for custom edit event dispatched from ui.js double-click
document.addEventListener('taskEdited', e => {
  editTask(e.detail.id, e.detail.title);
});
"""

UI_THAT_SENDS_NOTHING = "export function render(state) { /* builds the list */ }\n"


def _found(tmp_path: Path, ui: str, extra: dict[str, str] | None = None) -> list[str]:
    project = tmp_path / "app"
    project.mkdir()
    for name, text in {"app.js": APP, "ui.js": ui, **(extra or {})}.items():
        (project / name).write_text(text, encoding="utf-8")
    return _a_listener_for_an_event_nothing_dispatches(sorted(project.glob("*.js")), tmp_path)


def test_an_event_nothing_sends_is_reported_with_its_line(tmp_path) -> None:
    found = _found(tmp_path, UI_THAT_SENDS_NOTHING)

    assert len(found) == 1
    assert "app/app.js line 6 listens for `taskEdited`" in found[0]
    assert "cannot be reached by a user" in found[0]


def test_an_event_only_a_test_sends_is_still_unsent(tmp_path) -> None:
    sent_by_a_test = {"app.test.js": "document.dispatchEvent(new CustomEvent('taskEdited'));\n"}

    assert len(_found(tmp_path, UI_THAT_SENDS_NOTHING, sent_by_a_test)) == 1


@pytest.mark.parametrize("ui", [
    "span.addEventListener('dblclick', () => {\n"
    "  document.dispatchEvent(new CustomEvent('taskEdited', { detail: { id, title } }));\n});\n",
    # An emitter that sends it by name.
    "bus.emit('taskEdited', { id, title });\n",
    # A name made at run time: it cannot know what `new CustomEvent(name)` will be called.
    "export const send = name => document.dispatchEvent(new CustomEvent(name));\n",
], ids=["dispatched", "emitted-by-name", "name-made-at-run-time"])
def test_an_event_something_may_send_is_fine(tmp_path, ui) -> None:
    assert _found(tmp_path, ui) == []


def test_the_browser_s_own_events_are_never_questioned(tmp_path) -> None:
    extra = {"extra.js": "document.addEventListener('DOMContentLoaded', init);\n"
                         "form.addEventListener('submit', onSubmit);\n"
                         "box.addEventListener('transitionend', done);\n"}

    assert _found(tmp_path, "bus.emit('taskEdited');\n", extra) == []
