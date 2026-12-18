"""Technical Lead Deep Agent (Step 5.2).

This role worker selects exactly one sprint from the approved implementation
plan, defines a small milestone for it, and delegates only the specialist work
that sprint actually needs. Per the plan, the Technical Lead must not:
execute multiple unreviewed sprints at once, hide failing tests, change
approved architecture silently, accept undocumented assumptions, or grant a
specialist unrestricted access. Those constraints are stated in the system
prompt and reflected in the structured output shape (one sprint per milestone,
explicit blockers instead of silent assumptions).
"""

from __future__ import annotations

import logging
from pathlib import Path
import re
from typing import Any, Literal

from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.checkpoint.base import BaseCheckpointSaver
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.agents.project_layout import PROJECT_LAYOUT, WORKSPACE_ROOT_NOTE
from app.agents.scope_discipline import SCOPE_DISCIPLINE
from app.agents.project_layout import PLANNED_PROJECT_DIRECTORY
from app.agents.structured_response import STRUCTURED_RESPONSE_RULE
from app.agents.role_agent import create_role_agent

logger = logging.getLogger(__name__)

_STAGE = "implementation"
_NAME = "technical_lead"

#: Descriptions that mean "this role has nothing to do".
_NOT_A_TASK = frozenset({
    "n/a", "na", "none", "nothing", "no work", "not applicable", "not required",
    "skip", "skipped", "-", "--", "tbd", "n/a - no work required",
})

SpecialistRole = Literal[
    "ui_ux",
    "database",
    "backend",
    "testing",
    "documentation",
    "security_reliability",
]
"""The six specialist roles this workflow supports (Step 5.3).

Defined once here (rather than in each specialist module) so the Technical
Lead's delegated tasks and the specialists themselves always agree on the set
of valid role names.
"""


def _as_a_line(item: Any) -> Any:
    """One structured item of a work-order list, as the line of text it says.

    `{"given": g, "when": w, "then": t}` reads "Given g, when w, then t", with
    any other keys after it; an object with one key reads as its value; any
    other object as "key: value" pairs; a nested list as its items joined.
    Strings, and anything that is neither, are returned as they came.
    """
    if isinstance(item, list):
        return "; ".join(str(_as_a_line(part)) for part in item if part not in (None, ""))
    if not isinstance(item, dict):
        return item
    parts = {str(k).strip().lower(): v for k, v in item.items() if v not in (None, "", [])}
    if not parts:
        return ""
    if len(parts) == 1:
        return str(_as_a_line(next(iter(parts.values()))))
    ordered = [key for key in ("given", "when", "then") if key in parts]
    if ordered:
        line = ", ".join(f"{key} {_as_a_line(parts.pop(key))}" for key in ordered)
        line = line[0].upper() + line[1:]
        rest = "; ".join(f"{key} {_as_a_line(value)}" for key, value in parts.items())
        return f"{line}; {rest}" if rest else line
    return "; ".join(f"{key}: {_as_a_line(value)}" for key, value in parts.items())


class SpecialistTask(BaseModel):
    """One unit of delegated work for a single specialist."""

    model_config = ConfigDict(extra="forbid")

    specialist_role: SpecialistRole = Field(..., description="Which specialist should perform this task.")
    title: str = Field(
        default="",
        description=(
            "A short name for what this task delivers, as a reader would list it: "
            "'Delete an item', 'Persist items between sessions'. One line."
        ),
    )
    task_description: str = Field(..., description="The specific, scoped piece of work being delegated.")
    acceptance_criteria: list[str] = Field(default_factory=list)
    # The work order. A developer new to this codebase should be able to do the
    # task from these fields alone, without the specification in front of them
    # and without guessing. See `app.analysis.work_orders`, which checks them.
    files: list[str] = Field(
        default_factory=list,
        description=(
            "Every file this task creates or changes, as a path inside the project "
            "directory. One owner per file: a file listed here is this task's."
        ),
    )
    interfaces: list[str] = Field(
        default_factory=list,
        description=(
            "The exact contracts this task implements or calls, copied from the "
            "technical specification: names, parameters, return values, data "
            "shapes, messages or endpoints. The tests are written against these."
        ),
    )
    steps: list[str] = Field(
        default_factory=list,
        description="The implementation steps, in order, specific enough to follow without guessing.",
    )
    edge_cases: list[str] = Field(
        default_factory=list,
        description=(
            "Inputs and conditions the work must handle and the rule for each: empty, "
            "too long, missing, duplicate, invalid - and the same rule on every other "
            "path that sets the same value."
        ),
    )
    test_cases: list[str] = Field(
        default_factory=list,
        description=(
            "Given/when/then cases that prove the acceptance criteria. The testing "
            "task turns these into automated tests; the developer knows from them "
            "exactly what will be checked."
        ),
    )
    verification: list[str] = Field(
        default_factory=list,
        description=(
            "Commands the specialist runs to prove the work: one program and its "
            "arguments per entry, no shell operators. Prefer the project's own test "
            "command."
        ),
    )
    out_of_scope: list[str] = Field(
        default_factory=list,
        description="What this task must not change, so it does not collide with another task.",
    )

    @field_validator(
        "acceptance_criteria", "files", "interfaces", "steps", "edge_cases",
        "test_cases", "verification", "out_of_scope",
        mode="before",
    )
    @classmethod
    def _each_item_as_a_line(cls, value: Any) -> Any:
        """Accept a structured item where a line of text is asked for.

        The readiness check asks for test cases as given/when/then, and one
        run's lead did exactly that - `{"given": ..., "when": ..., "then": ...}`
        for each case. The schema wanted strings, so the answer was refused on
        `delegated_tasks.0.test_cases.0` through `.5`, and the lead's next
        answer dropped its test cases altogether. The plan was then dispatched
        with "no `test_cases`" noted against it, after three rounds spent on
        exactly the thing the lead had written.
        """
        if not isinstance(value, list):
            return value
        return [_as_a_line(item) for item in value]

    @field_validator("test_cases", mode="after")
    @classmethod
    def _test_names_as_identifiers(cls, value: list[str]) -> list[str]:
        """A test name a case gives is one every language can write: `test_AC-2_x` is `test_AC_2_x` (`case_names`)."""
        from app.acceptance.case_names import with_test_names_as_identifiers

        return with_test_names_as_identifiers(value)

    @field_validator("task_description", mode="after")
    @classmethod
    def _a_task_is_work(cls, value: str) -> str:
        """Refuse a task that says there is nothing to do.

        A specialist with no work should not be on the list. Measured on
        one run, whose milestone plan read

            #### backend — N/A
            #### database — N/A
            #### documentation — N/A

        The lead was right that those roles had nothing to do - the technical
        specification says "no server-side infrastructure", "no server-side
        storage or transmission" and "No server side needed". But a task was
        delegated anyway, so `specialist_backend_1` was dispatched with the
        description "N/A", spent thirty model calls, and wrote a 3,696-byte
        `server.js` that contradicts all of it.

        An agent handed an empty task does not stop; it finds something to do.
        `delegated_tasks` is a list, and the way to say a role is not needed is
        to leave it out.
        """
        stripped = (value or "").strip()
        if stripped.lower().strip(".") in _NOT_A_TASK or len(stripped) < 4:
            raise ValueError(
                f"'{value}' is not a task. If this specialist has nothing to do "
                "in this milestone, leave it out of `delegated_tasks` - a task "
                "that says there is no work still dispatches the specialist, "
                "and an agent handed an empty task invents one."
            )
        return value

    @model_validator(mode="after")
    def _a_task_is_more_than_a_document_the_workflow_owns(self) -> "SpecialistTask":
        """Refuse a task whose whole deliverable is a document nobody may write.

        The sibling of `_a_task_is_work`, and the same lesson: an agent handed
        a task it cannot complete does not stop, it finds something to do.

        Measured on one run. The lead delegated

            Update docs/sprint_plan.md to include a new section detailing the
            filtering feature implementation.
            - docs/sprint_plan.md contains updated content with filtering details

        The brief carried the note that already exists for this, which says
        plainly that the tool refuses and that the content belongs in the
        structured response. `specialist_documentation_3` read it and wrote
        `docs/placeholder_for_sprint_plan_content.md` instead;
        `specialist_ui_ux_3` later wrote the same invented file, twice more
        and empty. Seven model calls across two stages, for a file nothing
        reads.

        The note is right and cannot be enough here, because it says "do the
        part of this task that is real work" and there is no such part. The
        task has to not be delegated.

        Only when the task is ENTIRELY that document: a description naming one
        with criteria that name nothing else. "Implement filtering and update
        docs/sprint_plan.md" has real work in it, keeps the note, and is left
        alone.
        """
        from app.tools.repository import WORKFLOW_DOCUMENTS

        def names_one(text: str) -> bool:
            low = (text or "").lower()
            return any(name.lower() in low for name in WORKFLOW_DOCUMENTS)

        if not names_one(self.task_description):
            return self
        # A task whose opening verb acts on the document is entirely about it,
        # however its criteria are worded. The `all(...)` test below misses
        # these because a criterion often continues the sentence rather than
        # repeating the filename - "- contains a section titled 'Test
        # Results'" is about `docs/milestone_review.md` and never says so.
        #
        # Measured across the stored transcripts: 25 documentation stages, 223
        # model calls, two writes between them. Every task sampled read
        # "Update docs/technical_specification.md ...", "Update
        # docs/milestone_review.md ..." or "Edit the existing
        # docs/architecture_review.md ...", and the tool refuses all three.
        #
        # "Implement filtering and update docs/sprint_plan.md" opens on the
        # real work and is left alone, which is what the `and` boundary is for.
        first_clause = re.split(r"\band\b", self.task_description, maxsplit=1)[0]
        acts_on_it = bool(
            re.match(r"\s*(update|edit|revise|amend|modify|rewrite)\b", first_clause, re.I)
        ) and names_one(first_clause)
        if not acts_on_it:
            if self.acceptance_criteria and not all(
                names_one(criterion) for criterion in self.acceptance_criteria
            ):
                return self
        raise ValueError(
            f"'{self.task_description}' asks only for a document the workflow "
            "writes itself and no agent can change - the tool refuses it. There "
            "is no part of this task a specialist could do. Delegate the real "
            "work instead, and leave the document to the stage that produces "
            "it: what belongs in it reaches the workflow through that stage's "
            "structured response, not through a file."
        )

    @field_validator("specialist_role", mode="before")
    @classmethod
    def _role_slug(cls, value: Any) -> Any:
        """Accept the role written the way a person writes it.

        A milestone plan is rejected whole, so "Backend Engineer" in one of six
        tasks loses the other five as well. See `app.agents.specialist_roles`;
        anything it cannot place is still refused.
        """
        from app.agents.specialist_roles import role_slug

        return role_slug(value)


class MilestonePlanOutput(BaseModel):
    """Structured milestone plan produced by the Technical Lead for one sprint."""

    model_config = ConfigDict(extra="forbid")

    # Not required: the harness knows the sprint's goal. Measured on one run:
    # a lead's every answer left this one field out and was refused, eight
    # times in 12 minutes, each the whole plan again.
    selected_sprint_goal: str = Field(
        default="",
        description="The single sprint goal this milestone covers. Left out, it is the sprint's own goal.",
    )
    milestone_scope: list[str] = Field(default_factory=list, description="What this milestone will actually deliver.")
    delegated_tasks: list[SpecialistTask] = Field(default_factory=list)
    integration_notes: list[str] = Field(
        default_factory=list,
        description=(
            "How the delegated pieces fit together once complete. Context only - never "
            "work. A change recorded here and not in `delegated_tasks` belongs to nobody "
            "and will not be made."
        ),
    )
    review_task_assignments: list[str] = Field(
        default_factory=list,
        description=(
            "When revising after a review, one line per requested change naming the "
            "delegated task that will make it, e.g. 'Add the missing test setup file -> "
            "task 3 (testing)'. Empty on a first plan. Purpose: a requested change that no task "
            "owns is a change nobody makes. Producer: Technical Lead. Consumer: the "
            "workflow, which refuses a revision that assigns nothing."
        ),
    )
    carried_forward_decisions: list[str] = Field(
        default_factory=list,
        description=(
            "One line per item carried forward from an earlier sprint, saying which "
            "task in this milestone takes it, or why it is declined - e.g. "
            "'Description cannot be edited once empty -> task 2' or 'Stale label on "
            "filter controls -> declined: removed by task 1'. Empty when nothing was "
            "carried forward."
        ),
    )
    blockers: list[str] = Field(
        default_factory=list, description="Anything preventing this milestone from starting or completing."
    )

    @model_validator(mode="after")
    def _a_plan_assigns_something(self) -> "MilestonePlanOutput":
        """A milestone with scope and no tasks is not a plan.

        Measured on one run, whose fifth plan named a full scope - "Add
        event handlers and UI rendering for add, edit, delete, toggle in
        app.js; unit tests; documentation; encrypt data before saving" - and
        delegated nothing, with no blockers. The workflow accepted it, found no
        specialists to dispatch, and ran a test round, a security review and a
        milestone review on a milestone where nothing had been built: thirteen
        model calls before the lead was asked again and produced three tasks.

        Rejecting it here costs one model call and returns the validation error,
        which is the same conversation thirteen calls earlier.

        A milestone that genuinely cannot start is still allowed - it just has
        to say so in `blockers`, which is what that field is for.
        """
        if self.delegated_tasks or self.blockers:
            return self
        if not self.milestone_scope:
            return self
        raise ValueError(
            "This plan has a milestone scope and no delegated_tasks, so nobody "
            "will build any of it. Every item of scope needs a task with an "
            "owning specialist, or - if the milestone genuinely cannot start - "
            "a reason in `blockers`."
        )


#: How much of two requested changes must be the same words for the second to
#: count as a repeat. Measured over the milestone reviews of 20 stored runs, as
#: word-set overlap between consecutive rounds' gating findings:
#:
#:   clearly different  0.05 0.07 0.08 0.08 0.09 0.10 0.10 0.10 0.11 0.12 0.13
#:                      0.14 0.15 0.15 0.15 0.17 0.18 0.18 0.18 0.20 0.24 0.25
#:                      0.28 0.29 0.30 0.36
#:   repeats            0.45 0.46 0.49 0.51 0.61 0.61 0.61 0.70 0.80
#:
#: Two of those are known ground truth: one run's 0.70 is the pair whose
#: text was byte-identical, and one run's 0.49 is the pair that said "the
#: CSS in index.html contains no responsive rules" and then "the <style> block in
#: index.html contains no responsive rules" - the same finding, reworded, which
#: an exact-match test missed while that run died on the revision cap.
#:
#: 0.40 rather than a line fitted between 0.46 and 0.49, which would be two
#: adjacent observations deciding a constant. This note is advice and not a gate:
#: a false positive tells a lead that a change looks like last round's and to name
#: the file and the edit, which is sound whether or not it repeated, and a false
#: negative is what cost one run four sprints.
SAME_CHANGE_WORD_OVERLAP = 0.40


def _the_same_words(first: str, second: str) -> float:
    """Word-set overlap of two requested changes, 0.0 to 1.0.

    Words rather than characters, because the rewording that matters swaps a
    phrase and keeps the subject: "the CSS in index.html" for "the <style> block
    in index.html". Numbers are kept - a budget finding that moves from 506 lines
    to 688 is a different measurement, and dropping the digits would merge them.
    """
    import re

    def words(text: str) -> set[str]:
        return set(re.findall(r"[a-z0-9]+", str(text).lower()))

    mine, theirs = words(first), words(second)
    if not mine or not theirs:
        return 0.0
    return len(mine & theirs) / len(mine | theirs)


def _a_change_asked_for_twice(comments: list[str]) -> str:
    """The note for a requested change that repeats the last one, or "".

    `revision_comments` accumulates, so a lead on its second revision is handed
    the same request twice and nothing says the measurement did not move. Round
    two then reads like round one and is answered the same way.

    Two runs died this way. One run's first two milestone reviews were
    byte-identical, both blocking on "The product exceeds the stated 500-line code
    limit ... 506 lines of code" - six lines over, asked for twice in the same
    words - and its third round got under the limit by deleting `updateTask`,
    which the suite still called, so `npm test` exited 1 and that became the new
    blocker.

    One run then showed the other shape. Its rounds 4 and 5 both blocked on
    the same missing responsive CSS, once as "the CSS in index.html" and once as
    "the <style> block in index.html". An exact-match test - which is what this
    was when it shipped - saw two different strings and said nothing, and the run
    died on the revision cap.

    So the comparison is by overlap, and the note says both things those runs
    demonstrated: the change is a repeat, and meeting a size limit by removing
    delivered behaviour is not meeting it.
    """
    trimmed = [" ".join(str(comment).split()) for comment in comments if str(comment).strip()]
    if len(trimmed) < 2:
        return ""
    if (
        trimmed[-1] != trimmed[-2]
        and _the_same_words(trimmed[-1], trimmed[-2]) < SAME_CHANGE_WORD_OVERLAP
    ):
        return ""
    return (
        "\n\nTHIS IS THE SAME CHANGE YOU WERE GIVEN LAST ROUND.\n"
        "The review re-measured and asked for it again, so whatever the previous "
        "plan assigned did not move it. Assigning the same task again in the same "
        "terms will not either. Name the file and the specific edit this time, and "
        "give it to a specialist who can make exactly that edit.\n"
        "If the change is a size or count limit: meet it by removing duplication, "
        "dead code, comments or over-long constructs. Do NOT meet it by deleting "
        "behaviour the product has already delivered - the tests that cover it "
        "will fail, the promise in the intake goes unmet, and the next review "
        "blocks on that instead. That is what happened the last time this limit "
        "was answered by deletion."
    )


def build_milestone_revision_request(
    previous_plan_json: str, comments: list[str]
) -> dict[str, list[dict[str, str]]]:
    """The revision request for a milestone plan sent back by a review.

    The generic revision prompt asks the agent to "address every requested
    change", and for a *plan* there is a way to do that which changes nothing:
    write it down. Measured on one run - a review named the exact file,
    line and fix for a test-suite failure, the lead reproduced it verbatim under
    `## Integration Notes`, no delegated task mentioned it, and eighty minutes
    later the file was byte-for-byte unchanged. The relay worked; the assignment
    never happened.

    So the instruction here is not "address" but "assign": every requested
    change becomes a task with an owner, and the plan states which task took it.
    """
    from app.review import build_revision_prompt

    return {
        "messages": [
            {
                "role": "user",
                "content": build_revision_prompt(previous_plan_json, comments)
                + "\n\n"
                "HOW TO ADDRESS A REQUESTED CHANGE IN A PLAN:\n"
                "- Every requested change must become a DELEGATED TASK with an owning "
                "specialist and acceptance criteria. A plan is a list of assignments; "
                "writing a change into `integration_notes` assigns it to nobody and it "
                "will not be made.\n"
                "- If a change names an exact file, line or code, put that detail in the "
                "task itself. The specialist doing the work sees the task, not this "
                "conversation.\n"
                "- Fill `review_task_assignments` with one line per requested change "
                "naming the task that took it. If you cannot name a task for a change, "
                "you have not assigned it yet.\n"
                "- Fixing what the review raised comes before adding new work. Do not "
                "add new tests or features while a reported failure is unfixed.\n"
                # One run's second revision re-assigned a stray brace and a dead
                # CSS rule that the first revision had already removed; the
                # review that sent it back never mentioned them. The specialist
                # found nothing to fix and spent its turns re-reading the file to
                # be sure - fifteen refused reads and a 21,000-token reply.
                "- The tasks in the plan above HAVE ALREADY BEEN CARRIED OUT, and the "
                "review that sent it back judged their result. Do not assign them "
                "again. A task belongs in this revision only if one of the requested "
                "changes asks for it: work the review does not mention is done, and a "
                "specialist sent back to it finds nothing to fix."
                + _a_change_asked_for_twice(comments),
            }
        ]
    }


def _truncate(text: str, max_chars: int | None = None) -> str:
    """Truncate long text for local LLM context limits."""
    # Derived from the configured context window, not a fixed number: a
    # budget that does not move with the model is how every overflow in
    # this pipeline's history began.
    if max_chars is None:
        from app.agents.context_budget import ContextBudget

        max_chars = ContextBudget.resolve().document_budget_chars
    text = str(text or "")
    if len(text) <= max_chars:
        return text
    split = int(max_chars * 0.6)
    return (
        text[:split]
        + f"\n\n--- TRUNCATED ({len(text) - split} chars removed for context limits) ---\n\n"
        + text[len(text) - (max_chars - split):]
    )


#: The specification sections a work order copies from: where things live, what
#: the data is, the contracts between parts, how data moves, how it is tested.
_CONTRACT_SECTIONS = (
    ("component_boundaries", "Component boundaries"),
    ("domain_model", "Domain model"),
    # Named as the specification document names the section, so the project memory can leave out its own copy.
    ("api_and_event_contracts", "API and event contracts"),
    ("data_flows", "Data flows"),
    # What the interface looks like and how it behaves, from the UI/UX advice.
    # A work order building the interface copies its part; without it the
    # interface was built from functional tests alone, and 20 of 26 stored
    # products shipped the scaffold's stylesheet untouched.
    ("interface_design", "Interface design"),
    ("testing", "Testing"),
    # The builder's detail (`TechnicalSpecificationOutput.file_plan` and the
    # sections after it): a work order copies the entries for its files.
    ("file_plan", "File plan"),
    ("function_contracts", "Function contracts"),
    ("data_contracts", "Data contracts"),
    ("error_catalogue", "Error catalogue"),
    ("implementation_order", "Implementation order"),
    ("configuration", "Configuration"),
    ("library_usage", "Library usage"),
)


def _the_contracts(specification: Any, sprint_plan_text: str = "", goal: str = "",
                   repository_root: str = "") -> str:
    """The specification's contract sections, for the lead to copy into work orders: whole within the document
    budget; past it, fitted entry by entry to the selected sprint (`contracts_fitted`, LF.1470), never cut."""
    if specification is None:
        return ""
    sections: list[tuple[str, list[str]]] = []
    for field, heading in _CONTRACT_SECTIONS:
        items = [str(item).strip() for item in getattr(specification, field, None) or [] if str(item).strip()]
        if items:
            sections.append((heading, items))
    if not sections:
        return ""
    from app.agents import contracts_fitted
    from app.agents.context_budget import ContextBudget

    words, outside = contracts_fitted.the_sprint_s_words(sprint_plan_text, goal)
    text = contracts_fitted.fitted(sections, ContextBudget.resolve().document_budget_chars, words, outside,
                                   contracts_fitted.the_specification_document(repository_root))
    return (
        "--- From the approved technical specification: the contracts your work orders "
        "copy from (/docs/technical_specification.md has the rest) ---\n"
        + text + "\n\n"
    )


#: Open defects of a failed attempt quoted to the lead, and how much of each.
MOST_OPEN_DEFECTS_QUOTED = 8
_MOST_DEFECT_CHARACTERS = 600
_MOST_CAUSE_CHARACTERS = 900


def _what_the_last_attempt_left(attempt: Any) -> str:
    """Why this sprint is being planned again, and what is still open, or "".

    A sprint that exhausts its fix attempts goes back to the lead to be planned
    again, and the request for that plan was the same one as the first time:
    the sprint plan, the contracts, the files. Nothing said the sprint had been
    tried, or what stopped it. Measured on one run: sprint 1 failed its tests
    on one defect - an edit that never reached the browser's storage - and each
    of its three re-plans was "run the existing test suite", by a lead that had
    no way to know there was anything to fix. The same defect closed the run.

    What the last test round still found comes first, each with what it
    showed; what only an earlier round raised follows, marked so. Measured on
    one gate run: the re-plan was given round 0's "the unit tests fail" - which
    the last round's unit tests no longer did - and "the product does not
    start" twice and without its cause, and planned the unit tests' setup
    while the product went on failing to start.

    `attempt` is the sprint record's own entry for that attempt: its reason and
    its defects with their status.
    """
    if not isinstance(attempt, dict):
        return ""
    reason = str(attempt.get("reason") or "").strip()
    latest: dict[str, dict] = {}
    for defect in attempt.get("defects") or []:
        if not isinstance(defect, dict) or str(defect.get("status") or "open") != "open":
            continue
        # By its first sentence: a check's own words, the same each round,
        # where the output after them differs run to run.
        key = re.split(r"(?<=[.!?])\s|\n", " ".join(str(defect.get("description") or "").split()), maxsplit=1)[0]
        if key:
            # The latest of one description stands for all of them.
            latest.pop(key, None)
            latest[key] = defect
    still_open = list(latest.values())
    if not reason and not still_open:
        return ""
    rounds = [d.get("found_in_round") for d in still_open if isinstance(d.get("found_in_round"), int)]
    last = max(rounds) if rounds else None

    def earlier(defect: dict) -> bool:
        found = defect.get("found_in_round")
        return last is not None and isinstance(found, int) and found < last

    lines = [
        ATTEMPTED_MARK,
        f"Attempt {attempt.get('number', '?')} ended: {reason or 'not accepted'}.",
    ]
    current = [d for d in still_open if not earlier(d)]
    before = [d for d in still_open if earlier(d)]
    quoted = 0
    for heading, group in (("Defects its last test round still found:", current),
                           ("Raised by an earlier round and not found again by the last one - check each before "
                            "working on it:", before)):
        shown = group[:max(0, MOST_OPEN_DEFECTS_QUOTED - quoted)]
        if not shown:
            continue
        lines.append(heading)
        for defect in shown:
            text = " ".join(str(defect["description"]).split())[:_MOST_DEFECT_CHARACTERS]
            lines.append(f"- [owner: {defect.get('owner') or 'unassigned'}] {text}")
            showed = " ".join(str(defect.get("actual_behavior") or "").split())[:_MOST_CAUSE_CHARACTERS]
            if showed and showed not in text:
                lines.append(f"  What it showed: {showed}")
        quoted += len(shown)
    if len(still_open) > quoted:
        lines.append(f"- ... and {len(still_open) - quoted} more")
    lines.append(
        "What that attempt built is still in the workspace. This plan finishes the "
        "sprint; it does not start it again. Give every defect above to a work order "
        "that fixes it - in the product if the product is wrong, in the test if the "
        "test asks for something the product was never meant to do - and say in that "
        "work order which it is. A plan that only runs the suite again will fail on "
        "the same defects."
    )
    return "\n".join(lines) + "\n\n"


#: How a re-plan's request heads what the sprint's last attempt left (`_what_the_last_attempt_left`).
ATTEMPTED_MARK = "--- This sprint has already been attempted and was not accepted ---"
#: How the request heads the failing tests the harness ran alone and saw pass (`what_the_suite_measured`, LF.1701).
MEASURED_ALONE_MARK = "--- What the harness measured about these failures ---"
#: The sentence after the evidence that the request goes on to the planning with.
_PLANNING_LEAD = "You are now planning the milestone for this sprint"
#: Tests named as passing alone, at most.
MOST_NAMED_ALONE = 8


def _open_defect_texts(attempt: Any) -> list[str]:
    if not isinstance(attempt, dict):
        return []
    return [" ".join(f"{d.get('description') or ''} {d.get('actual_behavior') or ''}".split())
            for d in attempt.get("defects") or []
            if isinstance(d, dict) and str(d.get("status") or "open") == "open"]


def what_the_suite_measured(repository_root: Any, attempt: Any) -> str:
    """On a re-plan, the section naming the attempt's still-failing locked tests that the harness ran alone and saw pass,
    or "" (LF.1701). Never raises.

    The suite dispute runs each test it is asked to reclassify on its own against the product as it stands; one that
    passes alone stays locked, and the record of it (`dispute_outcomes.OUTCOMES_FILE`) went nowhere else. Measured on
    one run: a Go service's re-planning lead was told only that six tests expected id 1 and saw 6 or 14, spent 17 and
    more minutes and 67 reads - the suite's three spec files, its configuration and its service script 4-6 times each -
    working out that notes from earlier spec files persist in one database, which the dispute had measured 18 minutes
    before: all six passed alone."""
    try:
        import json

        from app.graph.dispute_outcomes import OUTCOMES_FILE

        texts = _open_defect_texts(attempt)
        path = Path(str(repository_root or "")) / OUTCOMES_FILE
        if not texts or not path.is_file():
            return ""
        named: list[str] = []
        for line in reversed(path.read_text(encoding="utf-8", errors="replace").splitlines()):
            try:
                row = json.loads(line)
            except ValueError:
                continue
            alone = [str(name) for name in row.get("passed_alone") or () if str(name).strip()]
            named = [name for name in alone if any(" ".join(name.split()) in text for text in texts)]
            if named:
                break
        if not named:
            return ""
        return (
            MEASURED_ALONE_MARK + "\n"
            "The harness ran each of these locked tests on its own against the product as it stands, and each "
            "passed; they fail only when the whole suite runs:\n"
            + "\n".join(f"- {name}" for name in named[:MOST_NAMED_ALONE])
            + "\nSo the behaviour each one checks works when it runs alone. What fails them is what ran before them: "
            "data an earlier test left in the product's store, an id or a count that went on growing, one service "
            "shared by the whole suite. The tests stay locked: plan from this, not from the behaviour each checks.\n\n"
        )
    except Exception:  # noqa: BLE001 - the request as before
        logger.debug("Could not read what the suite dispute measured", exc_info=True)
        return ""


#: How a re-plan's request heads the bound on a sprint whose locked suite already passes (`on_a_green_suite`, LF.1901).
GREEN_SUITE_MARK = "--- The acceptance suite already passes ---"


def on_a_green_suite(repository_root: Any, attempt: Any) -> str:
    """On a re-plan whose locked suite's last run passed every test due, the section bounding its work orders; else "".

    LF.1901. Measured on two runs: the suite passed every criterion and only the project's own unit tests failed or
    were thin, the sprint was planned again, and the lead's work orders asked for product rewrites ("Fix the service to
    handle all exceptions", 270 lines of a working service) - one product stopped starting, the other fell from 18 of
    18 criteria to 3. What is left after a green suite is at the level of the unit tests and the gaps the defects name.
    Never raises.
    """
    if not isinstance(attempt, dict):
        return ""
    try:
        from app.graph import settle_when_green

        root = str(repository_root or "")
        if not (settle_when_green.the_locked_suite_is_green(root)
                or settle_when_green.the_locked_suite_is_green_for_this_sprint(root)):
            return ""
    except Exception:  # noqa: BLE001 - the request as before
        logger.debug("Could not read whether the locked suite passes", exc_info=True)
        return ""
    return (
        GREEN_SUITE_MARK + "\n"
        "The harness's last run of the locked acceptance suite passed every test due in this sprint. The product files "
        "that suite reaches are proven to work as they are, so what is left is at the level of the project's own unit "
        "tests and the gaps the defects above name. In this plan a work order may add unit tests, correct the unit "
        "tests that fail or check too little, and make the one change a defect above names, in the file it names. No "
        "work order rewrites, restructures or reformats a product file the suite proves, or widens a named gap into a "
        "general rework (handling every error, cleaning up a module). If the product passes fewer acceptance tests "
        "after these work orders, the harness puts its best version back at once.\n\n"
    )


def failing_evidence(opening: str) -> str:
    """The part of a lead's re-plan request that says what failed - the last attempt's open defects and what the harness
    measured about them - or "" for a request without it (LF.1702)."""
    text = str(opening or "")
    start = text.find(ATTEMPTED_MARK)
    if start < 0:
        return ""
    end = text.find(_PLANNING_LEAD, start)
    return text[start:end if end > start else len(text)].strip()


def _the_sprint_s_own_files(attempt: Any) -> str:
    """On a re-plan, the section naming the files the sprint's last attempt planned and changed, or "".

    Behind `LEAD_REPLAN_REQUEST_SMALLER` (off until measured): the lead's project memory then holds those whole and
    the rest as their digest (`app.agents.prompt_size`). Measured: a lead's request ran to 96k-234k characters, 134k
    of them project memory, with the most cut-off replies of any role.
    """
    from app.agents import prompt_size

    if not isinstance(attempt, dict) or not prompt_size.lead_replan_smaller_switch.enabled():
        return ""
    files: list[str] = []
    for order in attempt.get("work_orders") or []:
        if isinstance(order, dict):
            for path in [*(order.get("files_planned") or []), *(order.get("files_changed") or [])]:
                path = str(path).strip().lstrip("/")
                if path and path not in files:
                    files.append(path)
    return prompt_size.sprint_files_section(files)


#: Measured on one run: the last sprint, whose goal was the responsive layout
#: and the finish, declined every interface item the specification had adopted
#: and its specialist found missing - "test suite passes, so ignore", "not
#: required by tests" - and the product shipped without them.
NOT_A_REASON_TO_DECLINE = (
    "That no test checks an item, or that the tests pass without it, is not a reason "
    "to decline it: what the specification adopted is for the person who uses the "
    "product, and a specialist found it missing."
)


def build_milestone_planning_request(
    sprint_plan_text: str,
    selected_sprint_goal: str,
    repository_root: str,
    specification: Any = None,
    carried_forward: Any = (),
    lessons: Any = (),
    last_attempt: Any = None,
) -> dict[str, list[dict[str, str]]]:
    """Build the Deep Agent input for planning one milestone from the approved sprint plan.

    `last_attempt` is this same sprint's previous attempt, when there was one
    and it was not accepted: see `_what_the_last_attempt_left`.

    `carried_forward` is what earlier sprints left open - review findings that
    did not block, defects accepted rather than fixed - and each must be taken by
    a task or declined with a reason. `lessons` is what the harness saw go wrong
    in earlier sprints of this run, for the lead to design around.
    """
    carried = [str(item).strip() for item in carried_forward or () if str(item).strip()]
    learned = [str(item).strip() for item in lessons or () if str(item).strip()]
    brief = (
        WORKSPACE_ROOT_NOTE
        + f"--- Approved sprint plan (/docs/sprint_plan.md) ---\n{_truncate(sprint_plan_text)}\n\n"
        + _the_contracts(specification, sprint_plan_text, selected_sprint_goal, repository_root)
        + (
            "--- Carried forward from earlier sprints ---\n"
            + "\n".join(f"- {item}" for item in carried)
            + "\nEach of these must either be taken by a work order in this milestone or "
            "declined with a reason. Record which in `carried_forward_decisions`, one "
            "line per item. " + NOT_A_REASON_TO_DECLINE + "\n\n"
            if carried else ""
        )
        + (
            "--- What went wrong earlier in this run (from the harness's own record) ---\n"
            + "\n".join(f"- {item}" for item in learned)
            + "\nWrite the work orders so these do not happen again.\n\n"
            if learned else ""
        )
        + _what_the_last_attempt_left(last_attempt)
        + on_a_green_suite(repository_root, last_attempt)
        + what_the_suite_measured(repository_root, last_attempt)
        + _the_sprint_s_own_files(last_attempt)
        + f"{_PLANNING_LEAD}: '{selected_sprint_goal}'.\n"
        "Draft the specialized tasks necessary to complete this specific sprint.\n\n"
        + PLANNED_PROJECT_DIRECTORY
    )
    return {"messages": [{"role": "user", "content": brief}]}


# Evidence for two of the rules below, kept here rather than in the prompt
# (Initiative X.4: the model needs the rule, not its history). Across the
# stored runs, 18 of 143 delegated specialist tasks were test-only work given
# to another role - most often `backend`, on products with no backend; one such
# stage ran 47 model calls and wrote its tests in another module system. And 17
# of 25 sprint plans assigned one file to more than one specialist; 157 writes
# were a stage writing byte for byte what another had written. And for the
# rule that every milestone changes what the product does: an entire milestone
# was "create the project directory", "copy the docs folder into it" and
# "initialise the dependency manifest" - 163 model calls, a test round, a
# security review and a milestone review, and the product had no application
# file at the end of it; the tests written for it asserted that README.md held
# a heading.

#: The `interfaces` field: contracts named, not copied (agent-roles review 2026-12-02, conflict 1). Every work order is
#: handed the specification's API and the entries naming its files and these names
#: (`specialists.specification_for_the_work_order`), so a copied body only cost the lead output and drifted from the
#: specification.
_INTERFACES_NAMED = """  - `interfaces`: each contract it implements or calls, named exactly as the
    specification names it - the function, route, message or command with its
    parameters and return value, one per line. The specification's full entry
    for each name and for each of its files is handed over with the work order,
    so name a contract here rather than copying its body.
"""
#: The testing work order changes test files only (`repository._a_tester_changing_the_product`): told "contract first",
#: the lead gave it work on the product it is refused (conflict 2).
_THE_TESTING_WORK_ORDER = """- A milestone that changes code includes one `testing` work order. It is given
  the other work orders' `interfaces` and `test_cases` and writes the automated
  tests from them. It changes test files only, never product code: a change to
  a product file belongs to the work order that lists that file.
"""
#: Failing tests are reported, and the harness decides what holds the sprint (`graph.unit_test_quarantine`,
#: `graph.settle_when_green`); no node routes a lead's blocker to a person, so a needed architecture change is said in
#: `blockers` without promising a review (conflicts 3 and 4).
_FAILING_TESTS_AND_ARCHITECTURE = """- Do not hide or downplay failing tests: name each one you know of in
  `blockers` with its evidence. The workflow decides whether it holds the sprint.
- Do not change approved architecture decisions; plan the sprint within them.
  If it cannot be done within them, say why in `blockers`.
"""

_SYSTEM_PROMPT = f"""You are the Technical Lead for this workflow.

Your role is to select exactly one sprint from the approved plan, define a
small milestone for it, and delegate only the specialist work that sprint
actually needs.

Responsibilities:
- Select exactly one sprint goal for this milestone; do not plan multiple
  sprints in the same milestone.
- Delegate work only to the specialist roles that sprint requires: ui_ux,
  database, backend, testing, documentation, security_reliability.
- Test files are the `testing` role's work. If what a work order delivers is test
  files, delegate it to `testing`, whatever part of the product the tests
  cover - tests for a UI component are still testing work, not ui_ux work.
  Only the `testing` specialist is given the validation tool that runs a
  suite; every other role has to fall back on a raw terminal command.
- One file, one owner. Two work orders that both write the same file are two
  specialists running at the same time on one file, and the second whole-file
  write discards the first. If two roles genuinely need the same file, say in each work order which part
  of it that work order owns, so neither has to rewrite the whole thing.
- A role whose part of the product does not exist has nothing to delegate. A
  product whose stack has no server and keeps its data in the client has no
  backend and no database: do not invent work for those roles to justify
  naming them.
- Write every piece of delegated work as a WORK ORDER that a developer new to this
  codebase can complete without asking anything. The specialist sees its own
  work order and nothing else of the plan; the harness adds the specification's
  entries for the files and the names the work order lists. Fill every field:
  - `title`: a short name for what it delivers, as a reader would list it.
  - `task_description`: what to build and why, in plain sentences.
  - `files`: every file it creates or changes, as paths inside the project
    directory. One owner per file.
{_INTERFACES_NAMED}  - `steps`: the implementation steps in order.
  - `edge_cases`: each input or condition to handle and the rule for it, and
    the same rule on every other path that sets the same value.
  - `test_cases`: given/when/then cases that prove the acceptance criteria.
  - `verification`: commands that prove the work, each one program with its
    arguments. There is no shell: no `&&`, `||`, pipes or redirections, and no
    code passed inline to an interpreter. Prefer the project's own test command.
  - `out_of_scope`: what this work order must not change.
  - `acceptance_criteria`: what a Milestone Reviewer checks.
{_THE_TESTING_WORK_ORDER}- The harness checks every plan before dispatch: a code work order with no
  `files` or no `test_cases`, a file outside the project directory or one the
  harness keeps, a file the sprint's scope names that no work order lists, a
  milestone with code and no `testing` work order, or a verification command
  the sandbox refuses sends the plan back to you.
- Every milestone must change what the product DOES. At least one work
  order must add or change application code that a user or a caller would
  notice. Creating directories, copying files and writing documentation are
  not deliverable work: the workspace and its project directory already exist,
  `docs/` is written by the workflow, and a milestone spent on them ships
  nothing.
- Record blockers explicitly instead of silently assuming they are resolved.

{SCOPE_DISCIPLINE}

{PROJECT_LAYOUT}

Constraints:
- Do not execute or plan more than one sprint at a time.
{_FAILING_TESTS_AND_ARCHITECTURE}- Do not grant a specialist access beyond their delegated work.
- Do not modify application source code or automated test files yourself; all
  changes must be delegated to specialist roles in your work orders.
- Do not attempt to change repository files directly; you have no file
  modification tools. Your plan reaches the workflow only through your
  structured response.

- Do not write a document. The workflow renders `docs/milestone_plan.md` from the
  structured response you return, so your milestone plan reaches its readers
  either way - and only through that response. Writing it yourself
  produces the same work twice from one understanding, and the two
  copies then disagree.
- Keep the output structured and concise.

Return the response in the required output schema only.

{STRUCTURED_RESPONSE_RULE}
"""


def create_technical_lead_agent(
    model: str | BaseChatModel | None = None,
    *,
    checkpointer: BaseCheckpointSaver | None = None,
    repo_root: str | Path | None = None,
        allow_subdirectories: bool = True,
) -> Any:
    """Create the Technical Lead role worker."""
    return create_role_agent(
        name=_NAME,
        stage=_STAGE,
        system_prompt=_SYSTEM_PROMPT,
        response_format=MilestonePlanOutput,
        model=model,
        checkpointer=checkpointer,
        repo_root=repo_root, allow_subdirectories=allow_subdirectories,
        # Its document is rendered from the structured response, so it needs no
        # write tool - see `app.agents.artifact_document`.
        can_write=False,
    )


__all__ = [
    "MilestonePlanOutput",
    "SpecialistRole",
    "SpecialistTask",
    "build_milestone_planning_request",
    "create_technical_lead_agent",
]
