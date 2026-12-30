"""Failing locked tests that fail the same way as one the dispute ruled wrong go to the suite's repair with it, as one
fault (LF.2403).

Measured on a medium run: seven failing page tests each ended with the runner refusing one lookup over the whole page
("strict mode violation: ... resolved to 4 elements", 4 to 9), because every test made its own record on one shared
page. The dispute was shown one test for each way of failing, ruled that one wrong, and the suite was repaired one
test a round - four rounds, three tests repaired, and the sprint ran out. On another, nine tests stopped at one line
of the suite's sign-up helper with one answer.

"The same way" is read from the failure alone, as the round reads one cause behind many tests
(`acceptance.first_failing_step`): one line of a shared helper with one answer, or one error the test or its runner
threw, the same once its numbers and quoted values are taken out. An assertion's own failure ("expected 2, received 1")
is never a shared way: two tests can fail one assertion shape for unrelated reasons. A ruling and the tests added to it
take one place under the reclassification cap; each added test is still run alone first, as every ruling is.
"""
from __future__ import annotations

import re
from typing import Any, Sequence

from app.observability.degraded import degraded

#: The fewest failing tests that make one way of failing.
LEAST_TESTS = 2


def ways_of_failing(failing: Sequence[tuple[str, str, str]]) -> dict[str, str]:
    """Each failing test (name, criterion, failure) mapped to the way it fails, for those that share one with another
    failing test; the others are left out. Pure, never raises."""
    try:
        from app.acceptance import first_failing_step
        from app.acceptance.first_failing_step import _scrubbed  # noqa: PLC2701 - the round's own reading

        read = first_failing_step.read([(criterion, {"name": name, "message": message})
                                        for name, criterion, message in failing])
        way: dict[str, str] = {}
        for (name, _, _), failure in zip(failing, read):
            if failure.frame and (failure.answer or failure.thrown):
                way[name] = f"each stops at the suite's step `{failure.frame}`, " + (
                    f"answered {failure.answer}" if failure.answer else f"throwing: {_scrubbed(failure.thrown)}")
            elif failure.thrown:
                way[name] = f"each throws: {_scrubbed(failure.thrown)}"
        counts: dict[str, int] = {}
        for shared in way.values():
            counts[shared] = counts.get(shared, 0) + 1
        return {name: shared for name, shared in way.items() if counts[shared] >= LEAST_TESTS}
    except Exception as error:  # noqa: BLE001 - each test is its own way, as before
        degraded("one_fault.ways_of_failing", error)
        return {}


def _named_in(ruling: str, names: Sequence[str]) -> list[str]:
    return [name for name in names if f"`{name}`" in str(ruling)]


def with_the_tests_failing_the_same_way(
    rulings: list[str], failing: Sequence[tuple[str, str, str]],
) -> tuple[list[str], dict[str, str]]:
    """(`rulings` with a ruling added for each failing test that fails the same way as a test one of them names and
    that none of them names, the way each ruling of one fault fails). Never raises."""
    try:
        way = ways_of_failing(failing)
        names = [name for name, _, _ in failing]
        named = {name for ruling in rulings for name in _named_in(ruling, names)}
        added: list[str] = []
        fault: dict[str, str] = {}
        for ruling in rulings:
            for test in _named_in(ruling, names):
                shared = way.get(test)
                if not shared:
                    continue
                fault[ruling] = shared
                reason = re.sub(r"\s+", " ", str(ruling))[:400]
                for other in names:
                    if other in named or way.get(other) != shared:
                        continue
                    named.add(other)
                    line = (f"`{other}` fails the same way as \"{test}\", which the dispute ruled no right product "
                            f"can pass ({shared}): one fault of the suite, repaired with it in the same pass. "
                            f"The ruling: {reason}")
                    added.append(line)
                    fault[line] = shared
        return [*rulings, *added], fault
    except Exception as error:  # noqa: BLE001 - the rulings as given
        degraded("one_fault.with_the_tests_failing_the_same_way", error)
        return list(rulings), {}


def merged(groups: list[list[str]], fault: dict[str, str]) -> list[list[str]]:
    """`groups` (`acceptance_nodes.by_shared_cause`) with the groups whose rulings fail one way made one; `groups` as
    they are when no ruling shares a way. Pure."""
    if not fault:
        return groups
    out: list[list[str]] = []
    where: dict[str, int] = {}
    for group in groups:
        ways = [fault[ruling] for ruling in group if ruling in fault]
        at = next((where[shared] for shared in ways if shared in where), None)
        if at is None:
            out.append(list(group))
            at = len(out) - 1
        else:
            out[at].extend(group)
        for shared in ways:
            where.setdefault(shared, at)
    return out


__all__ = ["LEAST_TESTS", "merged", "ways_of_failing", "with_the_tests_failing_the_same_way"]
