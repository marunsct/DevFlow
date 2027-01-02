"""Each role's rendered system prompt stays within a recorded size (Initiative X.4).

The prompt is paid for on a stage's first call and carried in every call's
prefix; it grew by accretion, one measured rule at a time, with the evidence
for each rule written into it. The ceilings are today's sizes with a margin:
growing past one is a decision, made by raising it here with the reason.
"""

from __future__ import annotations

import pytest

from tests.test_prompt_names_only_offered_tools import rendered  # noqa: F401 - the fixture

#: Characters, today's size plus about 5%. Lower one when a prompt shrinks.
CEILINGS = {
    # 13,500 since the core-logic rule says keeping pure logic in its own functions is not removing it (LF.967): it
    # contradicted the testability rule.
    # 13,700 since the builders are told the command tool refuses a service, so its tests prove it starts, and the
    # interface role that a test-only install is not the product's (LR.54): "start it" sent them to a refused command,
    # and "nothing to install" contradicted the testing rule's test-only install.
    # 14,000 since the testing role is told a unit test that stores data starts from an empty store of its own
    # (LF.1316): a store's tests shared one store file, and five tests-only rewrites never gave each its own.
    # 14,100 since the backend role is told which values a type rules out and that a byte order mark is not text
    # (LF.2000-2001): three release-candidate runs each lost an input-validity edge the brief only implied.
    "specialist": 14_100,
    # 4,450 since the security review is told which of its words are blocking and major, and which is a suggestion
    # (LR.54): the scope rule's "never a blocking or major finding" named no word of its scale, where high gates.
    # 4,800 since a finding names its harm, one that names none is a note about the code, and a finding the sprint
    # recorded is not raised again (PA.17): five of six findings on one run were not about security, three repeated.
    "security_reviewer": 4_800,
    # + the rule that the product ships every route, so none is added only for the tests (LF.757): a fixer added an
    # unauthenticated route that deletes every record, for a test's clean-up.
    # + the rule that a comparison rule also says how its values are shown (LF.780): two runs printed "The 3" where a
    # brief compared words in lower case.
    # + the rule that a count of example text is worked out from the text (LF.804): hand-typed counts in the
    # specification were copied into locked tests in three runs, one costing 283 model calls on a right product.
    # + what the brief states is never restated otherwise, and "instead" means nothing else (LF.807): a specification
    # added "followed by three-count summary lines" to a mode the brief said prints the top words instead.
    # 14,100 since a group of values compared in a normal form is reported in that form (LF.1317): two more runs of
    # that brief printed "The 3", the count's key as first read, while their locked suites passed.
    # 14,300 since what the brief asks for and cannot be tested here is still specified and built (LF.2553): three of
    # four runs of a brief asking for a database server left its driver out of the product.
    # 14,950 since a brief's examples open a list, names are ordered as a person reads them, and a limit the
    # specification adds gives no answer the brief does not (M2.46, M2.44, M2.31): the tests copied each fault.
    "principal_architect": 14_950,
    "technical_lead": 10_800,
    "stack_selector": 10_100,
    "senior_architect_reviewer": 9_500,
    "milestone_reviewer": 8_400,
    "scrum_master": 6_000,
    # + the rule that a test never starts a running product itself (LF.159): one
    # such test hung a whole acceptance suite and its writer for 40 minutes.
    # + the rule that a test never reads a kept file's text (LF.647): two full-stack runs in a row reopened their
    # locked suite after the build for a test asserting the kept start script's lines.
    # + the rule that a count of the test's own text is computed, not typed (LF.772): two runs in a row locked a test
    # expecting 24 characters for a string of 23 or 25.
    # 5,300 since a kind of input is tested with more than one member (a false acceptance: tabs never tested).
    # 5,700 since a mode whose output replaces another's is tested for the other's absence (LF.845): two false
    # acceptances of one brief, each a test that looked only for the mode's own part.
    # 5,750 since a read-only role is told where a needed change goes and what is worth reading (LF.967): it was told to
    # delegate with no tool for it, and that reading widely was its whole job.
    # 6,000 since a test picks out its own records by a marker each one carries whole (LF.1235): a locked test kept the
    # records whose title held "Work <id>", one of its two never did, and it failed a right product for a sprint.
    # 6,250 since a value compared in a normal form is tested in another form (LF.1255): three runs of one brief printed
    # "The 3" where words are compared in lower case, and no locked test gave a capital.
    # 6,450 since a test of a group of such values checks the key it reports, not only the merged count (LF.1317): two
    # runs passed their locked suite and printed "The 3".
    # 7,000 since each finding is given a severity by what it breaks (TG.2): in thorough delivery a blocking or major
    # one keeps the suite from locking, and the reviewer's findings had no severity to gate on.
    # 7,100 since a test of the state with no records makes that state itself (LF.1999): two locked tests expected an
    # empty store that other tests had filled, and no product could pass them.
    # 7,450 since a number of every record (a count shown, a list's length around a refused write) is compared before
    # and after the test's own change (LF.2018): page and API tests on two runs expected only their own records counted.
    # 7,650 since a summary by a value records carry is checked only at entries of values no other test uses (LF.2068):
    # a service run locked totals per category held to the test's own sums, and no product could pass them.
    "acceptance_reviewer": 7_650,
}
# 4,300 for the same read-only wording (LF.967).
OTHERWISE = 4_300


def _ceiling(name: str) -> int:
    for prefix, ceiling in CEILINGS.items():
        if name.startswith(prefix):
            return ceiling
    return OTHERWISE


def test_no_role_s_prompt_is_past_its_ceiling(rendered) -> None:  # noqa: F811
    over = {name: len(prompt) for name, (prompt, _) in rendered.items() if len(prompt) > _ceiling(name)}
    assert over == {}


def test_no_prompt_carries_the_evidence_for_its_rules(rendered) -> None:  # noqa: F811
    """The evidence belongs beside the code; the model needs the rule."""
    carrying = [name for name, (prompt, _) in rendered.items() if "Measured across the stored" in prompt]
    assert carrying == []
