"""Two checks by matching words held specifications back over statements that agree (M2.50).

The design gate after a revision paired a statement denying a phrase with one using it: "no exit codes beyond 0, 1 and
2" against "the three failures and their exit codes". Of 149 such pairs in 81 runs none was seen to be a contradiction.
The check of a command's options by their order took "the same one line as `<the other form>`" for another result.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.acceptance.interface_contract import commands_that_differ_only_in_order
from app.graph import workflow

AGREEING = {
    "exit codes": dict(
        api_and_event_contracts=["No events, no messages, no network calls, no exit codes beyond 0, 1 and 2."],
        file_plan=["`README.md` - what the tool does, the two output modes, the three failures and their exit codes."]),
    "request body": dict(
        api_and_event_contracts=["`POST /items` - request body `{\"title\": <string>}`, required."],
        reliability_and_observability=["Logging records method, path and status. No request body is in a log line.",
                                       "No request body, item payload or stored content is logged."]),
}


def _state(tmp_path, **sections):
    specification = SimpleNamespace(**{"product_scope": "An item service.", "open_questions": [], **sections})
    return {"document": SimpleNamespace(text="# Items\n\n- Items with a title.\n"), "architecture_revision_count": 1,
            "technical_specification": specification, "repository": SimpleNamespace(root_path=str(tmp_path)),
            "decisions": [], "architecture_review": SimpleNamespace(findings=["one"])}


@pytest.mark.parametrize("sections", AGREEING.values(), ids=list(AGREEING))
def test_a_revised_specification_whose_statements_agree_is_built_from(monkeypatch, tmp_path, sections):
    monkeypatch.setenv("ONE_DESIGN_REVIEW", "on")
    monkeypatch.setattr(workflow, "_fast_delivery", lambda: True)
    monkeypatch.setattr(workflow, "_record_document", lambda *args, **kwargs: None)
    monkeypatch.setattr(workflow, "_review_enabled", lambda state, point: False)

    decided = workflow._decided_after_one_revision(_state(tmp_path, **sections), "An item service.")

    assert decided["stage"] == "scaffold"


GIVEN = '{"requests": 8, "statuses": {"200": 6, "404": 2}}'


@pytest.mark.parametrize("second", [
    "stdout 'the same one-line JSON as `tool <file> --json` - flags accepted in any position' exit 0",
    f"stdout 'the same one line as `tool <file> --json`: {GIVEN}; stderr empty' exit 0",
    f"stdout '{GIVEN} followed by one newline' exit 0",
    "stdout '{\"requests\": <n>, \"statuses\": {...}}' exit 0",
    "stdout 'one line of JSON holding the counts' exit 0",
], ids=["says-the-same", "says-the-same-and-gives-it", "a-remark-after-it", "values-left-open", "described"])
def test_the_other_order_of_the_options_giving_the_same_result_is_no_second_result(second):
    lines = f"- AC-1 command tool <file> --json -> stdout '{GIVEN}' exit 0\n- AC-2 command tool --json <file> -> {second}\n"

    assert commands_that_differ_only_in_order(lines) == []


@pytest.mark.parametrize("second", [
    "stdout '{\"requests\": 8}' exit 0",
    f"stdout '{GIVEN}' exit 2",
    "stdout '{\"requests\": <n>, \"top\": [...]}' exit 0",
], ids=["another-object", "another-exit", "other-names"])
def test_another_result_by_the_order_alone_is_still_found(second):
    lines = f"- AC-1 command tool <file> --json -> stdout '{GIVEN}' exit 0\n- AC-2 command tool --json <file> -> {second}\n"

    assert len(commands_that_differ_only_in_order(lines)) == 1


def test_two_plain_texts_that_differ_are_still_found():
    lines = "- AC-1 command tool a --n 1 -> stdout 'one' exit 0\n- AC-2 command tool --n 1 a -> stdout 'two' exit 0\n"

    assert len(commands_that_differ_only_in_order(lines)) == 1
