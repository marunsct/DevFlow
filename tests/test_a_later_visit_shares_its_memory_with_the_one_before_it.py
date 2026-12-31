"""A stage's memory opens as an earlier visit's did, though files changed between the two and the requests name others
(LF.2458, `CANONICAL_MEMORY`).

Past the memory's room the files a request names stood first among the code, and a file changed since the last visit in
its place among the unchanged ones: a lead's re-plan shared 32% of its memory with the visit before it, and a second
review round 52%, though nearly every block was the same. The blocks are chosen as before and then placed: the files
held whole by when their text last changed, the newest at the end, then what the request chose.
"""
from __future__ import annotations

import os
import re

import pytest

from app.agents import project_memory
from app.agents.review_files import held_section

SERVICES = ["audit", "auth", "billing", "errors", "export", "files", "limits", "notes", "search", "tags", "teams", "users"]


@pytest.fixture(autouse=True)
def _switches(monkeypatch):
    monkeypatch.setenv("PROJECT_MEMORY", "on")
    monkeypatch.setenv("CANONICAL_MEMORY", "on")
    monkeypatch.setenv("STABLE_MEMORY_ORDER", "on")
    monkeypatch.setenv("SLICED_MEMORY", "on")
    monkeypatch.setenv("MODEL_CONTEXT_WINDOW", "104000")


def _plan(root, version: int) -> None:
    (root / "docs/sprint_plan.md").write_text("# Sprint plan\n\n" + "\n".join(
        f"- work order {n}: build app/{SERVICES[n % 12]}.py (plan {version})" for n in range(40)))


@pytest.fixture
def product(tmp_path):
    """Twelve services with their tests, about 1.6 times the memory's room, and the documents a build writes."""
    for folder in ("docs", "app", "tests"):
        (tmp_path / folder).mkdir()
    (tmp_path / "docs/technical_specification.md").write_text("# Technical specification\n\n" + "\n".join(
        f"## {name.title()} module\n" + "\n".join(f"- `{name}_op{i}(payload)` returns the {name} record {i}."
                                                  for i in range(14)) + "\n" for name in SERVICES))
    (tmp_path / "docs/acceptance_criteria.md").write_text("# Acceptance criteria\n\n" + "\n".join(
        f"- AC-{n}: the {SERVICES[n % 12]} flow {n} returns its record." for n in range(1, 60)))
    _plan(tmp_path, 0)
    for name in SERVICES:
        (tmp_path / f"app/{name}.py").write_text(f'"""The {name} service."""\n\n' + "\n".join(
            f"def {name}_op{i}(payload):\n    record = dict(payload, kind='{name}', op={i})\n    return record\n"
            for i in range(105)))
        (tmp_path / f"tests/test_{name}.py").write_text(f"from app import {name}\n\n" + "\n".join(
            f"def test_{name}_op{i}():\n    assert {name}.{name}_op{i}({{}})['op'] == {i}\n" for i in range(10)))
    return tmp_path


def _memory(root, stage: str, opening: str) -> str:
    return project_memory.render_for_a_stage(root, None, opening, stage, noted=False)[0]


def _edit(root, path: str, text: str = "\n# changed\n") -> None:
    (root / path).write_text((root / path).read_text() + text)


def _shared(before: str, after: str) -> float:
    return len(os.path.commonprefix([before, after])) / len(after)


def _order(memory: str) -> list[str]:
    return re.findall(r"(?m)^=== (\S+)", memory)


def _review(files: list[str]) -> str:
    return "Review the sprint.\n" + held_section(files, "code_review")


def test_a_lead_s_replan_past_the_room_shares_its_memory_with_the_visit_before_it(product):
    first = _memory(product, "technical_lead", "Plan sprint 2: app/tags.py and app/search.py")
    _edit(product, "app/tags.py")
    again = _memory(product, "technical_lead", "Plan sprint 2 again: app/tags.py failed its tests in test_tags.py")

    assert "app/users.py" not in _order(again), "the arrangement: the product is past the memory's room"
    assert _shared(first, again) >= 0.70


def test_the_next_replan_shares_its_memory_though_the_plan_changed_both_times(product):
    """A plan written again moves behind the code it stood before: that costs once, and the next one little."""
    _memory(product, "technical_lead", "Plan sprint 2: app/audit.py")
    _plan(product, 1)
    second = _memory(product, "technical_lead", "Plan sprint 2: app/audit.py")
    _plan(product, 2)
    third = _memory(product, "technical_lead", "Plan sprint 2: app/audit.py")

    assert _order(third)[-1] == "docs/sprint_plan.md"
    assert _shared(second, third) >= 0.70


@pytest.mark.parametrize("stage, first, second", [
    ("milestone_review_1", "Review sprint 1. Changed files: app/notes.py app/users.py",
     "Review sprint 2. Changed files: app/tags.py app/search.py"),
    ("code_review", _review(["app/tags.py", "app/search.py"]), _review(["app/tags.py", "app/search.py"])),
], ids=["files the request names", "files the request says are held numbered"])
def test_two_review_rounds_past_the_room_share_their_memory(product, stage, first, second):
    before = _memory(product, stage, first)
    _edit(product, "app/search.py")

    assert _shared(before, _memory(product, stage, second)) >= 0.70


def test_a_review_s_numbered_files_and_the_outline_come_after_the_files_held_whole(product):
    memory = _memory(product, "code_review", _review(["app/tags.py", "app/search.py"]))
    whole = [m.group(1) for m in re.finditer(r"(?m)^=== (\S+) ===$", memory)]

    order = _order(memory)
    assert "app/audit.py" in whole and order[-3] == "Outline"
    assert set(order[-2:]) == {"app/search.py", "app/tags.py"}
    assert order[:len(whole)] == whole


def test_a_builder_s_outline_stays_ahead_of_the_few_files_its_work_order_points_at(product):
    """Its code is cut to the work order's files, so they are the request's choice; the outline is what two share."""
    memory = _memory(product, "specialist_backend_1", "Work order 1: build app/export.py")

    order = _order(memory)
    assert order.index("Outline") < order.index("app/export.py")


VISITS = [("technical_lead", "Plan sprint 2: app/tags.py and app/search.py"), ("code_review", _review(["app/tags.py"])),
          ("specialist_backend_1", "Work order 1: build app/export.py"),
          ("defect_fix_1_1", "--- Defect ---\nAC-3 wrong\n--- Affected files ---\n- app/audit.py\n- app/notes.py")]


@pytest.mark.parametrize("stage, opening", VISITS, ids=[stage for stage, _ in VISITS])
def test_the_blocks_and_the_words_around_them_are_the_ones_there_were(product, monkeypatch, stage, opening):
    """Placed, and as chosen: the same blocks, the same words before and after them, the same files held."""
    _memory(product, stage, opening)
    _edit(product, "app/audit.py")
    _plan(product, 1)

    def rendered() -> tuple[list[str], str, list[str]]:
        memory, held = project_memory.render_for_a_stage(product, None, opening, stage, noted=False)
        head, *rest = re.split(r"(?m)^(?==== )", memory)
        last, *tail = rest[-1].split("\nNot included", 1)
        return sorted(block.strip() for block in [*rest[:-1], last]), head + "".join(tail), list(held)

    placed, order = rendered(), _order(_memory(product, stage, opening))
    monkeypatch.setattr(project_memory, "changed_when", lambda *_: {})
    assert rendered() == placed
    assert _order(_memory(product, stage, opening)) != order


@pytest.mark.parametrize("stage, opening", VISITS, ids=[stage for stage, _ in VISITS])
def test_with_the_switches_off_no_block_is_placed(product, monkeypatch, stage, opening):
    monkeypatch.setenv("CANONICAL_MEMORY", "off")
    monkeypatch.setenv("STABLE_MEMORY_ORDER", "off")
    _memory(product, stage, opening)
    _edit(product, "app/audit.py")

    monkeypatch.setattr("app.agents.oldest_change_first.placed", lambda *a, **k: pytest.fail("placed"))
    assert _memory(product, stage, opening)


def test_siblings_that_open_a_new_workspace_together_find_every_file_of_one_age(tmp_path, monkeypatch):
    """Two readings at once: the second began after the first had read a file, and gave the rest a later age."""
    names = [f"module_{n}.py" for n in range(6)]
    for name in names:
        (tmp_path / name).write_text(f"# {name}\n")
    candidates = project_memory._candidates
    readings: list[int] = []

    def one_file_read_then_a_sibling_opens(root):
        readings.append(1)
        if len(readings) > 1:
            yield from candidates(root)
            return
        first, *others = candidates(root)
        yield first
        yield others[0]
        project_memory.current(tmp_path)
        yield from others[1:]

    monkeypatch.setattr(project_memory, "_candidates", one_file_read_then_a_sibling_opens)
    project_memory.current(tmp_path)

    assert set(project_memory.changed_when(tmp_path, names).values()) == {0}
