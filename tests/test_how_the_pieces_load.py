"""The one cross-cutting choice the stack does not record.

The stack decides the language, the framework, the database and the test
runner. It does not decide how a module is loaded, and nothing else does
either - the specification is silent on it in every stored run but one. So each
specialist chooses alone: the page gets a plain `<script>` tag, the application
file gets `export`, the suite gets `import`, and the three do not agree.

That disagreement is the most expensive recurring failure in this harness. Five
separate cross-file checks exist to catch its shapes, and six runs each spent rounds on it.

What is stated is not a preference. Both combinations work and a stage may pick
either; what cannot work is picking differently in three files.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.agents.specialists import describe_stack


def _stack(**kwargs) -> SimpleNamespace:
    base = {
        "language": "JavaScript",
        "framework": "Vanilla JS",
        "database": "localStorage",
        "testing_framework": "node --test",
        "additional_tools": [],
    }
    base.update(kwargs)
    return SimpleNamespace(**base)


def test_a_javascript_stack_is_told_the_choice_is_shared_both_ways_that_work_and_why_tests_miss_it():
    """Neither combination is prescribed - a stage may pick either, and one run did. Both mixtures throw on page load
    while the suite stays green. The stack's own lines stay as they were."""
    note = describe_stack(_stack())

    assert "one choice, not three" in note
    assert "The page, the application file and the tests must share it" in note
    assert 'script type="module"' in note and "module.exports" in note and "`require` it" in note
    assert "the tests still pass" in note and "never open the page" in note
    assert "- Language: JavaScript" in note and "- Testing framework: node --test" in note
    assert "Build on exactly this" in note


@pytest.mark.parametrize("language", ["TypeScript", "javascript", "JavaScript (ES6+)"])
def test_every_spelling_of_a_module_language_gets_it(language: str):
    assert "one choice, not three" in describe_stack(_stack(language=language))


@pytest.mark.parametrize("language", ["Python", "Go", "Ruby"])
def test_a_language_without_this_problem_is_not_told_about_it(language: str):
    assert "one choice, not three" not in describe_stack(_stack(language=language))


def test_no_stack_recorded_is_unchanged():
    assert describe_stack(None) == ""
