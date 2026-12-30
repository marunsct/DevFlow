"""The specification sized to the brief (Fable review 2026-12-09, item S10; behind `SPECIFICATION_SIZED_TO_THE_BRIEF`).

Measured over five delivered products of the small benchmark briefs (`reports/reviews/2026-12-09-fable-product-and-
route-review.md`): the specification ran 16,000 to 22,000 words for 45 to 425 lines of product code - 16,229 words
for a library of four functions. The architect is told to write it "down to the smallest detail" whatever the brief,
and its length produced most of the "the specification says opposite things" notes the reviews then raised.

With the switch on, a brief inside the measured envelope (not red, its size measured by `app.graph.run_fit`: its
numbered criteria, or its statements when it lists none) gets a size: about `WORDS_PER_ITEM` words of specification
for each criterion or statement, never below `FEWEST_WORDS`. The architect, the writers of the sections in fast
delivery and a revision are told it, with what is never left out - every name, signature, message, status, setting
and contract line a builder or a test reads; the design review is told it too, so a short section for a concern the
product barely has is not sent back as thin. A red brief, or one whose size was not measured, is told nothing.

Off in code like every switch; deployed on since the frozen week (owner decision 2026-12-30, `ON_BY_OWNER_DECISION`).
"""
from __future__ import annotations

from typing import Any

from app.switches import declare_switch, is_on

#: Off in code like every switch; the compose file and each run's own setting decide.
ON_BY_DEFAULT = False

#: The words every request it changes carries, which the audit's switch-firing check reads.
SAID = "Specification sized to the brief"

#: Words of specification for each criterion (or statement) of the brief. The five products measured needed 11 to 21
#: criteria; at this rate their specifications would run about 4,400 to 8,400 words, a third to a half of what they
#: were, and the review judged half a page of decisions enough for the same products.
WORDS_PER_ITEM = 400
#: The fewest words a sized specification is given, for a brief of very few criteria.
FEWEST_WORDS = 3_000


def enabled() -> bool:
    return is_on("SPECIFICATION_SIZED_TO_THE_BRIEF", ON_BY_DEFAULT)


def size_of(state: Any) -> tuple[int, str] | None:
    """(how many, of what) the brief's size was measured in - its numbered criteria, or its statements when it lists
    none - for a brief inside the envelope; None for a red brief, one whose size was not measured, or nothing to read.
    No model call. Never raises."""
    try:
        from app.graph import run_fit

        fit = state.get("fit") if hasattr(state, "get") else None
        measures = dict((fit or {}).get("measures") or {}) if isinstance(fit, dict) else {}
        if not measures:
            brief = getattr(state.get("document"), "text", "") or ""
            if not brief.strip():
                return None
            from app.acceptance.criteria import from_brief, number

            measures = ({"criteria": len(number(brief))} if len(from_brief(brief)) >= 2
                        else {"statements": run_fit.statements_of(brief)})
            fit = run_fit.fit_of(measures)
        if isinstance(fit, dict) and fit.get("verdict") == run_fit.RED:
            return None
        criteria, statements = measures.get("criteria"), measures.get("statements")
        if isinstance(criteria, int) and criteria > 0:
            count, unit = criteria, "acceptance criteria"
        elif isinstance(statements, int) and statements >= run_fit.LEAST_STATEMENTS:
            count, unit = statements, "statements"
        else:
            return None
        most = run_fit.ENVELOPE[1].most_criteria
        if most is not None and count > most:
            return None
        return count, unit
    except Exception:  # noqa: BLE001 - unsized, the specification is written as before
        return None


def words_for(count: int) -> int:
    """About how many words the whole specification of a brief of `count` criteria (or statements) runs to."""
    return max(FEWEST_WORDS, WORDS_PER_ITEM * max(int(count), 0))


def applies(state: Any) -> tuple[int, str, int] | None:
    """(count, unit, words) when the switch is on and the brief is sized; else None."""
    if not enabled():
        return None
    found = size_of(state)
    if found is None:
        return None
    return found[0], found[1], words_for(found[0])


def rule_for(state: Any) -> str:
    """What the architect, the section writers and a revision are told of the specification's size, or ""."""
    found = applies(state)
    if found is None:
        return ""
    count, unit, words = found
    return (
        f"\n\n{SAID}: this brief states {count} {unit}, a small product, so keep the whole specification to about "
        f"{words:,} words, not tens of thousands. Every name, path, signature, message, status, setting and contract "
        "line a builder or a test reads is still given exactly, once; what is left out is repetition and prose. Give "
        "each section only what this product has: a concern it barely has (data flows, deployment, reliability, "
        "security) takes one or two entries; a function contract is its signature, what it returns and each error it "
        "raises, without retelling steps another section gives; a decision record is kept for a choice the brief "
        "leaves open, in a few lines; `test_cases` gives each criterion's checks in one entry, not test code. Never "
        "leave out an acceptance criterion, an interface contract line, an error's exact message or status, or a "
        "setting the product reads.\n"
    )


def review_note(state: Any) -> str:
    """What the design review is told of the size the architect was given, or ""."""
    found = applies(state)
    if found is None:
        return ""
    count, unit, words = found
    return (
        f"\n\n{SAID}: the architect was asked to keep this specification to about {words:,} words for a brief of "
        f"{count} {unit}. A section of one or two entries for a concern this product barely has is complete, and a "
        "function contract that gives the signature, the result and each error is enough: do not ask for more prose, "
        "for steps another section already gives, or for detail the brief does not need. A missing or inconsistent "
        "name, signature, message, status, setting or contract line is raised as before.\n"
    )


__all__ = ["FEWEST_WORDS", "ON_BY_DEFAULT", "SAID", "WORDS_PER_ITEM", "applies", "enabled", "review_note", "rule_for",
           "size_of", "words_for"]


#: Why it is deployed on (a declaration's `on`).
ON_BY_OWNER_DECISION = ("owner 12-30, after the frozen week: on by default, its switch kept as an efficiency change; "
                        "measured 24 active minutes a run less (-42 to -5) at no measurable change in hidden score")
declare_switch("SPECIFICATION_SIZED_TO_THE_BRIEF", "Specification and test size", on=ON_BY_OWNER_DECISION, signal=SAID,
               review_by="2027-01-15")
