"""A check that reads words off a list asks what the sentence around them says (M2.62).

Measured on one batch of runs, each a false finding that held a specification or a sprint:
- the design check called "usable", "largest", "headless" and "excludes" capabilities the specification lacks;
- the last-sprint check read "Explicitly deferred: acting on records (delete/move/archive)" as requiring `archive`;
- the rounding check held a text formatter the specification calls display-only, again after the revision said so.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.analysis.integration_checks import _a_required_action_nothing_implements
from app.graph.bounds_not_in_the_brief import bounds_only_the_specification_sets, finding_text, statements_left
from app.graph.workflow import _a_success_measure_the_specification_drops


def _held(measure: str, text: str):
    return _a_success_measure_the_specification_drops(
        {"product_intake": SimpleNamespace(success_measures=[measure])}, text)


@pytest.mark.parametrize("measure", [
    "JSON output is machine-readable and usable by downstream scripts",
    "For a numeric column, smallest, largest, total and average match the values of the non-empty cells only.",
    "All checks run headless and report pass or fail by themselves",
    "All checks run unattended and each reports a pass or a fail on its own",
    "`due_before` includes records due on that date and excludes records due later",
    "No scanned file is ever modified (verifiable via before/after checksums and metadata)",
    "Records stored before the change are readable and answer an empty list",
    "Every operation works as the interface specifies (correct endpoints, methods, status codes)",
])
def test_a_word_that_names_nothing_a_user_does_is_no_missing_capability(measure) -> None:
    assert _held(measure, "A service that keeps records.") is None


def test_a_quality_is_named_by_what_the_specification_calls_its_verb() -> None:
    measure = "A note is retrievable, updatable and deletable by id"
    assert _held(measure, "`PUT /notes/{id}` replaces a note, `GET` reads it, `DELETE` removes it.") is None


@pytest.mark.parametrize("measure, text, missing", [
    ("A note is retrievable, updatable and deletable by id", "`GET /notes/{id}` and `DELETE /notes/{id}`.", "updatable"),
    ("Users can add, edit, and delete notes", "Users add and delete notes.", "edit"),
    ("Visitors can sort, pin and bookmark entries", "Visitors sort and bookmark entries.", "pin"),
    ("The page supports print and export", "A reader prints the page.", "export"),
])
def test_an_action_a_measure_lists_and_the_specification_lacks_is_still_held(measure, text, missing) -> None:
    assert repr(missing) in _held(measure, text).description


def _last_sprint(tmp_path, documents: dict[str, str]) -> list[str]:
    (tmp_path / "docs").mkdir()
    for name, text in documents.items():
        (tmp_path / "docs" / name).write_text(text)
    source = tmp_path / "product" / "app.py"
    source.parent.mkdir()
    source.write_text("def scan(folder):\n    return []\n")
    return _a_required_action_nothing_implements([source], tmp_path)


@pytest.mark.parametrize("name, text", [
    ("technical_specification.md",
     "It reads a family archive and supports `--json`. Explicitly deferred (from the intake): acting on records "
     "(delete/move/archive), any review page. No server.\n"),
    ("tools_and_models.md", "- **Capability:** one schema; supports the full filter/sort/stats queries.\n"),
], ids=["a-list-of-what-is-left-out", "what-a-tool-can-do"])
def test_a_list_of_what_is_left_out_or_of_a_tool_s_abilities_requires_nothing(tmp_path, name, text) -> None:
    assert _last_sprint(tmp_path, {name: text}) == []


def test_an_action_the_criteria_require_and_another_line_defers_is_still_found(tmp_path) -> None:
    found = _last_sprint(tmp_path, {
        "product_intake.md": "## Acceptance criteria\n- Users can add, archive and delete records.\n",
        "technical_specification.md": "Explicitly deferred (from the intake): acting on records (delete/move/archive).\n",
    })
    assert any("`archive`" in problem and "also defer it" in problem for problem in found)


BRIEF = "Print the total size of each group, and give the same as JSON for my scripts."
#: What one specification's formatter said, before and after its revision, and what its JSON carries.
FORMATTER = ("`format_bytes(n: int) -> str` returns `{n / 1000**k:.1f} {UNIT} ({n:,} bytes)` - one decimal place, "
             "thousands separators inside the parentheses")
DISPLAY_ONLY = FORMATTER + (". Display-only helper: `render_text` is its only caller, its output is never parsed by a "
                            "program, and the response carries the byte count.")


def _bounds(*lines: str, brief: str = BRIEF):
    return bounds_only_the_specification_sets({"function_contracts": list(lines)}, brief)


@pytest.mark.parametrize("lines", [
    (DISPLAY_ONLY,),
    (FORMATTER + ". A display-only form.", "The JSON carries the exact byte count."),
    ("The JSON repeats the report's figures: the two-decimal form exists only in the human report, while the JSON "
     "carries the number as it is.",),
    ("`_check_digit(text)` returns one decimal digit character that makes the sum divisible by 10.",),
], ids=["no-program-reads-it", "exact-in-the-json", "only-in-the-human-report", "one-digit-is-no-rounding"])
def test_a_form_only_people_read_is_no_loss(lines) -> None:
    assert _bounds(*lines) == []


def test_a_held_formatter_the_revision_makes_display_only_is_settled() -> None:
    held, _ = finding_text(_bounds(FORMATTER + "; the value returned is stored."))
    assert "1 decimal place" in held
    assert statements_left(held, {"function_contracts": [DISPLAY_ONLY]}) == []


@pytest.mark.parametrize("lines", [
    ("The JSON hours are rounded to one decimal place.",),
    # Display-only said of the text, the program's output rounded in its own sentence.
    ("The report is display-only. The JSON renders each size rounded to one decimal place.",),
    # Called display-only, and nothing says what a program is given.
    (FORMATTER + "; the value returned is stored. A display-only helper.",),
], ids=["json-rounded", "json-rounded-beside-a-display", "nothing-says-the-exact-value-is-kept"])
def test_a_rounded_value_a_program_reads_is_still_held(lines) -> None:
    assert [bound.kind for bound in _bounds(*lines)] == ["precision"]
