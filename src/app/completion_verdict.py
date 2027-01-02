"""Which of a release's completion gaps mean the product may not work, and which a reader should simply know.

Every gap used to make a finished run "non-deliverable", so every run with a gap read the same whether it
scored full marks or almost nothing, and the verdict said nothing. A gap is one of two things:

- **Blocking:** evidence the product fails, or a thing it promised that has no proof at all: a defect a harness probe
  still finds, code that does not start, an install that fails on a fresh checkout, no suite. Which kinds block is
  calibrated on the hidden and quality tests (see `_NOTES`): a failing unit test of the product's own and a sprint an
  escalation accepted unfinished lost no more often than any run: notes.
- **A note:** the proof was weaker than it could be, or a worry was set aside, and every later measurement went on to
  pass: an unchecked contract line says nothing against the product, a design point is about a document, a change
  the suite did not notice may behave the same, a problem the suite was locked with was followed by a green suite.

- **A cut:** a criterion shipped deferred, unproven by the suite: stated to the reader as a scope cut (LR.21).
- **A known defect:** a major finding of the code review run after a sprint was accepted at an escalation, still open
  after its one fix pass (PQ.4), a review finding raised at a gating severity still open at release (LF.2153), or a
  release check replayed on the stored runs as predicting a lost test no better than chance - the interface contract
  not kept, the README's start line failing as written (LF.2203): the product is delivered with known defects, not
  plain delivered, each named to the reader.
- **A failing unit test:** one of the product's own unit tests that fails on the product as it ships, set aside or not,
  after its one fix (`app.graph.unit_test_one_fix`): a known defect, named first (LF.2589).
- **A unit shortfall:** the product's own unit test files that did not compile, or none collected, at release (LF.2153):
  a note, read as "delivered with cuts", never plain delivered.

Only the kinds listed here are notes or cuts; **a gap of any other kind blocks**, a new one included, because a false "not
deliverable" costs a reader a look and a false "deliverable" costs them a product that does not work. The split
changes what the verdict says and nothing the release checks or holds back. Notes stay in every record of the run.
"""
from __future__ import annotations

import re

#: The start of a gap saying a design review finding has a decision. It is not left open.
SETTLED_DESIGN_FINDING = "Design review finding settled by "

#: The start of a sentence said of an earlier product than the one that ships, and not shown again on this one
#: (`app.graph.said_earlier`, LF.2586): printed for the reader, and it cannot change the verdict.
SAID_EARLIER = "Said earlier, not checked again"
#: The same for a finding that a command fails, once that command was run on the product as it ships and passed
#: (`app.graph.measured_again`, LF.2614).
ANSWERED_BY_A_RUN = "Said earlier, answered by a run since"
#: What either kind of line starts with.
OF_AN_EARLIER_PRODUCT = (SAID_EARLIER, ANSWERED_BY_A_RUN)

#: The start of a known issue for a code review's major finding still open after a sprint accepted at an escalation
#: had its one fix pass (PQ.4, `app.graph.review_after_escalation`), and of one that fix pass changed the code for.
OPEN_REVIEW_FINDING = "A code review's major finding is still open after the escalation:"
REVIEW_FINDING_GIVEN_A_FIX = "A code review's major finding had one fix pass after the escalation, not reviewed again:"
#: The start of a note for a code review's major finding after an escalation that is in one of the product's own test
#: files (LF.1645): about the suite's strength, not the product; the suite measured at release says whether it works.
REVIEW_FINDING_ON_TESTS = "A code review's major finding after the escalation is about the product's own tests:"
_AT_AN_ESCALATION = r"(?:An escalation left this open(?: \(DR-\d+\))?: )?"
#: A review finding raised at a gating severity and still open at release, filtered below it or accepted past (LF.2153):
#: measured on one release, the milestone review's major finding that the page's unit tests never ran was raised twice,
#: filtered to minor, and the run read "delivered".
_GATING_FINDING_OPEN = (r"A review finding filtered below its severity is still open at release",
                        r"A review finding of a gating severity is still open at release")
#: Release checks whose failures, replayed on every stored run (`scripts/loop/gate_replay.py`, 2026-12-13), lost a
#: hidden or quality test no more often than any run, while blocking many that lost nothing (LF.2203): named to the
#: reader as known defects, never plain "delivered", and no longer "not deliverable".
#:   check (sole block of the run)                     all records: sole, lost   since 12-01   base rate
#:   the product does not keep its interface contract          78, 16 (21%)    11, 1 (9%)    17% / 14%
#:   the stranger replay's README start line fails             14, 3 (21%)     14, 3 (21%)   17% / 14%
#: A harness probe that still finds a defect (65% lost) keeps blocking. Of the stranger replay's gaps only those about
#: reading the README are here: the line it names that starts the product fails as written before the product answers
#: (a `cd`, a path, a value it never says how to set, a script that is not there), or it names no such line. The
#: release's own start and locked suite have already run the product; the README is what disagrees. Those that say the
#: product itself fails keep blocking: its install fails on a fresh checkout of what ships, the product the README
#: started answers with an error, or the CI file's test command fails.
_INTERFACE_CONTRACT_NOT_KEPT = r"At release the product does not keep its interface contract: "
_README_START_NOT_READ = (
    re.escape("At release the stranger replay fails: the README start line fails as written: ")
    + r"(?!.*\(only `PORT` set[^)]*\) - `[^`]*` answered \d{3}\b)",
    re.escape("At release the stranger replay fails: the README names no line that starts the product"),
)
#: The final check of the last sprint against the operator's own brief, where a model reads the brief's words against the
#: product's and names a requirement it finds unbuilt. Replayed on stored runs (gate replay, 2026-12-16): where it was
#: the only gap that blocked, 1 of 9 runs lost a hidden or quality test (11%, against a base rate of 17%), and the three
#: runs it held in the last two batches lost nothing - the product used a word the specification did not (`Remove` for
#: `delete`). A check that predicts a lost test no more often than chance is named to the reader, not a block.
_BRIEF_REQUIREMENT_NEVER_BUILT = r"The last sprint was accepted, but the brief has a requirement this run never built"
#: A text the specification fixes for a named control, which the page shows without its words (LF.2471): a person sees it.
_A_FIXED_TEXT_NOT_SHOWN = re.escape("At release the page does not show a text the specification fixes:")
#: The product counted at release against a limit the brief states (`app.analysis.size_limit_at_release`, M2.28).
_OVER_THE_BRIEF_S_SIZE = r"At release the product is over the brief's limit on its size: "
#: The product's own unit tests failing on the product as it ships, set aside, marked skipped or not, after their one fix
#: (LF.2589). In November a failing unit test lost a hidden test no more often than any run did and was a cut. Replayed
#: over 156 runs in January: 4 of the 12 that shipped one truly failing lost a hidden test, 11 of the other 144.
_A_FAILING_UNIT_TEST = re.compile(r"\d+ unit test\(s\) were set aside, not raised as defects:|"
                                  r"\d+ of the project's own unit tests still fail and ship failing")
_KNOWN_DEFECT = re.compile(_A_FAILING_UNIT_TEST.pattern + "|" + _AT_AN_ESCALATION + re.escape(OPEN_REVIEW_FINDING) + "|" + "|".join(_GATING_FINDING_OPEN)
                           + "|" + _INTERFACE_CONTRACT_NOT_KEPT + "|" + "|".join(_README_START_NOT_READ)
                           + "|" + _AT_AN_ESCALATION + _BRIEF_REQUIREMENT_NEVER_BUILT
                           + "|" + _A_FIXED_TEXT_NOT_SHOWN + "|" + _OVER_THE_BRIEF_S_SIZE, re.S)
#: The product's own unit tests short of a full run at release (LF.2153): not compiling, or none collected while test
#: files exist. Each is a note - none predicted a lost hidden test - but a run
#: whose unit tests did not all run and pass is not plainly delivered: it reads "delivered with cuts".
_UNIT_SHORTFALL = re.compile("|".join((
    r"\d+ unit test file\(s\) did not compile and were set aside at release",
    r"The product ships no unit tests: its unit test command ran none",
)))

#: Severity a milestone review gives a defect it says must not ship.
_BLOCKING_FINDING = re.compile(r"\[blocking\]", re.IGNORECASE)
_A_MILESTONE_RISK = "A milestone review's findings were recorded as risks"

_NOTES = re.compile(
    "|".join((
        # About the suite's own strength or history. The suite ran again at release and passed.
        r"\d+ locked test\(s\) were reclassified under dispute",  # a criterion left with no test is deferred, and blocks
        r"The suite was locked with this still open:",
        re.escape(SAID_EARLIER) + r"\b",
        re.escape(ANSWERED_BY_A_RUN) + r"\b",
        r"The locked suite did not notice the product changed:",
        r"No test holds the product to a behaviour a deliberate change showed:",
        # A locked test a dispute ruled wrong, left out of the CI file or still in it (LF.2108): about the test, not
        # the product; its criterion is named as a cut.
        r"The CI file leaves out the locked test\(s\) a dispute ruled wrong:",
        r"The CI file still runs the locked test\(s\) a dispute ruled wrong:",
        # What was not checked: no reading against the product.
        r"\d+ line\(s\) of the interface contract were not checked at release",
        r"\d+ write line\(s\) of the interface contract were not asked with an unparsable body",
        # A call line the product failed where the locked suite, passing in full, is silent, and a judgement against
        # the brief backed the product (`contract_example_judged`): the specification's example is what was wrong.
        r"The specification's example .* disagrees with the brief; the product follows the brief",
        # A product that reads text files the byte-order-mark probe could not ask (LF.2085): named, not held against it.
        r"Not checked whether the product reads a text file that begins with a byte order mark:",
        # A fresh install the replay's own network stopped (LF.2394): the replay's limit, and the start was replayed in
        # the workspace instead.
        r"Not checked whether the product installs on a fresh checkout of what ships:",
        r"The product ships no unit tests:",
        # Unit tests that kept failing beside a green locked suite, set aside and named (B6).
        r"\d+ unit test\(s\) were set aside, not raised as defects:",
        # A unit test corrected at release, not the product (LF.2588): the reader is told which.
        r"A unit test was changed at release, not the product:",
        # Those tests leave data in the product's own folder a second run fails on (LF.2022): the step a stranger's
        # fresh checkout runs passed without it; the reader is told what failed on it.
        r"The project's unit tests leave data behind:",
        # Unit test files that did not compile, set aside by name at release so the rest could run (OR.16): before,
        # the same run shipped as "N of the project's own unit tests still fail", a note below.
        r"\d+ unit test file\(s\) did not compile and were set aside at release",
        r"No review read the product's code:",
        # About the documents the product was built from, not the product.
        r"The plan was dispatched with this noted against it:",
        # A reviewer's gating finding about the suite or the specification no check confirmed (L6).
        r"Review note, not confirmed \(",
        # A review finding still open at release that a filter moved below its severity, one of a gating severity the
        # sprint was accepted past, or one that says stored data is lost but was never of a gating severity (`app.graph.open_findings_at_release`): named with the severity it was
        # raised at. One that says the product destroys stored data and was ever gating is not listed here: it blocks.
        r"A review finding filtered below its severity is still open at release",
        r"A review finding of a gating severity is still open at release",
        r"A review finding says the product loses stored data, still open at release",
        r"(An escalation left this open(?: \(DR-\d+\))?: )?" + re.escape(SETTLED_DESIGN_FINDING),
        r"An escalation left this open(?: \(DR-\d+\))?: Design review left open:",
        r"An escalation left this open(?: \(DR-\d+\))?: The sprint plan is ",
        # A major review finding the one fix pass after an escalation changed the code for (PQ.4): no review read it
        # again, so the reader is told, and the suite measured at release says whether the product works.
        _AT_AN_ESCALATION + re.escape(REVIEW_FINDING_GIVEN_A_FIX),
        # One in the product's own test files (LF.1645): measured on its first live review, such a finding about a
        # unit test file's strength made a product whose hidden tests all passed "delivered with known defects".
        _AT_AN_ESCALATION + re.escape(REVIEW_FINDING_ON_TESTS),
        # A sprint accepted unfinished whose tests the locked suite passes in full at release (LR.21).
        r"An escalation left this open(?: \(DR-\d+\))?: every locked test (?:of the criteria not deferred )?passes at release"
        r"(?: \(\d+ of a deferred criterion fails?\))?: ",
        # Worth knowing about what ships beside the product, or who judged it.
        r"Code the product does not run:",
        # Another product's scaffold taken out before the suite measured the product as it ships (LF.2151).
        r"Taken out at release, another product's scaffold the product does not use:",
        # The project's own start file given the packs' defaults at release, or named as not a shell script (LF.2128):
        # the stranger replay, after it, measures whether the product starts.
        re.escape("At release `start.sh` was given the defaults the packs' start files have:"),
        re.escape("At release `start.sh` was not given a default, as it is not a shell script:"),
        # A service given the start file it lacked (LF.2255): the stranger replay, after it, starts the product with it.
        re.escape("At release the service was given the `start.sh` every service the harness builds starts with:"),
        r"The product serves through a development server:",
        r"AC-\d+ was deferred during the run; its own locked tests pass at release:",
        r"CR-\d+ was deferred during the run; its own locked tests pass at release:",
        # How the product starts, proven by the harness's own start at a green suite run (Fable review B4): no cut.
        r"(?:AC|CR)-\d+ is proven by the harness's own start:",
        r"Ships \d+ dependenc(y|ies) under a strong-copyleft licence",
        # What the stack facts hold against what ships (HK.1): the suite that passed at release ran on it.
        r"A dependency its registry marks withdrawn ships:",
        r"A resolved package needs a newer toolchain than the one here:",
        # A database the brief names with no driver in the dependency files (LF.2134): the release's start check
        # measures whether the product starts and talks to its store; this tells the reader why it may not.
        r"A database the brief names has no driver in the project's dependency files:",
        # Advisories and support dates (HK.6, `app.stacks.advisories`): a package for development only does not ship;
        # a support window and a check that could not be made are for the reader. A shipped advisory blocks.
        r"A development-only dependency has a known advisory; it does not ship:",
        r"What the product runs on is past its end of support:",
        r"Advisories for what ships are not known:",
        r"The judgement model .* could not be built ",
        # What the intake assumed where the brief does not say (deep review C8): the reader is told, nothing failed.
        r"Assumed at intake where the brief does not say:",
        # A specialist's adopted item still not built after its one send-back (SP.1): the specification's promise is
        # stated unkept, but a specialist's reading of the code is no measure that the product fails - the suite,
        # measured at release, is. Not yet calibrated on the hidden tests; a note until it is.
        r"Adopted specialist advice still not built after its one send-back",
        # A rule the brief states, tried at release on an input the harness chose (a class member, a body it filled;
        # launch plan L7, `app.acceptance.brief_checks`): named for the reader, not yet calibrated on the hidden tests.
        # Where the brief's own example is contradicted ("Brief check: ...") the gap blocks.
        r"Brief check, noted: ",
        # Calibrated on the hidden and quality tests (deep review 2026-11-18, item B4): 427 scored runs, 92 of them
        # (22%) lost a hidden or quality test, and a "not deliverable" verdict lost no more often than "delivered"
        # (39 of 181 against 53 of 246). Each kind of gap that blocked, the runs it was in, and how many lost one:
        #   kind                                                   runs  lost
        #   An escalation left a sprint open (re-planned, or its     105    18   (17%)  -> a note
        #     suite still failing), the locked suite green later
        #   An escalation left a brief requirement unbuilt            2     0          blocks (too few)
        #   N of the project's own unit tests still fail             94    22   (23%)  -> a note
        #   At release the product does not keep its contract        63    14   (22%; 5 of 9 with quality tests)
        #     blocked; a known defect since LF.2203 (`_KNOWN_DEFECT`), replayed on 766 runs
        #   At release, reading the files still finds               19     4   (21%)  -> a note
        #   A milestone review's [blocking] finding as a risk        12     4   (33%)  blocks
        #   The project setup was never proven                       10     4   (40%)  blocks
        #   The product changed at release, the suite failed          3     1          blocks
        #   N write lines were not sent creates at once               1     0          -> a note (what went unasked)
        # A kind seen in 15 runs or more that lost no more often than all runs did predicts nothing and is a note; a
        # kind seen too seldom to say keeps blocking. A loss the verdict did not foresee is the probes' to find.
        r"An escalation left this open(?: \(DR-\d+\))?: (?:Sprint ['\"]|The sprint's own test suite was still failing)",
        r"\d+ of the project's own unit tests still fail and ship failing",
        r"At release, reading the files still finds:",
        r"\d+ write line\(s\) of the interface contract were not sent \d+ creates at once",
    ))
)


#: A criterion the release ships without proof, stated: a scope cut the reader is told about, not a sign the product
#: fails. Measured over the last 150 scored runs (LR.22): 29 runs shipped one or more deferred criteria, and none of
#: them lost a hidden test, while every one was marked non-deliverable beside runs that did lose one.
_CUTS = re.compile(r"(?:AC|CR)-\d+ ships deferred, unproven by the suite:")

#: The things a finished run can say about its product (LR.21; known defects PQ.4).
DELIVERED, DELIVERED_WITH_CUTS, NOT_DELIVERABLE = "delivered", "delivered_with_cuts", "not_deliverable"
DELIVERED_WITH_KNOWN_DEFECTS = "delivered_with_known_defects"
#: A failed run stopped at its whole-run budget before another sprint started (launch plan L3, `app.graph.run_fit`):
#: not deliverable as a whole, what its accepted sprints proved delivered in part.
NOT_DELIVERABLE_BUDGET = "not_deliverable_budget"


def is_a_cut(gap: str) -> bool:
    """Whether this gap is a stated scope cut: a criterion shipped deferred, unproven by the suite."""
    return _CUTS.match(str(gap).lstrip()) is not None


def is_a_known_defect(gap: str) -> bool:
    """Whether this gap is a code review's major finding still open after an escalation's one fix pass (PQ.4), a gating
    review finding still open at release (LF.2153), or a release check calibrated as a known defect (LF.2203): the
    interface contract not kept, or the README's start line not starting the product as written."""
    return _KNOWN_DEFECT.match(str(gap).lstrip()) is not None


def is_a_failing_unit_test(gap: str) -> bool:
    """Whether this gap names unit tests that fail on the product as it ships, set aside or not (LF.2589)."""
    return _A_FAILING_UNIT_TEST.match(str(gap).lstrip()) is not None


def is_a_unit_shortfall(gap: str) -> bool:
    """Whether this gap says the product's own unit tests did not all run and pass at release (LF.2153)."""
    return _UNIT_SHORTFALL.match(str(gap).lstrip()) is not None


def verdict(gaps: list[str] | None) -> str:
    """What a finished run's gaps say about its product: not deliverable, delivered with known defects, delivered with
    cuts, or delivered. A gating review finding still open is a known defect, and unit tests short of a full run are a
    cut: neither ships as plain "delivered" (LF.2153)."""
    texts = [str(gap) for gap in gaps or []]
    if any(is_blocking(gap) for gap in texts):
        return NOT_DELIVERABLE
    if any(is_a_known_defect(gap) for gap in texts):
        return DELIVERED_WITH_KNOWN_DEFECTS
    return DELIVERED_WITH_CUTS if any(is_a_cut(gap) or is_a_unit_shortfall(gap) for gap in texts) else DELIVERED


#: The gaps that block: each is the finding of the harness running the product, or of a tool that read what ships,
#: not of a check reading prose against prose. Every other gap - a kind no rule here names, a new check's first
#: wording included - is a note shown to the reader and blocks nothing (Fable review 2026-12-16, C1; the owner's
#: 12-13 decision: default-allow, blockers by evidence). Before, "every other text blocks, a new one included", so each
#: new check or rewording blocked right products until a pattern was added: twelve fixes in four days.
_BLOCKS = re.compile(_AT_AN_ESCALATION + "(?:" + "|".join((
    # The product answered a request wrongly, or failed one it should have refused (the harness's own probes).
    r"At release a harness probe still finds",
    # Its install, its CI file's test command, or the product its README started failed when a stranger ran them.
    r"At release the stranger replay fails:",
    # The locked suite failed again on the product as it ships.
    r"The product changed at release, after the suite last measured it, and the suite run again failed",
    # The setup the suite stands on was never proven to run.
    r"The project setup was never proven:",
    # A dependency that ships has a published advisory.
    r"A dependency that ships has a known advisory:",
    # A review finding that the product destroys stored data, backed by a failing behaviour.
    r"A review finding that the product destroys stored data is still open at release",
    # The brief's own example, tried against the product (the request is sent, not read).
    r"Brief check: ",
    # An example written from the brief alone and confirmed by a second blind reading, run against the product
    # (`acceptance.brief_examples`, only with BRIEF_ONLY_EXAMPLES_AT_RELEASE on).
    r"An example the brief states fails at release",
    # No suite stood behind the sprints, the release's own files could not be added, or the last sprint's suite still
    # said the product is not ready: the product is unproven or not complete.
    r"No acceptance suite was locked",
    r"Adding the release files failed",
    r"The product is not ready to release",
    # A test the harness locked that no product can satisfy as the brief is written (a step the brief never names), and
    # a product that needs the harness's own folder to build: each kept as a block when the default flipped.
    r"The locked suite holds a control the brief names to a step the brief never names",
    r"The locked suite moves a thing the brief lets move freely through one stepping control",
    r"The product depends on the harness's own folder",
    # A credential written into the product's own files, found by a scan of what ships.
    r"`[^`]+` line \d+ holds [^:]+: a credential must come from the environment",
)) + ")")


def is_blocking(gap: str) -> bool:
    """Whether this gap means the product may not work: one of `_BLOCKS` (the harness ran the product, or a tool read
    what ships, and it failed), or a milestone review's [blocking] finding recorded as a risk. Any other gap, a scope
    cut or a known defect included, is named to the reader and blocks nothing."""
    text = str(gap).lstrip()
    if is_a_cut(text) or is_a_known_defect(text):
        return False
    if text.startswith(_A_MILESTONE_RISK):
        return bool(_BLOCKING_FINDING.search(text))
    return _NOTES.match(text) is None and _BLOCKS.match(text) is not None


def split(gaps: list[str] | None) -> tuple[list[str], list[str]]:
    """(the gaps that block, the notes), each in the order given; none is lost."""
    texts = [str(gap) for gap in gaps or []]
    return [gap for gap in texts if is_blocking(gap)], [gap for gap in texts if not is_blocking(gap)]


__all__ = ["DELIVERED", "DELIVERED_WITH_CUTS", "DELIVERED_WITH_KNOWN_DEFECTS", "NOT_DELIVERABLE", "OPEN_REVIEW_FINDING",
           "REVIEW_FINDING_GIVEN_A_FIX", "REVIEW_FINDING_ON_TESTS", "SAID_EARLIER", "SETTLED_DESIGN_FINDING", "is_a_cut", "is_a_failing_unit_test",
           "is_a_known_defect",
           "is_a_unit_shortfall", "is_blocking", "split",
           "verdict"]
