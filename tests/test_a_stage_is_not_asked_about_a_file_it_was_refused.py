"""A stage is asked to fix what the language service underlines only in files it wrote, not ones it was refused.

Measured on one run: QA tried to edit the product's `src/app.ts`, which only the product's builders may
write, and was refused. The check that asks a stage once to fix certain errors in the files it touched
counted the refused call, found the product's missing import there, and asked QA to fix it; QA spent
sixteen more refused writes on a product file in each of its passes.
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from app.graph import workflow


@pytest.mark.parametrize("answered, asked", [
    ('{"error": "\'app.ts\' is not part of the acceptance suite."}', 0),
    ('{"status": "written"}', 1),
], ids=["a-refused-write-is-not-the-stage-s", "a-file-it-wrote-is-still-checked"])
def test_only_files_the_stage_wrote_are_checked(tmp_path: Path, monkeypatch, answered, asked) -> None:
    (tmp_path / "app.ts").write_text("import { x } from './missing.ts';\n")
    found = SimpleNamespace(here=[{"line": 1, "message": "Cannot find module './missing.ts'.", "code": 2307}])
    monkeypatch.setattr("app.analysis.language_service.underlined_any", lambda *a, **k: found)
    result = {"messages": [
        AIMessage(content="", tool_calls=[{"name": "edit_artifact", "id": "c1", "args": {"relative_path": "app.ts"}}]),
        ToolMessage(content=answered, tool_call_id="c1"),
    ]}

    diagnostics = workflow._diagnostics_in_files_touched(
        {"repository": SimpleNamespace(root_path=str(tmp_path))}, result, SimpleNamespace(changed_files=[]))

    assert len(diagnostics) == asked and all("app.ts" in d for d in diagnostics)
