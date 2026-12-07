"""The harness must not import through a path its dependency has deprecated.

`from langgraph.constants import Send` worked and warned:

    LangGraphDeprecatedSinceV10: Importing Send from langgraph.constants is
    deprecated. Please use 'from langgraph.types import Send' instead.
    Deprecated in LangGraph V1.0 to be removed in V2.0.

A warning in a suite of 4,800 tests is invisible, and the removal it announces
turns an import-time crash into every stage of every run failing at once.
"""

from __future__ import annotations

import ast
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent / "src"

#: Module -> where its names live now. A module that only re-exports for
#: backwards compatibility belongs here whether or not it warns yet.
MOVED: dict[str, str] = {
    "langgraph.constants": "langgraph.types",
}


def test_no_module_imports_from_a_deprecated_path() -> None:
    files = sorted(path for path in SOURCE.rglob("*.py") if "__pycache__" not in path.parts)
    assert len(files) > 50, "a scan over nothing passes, which is the wrong kind of green"

    found = []
    for path in files:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=str(path))):
            if isinstance(node, ast.ImportFrom):
                named = [node.module]
            elif isinstance(node, ast.Import):
                named = [alias.name for alias in node.names]
            else:
                continue
            found += [f"{path.relative_to(SOURCE)}:{node.lineno} imports {module}; use {MOVED[module]}"
                      for module in named if module in MOVED]

    assert found == []
