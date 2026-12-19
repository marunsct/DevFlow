"""A stack choice that names no kind of product keeps the kind the stage before it decided.

Measured on one library run: the tools stage recorded `library`, the stack selector returned its stack without a
kind, and the kind was then guessed from the brief's words - "our website, our phone bot" - as a browser app. The
library was set up by hand, and the release tried to start its README's lint command as a service.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.agents.stack_selector import StackSelectorOutput, TechnologyStack
from workflow_node_stubs import run_node

BRIEF = "Our website and our phone bot need to know whether a shop is open. I'd like one small Python library."


def _stack(kind: str) -> TechnologyStack:
    return TechnologyStack(language="Python", framework="none", database="none", testing_framework="pytest",
                           additional_tools=[], product_kind=kind)


@pytest.mark.parametrize("decided_before, chosen, kept", [
    ("library", "", "library"),
    ("library", "cli", "cli"),
    ("", "", ""),
])
def test_the_selection_s_kind_is_its_own_or_else_the_one_decided_before_it(tmp_path, monkeypatch, decided_before,
                                                                           chosen, kept):
    seen = run_node(monkeypatch, tmp_path, "stack_selector",
                    answer=StackSelectorOutput(technology_stack=_stack(chosen), rationale="As the brief asks."),
                    product_intake={"product_name": "openhours"}, document=SimpleNamespace(text=BRIEF),
                    tools_models=SimpleNamespace(technology_stack=_stack(decided_before)))

    assert seen.update["stack_selection"].technology_stack.product_kind == kept
