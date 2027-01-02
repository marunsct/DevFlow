"""After a sprint's attempt fails, the QA lead says which locked tests no right product could pass.

The locked suite is the definition of done, and a test in it that cannot pass
holds a sprint until its attempts run out and its criteria are deferred - while
the product's fixers, who may not change the suite, spend every round on it.
The mechanical checks catch the shapes measured so far: a test that throws, an
assertion the runner does not define, a locator left behind by its own change.
Measured on one run, the shape they cannot see: a test that added one item,
then expected two in the list - "Expected: 2, Received: 1" on a page showing
exactly the one it made, through every round of the sprint's first attempt.

So when an attempt has failed, before the sprint is planned again, the QA lead
is shown each locked test still failing - its code, its criterion, the failure
and the page it failed on - and names only those that no product doing what
the criterion says could pass. Those go back to QA through the suite's repair
(`acceptance_nodes.reopen_the_suite_for`); a test the product fails because the
product is wrong is not named, and stays the product's to fix.
"""

from __future__ import annotations

import logging
import re

from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.checkpoint.base import BaseCheckpointSaver
from pydantic import BaseModel, ConfigDict, Field

from app.agents.role_agent import create_role_agent
from app.agents.structured_response import STRUCTURED_RESPONSE_RULE
from app.switches import BUILT, declare_switch

#: The failing tests shown, and the characters of each one's failure.
MOST_TESTS = 6
FAILURE_CHARS = 2500
#: With `DISPUTE_SEES_EVERY_CAUSE` on, the most failing tests shown when more causes than `MOST_TESTS` fail; each
#: failure is then cut so that all of them take no more characters than `MOST_TESTS` whole ones did.
MOST_CAUSES = 12
#: The words of the request's heading when the window was chosen by cause.
CHOSEN_BY_CAUSE = "one test for each different way they fail"
#: Added to it when the window was widened past `MOST_TESTS`: the switch's firing signal.
EVERY_CAUSE_SEEN = "each failure is cut shorter so that more ways of failing are in view"


class _SeesEveryCause:
    """`DISPUTE_SEES_EVERY_CAUSE` as the switch registry reads one: off in code and in compose until measured."""

    ON_BY_DEFAULT = False
    #: What the admin page says this switch does.
    explanation = ("When a failed attempt's locked tests fail in more different ways than the six a dispute shows, the "
                   "QA lead is shown one test for each way, up to twelve, each failure cut shorter so that the "
                   "characters shown stay the same. Off until measured.")

    def enabled(self) -> bool:
        from app.switches import is_on

        return is_on("DISPUTE_SEES_EVERY_CAUSE", self.ON_BY_DEFAULT)


every_cause_switch = _SeesEveryCause()


def _causes_of(failing: Sequence[tuple[str, str, str]]) -> list[str]:
    """One key per failing test: the step and answer it stops at when several tests stop there (a shared helper of the
    suite), else the test itself. Read the way the round reads one cause behind many tests (`first_failing_step`)."""
    from app.acceptance import first_failing_step

    read = first_failing_step.read([(criterion, {"name": name, "message": message})
                                    for name, criterion, message in failing])
    return [f"{failure.frame} {failure.answer}" if failure.frame else f"test {name}"
            for (name, _, _), failure in zip(failing, read)]


def the_failures_to_show(
    failing: Sequence[tuple[str, str, str]], named_by_the_harness: Sequence[str] = (), first: Iterable[str] = (),
) -> list[tuple[str, str, str]]:
    """The failing tests the QA lead is shown: all of them when they fit; else one for each different way they fail,
    taken criterion by criterion, before a second of any, and those the harness already names itself last.

    Measured on a medium run's copy: 37 locked tests failed, and the first six in the criteria's order - the only six a
    dispute shows - were six tests answered 429 at one line of the suite's sign-in helper, which the harness names by
    itself (`first_failure.refused_by_a_limit`). The suite's own faults behind the rest - two sign-in helpers giving one
    user, a cookie header read as a list and compared case by case, 404 expected where the product rightly answers 401
    first, a helper signing in with no password - were never in the window, so no dispute could rule on them and the
    fixers never reached the product's real fault behind them. With `DISPUTE_SEES_EVERY_CAUSE` on, the window widens to
    one test for each different way they fail, up to `MOST_CAUSES`.

    `first`: the tests a fixer declared impossible, shown before any other (`graph.declared_impossible`, LF.2472).
    """
    failing = list(failing)
    already = set(named_by_the_harness)
    entries = list(zip(failing, _causes_of(failing)))
    fresh = [(item, cause) for item, cause in entries if item[0] not in already]
    most = MOST_TESTS
    if every_cause_switch.enabled():
        most = max(MOST_TESTS, min(MOST_CAUSES, len({cause for _, cause in fresh})))
    if len(failing) <= most:
        return failing
    wanted = list(first)
    chosen = sorted((entry for entry in entries if entry[0][0] in wanted), key=lambda entry: wanted.index(entry[0][0]))
    shown: list[tuple[str, str, str]] = [item for item, _ in chosen][:most]
    seen: set[str] = {cause for _, cause in chosen[:most]}
    while len(shown) < most:
        # One new way of failing for each criterion in turn, so no one criterion's tests fill the window.
        taken: set[str] = set()
        for item, cause in fresh:
            if len(shown) >= most:
                break
            if cause in seen or item[1] in taken or item in shown:
                continue
            shown.append(item)
            seen.add(cause)
            taken.add(item[1])
        if not taken:
            break
    # Then the rest in their order: the same ways of failing again, and last what the harness names by itself.
    for item, _ in [*fresh, *(entry for entry in entries if entry[0][0] in already)]:
        if len(shown) >= most:
            break
        if item not in shown:
            shown.append(item)
    return shown


class SuiteDispute(BaseModel):
    """The QA lead's answer: the locked tests no right product could pass."""

    model_config = ConfigDict(extra="forbid")

    cannot_pass: list[str] = Field(
        default_factory=list,
        description=(
            "One line per locked test that no product doing what its criterion says could "
            "pass as written, starting with the test's name exactly as given, then why - what "
            "it asserts that its own steps never set up, or what it asks that the criterion "
            "does not. A line with no reason is not counted. Empty when every failure is the "
            "product's."
        ),
    )


class DisputeRuling(BaseModel):
    """One failing test, ruled on against a quoted standard (plan item 19, behind `STRUCTURED_DISPUTE_VERDICT`)."""

    model_config = ConfigDict(extra="forbid")

    test: str = Field(..., description="The failing test's name exactly as given.")
    the_test_is_wrong: bool = Field(
        ...,
        description=(
            "True only when no product doing what the standard below says could pass the test as written; "
            "false when a right product would pass it and this product fails it."
        ),
    )
    the_test_asserts: str = Field(..., description="What the test checks, in one sentence, from its code.")
    the_standard_says: str = Field(
        ...,
        description=(
            "The sentence of the criterion, the brief or the specification the test is judged against, quoted "
            "word for word."
        ),
    )


class SuiteDisputeWithRulings(SuiteDispute):
    """The answer with one ruling per failing test, so the harness reads the verdict, not the wording."""

    rulings: list[DisputeRuling] = Field(
        ...,
        min_length=1,
        description=(
            "One ruling for each failing test shown - required, even when every failure is the product's (then each "
            "ruling says the test is not wrong). The harness reopens a test only when its ruling says the test is "
            "wrong and quotes the standard."
        ),
    )


class ProposedRepair(BaseModel):
    """The repair a test called wrong implies, quoted from its own code (behind `CONTESTED_TESTS_CONFIRMED`)."""

    model_config = ConfigDict(extra="forbid")

    test: str = Field(..., description="The failing test's name exactly as given.")
    the_faulty_code: str = Field(
        ...,
        description=(
            "The code in that test's own file that makes it wrong, copied character for character: one expression "
            "or one line of its steps, never a line that checks a result."
        ),
    )
    the_corrected_code: str = Field(
        ...,
        description=(
            "What that code should be so the test checks what its criterion says. The harness runs a copy of the "
            "test with only this change against the product, and against a deliberately broken one; the locked "
            "suite itself is not changed by it."
        ),
    )


#: What the dispute is told of the `repairs` it may add.
REPAIRS_DESCRIPTION = (
    "For a test named as wrong whose fault is in its own steps - a value it sends, reads or builds - and not in what "
    "it checks: the code at fault and its correction. Rulings quoting the same code at fault are one cause. Empty "
    "when no correction is clear."
)


class SuiteDisputeWithRepairs(SuiteDispute):
    """The prose answer, with the repairs it implies."""

    repairs: list[ProposedRepair] = Field(default_factory=list, description=REPAIRS_DESCRIPTION)


class SuiteDisputeWithRulingsAndRepairs(SuiteDisputeWithRulings):
    """The answer with one ruling per failing test, and the repairs it implies."""

    repairs: list[ProposedRepair] = Field(default_factory=list, description=REPAIRS_DESCRIPTION)


class _StructuredDisputeVerdict:
    """`STRUCTURED_DISPUTE_VERDICT` as the switch registry reads one: off in code and in compose until measured."""

    ON_BY_DEFAULT = False
    #: What the admin page says this switch does.
    explanation = ("The QA lead's dispute answer carries one ruling per failing test - wrong or right, what it asserts, "
                   "the standard's sentence quoted - and the harness reopens tests by the ruling rather than reading "
                   "its prose (plan item 19). Off until measured against the prose reading.")

    @staticmethod
    def enabled() -> bool:
        from app.switches import is_on

        return is_on("STRUCTURED_DISPUTE_VERDICT", _StructuredDisputeVerdict.ON_BY_DEFAULT)


structured_verdict_switch = _StructuredDisputeVerdict()


from app.agents.brief_over_spec import QA_RULE  # the rule the suite's writer was given

#: Measured: a dispute corrected the line that failed and left the same mistake two lines below it, and the sprint was
#: planned again for a right product; another let a test stand that never gives an input the contract requires.
EVERY_LINE_OF_THE_TEST = (
    "Judge the whole test, not only the line that failed: read each of its steps and each value it expects, before and "
    "after that line, for a right product must pass them all. The same mistake often stands in the test more than once, "
    "and a step that leaves out an input the interface requires makes the test impossible although every check in it is "
    "fair. When you name a test, give every line of it that is wrong and what each should be, for its repair corrects "
    "what you name."
)

#: What decides what a test may expect; the writers of a later sprint's tests are told it too (`by_sprint.note`).
THE_PRODUCT_S_CODE_IS_NOT_THE_STANDARD = (
    "The product's code is not the standard: what "
    "it renders, returns or lacks says nothing about whether a test is right, so never open "
    "the product's files, even one a test imports, to decide what a test may expect - the criterion and the brief decide, "
    "and the specification only what the brief leaves open."
)

_SYSTEM_PROMPT = (
    "You are the QA lead. The acceptance suite you approved is locked: it is the definition "
    "of done, and only QA may change it. A sprint's attempt has failed, and some locked tests "
    "failed through every round of fixes. For each one you are shown its code, the criterion "
    "it proves, how it failed and what the page showed when it did. Decide one thing: could a "
    "product that does exactly what the criterion says pass this test as it is written? Name "
    "a test only when it could not - it asserts something its own steps never set up (more "
    "records than it created, a state it never brought about, a way of picking out its own records that "
    "does not match every record it made), or it asks for something the "
    "criterion and the brief do not. A test the product fails because the product is wrong is "
    "not named: that is the product's to fix. " + EVERY_LINE_OF_THE_TEST + " " + THE_PRODUCT_S_CODE_IS_NOT_THE_STANDARD + " "
    + QA_RULE.lstrip("- ").strip() + " "
    "An empty answer is a good answer. You write no code and no files."
    "\n\n" + STRUCTURED_RESPONSE_RULE
)


#: Said to the QA lead when the suite runs against one service. Measured: a locked test that counted every entry
#: in a list other tests also add to was judged fair, and failed a right product through every round.
ONE_SHARED_SERVICE = (
    "--- How the suite runs ---\n"
    "Every test runs against one service, started once for the whole suite and never emptied between tests, "
    "in whatever order the runner picks. A test that assumes the service starts empty, or counts or indexes "
    "records other tests also create, cannot pass for a right product: name it.\n\n"
)


#: The lock's open remarks shown to the judge at most, and each to this length.
MOST_NOTED_AT_THE_LOCK = 8
NOTED_CHARS = 1_200


def noted_at_the_lock(failing: Sequence[tuple[str, str, str]], open_problems: Sequence[str]) -> list[str]:
    """The remarks the suite was locked with still open that name a failing test's criterion.

    Measured on one run: the review named a test's stale count at its line, the suite was locked with it open, and the
    judge, never shown it, ruled the test sound.
    """
    from app.acceptance.junit import tags_in

    failed = {tag for name, _, _ in failing for tag in tags_in(name)}
    return [str(problem)[:NOTED_CHARS] for problem in open_problems
            if failed & set(tags_in(str(problem)))][:MOST_NOTED_AT_THE_LOCK]


def build_dispute_request(
    failing: Sequence[tuple[str, str, str]], test_code: str, brief: str, measured: Sequence[str] = (),
    *, noted: Sequence[str] = (), shared_service: bool = False, found_in_the_code: Sequence[str] = (), suggested_by_the_code: Sequence[str] = (),
    named_by_the_harness: Sequence[str] = (), declared: Mapping[str, str] | None = None,
    heading: str = "The locked tests that failed through every round of the attempt",
) -> dict[str, list[dict[str, str]]]:
    """The QA lead's input: (test name, criterion, failure) for each, the suite's code, the brief, and what was measured.

    `measured`: `suite.the_suite_failed_in_its_own_words`. Measured on one run: a dispute ruled on what 46 tests assert,
    found each fair, and none of them had ever reached the product. `found_in_the_code`: `suite.what_the_code_shows_of`,
    what the test runner's own matching rules out. Measured on one run: a dispute called a test sound whose expected
    absence its own locator could never give. `suggested_by_the_code`: `suite.what_the_code_suggests_of`, what may
    explain a failure and is weighed, never taken as proof. Measured on one run: fixers worked forty minutes on a product
    while the test looked inside an item by a text its own action had taken off it. `named_by_the_harness`: tests the
    harness sends to the repair by itself, shown only when room is left (`the_failures_to_show`). `declared`: what a
    builder or fixer said of a test it calls impossible; such a test is shown first (`graph.declared_impossible`).
    """
    from app.graph import declared_impossible

    chosen = the_failures_to_show(failing, named_by_the_harness, declared or ())
    # The same characters in all, however many are shown.
    chars = min(FAILURE_CHARS, FAILURE_CHARS * MOST_TESTS // max(1, len(chosen)))
    shown = "\n\n".join(
        f"### {name}\nCriterion: {criterion}\nHow it failed:\n{message[:chars]}"
        for name, criterion, message in chosen
    )
    total = len(list(failing))
    widened = len(chosen) > MOST_TESTS
    content = (
        "The workspace is rooted at '/'; all paths you use are relative to it.\n\n"
        f"--- {heading} ---\n"
        + (f"{len(chosen)} of {total} failing tests are shown: {CHOSEN_BY_CAUSE} first, and last those the harness "
           "already sends to QA by itself" + (f"; {EVERY_CAUSE_SEEN}" if widened else "") + ".\n\n"
           if total > len(chosen) or widened else "")
        + f"{shown}\n\n"
        + (
            "--- What the harness measured about these failures ---\n" + "\n".join(measured) + "\n"
            "A fair assertion that never ran proves nothing: rule on whether these tests can pass as the suite stands, "
            "not only on what they assert.\n\n"
            if measured else ""
        )
        + (
            "--- What the harness found in these tests' own code ---\n" + "\n".join(found_in_the_code) + "\n"
            "Each of these follows from how the test runner matches what a test looks for, not from the product: a "
            "test named here cannot pass as it is written. Name it.\n\n"
            if found_in_the_code else ""
        )
        + (
            "--- What the harness read in these tests' own code that may explain a failure ---\n"
            + "\n".join(suggested_by_the_code) + "\n"
            "Each is evidence, not proof: weigh it with how the test failed and with what its criterion asks.\n\n"
            if suggested_by_the_code else ""
        )
        + (
            "--- What the suite's review left open about these criteria when it locked the suite ---\n"
            + "\n".join(f"- {remark}" for remark in noted) + "\n"
            "The suite's writers did not repair these. Check each against the test's code: where it shows why no right "
            "product can pass a test above, name that test.\n\n"
            if noted else ""
        )
        + declared_impossible.for_the_judge(declared or {}, [name for name, _, _ in chosen])
        + (ONE_SHARED_SERVICE if shared_service else "")
        + f"--- The suite's code ---\n{test_code}\n\n"
        + (f"--- The brief ---\n{brief.strip()[:4000]}\n\n" if brief.strip() else "")
        + "Name each test above that no product doing what its criterion says could pass, "
        "and why. Leave out every one the product fails because it is wrong."
    )
    return {"messages": [{"role": "user", "content": content}]}


def answer_format() -> type[SuiteDispute]:
    """The dispute's answer schema: with rulings when the verdict is structured, with repairs to confirm when
    `CONTESTED_TESTS_CONFIRMED` is on (`graph.contested_tests`)."""
    from app.graph import contested_tests

    structured = structured_verdict_switch.enabled()
    if contested_tests.enabled():
        return SuiteDisputeWithRulingsAndRepairs if structured else SuiteDisputeWithRepairs
    return SuiteDisputeWithRulings if structured else SuiteDispute


def create_suite_dispute_agent(
    model: str | BaseChatModel | None = None,
    *,
    checkpointer: BaseCheckpointSaver | None = None,
    repo_root: str | Path | None = None,
    allow_subdirectories: bool = True,
) -> Any:
    """The QA lead, asked which locked tests cannot pass. It reads; it writes nothing."""
    return create_role_agent(
        name="suite_dispute",
        stage="acceptance_dispute",
        system_prompt=_SYSTEM_PROMPT,
        response_format=answer_format(),
        model=model,
        checkpointer=checkpointer,
        repo_root=repo_root,
        allow_subdirectories=allow_subdirectories,
        can_write=False,
    )


#: A test title's criterion tags: `[AC-5][AC-12] `.
logger = logging.getLogger(__name__)

_TAGS = re.compile(r"^(?:\s*\[[^\]]+\])+\s*")


def _what_a_line_says_of(lines: Sequence[str], spellings: Sequence[str]) -> str | None:
    """What the first line naming a test by any of its spellings says after the name; None if none does."""
    for line in lines:
        lowered = line.lower()
        for spelling in spellings:
            if spelling and spelling.lower() in lowered:
                at = lowered.index(spelling.lower())
                return line[at + len(spelling):].lstrip(" `:-–—").strip()
    return None


#: A clause whose cause is what the product does: the implementation, the code, the actual answer.
_THE_PRODUCT_DOES = re.compile(
    r"\b(?:the\s+)?(?:implementation|product|code|actual(?:\s+\w+){0,2}|server|service|api|endpoint|handler|"
    r"response|returned\s+\w+)\b[^.;]{0,40}?\b(?:includes?|returns?|contains?|has|have|adds?|sends?|responds?|gives?|"
    r"lacks?|omits?|parses?|sets?|uses?|loads?|reads?|writes?|persists?|stores?|saves?|ignores?|throws?|crash\w*|"
    r"never\s+\w+|fails?\s+to|cannot|can't|did\s+not|didn't|does\s+not|doesn't|is\s+not|isn't|are\s+not|aren't)\b", re.I)
#: A clause whose subject is the test asking for what the standard does not give.
_THE_TEST_OVERASKS = re.compile(
    r"\b(?:test|it|assert\w*|expect\w*|asks?|requires?)\b[^.;]{0,100}?\b(?:criterion|criteria|brief|specification|spec|"
    r"interface)\b[^.;]{0,40}?\b(?:does\s+not|do\s+not|doesn't|never|nowhere|not\s+(?:require|mention|state|say|specify|define|ask))\b",
    re.I)


#: A predicate about what the product does, whatever its subject - a product's own symbol as often as "the product":
#: `StorageService.load() is never called`, `data is not loaded on startup`, `the handler never runs`.
_A_PRODUCT_PREDICATE = re.compile(
    r"\b(?:is|are|was|were|gets?)\s+(?:never|not)\s+\w+(?:ed|en)\b|"
    r"\bnever\s+(?:called|invoked|runs?|executed|loaded|loads|read|reads|written|writes|persisted|persists|saved|saves|"
    r"stored|stores|implemented|happens|reached|triggered|set|initiali[sz]ed|awaited|registered|mounted|wired)\b|"
    r"\b(?:is|are)\s+(?:missing|undefined|absent|unimplemented|hard-?coded)\b", re.I)


#: A clause about the test's own steps, in the words the dispute asks for ("it asserts something its own steps never
#: set up"), or saying it fails whatever the product does. Measured on one run: "it asserts that updated.title equals
#: a freshly generated random string ...; its own steps never set up" matched "never set" as the product's, and a
#: test no product can pass stayed locked.
_THE_TEST_S_OWN = re.compile(
    r"\b(?:its|the\s+test'?s?)\s+own\s+(?:steps|setup|calls?|requests?|data|values?|arguments?)\b|"
    r"\b(?:would|will|must)\s+fail\s+(?:even|whatever|for\s+any|on\s+any|against\s+any)\b", re.I)


def judged_by_the_code(why: str) -> bool:
    """Whether a reason sets a test aside for what the product does rather than for what the criterion says.

    Measured on two runs: "the implementation includes createdAt and updatedAt, which are not part of the criterion"
    set aside the tests of a criterion that lists a record's three fields; "the implementation parses the body as
    JSON regardless of header and responds with 200 instead of the 415 the specification defines" set aside the
    specification's own test. Each is the product departing from the standard, which is the product's to fix. A
    reason is the product's only when no clause of it says the test asks for what the standard does not.
    """
    clauses = [clause for clause in re.split(r"[.;]", str(why or "")) if clause.strip()]
    if any(_THE_TEST_OVERASKS.search(clause) or _THE_TEST_S_OWN.search(clause) for clause in clauses):
        return False
    return any(_THE_PRODUCT_DOES.search(clause) or _A_PRODUCT_PREDICATE.search(clause) for clause in clauses)


def _plainly(text: str) -> str:
    """Text as a reader sees it, for comparing a quote: no markdown marks, one kind of quote mark, single spaces."""
    text = re.sub(r"[`*]", "", str(text or "")).replace('"', "'").replace("\u2014", " ").replace("\u2013", " ")
    # "AC-3:" quoted for the criteria's "AC-3", a comma dropped: marks a reader does not weigh.
    text = re.sub(r"[:,]", " ", text)
    return " ".join(text.split()).casefold()


#: The run of a quoted sentence's words the standard must hold in order, or all of them when it has fewer.
WORDS_IN_A_ROW = 8


def _with_dashes_kept(text: str) -> str:
    """`text` with a dash between words kept as " - ", which `_plainly` would otherwise make a space."""
    return re.sub(r"\s*[\u2014\u2013]\s*", " - ", str(text or ""))


#: The fewest words a quote before a dash must have to stand on its own as the standard quoted.
LEAST_QUOTED_WORDS = 4


def _a_run_held(words: list[str], the_standard: str) -> bool:
    """Whether `WORDS_IN_A_ROW` of `words` in order (all of them when fewer) are in the plain standard."""
    needed = min(WORDS_IN_A_ROW, len(words))
    return any(
        f" {' '.join(words[at:at + needed])}".rstrip(".;") in the_standard
        for at in range(len(words) - needed + 1)
    )


#: A criterion's label - `AC-15`, `[AC-15]` - names the sentence; it is not one of the standard's words. Measured on one
#: run: "AC-15: Filter functionality works correctly." was refused where the standard held the criterion unlabelled.
_A_LABEL = re.compile(r"\[?(?<![\w-])[a-z]{1,6}-\d+(?![\w-])\]?")


def _without_labels(plain: str) -> str:
    return " ".join(_A_LABEL.sub(" ", plain).split())


def _the_standard_holds(quoted: str, standard: str) -> bool:
    """Whether most of a quote - by its words - is sentences with a long run of words in the standard, marks aside.

    Measured on one run: right rulings joined sentences of the specification, left out its backticks and put a
    function's signature before a sentence of it, a match of the whole string refused each, and fixers went after a
    product doing what the standard says. A sentence the standard does not hold still refuses the quote: one run's
    "standard" was a sentence of the instructions.
    """
    the_standard = " " + " ".join(word.strip("'") for word in _without_labels(_plainly(standard)).split()) + " "
    # A quote, a dash, then the judge's reason: the reason is not offered as the standard. Measured on one run: a
    # criterion quoted verbatim, then a longer "- the test creates two but asserts three", was refused twice and the
    # run re-planned a right product. The quoted half must be the standard's own words, at least four of them.
    quoted = _without_labels(_plainly(_with_dashes_kept(quoted)))
    lead, dash, _ = quoted.partition(" - ")
    lead_words = [word.strip("'") for word in lead.split() if word.strip("'")]
    if dash and len(lead_words) >= LEAST_QUOTED_WORDS and _a_run_held(lead_words, the_standard):
        return True
    # The same with a full stop: the standard's sentence, then the judge's working. Measured on one run: "characters
    # counts every character, newlines included. The string ... is 23 characters long (11 + 1 + 11)" was refused for
    # both of two wrong tests, and the run went on fixing a product that counted right.
    first, stop, _ = quoted.partition(". ")
    first_words = [word.strip("'") for word in first.split() if word.strip("'")]
    if stop and len(first_words) >= LEAST_QUOTED_WORDS and _a_run_held(first_words, the_standard):
        return True
    held = total = 0
    # A quoted passage and a gloss after a dash are parts of their own: `"when it is empty, all are shown" - meaning
    # every bookmark` was one 12-word sentence needing 8 words in a row, though its quoted half was verbatim.
    parts = re.split(r"(?<=[.;])\s+|\s+-\s+|'\s+|\s+'", quoted)
    for sentence in parts:
        words = [word.strip("'") for word in sentence.split() if word.strip("'")]
        if not words:
            continue
        total += len(words)
        if _a_run_held(words, the_standard):
            held += len(words)
    # Most of the quote must be the standard's own sentences; a line of the judge's own beside them does not refuse
    # it. Measured on one run: three right rulings in a row, each with one summary line, were refused.
    return bool(total) and held * 2 >= total


class _CriterionQuoted:
    """Whether a ruling whose quote is not the standard's own words is taken with its test's own criterion quoted.

    Measured on two runs: five rulings rightly called a test wrong (24 characters for a 25-character string), each
    quoting the criterion in its own words ("count_characters returns len(text)"); each was refused, and the runs
    went on fixing products that counted right. The criterion each test is for is the harness's own text.
    """

    #: `DISPUTE_QUOTES_THE_CRITERION` set to on or off overrides this.
    ON_BY_DEFAULT = False
    #: What the admin page says this switch does.
    explanation = ("A dispute ruling that calls a test wrong in its own words, not the standard's, is taken with the "
                   "failing test's own criterion quoted for the repair and the judge's wording labelled as the "
                   "judge's; a ruling with no criterion of its own is still refused. Off until measured.")

    def enabled(self) -> bool:
        from app.switches import is_on

        return is_on("DISPUTE_QUOTES_THE_CRITERION", self.ON_BY_DEFAULT)


criterion_quoted_switch = _CriterionQuoted()
CRITERION_QUOTED_ON_BY_DEFAULT = _CriterionQuoted.ON_BY_DEFAULT


def _tests_the_rulings_name(
    rulings: Sequence[Any], failing_names: Sequence[str], standard: str = "", refused: list[tuple[str, str]] | None = None,
    criteria_of: dict[str, str] | None = None,
) -> list[str]:
    """The repair feedback for each failing test a ruling calls wrong, with what it asserts and the standard quoted.

    Read by the field, not the wording: tonight's prose classifier filed "its own steps never set up" as a reason about
    the product (LF.405) and needed four patches. A ruling with no quoted standard reopens nothing.
    """
    named = []
    for ruling in rulings:
        test = " ".join(str(getattr(ruling, "test", "") or "").split())
        quoted = " ".join(str(getattr(ruling, "the_standard_says", "") or "").split())
        asserts = " ".join(str(getattr(ruling, "the_test_asserts", "") or "").split())
        if not getattr(ruling, "the_test_is_wrong", False) or len(quoted.split()) < 3 or not asserts:
            continue
        name = next((n for n in failing_names if n == test or _TAGS.sub("", n).strip() == _TAGS.sub("", test).strip()), None)
        # Measured on one run: the "standard" quoted was a sentence of the instructions this very call was given.
        if standard.strip() and not _the_standard_holds(quoted, standard):
            own = " ".join(str((criteria_of or {}).get(name or "", "") or "").split())
            if name and own and criterion_quoted_switch.enabled():
                # The test's own criterion, as the harness holds it, is what the repair is held to; the judge's
                # wording goes with it as the judge's.
                if not any(line.startswith(f"`{name}`") for line in named):
                    named.append(
                        f"`{name}` cannot pass for any product that does what its criterion says: it checks that "
                        f"{asserts}. Its criterion says \"{own}\" (the judge's reading: {quoted}). Fix the test so "
                        "that it checks what the criterion says."
                    )
                continue
            logger.warning("A ruling on `%s` quotes what the standard does not say; the test stays locked: %s", test, quoted[:200])
            if refused is not None:
                refused.append((test, "quotes what the standard does not say"))
            continue
        if name and not any(line.startswith(f"`{name}`") for line in named):
            named.append(
                f"`{name}` cannot pass for any product that does what its criterion says: it checks that {asserts}, "
                f"and the standard says \"{quoted}\". Fix the test so that it checks what the standard says."
            )
    return named


def tests_it_names(
    answer: Any, failing_names: Sequence[str], standard: str = "", refused: list[tuple[str, str]] | None = None,
    criteria_of: dict[str, str] | None = None,
) -> list[str]:
    """The suite's repair feedback for each failing test the answer names.

    By its name, or by its title without the criterion tags, in any case: one
    run's QA lead named all three tests that could not pass as
    "ac-ac5.spec.js: filter tasks by status cannot ..." - right about each,
    and none of them reopened while only the exact name counted. Only tests
    that are failing can be named, so a loose match names nothing else.
    """
    rulings = list(getattr(answer, "rulings", None) or []) if structured_verdict_switch.enabled() else []
    if rulings:
        return _tests_the_rulings_name(rulings, failing_names, standard, refused, criteria_of)
    lines = [" ".join(str(line).split()) for line in getattr(answer, "cannot_pass", None) or []]
    named = []
    # A bare tag stands for a test only when no other failing test carries it: two tests of one criterion named as
    # "[AC-4]" reopened both, counted both against the cap, and told QA to change the right one (deep review, A3).
    leading = [name.split()[0] if name.startswith("[") else name for name in failing_names]
    for name, clean_tag in zip(failing_names, leading):
        alone = leading.count(clean_tag) == 1
        why = _what_a_line_says_of(lines, (name, _TAGS.sub("", name).strip(), clean_tag if alone else ""))
        # A name with no reason is not a judgement: one run's QA lead listed
        # nine names bare, eight of them a later sprint's unbuilt work.
        if why and len(why.split()) >= 3 and judged_by_the_code(why):
            # The code is not the standard (the prompt's rule): a test set aside for what the product does stays.
            logger.warning("The QA lead set `%s` aside for what the product does, not what its criterion says; it stays locked: %s", name, why[:200])
            if refused is not None:
                refused.append((name, "judged by what the product does"))
            continue
        if why and len(why.split()) >= 3:
            named.append(
                f"`{name}` cannot pass for any product that does what its criterion says"
                + (f": {why}" if why else "")
                + ". Fix the test so that it checks what the criterion says."
            )
    return named


__all__ = [
    "SuiteDispute",
    "ONE_SHARED_SERVICE",
    "ProposedRepair",
    "SuiteDisputeWithRepairs",
    "SuiteDisputeWithRulingsAndRepairs",
    "answer_format",
    "build_dispute_request",
    "create_suite_dispute_agent",
    "judged_by_the_code",
    "tests_it_names",
    "the_failures_to_show",
]


#: Measured and kept: it changes what a run proves or how it repairs, so it is quality, not an option (owner,
#: 2026-11-05: bug fixes and changes that affect quality are always on, with no switch).
declare_switch("STRUCTURED_DISPUTE_VERDICT", BUILT, reader="structured_verdict_switch")
#: A right ruling in the judge's own words is held to its test's criterion: on 11-13 three rulings on a name signed up
#: in 40 calls, and one on a lookup by text of only spaces (a false acceptance followed), were refused without it.
#: Measured so far: hidden 1.00 on (2 runs), 0.94 off (4); watch its minutes.
declare_switch("DISPUTE_QUOTES_THE_CRITERION", BUILT, reader="criterion_quoted_switch")
#: One test for each way a failed attempt's locked tests fail, past the six a dispute shows (LF.2142). Off until
#: measured: one medium run's copy is the only measurement, and it fitted in six once chosen by cause.
declare_switch("DISPUTE_SEES_EVERY_CAUSE", "Suite disputes", reader="every_cause_switch", signal=EVERY_CAUSE_SEEN,
               review_by="2027-01-15")
