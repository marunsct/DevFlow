"""Tests for the in-stage syntax and reference error interceptor (Pillar 7).

Catches syntax, import, and reference errors in files modified during a stage,
asking the agent once to fix them before completing the stage rather than
deferring them to multi-minute test rounds and defect triage.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from app.analysis import language_service
from app.graph import workflow

BANNED = ("task", "tasks", "to-do", "todo", "button", "click", "checkbox")


def test_interceptor_prompt_contains_no_banned_words(monkeypatch) -> None:
    asked: dict[str, str] = {}
    monkeypatch.setattr(workflow, "_nudge_for_the_structured_response",
                        lambda *args, text=None, **kwargs: asked.update(text=text))

    workflow._ask_about_high_confidence_diagnostics(
        None, "test-thread", [], ["- In `src/app.js` line 12: `undefinedVar` is not defined"], None, "specialist_ui_ux_0"
    )

    text = asked.get("text") or ""
    assert "undefinedVar" in text
    outside = re.sub(r"`[^`]*`", "", text).lower()
    assert [word for word in BANNED if re.search(rf"\b{word}\b", outside)] == [], text


def _underlined(monkeypatch, *findings: dict) -> None:
    """The language service's answer for every file asked about (it needs a compiler this suite does not run)."""
    monkeypatch.setattr(language_service, "underlined_any",
                        lambda repo_root, target, content, project=None: SimpleNamespace(here=list(findings)))


def _written(tmp_path: Path, name: str, content: str) -> list[str]:
    (tmp_path / name).write_text(content, encoding="utf-8")
    result = {"messages": [
        AIMessage(content="", tool_calls=[{"name": "write_artifact", "id": "call-1", "args": {"relative_path": name}}]),
        ToolMessage(content='{"status": "written"}', tool_call_id="call-1"),
    ]}
    state = {"repository": SimpleNamespace(root_path=str(tmp_path))}
    return workflow._diagnostics_in_files_touched(state, result, SimpleNamespace(changed_files=[name]))


def test_a_file_the_stage_wrote_is_checked_for_what_the_language_service_underlines(tmp_path, monkeypatch) -> None:
    _underlined(monkeypatch, {"line": 1, "message": "Cannot find name 'nonExistentSymbol'.", "code": 2304})

    (diagnostic,) = _written(tmp_path, "app.js", "export function run() { return nonExistentSymbol(); }\n")

    assert "app.js" in diagnostic and "nonExistentSymbol" in diagnostic


def test_a_scratch_file_is_not_checked(tmp_path, monkeypatch) -> None:
    _underlined(monkeypatch, {"line": 1, "message": "Cannot find name 'badSymbol'.", "code": 2304})

    assert _written(tmp_path, "tmp-check.js", "export const x = 1;\n") == []


class TestAnImportOfAnotherWorkOrdersFile:
    """Work orders run side by side, or one after another: an import of a file
    another work order has yet to write is expected, in either execution mode.
    Measured on one run: a builder told "Cannot find module ... Fix these errors
    now" wrote the other work order's file next, and was refused."""

    STORAGE = {"line": 1, "code": 2307, "message": "Cannot find module './storage.js'",
               "text": "import { load } from './storage.js';"}
    UNDEFINED = {"line": 2, "code": 2304, "message": "Cannot find name 'render'.", "text": "render(load());"}

    def _diagnostics(self, tmp_path: Path, monkeypatch, stage: str) -> list[str]:
        (tmp_path / ".project-directory").write_text("app\n")
        (tmp_path / "app" / "src").mkdir(parents=True)
        (tmp_path / "app" / "src" / "main.js").write_text("import { load } from './storage.js';\nrender(load());\n")
        (tmp_path / ".work-order-files.json").write_text(json.dumps({
            "app/src/main.js": "specialist_ui_ux_0", "app/src/storage.js": "specialist_database_1",
        }))
        _underlined(monkeypatch, self.STORAGE, self.UNDEFINED)
        state = {"repository": SimpleNamespace(root_path=str(tmp_path))}
        answer = SimpleNamespace(changed_files=["app/src/main.js"])
        return workflow._diagnostics_in_files_touched(state, {"messages": []}, answer, stage)

    def test_is_no_error_of_the_builder_s(self, tmp_path: Path, monkeypatch) -> None:
        diagnostics = self._diagnostics(tmp_path, monkeypatch, "specialist_ui_ux_0")

        assert not any("storage.js" in line for line in diagnostics)
        assert any("render" in line for line in diagnostics)

    def test_is_an_error_once_every_work_order_is_done(self, tmp_path: Path, monkeypatch) -> None:
        diagnostics = self._diagnostics(tmp_path, monkeypatch, "defect_fix_1_0")

        assert any("storage.js" in line for line in diagnostics)


def test_the_note_on_a_write_says_such_an_import_clears() -> None:
    from app.analysis.language_service import Underlined

    note = Underlined(here=[{"line": 1, "message": "Cannot find module './b.js'", "text": "import './b.js'"}]).note()

    assert "An import of a file another work order is about to write clears when it does" in note
