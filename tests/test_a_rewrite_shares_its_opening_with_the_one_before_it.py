"""A whole-file rewrite's request, and a fixer's memory, open as the one before them did (LF.2457, `STABLE_MEMORY_ORDER`).

A prompt cache reuses a request up to its first differing character. The memory put the specification's sections the
defect points at first, then the files its failure names, and left a file the last rewrite changed in its place among
the unchanged ones: sixteen rewrites of eight defects shared 6% of their characters with an earlier request, though
each held the same files. The blocks are chosen as before and then placed: the files held whole by when their text
last changed, the newest at the end, then what the defect chose.
"""
from __future__ import annotations

import os
import re
from types import SimpleNamespace

import pytest

from app.agents import project_memory, stable_memory_order
from app.graph import rewritten_fixes

SERVICES = ["notes", "users", "auth", "tags", "search", "export", "audit", "billing", "teams", "files", "limits", "errors"]


@pytest.fixture(autouse=True)
def _switches(monkeypatch):
    monkeypatch.setenv("PROJECT_MEMORY", "on")
    monkeypatch.setenv("STABLE_MEMORY_ORDER", "on")
    monkeypatch.setenv("CANONICAL_MEMORY", "on")


@pytest.fixture
def product(tmp_path):
    """Twelve services of one size with their tests, and the documents a build writes."""
    for folder in ("docs", "app", "tests"):
        (tmp_path / folder).mkdir()
    (tmp_path / "docs/technical_specification.md").write_text("# Technical specification\n\n" + "\n".join(
        f"## {name.title()} module\n" + "\n".join(
            f"- The {name} service exposes `{name}_op{i}(payload)` and returns the {name} record {i}." for i in range(14))
        + "\n" for name in SERVICES))
    (tmp_path / "docs/acceptance_criteria.md").write_text("# Acceptance criteria\n\n" + "\n".join(
        f"- AC-{n}: the {SERVICES[n % 12]} flow {n} returns its record and status 200." for n in range(1, 90)))
    for name in SERVICES:
        (tmp_path / f"app/{name}.py").write_text(f'"""The {name} service."""\nfrom app import errors\n\n' + "\n".join(
            f"def {name}_op{i}(payload):\n    if not payload:\n        raise ValueError('{name} {i}: empty payload')\n"
            f"    record = dict(payload, kind='{name}', op={i})\n    return record\n" for i in range(22)))
        (tmp_path / f"tests/test_{name}.py").write_text(f"from app import {name}\n\n" + "\n".join(
            f"def test_{name}_op{i}():\n    assert {name}.{name}_op{i}({{'a': {i}}})['op'] == {i}\n" for i in range(10)))
    return tmp_path


def _fixer_memory(root, focus="AC-1 fails in app/auth.py", **kw):
    return project_memory.render(root, 200_000, focus=focus, for_a_fixer=True, **kw)[0]


def _order(memory: str) -> list[str]:
    return re.findall(r"(?m)^=== (\S+)", memory)


def _edit(root, path, text="\n# changed\n"):
    (root / path).write_text((root / path).read_text() + text)


def test_sixteen_rewrites_share_two_fifths_of_their_characters_with_an_earlier_one(product):
    sent: list[str] = []
    shared = 0
    for number in range(8):
        name, other = SERVICES[(number * 5) % 12], SERVICES[(number * 5 + 3) % 12]
        files = [f"app/{name}.py", *([f"app/{other}.py"] if number % 2 else [])]
        defect = SimpleNamespace(
            description=f"AC-{number + 3}: {name}_op{number} returns the wrong record", expected_behavior="status 200",
            actual_behavior=f"KeyError in app/{name}.py", reproduction_steps="", affected_files=files, attempts=[])
        failure = "\n".join([f"FAILED tests/test_{name}.py::test_{name}_op{number} - KeyError: 'op'",
                             *(f'  File "{path}", line 9' for path in files)])
        for again in range(2 if number % 3 == 0 else 1):
            for path in files:
                text = rewritten_fixes.fix_request(
                    product, path, defect, failure, None, None, [f for f in files if f != path],
                    [f"- In `{path}`: name 'x' is not defined"] if again else [])
                shared += max((len(os.path.commonprefix([text, earlier])) for earlier in sent), default=0)
                sent.append(text)
                _edit(product, path, f"\n# rewrite {len(sent)}\n")

    assert len(sent) == 16
    assert shared / sum(map(len, sent)) >= 0.40


def test_the_file_changed_last_stands_last_among_the_files_held_whole(product):
    before = _order(_fixer_memory(product))
    _edit(product, "app/billing.py")
    first = _order(_fixer_memory(product))
    _edit(product, "app/audit.py")
    second = _order(_fixer_memory(product))

    digest = "docs/technical_specification.md"
    assert before[0] == "docs/acceptance_criteria.md" and before[-1] == digest
    assert first == [p for p in before if p not in ("app/billing.py", digest)] + ["app/billing.py", digest]
    assert second[-3:] == ["app/billing.py", "app/audit.py", digest]


def test_a_file_written_again_with_the_same_text_keeps_its_place(product):
    before = _fixer_memory(product)
    for path in ("app/audit.py", "docs/acceptance_criteria.md"):
        text = (product / path).read_text()
        (product / path).write_text(text)
        os.utime(product / path, (2_000_000_000, 2_000_000_000))

    assert _fixer_memory(product) == before


def test_the_times_files_were_written_at_before_the_first_reading_decide_nothing(product):
    """A copied or restored workspace: every file written again, in an order that says nothing."""
    for place, name in enumerate(reversed(SERVICES)):
        os.utime(product / f"app/{name}.py", (1_000_000_000 + place, 1_000_000_000 + place))

    code = [path for path in _order(_fixer_memory(product)) if path.startswith("app/")]
    assert code == sorted(code)


def test_the_documents_that_hold_for_every_fix_come_first_even_when_one_changed_last(product):
    _fixer_memory(product)
    _edit(product, "app/audit.py")
    _fixer_memory(product)
    _edit(product, "docs/acceptance_criteria.md", "- AC-90: one more\n")
    memory = _fixer_memory(product)

    assert stable_memory_order.SAID in memory
    assert _order(memory)[0] == "docs/acceptance_criteria.md"


def test_the_order_of_what_the_defect_chose_and_every_block_are_as_they_were(product, monkeypatch):
    (product / "app/long.py").write_text("\n".join(f"LINE_{n} = {n}" for n in range(2_500)) + "\n")
    focus = 'AC-1 fails: app/long.py:700: ValueError'
    _fixer_memory(product, focus)
    _edit(product, "app/audit.py")

    def body(memory: str) -> list[str]:
        blocks = re.split(r"(?m)^(?==== )", memory.split("\nNot included")[0])
        return [block.strip() for block in blocks if block.startswith("=== ")]

    on, off = body(_fixer_memory(product, focus)), None
    with monkeypatch.context() as patched:
        patched.setenv("STABLE_MEMORY_ORDER", "off")
        off = body(_fixer_memory(product, focus))
    assert on != off and sorted(on) == sorted(off)
    assert [block.split(" ", 2)[1] for block in on[-2:]] == ["docs/technical_specification.md", "app/long.py"]
    assert "only the lines around those the failure names" in on[-1]


def test_a_memory_cut_to_the_failure_s_files_keeps_the_specification_s_outline_ahead_of_them(product):
    first = _fixer_memory(product, "AC-1 fails in app/auth.py", sliced=True)
    second = _fixer_memory(product, "AC-2 fails in app/tags.py", sliced=True)

    assert _order(first)[:2] == ["docs/acceptance_criteria.md", "docs/technical_specification.md"]
    assert "Errors module" in os.path.commonprefix([first, second]), "the outline both open with"


def test_a_file_whose_change_is_not_known_leaves_the_order_as_it_was(product, monkeypatch):
    whole = _order(_fixer_memory(product))
    monkeypatch.setattr(project_memory, "changed_when", lambda *_: {})

    unplaced = _order(_fixer_memory(product))
    assert sorted(unplaced) == sorted(whole)
    assert unplaced[:2] == ["docs/acceptance_criteria.md", "docs/technical_specification.md"], "the order before"
