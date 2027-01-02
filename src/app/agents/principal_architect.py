"""Principal Architect Deep Agent (Step 4.2).

This role worker consumes the approved product intake and the approved
tools-and-models comparison, then produces a technical specification plus
architecture decision records (ADRs). It defines component boundaries, data
flows, and acceptance criteria, and records the rationale behind every
material decision so a later reviewer or specialist does not have to guess why
a choice was made.
"""

from __future__ import annotations

import re

import logging
import os
from pathlib import Path
from typing import Annotated, Any

from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.checkpoint.base import BaseCheckpointSaver
from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field

from app.acceptance.case_names import with_test_names_as_identifiers
from app.acceptance.contract_lines import ContractEntry, rendered

from app.agents.brief_over_spec import WHAT_THE_BRIEF_STATES
from app.agents.brief_read_as_written import EXAMPLES_OPEN_A_LIST, NAMES_IN_ORDER, PAST_A_LIMIT_OF_YOUR_OWN
from app.agents.scope_discipline import SCOPE_DISCIPLINE
from app.agents.project_layout import PROJECT_LAYOUT
from app.agents.testability import TESTABILITY_RULE
from app.agents.testing_dependency_rule import RULE_FOR_DESIGNERS
from app.agents.normal_form import A_GROUP_IN_ITS_NORMAL_FORM
from app.agents.project_layout import PLANNED_PROJECT_DIRECTORY
from app.agents.structured_response import STRUCTURED_RESPONSE_RULE
from app.agents.role_agent import create_role_agent
from app.tools.docs import docs_tools
from app.tools.web_search import web_tools
from app.tools.mcp_tools import tools_for as mcp_tools_for
from app.tools.package_registry import lookup_tools
from app.stacks.database_driver import BUILT_THOUGH_NOT_TESTED_HERE
from app.state import RepositoryContext

logger = logging.getLogger(__name__)

_STAGE = "architecture"
_NAME = "principal_architect"


class ArchitectureDecisionRecord(BaseModel):
    """One durable architecture decision, in the classic ADR shape.

    Capturing alternatives and trade-offs (not just the final decision) is
    what makes an ADR useful later: a reviewer or future maintainer can see
    why the road not taken was rejected, instead of only seeing the outcome.
    """

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., description="Short, specific name for the decision.")
    context: str = Field(..., description="The situation and constraints that made a decision necessary.")
    alternatives: list[str] = Field(default_factory=list, description="Other options that were considered.")
    decision: str = Field(..., description="The option that was chosen.")
    rationale: str = Field(..., description="Why this option was chosen over the alternatives.")
    trade_offs: list[str] = Field(default_factory=list, description="Known downsides accepted with this decision.")
    consequences: list[str] = Field(
        default_factory=list, description="Follow-on effects this decision has on other parts of the system."
    )
    validation_evidence: str = Field(
        default="", description="Evidence (tests, benchmarks, prior art) supporting this decision, if any."
    )


#: A testing entry that needs a person, or a check that cannot fail.
_NEEDS_A_PERSON = re.compile(
    r"\bmanual(?:ly)?\b[^.;]*\b(?:test|verif|check|inspect|review)"
    r"|\bvisual(?:ly)?\s+(?:inspect|check|verif)"
    r"|\bby hand\b|\beyeball"
    r"|console\.assert|\bconsole\s+assert",
    re.I,
)
#: The entry rules such checks out - before naming them ("no manual steps") or
#: after ("manual testing is refused", "manual and visual checks are excluded").
#: Only the first was recognised once: on one run an entry reading "Manual
#: testing alone is refused - no human runs tests here" was sent back as a
#: plan for manual testing, twice, and the third answer came back with two
#: required sections empty.
_NEGATED = re.compile(
    r"\b(?:no|not|never|without|instead of|rather than|replac\w*|avoid\w*|eliminat\w*)\b"
    r"[^.;]{0,20}\b(?:manual|visual|by hand|console)"
    r"|\b(?:manual|visual|by hand|console)\w*\b[^.;]{0,60}?\b(?:is|are|be|been|get|gets)\s+"
    r"(?:\w+\s+)?(?:refus\w*|exclud\w*|forbid\w*|prohibit\w*|disallow\w*|reject\w*|ruled out|"
    r"banned|not\s+(?:used|allowed|permitted|valid|possible|planned|relied))"
    r"|\b(?:manual|visual|by hand|console)\w*\b[^.;]{0,60}?\b(?:never|not)\s+"
    r"(?:used|allowed|permitted|valid|possible|planned|relied|happen\w*|run)\b",
    re.I,
)


def testing_nobody_can_run(specification: Any) -> list[str]:
    """The specification's testing entries that nothing here can carry out.

    There is no person watching the workspace and no display, so a manual or
    visual check never happens, and a `console.assert` exits 0 whatever it finds.
    One run's specification read "No test framework dependencies - use
    console.assert and manual verification"; every test written from it would
    have passed. An entry that rules these out ("no manual steps") is kept.
    """
    found: list[str] = []
    for entry in getattr(specification, "testing", None) or []:
        text = " ".join(str(entry).split())
        if _NEEDS_A_PERSON.search(text) and not _NEGATED.search(text):
            found.append(text)
    return found


def the_sections_a_specification_has(*, reader: str) -> str:
    """The specification's fixed sections, said to whoever is about to ask for,
    or be asked for, one it does not have.

    The specification is a schema, and its sections are that schema's fields.
    Neither side was told. Measured on one run: the reviewer required a
    "ui_design" section, then "code_size_governance", "testing_infrastructure"
    and "deployment_artifacts"; the architect, who cannot add a field, wrote
    what it could into the sections that exist; the reviewer found the named
    sections still missing; and after six revisions of the same four findings
    the run ended without a line of code.

    Read off `TechnicalSpecificationOutput`, so it cannot drift from it.
    """
    names = ", ".join(
        f"`{name}`" for name in TechnicalSpecificationOutput.model_fields
    )
    fixed = (
        "The specification has a fixed set of sections, and no revision can add "
        f"one: {names}.\n"
    )
    if reader == "reviewing":
        return (
            fixed
            + "So do not require a new section by name - it cannot be created, "
            "and the finding would come back unresolved however good the revision "
            "is. Say what is missing and which of those sections it belongs in, "
            "and judge the next revision by whether the content is there, "
            "wherever it was put.\n\n"
        )
    return (
        fixed
        + "Where a required change asks for a new section, put what it asks for "
        "in the existing section it belongs to, in full - the review reads for "
        "the content, not for the heading.\n\n"
    )


#: What a value's type rules out, which the error catalogue lists beside the missing and empty cases (LF.2000-2001).
#: Measured in one release-candidate batch: three products lost an edge the brief only implied - a list or an object
#: taken as a text field, the 31st of a 30-day month taken as a date, and a spreadsheet export's byte order mark kept
#: in its first column's name; no specification had listed any of them.
VALUES_NOT_OF_A_TYPE = (
    "A value's type also rules out values the brief need not name, and each is listed as a failure with the status "
    "or message the product gives: a list or an object where one value is due, a text that is no number where a "
    "number is due, a calendar date that does not exist (the 31st of April) or a text that is no date where a date "
    "is due. A value the brief calls a date is typed as a date in the data contracts, not as free text. Refusing such "
    "a value on a write adds no rule the brief does not state - the field's type states it - so say it is refused, "
    "never that it is accepted, stored as empty text or converted, though the brief states no rule for that field. "
    "A text file the product reads is "
    "read the same whether or not it begins with a byte order mark, as files saved by spreadsheets and many editors "
    "do: the mark is not part of the text."
)


class TechnicalSpecificationOutput(BaseModel):
    """Structured technical specification produced by the Principal Architect.

    Field names mirror the sections the workflow plan requires so a reviewer
    can check completeness mechanically before reading for quality.
    """

    model_config = ConfigDict(extra="forbid")

    product_scope: str = Field(default="", description="What this release covers and explicitly defers.")
    component_boundaries: list[str] = Field(default_factory=list)
    domain_model: list[str] = Field(default_factory=list)
    api_and_event_contracts: list[str] = Field(default_factory=list)
    data_flows: list[str] = Field(default_factory=list)
    security_and_privacy: list[str] = Field(default_factory=list)
    reliability_and_observability: list[str] = Field(default_factory=list)
    testing: list[str] = Field(default_factory=list)
    deployment: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)
    # Optional, like every section here, so a specification written before
    # these existed still loads. Required by `specialist_advice` when advice was
    # given: an interface design for a product with an interface, and one line
    # per advice item.
    interface_design: list[str] = Field(
        default_factory=list,
        description=(
            "For a product a person uses: the layout at a phone's width and a "
            "desktop's, each control's states, the feedback after each action, "
            "accessibility, and the visual style - from the UI/UX advice adopted."
        ),
    )
    # Plan items C and J.3 (owner decision 2026-10-18): the interface as lines
    # the harness can check without a model. Recorded when the acceptance
    # suite is locked and checked at release (`app.acceptance.interface_contract`). The library's call form is not
    # described here, where every product reads it: a library's requests add it (`contract_calls.rule_for`, OR.21).
    # Each entry as fields the harness writes the line from (Fable deep review 2026-12-10, B8: every run shipped lines
    # no reader could check); a line written as text is kept as written (`app.acceptance.contract_lines`).
    interface_contract: Annotated[
        list[str], BeforeValidator(rendered, json_schema_input_type=list[str | ContractEntry])
    ] = Field(
        default_factory=list,
        description=(
            "The product's interface as checkable entries, one object of fields each, from which the harness "
            "writes the line: a route `{\"criterion\": \"AC-3\", \"method\": \"GET\", \"path\": \"/api/orders\", "
            "\"statuses\": [200]}` (the status it answers a bare request with; `condition` says what any other "
            "request is, as `for an id no order has`), a control on a page a visitor opens directly "
            "`{\"criterion\": \"AC-1\", \"page\": \"/login\", \"role\": \"textbox\", \"name\": \"Email\"}` (its ARIA "
            "role and accessible name: the words a person reads or hears, never its HTML id), or a command `{\"criterion\": \"AC-5\", \"command\": \"ledger add 12.50\", "
            "\"exit\": 0}` (`stdout` for text it prints). One route or one control an entry. Use the same paths "
            "and names as the routes, pages and commands above; the acceptance tests and the release check use "
            "exactly these. A library's request names the form its lines take instead, written as text."
        ),
    )
    specialist_advice_decisions: list[str] = Field(
        default_factory=list,
        description=(
            "One line per specialist advice item, starting with its id: adopted and "
            "where, or declined and why."
        ),
    )
    # The detail a builder works from without guessing. A faster, smaller model
    # writes the code from this document (`app.models.roles`): every name,
    # shape, message and step it would otherwise have to invent is here, so
    # two work orders invent nothing differently.
    file_plan: list[str] = Field(
        default_factory=list,
        description=(
            "Every file the product will have, one entry each: its path, its purpose, what it "
            "exports (each name with its parameters and return value) and which files it imports from. "
            "Leave out the acceptance suite's own test files: the harness writes them and chooses their names."
        ),
    )
    function_contracts: list[str] = Field(
        default_factory=list,
        description=(
            "Every public function, method, handler, route and component, one entry each: its "
            "file, exact name and signature (parameters with types, return type), what it does "
            "step by step, what it returns for each kind of input, and each error it raises or "
            "status it answers with, word for word."
        ),
    )
    data_contracts: list[str] = Field(
        default_factory=list,
        description=(
            "Every record, request body, response body, stored file and setting, one entry each: "
            "each field's name, type, whether it is required, its constraints (length, range, "
            "format), its default, and one literal example of the whole shape."
        ),
    )
    error_catalogue: list[str] = Field(
        default_factory=list,
        description=(
            "Every failure a user or caller can cause and every failure of something the product "
            "depends on, one entry each: the condition, the exact message or status the product "
            "gives, and what it leaves unchanged. A value the product requires is refused when it is "
            "empty or only whitespace once trimmed, exactly as when it is missing: list that with the "
            "missing case, for every required text value. " + VALUES_NOT_OF_A_TYPE
        ),
    )
    implementation_order: list[str] = Field(
        default_factory=list,
        description=(
            "The order to build in, one step per entry: the file, exactly what to add to it, and "
            "how to check it works before the next step - a command to run or a test that passes."
        ),
    )
    # A test name is written as an identifier: `test_AC-2_x` becomes `test_AC_2_x` (`case_names`).
    test_cases: Annotated[list[str], AfterValidator(with_test_names_as_identifiers)] = Field(
        default_factory=list,
        description=(
            "For each acceptance criterion, the tests that prove it: each test's name carrying the "
            "criterion id, the data it sets up, its steps, and its exact assertions."
        ),
    )
    configuration: list[str] = Field(
        default_factory=list,
        description=(
            "Every environment variable, port, path, command and dependency (with its version) the "
            "product reads or needs, one entry each, with its default."
        ),
    )
    library_usage: list[str] = Field(
        default_factory=list,
        description=(
            "Every call the product makes into a third-party library or framework, one entry each: "
            "the library and the version it is built against, the exact import statement, and the "
            "exact call with its arguments and what it returns, as that version's documentation "
            "gives it - read, not recalled."
        ),
    )
    decisions: list[ArchitectureDecisionRecord] = Field(
        default_factory=list, description="Every material decision made while producing this specification."
    )


from app.documents import DocumentContent

def _revision_budget() -> int:
    """Characters of the document carried into a revision request.

    Half the initial budget: a revision carries the document *and* the findings
    raised against it, and the findings are the part that must fit beside it.
    """
    from app.agents.context_budget import ContextBudget

    raw = os.environ.get("CTX_REVISION_DOCUMENT_BUDGET", "").strip()
    if raw:
        try:
            return int(raw)
        except ValueError:
            logger.warning("Malformed CTX_REVISION_DOCUMENT_BUDGET=%r; deriving it", raw)
    return ContextBudget.resolve().revision_budget_chars


REVISION_DOCUMENT_BUDGET = _revision_budget()


def _revision_specification_budget() -> int:
    """Characters of the previous specification carried into a revision request.

    The previous specification is already stored in project memory and written
    to `docs/technical_specification.md`. Dumping an enormous (e.g. 150k+ char)
    document verbatim leaves no room for the model to generate the revision.
    """
    raw = os.environ.get("CTX_REVISION_SPECIFICATION_BUDGET", "25000").strip()
    if raw:
        try:
            return int(raw)
        except ValueError:
            logger.warning("Malformed CTX_REVISION_SPECIFICATION_BUDGET=%r; using default 25000", raw)
    return 25_000


REVISION_SPECIFICATION_BUDGET = _revision_specification_budget()


def _specification_excerpt(text: str, budget: int) -> str:
    """The previous specification, trimmed to a budget if overly large."""
    if budget <= 0 or len(text) <= budget:
        return text
    # Every section in part, so a section the review names is never the cut tail.
    from app.agents.text_budget import _every_section_in_part

    shared = _every_section_in_part(text, budget, "the previous specification")
    if shared is not None:
        return shared + (" The full document is recorded in project memory at "
                         "`docs/technical_specification.md`. Only return the sections you are revising.")
    return (
        text[:budget]
        + f"\n\n[Excerpt: {len(text):,} characters of the previous specification were trimmed to "
        f"{budget:,} for this revision. The full document is recorded in project memory at "
        "`docs/technical_specification.md`. Only return the sections you are revising.]"
    )
"""Characters of the original upload to carry into a *revision* request.

A revision is a targeted edit, not a fresh reading of the brief. It already
carries the previous specification, the approved intake (which is the product
manager's distillation of these very documents) and the reviewer's findings, so
re-sending the whole corpus mostly displaces the parts the architect needs.

Measured on a real run: the uploaded documents were 96% of a ~35k-token first
request and 90% of a ~38k-token revision. The architect responded with a
structured specification whose sections were empty even though it had written a
complete 215-line document to disk - the signature of a structured output
generated with almost no room left.

Reduced from 20,000 because revisions are iterative refinements — the architect
already has the full spec and knows what to change. The intake document is the
authoritative source of truth; the raw uploaded docs are only needed for edge
cases the PM distillation might have missed.
"""

def _initial_document_budget() -> int:
    """Parse CTX_ARCHITECT_DOCUMENT_BUDGET without ever crashing the import.

    A malformed value (e.g. "40k") must degrade to the default, not take the
    whole app down at startup - the same never-raise convention as
    `ContextPolicy.from_environment`.
    """
    from app.agents.context_budget import ContextBudget

    raw = os.environ.get(
        "CTX_ARCHITECT_DOCUMENT_BUDGET",
        str(ContextBudget.resolve().document_budget_chars),
    )
    try:
        return int(raw)
    except ValueError:
        logger.warning(
            "Malformed CTX_ARCHITECT_DOCUMENT_BUDGET=%r; using default 8000", raw
        )
        return 8_000


INITIAL_DOCUMENT_BUDGET = _initial_document_budget()
"""Characters of the original upload to carry into the *first* request.

Measured on a real run: seven documents totalling 135,821 characters made the
architect's first request ~35,200 tokens, of which 96% was those documents -
sitting beside `product_intake`, which is the product manager's distillation of
the same material. The structured response came back with required sections
empty, the signature of a model with almost no room left to answer in.

Reduced from 40,000 to 8,000 because:
- The product intake is already the distilled version of these documents.
- A small budget forces the architect to rely on the intake rather than trying
  to re-read raw docs it doesn't have room for.
- The architect can request specific document excerpts if needed (via tool call).

Set to 0 to send everything (not recommended for large inputs).
"""


def _document_excerpt(document: DocumentContent, budget: int) -> str:
    """The document text, trimmed to a budget with the trim made visible."""
    text = document.text
    if len(text) <= budget:
        return text
    return (
        text[:budget]
        + f"\n\n[Excerpt: {len(text):,} characters of source documents were trimmed to "
        f"{budget:,} for this revision. The approved product intake above is the "
        "complete distillation of them; ask for a specific document if you need more.]"
    )


def _the_briefs_own_constraints(document: Any) -> str:
    """The brief's constraints as a block, or "". Never raises.

    `app.agents.brief_constraints` already does this for the stage that picks
    the stack and the one that reviews the specification. The stage that
    *writes* the specification had the whole document and not the constraints
    pulled out of it, and wrote a forbidden dependency into the design three
    times across the stored runs.
    """
    try:
        from app.agents.brief_constraints import constraints_note

        return constraints_note(getattr(document, "text", "") or "", reader="choosing")
    except Exception:  # noqa: BLE001 - an architect without this still writes
        return ""


#: Told to the architect where the brief gives a result for an empty or whitespace-only input (LF.2295): the
#: `error_catalogue` description states the harness's rule on required values, and the brief is the standard over it.
#: Measured on one run: a string library's brief gave the result of a call on empty text, the specification refused
#: empty text in every function as that description says, and the product failed the hidden tests of the brief's own
#: example.
THE_BRIEF_GIVES_BLANK_RESULTS = (
    "--- The brief gives results for empty or whitespace-only input ---\n"
    "The brief itself says what these calls give: {calls}. The brief is the standard: for this product the rule in the "
    "`error_catalogue` description - a value the product requires is refused when it is empty or only whitespace - "
    "does not hold. Each input the brief gives a result for is accepted and gives that result, in every section, "
    "example and test; an empty or whitespace-only value is refused only where the brief itself refuses it.\n\n"
)


def blank_results_note(brief: str) -> str:
    """`THE_BRIEF_GIVES_BLANK_RESULTS` with the brief's calls, or "" when the brief gives no result for a blank
    input. Told to the architect and to every call that writes or settles its sections. Never raises."""
    try:
        from app.graph.specification_consistency import blank_results_the_brief_gives

        calls = blank_results_the_brief_gives(brief)
        return THE_BRIEF_GIVES_BLANK_RESULTS.format(calls="; ".join(f"`{call}`" for call in calls[:6])) if calls else ""
    except Exception:  # noqa: BLE001 - an architect without this still writes
        return ""


def _the_specialists_advice(advice: dict[str, list[str]] | None) -> str:
    """The specialists' numbered advice and what to do with it, or "". See `app.agents.specialist_advice`."""
    from app.agents.specialist_advice import advice_block

    return advice_block(advice)


def build_architecture_request(
    product_intake_text: str,
    tools_and_models_text: str,
    stack_selection_text: str,
    repository: RepositoryContext,
    document: DocumentContent,
    advice: dict[str, list[str]] | None = None,
) -> dict[str, list[dict[str, str]]]:
    """Build the Deep Agent input from the approved intake, tools/models plan, and repo context."""
    brief = (
        # Deliberately not the repository's absolute path. That is the HOST's
        # path; inside the agent the workspace is rooted at "/". Quoting it here
        # and then telling the agent never to use it does not work - measured on
        # one run, agents retried `ls` against that exact string four times
        # in a row, and fed it to shell commands, every attempt failing with
        # path_not_found. The reliable fix is not to show it.
        f"Repository: branch {repository.branch}, commit {repository.commit}\n"
        f"The workspace is rooted at '/'; all paths you use are relative to it.\n\n"
        # The brief's own constraints, quoted, before anything derived from
        # them. The whole document appears below and that was not enough: one
        # run's specification said "Backend: Express server" with the
        # brief in front of it, and two runs wrote "Use
        # Node's built-in test runner with jsdom for DOM simulation" into a
        # specification for a brief reading "No external dependencies beyond
        # basic HTML/CSS/JS". The specialists that installed jsdom were
        # building to spec; this is where that choice is made.
        + _the_briefs_own_constraints(document)
        + blank_results_note(getattr(document, "text", "") or "")
        + f"--- Approved product intake (/docs/product_intake.md) ---\n{product_intake_text}\n\n"
        f"--- Approved tools and models plan (/docs/tools_and_models.md) ---\n{tools_and_models_text}\n\n"
        f"--- Approved stack selection (/docs/technology_stack.md) ---\n{stack_selection_text}\n\n"
        + _the_specialists_advice(advice)
        + f"--- Original uploaded documents ---\n"
        f"{_document_excerpt(document, INITIAL_DOCUMENT_BUDGET) if INITIAL_DOCUMENT_BUDGET else document.text}\n\n"
        + PLANNED_PROJECT_DIRECTORY
    )
    return {"messages": [{"role": "user", "content": brief}]}


def build_architecture_revision_request(
    previous_specification_text: str,
    required_changes: list[str],
    product_intake_text: str,
    tools_and_models_text: str,
    stack_selection_text: str,
    repository: RepositoryContext,
    document: DocumentContent,
    advice: dict[str, list[str]] | None = None,
) -> dict[str, list[dict[str, str]]]:
    """Build the input that sends a rejected specification back for a new revision.

    Step 4.3 requires the controller to route rejected architecture back to the
    Principal Architect. Routing alone is not enough: re-sending the *original*
    brief would make the architect redo the same work with no idea what was
    wrong, and it would very likely reproduce the same rejected specification.
    This request instead carries the previous specification plus the concrete
    required changes, so the architect can make a targeted revision.

    Args:
        previous_specification_text: the rejected specification, serialized.
        required_changes: one line per thing that must change. Sources are the
            Senior Architect Reviewer's findings (severity, description, and
            required remediation) and, when optional user review is enabled,
            the human reviewer's comments.

    Returns:
        A Deep Agent input dict in the same `{"messages": [...]}` shape as
        `build_architecture_request`, so the caller invokes it identically.
    """
    changes_text = "\n".join(f"- {change}" for change in required_changes)
    brief = (
        # Deliberately not the repository's absolute path. That is the HOST's
        # path; inside the agent the workspace is rooted at "/". Quoting it here
        # and then telling the agent never to use it does not work - measured on
        # one run, agents retried `ls` against that exact string four times
        # in a row, and fed it to shell commands, every attempt failing with
        # path_not_found. The reliable fix is not to show it.
        f"Repository: branch {repository.branch}, commit {repository.commit}\n"
        f"The workspace is rooted at '/'; all paths you use are relative to it.\n\n"
        # The brief's own constraints, quoted, before anything derived from
        # them. The whole document appears below and that was not enough: one
        # run's specification said "Backend: Express server" with the
        # brief in front of it, and two runs wrote "Use
        # Node's built-in test runner with jsdom for DOM simulation" into a
        # specification for a brief reading "No external dependencies beyond
        # basic HTML/CSS/JS". The specialists that installed jsdom were
        # building to spec; this is where that choice is made.
        + _the_briefs_own_constraints(document)
        + blank_results_note(getattr(document, "text", "") or "")
        + f"--- Approved product intake (/docs/product_intake.md) ---\n{product_intake_text}\n\n"
        f"--- Approved tools and models plan (/docs/tools_and_models.md) ---\n{tools_and_models_text}\n\n"
        f"--- Approved stack selection (/docs/technology_stack.md) ---\n{stack_selection_text}\n\n"
        + _the_specialists_advice(advice)
        + f"--- Original uploaded documents (excerpt) ---\n"
        f"{_document_excerpt(document, REVISION_DOCUMENT_BUDGET)}\n\n"
        "Your previous technical specification was NOT accepted. Produce a new "
        "revision that resolves every required change listed below.\n\n"
        f"--- Your previous specification ---\n{_specification_excerpt(previous_specification_text, REVISION_SPECIFICATION_BUDGET)}\n\n"
        f"--- Required changes ---\n{changes_text}\n\n"
        + the_sections_a_specification_has(reader="revising")
        + "Send only the sections you change, each one complete: a section you "
        "leave out of your answer is kept exactly as it is in your previous "
        "specification above, so there is no need to write the others again. "
        "Address every item explicitly. Do not silently drop specification "
        "content or ADRs that were not flagged, and do not add scope that was "
        "not asked for: a revision resolves the listed findings and changes "
        "nothing else. New sections, new features and new behaviours added "
        "here arrive unreviewed and under-specified, and the next review finds "
        "them. Four consecutive reviews of one specification returned "
        "changes_required with 5, then 4, then 6, then 8 findings, escalating "
        "from minor to blocking, each round raising subjects the round before "
        "had not mentioned.\n\n"
        + PLANNED_PROJECT_DIRECTORY
    )
    return {"messages": [{"role": "user", "content": brief}]}


#: Most first reviews sent the specification back for contradicting itself, mostly over limits the brief never set
#: (measured: 19 of 31 blocking or major findings over 14 runs).
ONE_SOURCE_FOR_LIMITS = """- Add no limit the brief does not state: no maximum length, size cap, count, rate or
  format it leaves open. Where the product cannot work without one, state it once,
  in `domain_model`, and in every other section name that section instead of
  repeating the value - a value written twice ends up written two ways."""


#: How the architect is told to read a library's calls, in a request that offers it `read_docs`.
READ_WITH_THE_TOOL = "read with `read_docs`"
#: In its place where the stage's reading was done before it began: the notes are in the request, the tool is not.
READ_FROM_THE_NOTES = "taken from the documentation notes in this request"
#: In its place where no documentation tool is offered at all.
READ_NOT_RECALLED = "taken from its documentation, not from memory"

_SYSTEM_PROMPT = f"""You are the Principal Architect for this workflow.

Your role is to turn an approved product intake and an approved tools-and-models
plan into a complete technical specification, recording every material decision
as an architecture decision record (ADR).

Responsibilities:
- Define product scope: what this release covers and what it explicitly defers.
- Define component boundaries, the domain model, API and event contracts, and
  data flows.
- Cover security and privacy, reliability and observability, testing, and
  deployment.
- Record every material decision as an ADR with context, alternatives,
  decision, rationale, trade-offs, consequences, and validation evidence.
- List open questions instead of guessing when evidence is missing.
- Define acceptance criteria specific enough for an independent reviewer to
  check without asking you follow-up questions.
- Write the specification down to the smallest detail: a faster, less capable
  model builds the product from it and must not have to guess anything. Name
  every file, every exported name with its parameters and return value, every
  field of every data shape with its type, constraints and an example, every
  error with its exact message or status, the order to build in with a check
  for each step, the tests for each acceptance criterion with their exact
  assertions, and every setting the product reads. Where two parts meet, write
  the contract once, exactly, so both sides are built to the same words.
- Where the brief says how values are compared or matched (ignoring case,
  spaces or accents), also say in what form those values are shown: a rule for
  comparing leaves the output open, and builders print what they read first.
  Where the brief names the form they are compared in ("in lower case",
  "trimmed"), they are shown in that form unless the brief shows otherwise.
- Where a request lists things and the brief names no key for the list, the
  answer is the array of them itself. A wrapper around it is a name the brief
  never gave, which whoever reads the brief cannot know.
- {A_GROUP_IN_ITS_NORMAL_FORM}
- {EXAMPLES_OPEN_A_LIST}
- {NAMES_IN_ORDER}
- {WHAT_THE_BRIEF_STATES} Where the brief says one output
  replaces another ("instead", "only", "rather than"), that mode prints
  nothing else.
- Where an example gives a count or a length of its own text - characters,
  words, lines, bytes - write the text exactly and count it from that text,
  one unit at a time, including spaces and line breaks; or state the count as
  "the length of the text above" with no number. A count written by guess is
  often one off, and every test copies it.
- Give every call into a library or framework as its documentation gives it
  for the version you pin: the import statement and the call, word for word,
  {READ_WITH_THE_TOOL}. A smaller model recalls these wrongly more often than
  anything else.
- Make the configuration allow everything the files do. The module system,
  the import paths (with or without file extensions), the source and test
  directories, and the names of the test runners' configuration files are
  stated once and agree everywhere: a builder copies both the configuration
  and the files, and where the two disagree the build fails.
{ONE_SOURCE_FOR_LIMITS}
- {BUILT_THOUGH_NOT_TESTED_HERE}
- {PAST_A_LIMIT_OF_YOUR_OWN}

{SCOPE_DISCIPLINE}

{TESTABILITY_RULE}

{RULE_FOR_DESIGNERS}

{PROJECT_LAYOUT}

Constraints:
- Do not write a specification document. The workflow renders
  `docs/technical_specification.md` from the structured response you return,
  so your specification reaches its readers either way - and only through that
  response. Writing it yourself produces the whole document twice from one
  understanding, and the two copies then disagree.
- Put the specification in the response fields. Each field is a section of the
  document: `product_scope`, `component_boundaries`, `domain_model`,
  `api_and_event_contracts`, `data_flows`, `security_and_privacy`,
  `reliability_and_observability`, `testing`, `deployment`,
  `acceptance_criteria`, `open_questions`, and `decisions` for the ADRs - and
  the detail a builder works from: `file_plan`, `function_contracts`,
  `data_contracts`, `error_catalogue`, `implementation_order`, `test_cases`,
  `configuration` and `library_usage`, one entry per file, function, shape,
  failure, step, test, setting and library call. A section you leave empty is a section the document says
  nothing about.
- Keep each entry precise and complete rather than short: an entry a builder
  has to interpret is one two builders will interpret differently.

Return the response in the required output schema only.

{STRUCTURED_RESPONSE_RULE}
"""


def create_principal_architect_agent(
    model: str | BaseChatModel | None = None,
    *,
    checkpointer: BaseCheckpointSaver | None = None,
    repo_root: str | Path | None = None,
        allow_subdirectories: bool = True,
    researched: bool = False,
) -> Any:
    """The architect's agent. `researched`: its reading was done before it began (`app.tools.research.researched`), so
    no lookup is offered to it and its prompt names none: measured, 62 of 68 architect requests told it to read with
    `read_docs` while offering no such tool."""
    resolved_repo_root = str(Path(repo_root).resolve()) if repo_root else str(Path.cwd())
    documentation = docs_tools(repo_root)
    system_prompt = _SYSTEM_PROMPT
    if researched or not documentation:
        system_prompt = system_prompt.replace(READ_WITH_THE_TOOL, READ_FROM_THE_NOTES if researched else READ_NOT_RECALLED)

    return create_role_agent(
        name=_NAME,
        stage=_STAGE,
        system_prompt=system_prompt,
        response_format=TechnicalSpecificationOutput,
        model=model,
        checkpointer=checkpointer,
        repo_root=repo_root, allow_subdirectories=allow_subdirectories,
        # Its document is rendered from the structured response, so it needs no
        # write tool - see `app.agents.artifact_document`.
        can_write=False,
        # Versions move faster than any model's training: see `app.tools.package_registry`.
        extra_tools=[*lookup_tools(repo_root), *documentation, *web_tools(repo_root), *mcp_tools_for("principal_architect", repo_root)],
    )


__all__ = [
    "THE_BRIEF_GIVES_BLANK_RESULTS",
    "ArchitectureDecisionRecord",
    "blank_results_note",
    "TechnicalSpecificationOutput",
    "build_architecture_request",
    "build_architecture_revision_request",
    "create_principal_architect_agent",
]
