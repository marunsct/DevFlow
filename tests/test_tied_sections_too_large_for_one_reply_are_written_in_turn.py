"""Sections one change ties together are written in turn when one reply cannot hold them.

Measured on three runs: every revision asking for 7 to 13 sections at once was cut at the reply limit, continued and
still lost whole, and the architect then wrote the entire specification again: 10 to 15 minutes each.
"""
from __future__ import annotations

import json
import re
from types import SimpleNamespace

from pydantic import BaseModel, Field

from app.graph import specification_parts

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
NAMES = ("file_plan", "testing", "decisions", "data_contracts", "error_catalogue")


class Spec(BaseModel):
    product_scope: str = Field(description="What the release covers.")
    file_plan: list[str] = Field(description="Every file and what it holds.")
    testing: list[str] = Field(description="How it is tested.")
    decisions: list[str] = Field(description="Decisions and why.")
    data_contracts: list[str] = Field(description="Shapes of the data.")
    error_catalogue: list[str] = Field(description="Every error.")


def _spec(size: int) -> Spec:
    return Spec(product_scope="Notes over HTTP.", **{name: [name + " " + "x" * size] for name in NAMES})


class _Model:
    def __init__(self):
        self.written: list[tuple[list[str], str]] = []

    def invoke(self, messages, **kwargs):
        text = str(messages[-1].content)
        if '{"sections"' in text:
            return SimpleNamespace(content=json.dumps({"sections": list(NAMES)}))
        asked = [n for n in NAMES if f'"{n}"' in text.split("--- The sections to rewrite")[1]]
        self.written.append((asked, text))
        return SimpleNamespace(content=json.dumps({name: [f"new {name}"] for name in asked}))


CHANGE = "- [major] " + ", ".join(f"`{name}`" for name in NAMES) + " disagree about the note's fields."


def test_no_reply_is_asked_for_more_than_it_can_hold_and_the_next_sees_what_was_written():
    model = _Model()

    revised = specification_parts.revised_in_place(_spec(15_000), CHANGE, model, "")

    assert revised is not None and all(getattr(revised, name) == [f"new {name}"] for name in NAMES)
    assert [len(asked) for asked, _ in model.written][:3] == [2, 2, 1]
    second = model.written[1][1]
    assert "new file_plan" in second and "new testing" in second
    assert not BANNED.search(second.split("--- Required changes")[0])


def test_tied_sections_one_reply_holds_are_still_written_in_one_call():
    model = _Model()

    revised = specification_parts.revised_in_place(_spec(100), CHANGE, model, "")

    assert revised is not None
    assert sorted(model.written[0][0]) == sorted(NAMES)
