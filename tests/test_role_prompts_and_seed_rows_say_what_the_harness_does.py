"""Role prompts and seed rows say what the harness and the image do, not something they contradict (agent-roles review
2026-12-02, section 5.2).

- The lead copied the specification's contract into every work order, which every builder is handed anyway
  (`specialists.specification_for_the_work_order`): it names a contract now.
- The lead was told the testing work order writes tests "contract first"; that work order's writes of product code are
  refused (`repository._a_tester_changing_the_product`). The lead is told it changes test files only.
- The lead was told a failing test is a blocker and an architecture change a blocker "for human review"; the harness
  decides what holds a sprint, and no node routes a lead's blocker to a person.
- The testing role claimed integration, end-to-end, accessibility and security tests, which are the acceptance suite's
  and the page check's.
- Seed rows named programs the sandbox images do not have (pnpm, poetry, uv, ESLint, ruff, mypy, clippy ...), asked for
  pins "appropriately", and offered optional architecture (state libraries, `React.memo`) against the scope rule.
- Incident stories in four prompts were the maintainer's reasons, not instructions: they are code comments now.
"""
from __future__ import annotations

import re

import pytest

from app.agents import scrum_master, stack_selector, technical_lead
from app.agents.specialists import _ROLE_DESCRIPTIONS, _WRITES_THE_SUITE, _system_prompt
from app.plugins.seed import SEED_INSTRUCTIONS

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
LEAD = " ".join(technical_lead._SYSTEM_PROMPT.split())
#: Programs no sandbox image has (`deploy/sandbox-images/*/Dockerfile`, `tests/captured/python_pack_image_which.txt`)
#: and no pack runs.
ABSENT = ("pnpm", "poetry", "uv", "eslint", "prettier", "ruff", "flake8", "black", "mypy", "clippy")
EDITED_ROWS = ("typescript", "python", "react", "rust")


def _flat(text: str) -> str:
    return " ".join(text.split())


def test_the_lead_names_a_contract_rather_than_copying_it():
    assert "copied from the specification" not in LEAD
    assert "without the specification in front of them" not in LEAD
    assert "rather than copying its body" in LEAD and "the harness adds the specification's entries" in LEAD


def test_the_lead_is_told_the_testing_work_order_changes_test_files_only():
    assert "contract first" not in LEAD and "while the code is written" not in LEAD
    assert "changes test files only, never product code" in LEAD


def test_the_lead_is_promised_no_human_review_and_reports_failing_tests_with_evidence():
    assert "human review" not in LEAD and "that is a blocker, not something to omit" not in LEAD
    assert "with its evidence" in LEAD and "say why in `blockers`" in LEAD


@pytest.mark.parametrize("text", [technical_lead._INTERFACES_NAMED, technical_lead._THE_TESTING_WORK_ORDER,
                                  technical_lead._FAILING_TESTS_AND_ARCHITECTURE],
                         ids=["interfaces", "testing work order", "failing tests and architecture"])
def test_the_lead_s_new_rules_use_none_of_the_banned_words(text):
    assert not BANNED.search(text)


@pytest.mark.parametrize("prompt, story, rule", [
    (technical_lead._SYSTEM_PROMPT, "163 model calls", "Every milestone must change what the product DOES"),
    (scrum_master._SYSTEM_PROMPT, "Address open questions and prepare", "The first sprint must ship working behaviour"),
    (scrum_master._SYSTEM_PROMPT, "Create project directory and basic documentation", "deliver nothing a user could use"),
    (stack_selector._SYSTEM_PROMPT, "two test frameworks", "A stack that cannot be stood up is worse"),
], ids=["lead", "scrum master: open questions", "scrum master: setup sprint", "stack selector"])
def test_an_incident_story_left_the_prompt_and_its_rule_stayed(prompt, story, rule):
    flat = _flat(prompt)
    assert story not in flat and rule in flat


def test_the_testing_role_claims_only_the_tests_it_writes():
    description = _flat(_ROLE_DESCRIPTIONS["testing"])

    assert "accessibility" not in description and "security regression" not in description
    assert "the product code belongs to the other work orders" in description
    assert not BANNED.search(description.split("Use the testing")[0])


def test_the_suite_writer_still_reads_its_own_job():
    prompt = _flat(_system_prompt("testing", writing_the_suite=True))

    assert _WRITES_THE_SUITE in prompt and "the product code belongs to the other work orders" not in prompt


@pytest.mark.parametrize("key", sorted(SEED_INSTRUCTIONS))
def test_no_seed_row_sends_a_stage_to_a_program_the_image_lacks(key):
    words = set(re.findall(r"[a-z0-9]+", SEED_INSTRUCTIONS[key].lower()))
    named = [name for name in ABSENT if name in words]
    assert not named, f"the {key} row names {named}, which no sandbox image has"


def test_the_python_row_asks_for_a_floor_not_an_exact_pin():
    row = SEED_INSTRUCTIONS["python"]

    assert "pinned appropriately" not in row and "`name>=1.4.2`" in row
    assert "exact `==` pin only where the brief names that version" in row


def test_the_react_row_offers_no_architecture_the_specification_did_not_choose():
    row = SEED_INSTRUCTIONS["react"]

    assert "React.memo" not in row and "dedicated state libraries" not in row
    assert "only when the specification names one" in row


@pytest.mark.parametrize("key", EDITED_ROWS)
def test_the_edited_seed_rows_use_none_of_the_banned_words(key):
    assert not BANNED.search(SEED_INSTRUCTIONS[key])
