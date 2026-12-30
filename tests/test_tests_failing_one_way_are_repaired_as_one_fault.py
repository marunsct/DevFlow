"""Failing locked tests that fail the same way as one the dispute ruled wrong are repaired with it, as one fault
(LF.2403).

Measured on a medium run: seven page tests each ended with the runner refusing one lookup over the whole page
("strict mode violation ... resolved to N elements"); the dispute saw one of them, ruled it wrong, and the suite was
repaired one test a round until the sprint ran out.
"""
from __future__ import annotations

from workflow_nodes import a_dispute

from app.graph import one_fault


def _several(name: str, count: int, line: int) -> str:
    return (f"Error: locator.click: Error: strict mode violation: getByRole('button', {{ name: '{name}', exact: true }})"
            f" resolved to {count} elements:\n    1) <button>{name}</button>\n\n"
            f"    at /w/shop/acceptance/s02_page.spec.js:{line}:5")


PAGE_TESTS = [(f"[AC-{n}] the page row {n}", f"AC-{n} a row of the catalogue", _several("Add to order", n, 100 + n))
              for n in range(3, 10)]
OTHER = ("[AC-15] a zero quantity is refused", "AC-15 a zero quantity is refused",
         "Error: expect(received).toBe(expected)\n\nExpected: 422\nReceived: 201\n\n    at /w/shop/acceptance/s02.spec.js:9:5")


def test_seven_tests_failing_one_way_go_to_one_repair_as_one_cause(tmp_path):
    ruling = "`[AC-3] the page row 3` cannot pass: it looks up the control over the whole shared page."

    _, asked = a_dispute(tmp_path, [*PAGE_TESTS, OTHER], [ruling], reopened={"stage": "acceptance_author"})

    (reopen,) = asked["reopen"]
    repaired = [line for line in reopen["broken"]]
    assert repaired[0] == ruling and len(repaired) == 7
    assert all(f"`{name}`" in " ".join(repaired) for name, _, _ in PAGE_TESTS)
    assert "[AC-15]" not in " ".join(repaired)
    assert reopen["causes"] == 1


def test_an_assertion_s_own_failure_is_no_shared_way():
    other = ("[AC-16] a kept price", "AC-16", OTHER[2].replace("s02.spec.js:9", "s02.spec.js:40"))

    assert one_fault.ways_of_failing([OTHER, other]) == {}


HELPER = ("Error: register for manager answered 409\n\n    at signUp (/w/shop/acceptance/support/session.js:37:11)\n"
          "    at /w/shop/acceptance/s01.spec.js:{line}:3")
AT_ONE_HELPER = [(f"[AC-{n}] t", f"AC-{n}", HELPER.format(line=10 * n)) for n in range(1, 5)]


def test_tests_at_one_helper_line_with_one_answer_are_one_way():
    ways = one_fault.ways_of_failing(AT_ONE_HELPER)

    assert len(ways) == 4 and len(set(ways.values())) == 1 and "session.js:37" in next(iter(ways.values()))


def test_the_added_lines_avoid_the_banned_words():
    """The harness's own words; the runner's quoted error is the product's text, not the harness's."""
    import re

    lines, _ = one_fault.with_the_tests_failing_the_same_way(["`[AC-1] t` cannot pass."], AT_ONE_HELPER)
    added = [line.split(" The ruling: ")[0] for line in lines[1:]]

    assert len(added) == 3 and not any(re.search(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", line, re.I)
                                       for line in added)
