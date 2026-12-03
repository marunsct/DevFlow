"""A rule the specification adds beyond the brief, on a subject the brief covers (behind `BRIEF_OVER_SPEC_ADDITIONS`).

Measured on one run: the architect added a rule about what a command prints, on a subject the brief had spoken to. The
review saw only the brief's constraint lines, so it had nothing to compare with; the tests followed the specification,
the code followed the tests, and a green suite held a product the brief's plain reading rejects. Each stage below the
specification treats it as the requirement, so this is the last place the addition can be seen as one.

So the design review is given the brief's text and asked to raise such an addition, which reaches the architect's
revision as any finding does, and QA is told a test of one is a choice. These are prompt rules: no unit test can show
a model obeys them, so this stays off until runs have measured it.

LF.2024: on one run the review saw a prompt to confirm put between a control the brief named and what the brief said it
does, called it "a deliberate choice that does not contradict" the brief, and the product shipped asking for that step;
the review is now told such a step is an addition. The locked suite is checked for it as well
(`suite.controls_held_to_a_step_the_brief_never_names`), since a prompt rule alone did not hold.
"""

from __future__ import annotations

from app.switches import BUILT, declare_switch, is_on

#: `BRIEF_OVER_SPEC_ADDITIONS` set to on or off overrides this; off until measured.
ON_BY_DEFAULT = False
#: What the admin page says this switch does.
explanation = (
    "The design review is given the brief's text and raises any rule the specification adds to observable behaviour on "
    "a subject the brief covers; QA is told a test of such a rule is a choice, and that the brief's plainer reading stands."
)

#: The most of the brief the review is handed. Briefs are short; this is a ceiling.
MOST_BRIEF_CHARS = 12_000

HEADING = "--- What the specification adds beyond the brief ---"

QA_RULE = (
    "- A test that asserts something the brief does not say, about a subject the brief does cover, is a choice, even "
    "where the specification says it. Where the brief's own words suggest a plainer reading, the plainer reading stands: "
    "the test holds the product to that, and leaves out what the specification added.\n"
)


#: Told to every stage that may fill a gap before the specification - the intake, its assumptions and the specialists'
#: advice. Measured over 30 runs (per-role audit): all four false acceptances came from the brief's wording overridden
#: on the way to the suite; two began as an intake assumption that output "preserves the original casing" where the
#: brief said words are compared in lower case, which the advice repeated and the specification adopted.
WHAT_THE_BRIEF_STATES = (
    "An assumption or a recommendation only fills what the brief leaves open. Where the brief states how a value is "
    "shown, compared, ordered, counted, formatted or named, that statement is the requirement: never assume, advise "
    "or restate a different one, and never list it as an open question."
)


def enabled() -> bool:
    return is_on("BRIEF_OVER_SPEC_ADDITIONS", ON_BY_DEFAULT)


def review_section(brief: str) -> str:
    """What the design review is given to compare the specification with; "" when off or there is no brief."""
    text = str(brief or "").strip()
    if not enabled() or not text:
        return ""
    return (
        f"\n{HEADING}\n"
        f"The brief, as the customer wrote it:\n{text[:MOST_BRIEF_CHARS]}\n\n"
        "Where the brief speaks to a subject - what the user is shown, in what form, what an action does - read what the "
        "specification says of that same subject. A rule it adds there, one that changes what can be observed beyond what "
        "the brief says, is a major finding: quote the brief's line and the specification's rule, and the remediation is "
        "to drop the rule or to state it as the brief does. Where the brief's own words suggest a plainer reading, the "
        "plainer reading stands, however reasonable the addition looks; every later stage treats the specification as the "
        "requirement, so nothing after this review will question it.\n"
        "Where the brief names a control and says what it does, a step the specification puts between them - a prompt "
        "to confirm, a second control to press, a question to answer first - is such a rule, however usual it is: the "
        "brief's control alone must do what the brief says.\n"
        "A rule on a subject the brief does not speak to is a design choice and no finding. So is the detail needed to "
        "carry out what the brief says, and anything the setup decides.\n"
    )


def qa_rule() -> str:
    """The line in QA's rules; "" when off."""
    return QA_RULE if enabled() else ""


__all__ = ["HEADING", "ON_BY_DEFAULT", "QA_RULE", "enabled", "explanation", "qa_rule", "review_section"]


#: Measured and kept: it changes what a run proves or how it repairs, so it is quality, not an option (owner,
#: 2026-11-05: bug fixes and changes that affect quality are always on, with no switch).
declare_switch("BRIEF_OVER_SPEC_ADDITIONS", BUILT, signal="What the specification adds beyond the brief")
