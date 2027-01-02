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

from app.agents.brief_read_as_written import PAST_A_LIMIT_REVIEW_RULE
from app.agents.normal_form import THE_FORM_THE_BRIEF_S_RULE_NAMES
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

# LF.2027. Measured on one run, a silent loss: the brief defined a count in plain words, the specification wrote a
# formula giving one more on ordinary input and examples to match; the first review saw an example and the formula
# disagree and told the architect to bring the example into line with the formula. The suite copied the examples, and
# a green suite held a product whose hidden tests of that count failed. The rule above covers additions, not this.
DEFINED_VALUE_REVIEW_RULE = (
    "Where the brief defines a value - how it is counted, computed, compared, ordered or formatted - work out from the "
    "brief's words alone what that value is for each worked example the specification gives, and what each formula it "
    "states gives. An example or a formula that gives another value redefines the brief, a major finding: say so in "
    "those words, quote the brief's definition "
    "and the specification's statement, give the brief's value for the example's own input, and the remediation "
    "states the value as the brief defines it. Where an example and a formula of the specification disagree, the "
    "brief decides which is wrong, never the formula: a remediation that brings an example into line with a formula "
    "the brief does not give carries the error into every test written from it.\n"
)

# LF.2063. Measured on two runs of one brief, each a lost run: the brief let a thing move from any of its three values to
# any other; one specification offered from the first value only the second, the other one control stepping through
# all three in a fixed order, and the review let both stand. The workflow finds the fixed order in the specification's
# words (`workflow._free_moves_held_to_an_order`); only the review can see a design that offers some values and not
# others.
FREE_MOVES_REVIEW_RULE = (
    "Where the brief lets a person move something from any of its values to any other, every other value is one "
    "choice away from each value. A design that goes through them in a fixed order, or offers from some value only "
    "some of the others, narrows what the brief allows - a major finding, however tidy it looks: the remediation is "
    "one choice per value that says the value it sets, from every value.\n"
)

# LF.2147. Measured on one run: the brief said values are compared in lower case; the specification showed them
# lower-cased, the review rated that a major finding because the brief "fixes the comparison, not the printing", and a
# ruling then had each value shown in its first spelling - a requirement the brief never states - losing the hidden tests
# of that output (`app.agents.normal_form`).
THE_FORM_THE_BRIEF_NAMES_REVIEW_RULE = (
    THE_FORM_THE_BRIEF_S_RULE_NAMES
    + "A specification that shows values in that form follows the brief's own words: it is no addition, and never a "
    "major finding because another reading is possible. One that shows them as they were read adds a rule the brief "
    "never states.\n"
)

# LF.2257. Measured on one run: the brief said a function leaves its input's spacing "exactly as it was"; the
# specification's worked example and algorithm changed one kind of spacing character into another, the design review
# let it stand, every test copied the example, and the final review judged the product by the example and the suite
# rather than by the brief. A word of the brief that says a thing is kept as it was is a definition of the value like
# any other, and the rule above did not name it.
KEPT_AS_IT_WAS_REVIEW_RULE = (
    "Where the brief says something is kept, copied or left exactly as it was - unchanged, verbatim, untouched, as "
    "given - every example and every step of the specification must leave it so, character for character and value "
    "for value. An example or a step that changes any part of it, however small or well meant, contradicts the brief, "
    "a major finding: quote the brief's words and the specification's example or step, and the remediation leaves "
    "that part as it was. Where the specification's example and its own prose disagree on this, the brief's words "
    "decide, and the example is the one to change.\n"
)

DEFINED_VALUE_QA_RULE = (
    "- Where the brief defines how a value is counted, computed or formatted, a test's expected value is worked out "
    "from the brief's words for that test's own input, never copied from an example or a formula of the "
    "specification. Where the two give different values, the brief's value stands.\n"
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
        + FREE_MOVES_REVIEW_RULE
        + DEFINED_VALUE_REVIEW_RULE
        + PAST_A_LIMIT_REVIEW_RULE
        + KEPT_AS_IT_WAS_REVIEW_RULE
        + THE_FORM_THE_BRIEF_NAMES_REVIEW_RULE
        + "A rule on a subject the brief does not speak to is a design choice and no finding. So is the detail needed to "
        "carry out what the brief says, and anything the setup decides.\n"
        + harness_rule_review_rule(text)
    )


def harness_rule_review_rule(brief: str = "") -> str:
    """The harness's rule on required values, told to the design review as no addition (LF.2136); "" where `brief`
    gives a result for a blank input, which is the standard then (LF.2295).

    Measured on one run: the review read "a missing or empty value is refused" plainly, raised the specification's
    refusal of a value of only whitespace as a rule the brief never states, and the run built a product accepting
    one; the release's probe refused it, and the hidden edge was lost."""
    from app.graph.specification_consistency import HARNESS_RULE, blank_results_the_brief_gives

    if blank_results_the_brief_gives(brief):
        return ""
    return (
        f"The harness's own rule is no addition either: {HARNESS_RULE}. A value of only whitespace is empty once "
        "trimmed, so a specification refusing it as the brief refuses an empty one follows the brief: never raise that "
        "refusal as a finding, and never ask for such a value to be accepted.\n"
    )


def qa_rule() -> str:
    """The line in QA's rules; "" when off."""
    return QA_RULE + DEFINED_VALUE_QA_RULE if enabled() else ""


__all__ = ["DEFINED_VALUE_QA_RULE", "DEFINED_VALUE_REVIEW_RULE", "KEPT_AS_IT_WAS_REVIEW_RULE", "FREE_MOVES_REVIEW_RULE", "HEADING", "THE_FORM_THE_BRIEF_NAMES_REVIEW_RULE", "harness_rule_review_rule", "ON_BY_DEFAULT", "QA_RULE", "enabled",
           "explanation", "qa_rule", "review_section"]


#: Measured and kept: it changes what a run proves or how it repairs, so it is quality, not an option (owner,
#: 2026-11-05: bug fixes and changes that affect quality are always on, with no switch).
declare_switch("BRIEF_OVER_SPEC_ADDITIONS", BUILT, signal="What the specification adds beyond the brief")
