"""A tiny Python library's run, stage by stage: the brief and every stage's reply, for the whole-graph tests.

Each reply is what a stage sends through its own tools and its answer schema, as a capable model would: the files
it writes, then its answer. A test changes one stage's turns (`wordcount_script(**turns)`) to steer the run down
another route - a defect found and fixed, a sprint that cannot be made to pass.
"""
from __future__ import annotations

from typing import Any

from a_scripted_run import Script, edits, writes

BRIEF = """# Product Brief: Word Count Library

## Overview
A tiny Python library that counts the words in a text.

## Interface
- A Python package named `wordcount`, used as `import wordcount`.
- `wordcount.count(text)` returns the number of words, a word being a run of characters that are not whitespace: `count("a  b\\nc")` is 3 and `count("")` is 0.

## Technical Constraints
- Python 3, standard library only

## Acceptance Criteria
- `count` raises TypeError when given something that is not a string
"""

PROJECT = "wordcount-project"

INTAKE = {
    "product_name": "wordcount",
    "users_and_stakeholders": ["Programmers who import the library"],
    "problems_and_desired_outcomes": ["Count the words in a text with one call"],
    "core_workflows": ["Count the words in a text"],
    "mvp_candidates": ["wordcount.count"],
    "constraints": ["Python 3, standard library only"],
    "success_measures": ["`count` raises TypeError when given something that is not a string"],
}

STACK = {"language": "python", "framework": "none", "database": "none", "testing_framework": "pytest",
         "product_kind": "library"}

SPECIFICATION = {
    "product_scope": "A Python package `wordcount` with one pure function, standard library only.",
    "component_boundaries": ["wordcount/__init__.py exports count; wordcount/core.py holds it."],
    "domain_model": ["Text in, a count out; no state."],
    "api_and_event_contracts": ["count(text: str) -> int"],
    "testing": ["Unit tests in tests/, acceptance tests in acceptance/, both with pytest."],
    "file_plan": [f"{PROJECT}/wordcount/__init__.py", f"{PROJECT}/wordcount/core.py", f"{PROJECT}/tests/test_core.py"],
    "function_contracts": ["count(text: str) -> int: the number of runs of non-whitespace characters; "
                           "TypeError when text is not a str"],
    "error_catalogue": ["TypeError from count when text is not a str"],
    "implementation_order": ["core.py, then __init__.py, then the unit tests"],
    "test_cases": ['count("a  b\\nc") == 3', 'count("") == 0', "count(None) raises TypeError"],
}

SPRINT_PLAN = {"sprints": [{
    "goal": "Count the words in a text", "user_value": "Programs can count words with one call",
    "criteria": ["AC-1", "AC-2", "AC-3"], "in_scope": ["wordcount.count"],
}], "success_measure_coverage": ["1: sprint 1", "2: sprint 1"]}

#: The locked suite: one test per criterion, named after it, using the package only as a caller does.
SUITE = {
    f"{PROJECT}/acceptance/test_count.py": '''import pytest

import wordcount


def test_ac1_the_package_imports_as_wordcount():
    assert callable(wordcount.count)


def test_ac2_count_counts_runs_of_non_whitespace():
    assert wordcount.count("a  b\\nc") == 3
    assert wordcount.count("") == 0


def test_ac3_count_refuses_what_is_not_a_string():
    with pytest.raises(TypeError):
        wordcount.count(None)
''',
}

WORK_ORDERS = {
    "selected_sprint_goal": "Count the words in a text",
    "milestone_scope": ["AC-1", "AC-2", "AC-3"],
    "delegated_tasks": [{
        "specialist_role": "backend", "title": "The count function",
        "task_description": "Write wordcount.count in wordcount/core.py, export it from wordcount/__init__.py, and "
                            "unit test it in tests/test_core.py.",
        "acceptance_criteria": ["AC-1", "AC-2", "AC-3"],
        "files": [f"{PROJECT}/wordcount/core.py", f"{PROJECT}/wordcount/__init__.py", f"{PROJECT}/tests/test_core.py"],
    }],
}

CORE = '''"""Counting words."""


def count(text):
    """The number of runs of non-whitespace characters in `text`."""
    if not isinstance(text, str):
        raise TypeError("count needs a str")
    return len(text.split())
'''

#: The same function with a bug: it splits on single spaces, so an empty text has one word.
CORE_WITH_A_BUG = '''"""Counting words."""


def count(text):
    """The number of runs of non-whitespace characters in `text`."""
    if not isinstance(text, str):
        raise TypeError("count needs a str")
    return len(text.split(" "))
'''

#: The scaffold's `__init__.py` exports nothing; the builder exports `count`.
EXPORTED = ("__all__: list[str] = []", "from wordcount.core import count\n\n__all__ = [\"count\"]")

UNIT_TESTS = '''import pytest

from wordcount import count


def test_words_are_runs_of_non_whitespace():
    assert count("one two  three") == 3


def test_an_empty_text_has_no_words():
    assert count("") == 0


def test_a_number_is_refused():
    with pytest.raises(TypeError):
        count(3)
'''


def built(core: str = CORE) -> list[Any]:
    """The builder's turns: the package and its unit tests written, then its account of them."""
    return [
        writes({f"{PROJECT}/wordcount/core.py": core, f"{PROJECT}/tests/test_core.py": UNIT_TESTS}),
        edits(f"{PROJECT}/wordcount/__init__.py", *EXPORTED),
        {"changed_files": [f"{PROJECT}/wordcount/core.py", f"{PROJECT}/wordcount/__init__.py",
                           f"{PROJECT}/tests/test_core.py"],
         "tests": [f"{PROJECT}/tests/test_core.py"]},
    ]


#: The test round's report of the bug in `CORE_WITH_A_BUG`.
THE_EMPTY_TEXT_DEFECT = {
    "description": "[AC-2] count(\"\") is 1, not 0: an empty text is counted as one word",
    "severity": "major", "reproduction_steps": "import wordcount; wordcount.count(\"\")",
    "expected_behavior": "0", "actual_behavior": "1", "affected_files": [f"{PROJECT}/wordcount/core.py"],
    "owner": "backend",
}


#: The fixer's turns for that defect: the split made whitespace-wise, then its account.
FIXED = [
    edits(f"{PROJECT}/wordcount/core.py", 'return len(text.split(" "))', "return len(text.split())"),
    {"changed_files": [f"{PROJECT}/wordcount/core.py"]},
]


#: The QA lead's ruling on the failing test: a right product passes it, so the product is wrong.
A_RIGHT_TEST = {
    "test": "test_ac2_count_counts_runs_of_non_whitespace", "the_test_is_wrong": False,
    "the_test_asserts": "count of an empty text is 0",
    "the_standard_says": "`count(\"a  b\\nc\")` is 3 and `count(\"\")` is 0.",
}


def with_a_bug(**turns: Any) -> dict[str, Any]:
    """The turns of a run whose builder writes `CORE_WITH_A_BUG`: the test round reports it, the fixer fixes it
    (unless `turns` say otherwise)."""
    return {"specialist_backend": built(CORE_WITH_A_BUG), "test_round": [{"defects": [THE_EMPTY_TEXT_DEFECT]}],
            "defect_fix": FIXED, **turns}


def wordcount_script(**turns: Any) -> Script:
    """Every stage of a clean run of the brief, with `turns` (a stage, or an answer schema, to its turns) instead."""
    stages: dict[str, Any] = {
        "ProductManagerOutput": [INTAKE],
        "ToolsAndModelsOutput": [{"technology_stack": STACK}],
        "StackSelectorOutput": [{"technology_stack": STACK, "rationale": "The brief asks for a Python library."}],
        "SpecialistAdvice": [{"recommendations": ["Keep count pure: no state, no input or output."]}],
        "TechnicalSpecificationOutput": [SPECIFICATION],
        "ArchitectureReviewOutput": [{"status": "approved"}],
        "SprintPlanOutput": [SPRINT_PLAN],
        "acceptance_author": [writes(SUITE), {"changed_files": list(SUITE), "tests": list(SUITE)}],
        "AcceptanceReviewOutput": [{"approved": True}],
        "MilestonePlanOutput": [WORK_ORDERS],
        "specialist_backend": built(),
        "specialist_testing": [{"tests": [f"{PROJECT}/tests/test_core.py"]}],
        "test_round": [{"tests": [f"{PROJECT}/tests/test_core.py"]}],
        # The QA lead, asked whether a locked test cannot pass: none is wrong, in whichever form its answer takes.
        "SuiteDispute": [{"cannot_pass": []}],
        "SuiteDisputeWithRepairs": [{"cannot_pass": []}],
        "SuiteDisputeWithRulings": [{"cannot_pass": [], "rulings": [A_RIGHT_TEST]}],
        "SuiteDisputeWithRulingsAndRepairs": [{"cannot_pass": [], "rulings": [A_RIGHT_TEST]}],
        "CodeReviewOutput": [{"approved": True}],
        "MilestoneReviewOutput": [{"status": "accepted", "acceptance_evidence": "The locked suite passes.",
                                   "documentation_reviewed": True, "tests_reviewed": True}],
        "SecurityReviewOutput": [{"status": "passed"}],
    }
    stages.update(turns)
    return Script(stages=stages)
