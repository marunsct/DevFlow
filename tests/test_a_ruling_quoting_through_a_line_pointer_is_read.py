"""A specification ruling that quotes the words inside a pointer to where they are is read for those words.

Measured on one run: three right rulings each quoted as `File Plan (line 138: 'Exports: generateId(): string')`, all
three were rejected as "not in the specification word for word", and the contradiction stayed open.
"""
import pytest

from app.agents import specification_rulings as sr

SPEC = ("## File Plan\n- utils.ts. Exports: generateId(): string\n## Component Boundaries\n"
        "- utils.ts exports generateTaskId(): string\n")


def _ruling(first_statement: str) -> sr.Rulings:
    return sr.Rulings(rulings=[sr.Ruling(
        finding=1, first_statement=first_statement,
        second_statement="utils.ts exports generateTaskId(): string", stands="second", why="The boundary names it.")])


@pytest.mark.parametrize("said", ["File Plan (line 138: 'Exports: generateId(): string')",
                                  'line 2: "Exports: generateId(): string"'])
def test_a_ruling_quoted_through_a_pointer_is_kept_with_the_words_inside_it(said):
    [kept] = sr.verified(_ruling(said), SPEC, ["generateId and generateTaskId disagree"])
    assert kept.first_statement == "Exports: generateId(): string"


def test_a_pointer_to_words_not_there_is_still_rejected():
    rejected: list[str] = []
    answer = _ruling("File Plan (line 2: 'Exports: makeId(): string')")
    assert sr.verified(answer, SPEC, ["f"], rejected=rejected) == [] and rejected
