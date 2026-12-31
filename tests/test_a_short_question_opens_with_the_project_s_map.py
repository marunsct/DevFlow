"""The short calls that ask where to look open with the project's map, not with the defect or the request (LF.2459).

Where a defect is, why its fixes failed, and which lines a stage needs are each asked with a map or an outline of the
whole project behind the one part that differs from call to call, so no call shared its map with the one before it in
a server's prompt cache. The sentences are the ones there were; only their order changed, behind the switches that
order a fixer's memory (`STABLE_MEMORY_ORDER`) and every other stage's (`CANONICAL_MEMORY`).
"""
from __future__ import annotations

import os
import re
from types import SimpleNamespace

import pytest

from app.agents import ranges_chosen_first
from app.analysis import outline
from app.graph import localisation

NAMES = ["audit", "auth", "billing", "export", "files", "limits", "notes", "search", "tags", "users"]


class _Model:
    def __init__(self) -> None:
        self.asked: list[str] = []

    def invoke(self, messages, **_):
        self.asked.append(messages[-1].content)
        return SimpleNamespace(content='{"files": ["app/auth.py"], "symbols": [], "hypothesis": "It is there."}')


@pytest.fixture
def product(tmp_path, monkeypatch):
    monkeypatch.setattr("app.agents.thinking.without_reasoning", lambda model: model)
    (tmp_path / "app").mkdir()
    for name in NAMES:
        (tmp_path / f"app/{name}.py").write_text("\n".join(
            f"def {name}_operation_{n}(payload):\n    return payload\n" for n in range(8)))
    return tmp_path


def _defect(name: str) -> SimpleNamespace:
    return SimpleNamespace(description=f"The {name} page is empty", expected_behavior="It lists what was saved",
                           actual_behavior=f"{name}: nothing is shown")


def _where(root, model, name):
    localisation.asked(_defect(name), f"FAILED: {name} shows nothing", root, model, lambda _: True, [f"app/{name}.py"])


def _why(root, model, name):
    localisation.diagnosis(_defect(name), f"FAILED: {name} shows nothing", root, model, f"1. edited {name}: still fails")


def _shared(texts: list[str]) -> float:
    return len(os.path.commonprefix(texts)) / len(texts[-1])


def _paragraphs(text: str) -> list[str]:
    return sorted(re.split(r"\n\n+", text))


@pytest.mark.parametrize("ask", [_where, _why], ids=["where it is", "why its fixes failed"])
def test_two_defects_share_the_map_of_the_project(product, monkeypatch, ask):
    asked: dict[str, list[str]] = {}
    for switch in ("on", "off"):
        monkeypatch.setenv("STABLE_MEMORY_ORDER", switch)
        model = _Model()
        ask(product, model, "auth")
        ask(product, model, "users")
        asked[switch] = model.asked

    assert _shared(asked["on"]) >= 0.70 and _shared(asked["off"]) < 0.10
    assert [_paragraphs(text) for text in asked["on"]] == [_paragraphs(text) for text in asked["off"]]
    first = asked["on"][0]
    assert first.index("users_operation_7") < first.index("A defect:") < first.index("What failed:") < first.index("Answer with one")
    assert asked["off"][0].startswith("A defect:")


def test_two_visits_share_the_outline_their_lines_are_chosen_from(product, monkeypatch):
    code = {f"app/{name}.py": (product / f"app/{name}.py").read_text() for name in NAMES}
    shown = outline.rendered(code, ranges_chosen_first.MOST_OUTLINE_CHARACTERS, outside=True)
    asked: dict[str, list[str]] = {}
    for switch in ("on", "off"):
        monkeypatch.setenv("CANONICAL_MEMORY", switch)
        asked[switch] = [ranges_chosen_first._prompt(f"Plan the {name} work.\n", shown) for name in ("auth", "users")]

    assert _shared(asked["on"]) >= 0.70 and _shared(asked["off"]) < 0.10
    assert [_paragraphs(text) for text in asked["on"]] == [_paragraphs(text) for text in asked["off"]]
    first = asked["on"][0]
    assert first.index("on the request below") < first.index("users_operation_7") < first.index("The request:\n")


def test_what_failed_still_comes_just_before_the_request(monkeypatch):
    monkeypatch.setenv("CANONICAL_MEMORY", "on")
    monkeypatch.setattr(ranges_chosen_first, "_what_failed", lambda _: "store_test.go:113")

    text = ranges_chosen_first._prompt("Plan it again.", "app/auth.py (9 lines)")
    assert text.index("app/auth.py (9 lines)") < text.index("store_test.go:113") < text.index("Plan it again.")
