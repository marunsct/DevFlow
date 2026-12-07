"""Tests for the top-level LangGraph controller: routing, gates, and resume.

These tests never call a model. Every role agent is replaced with a scripted
fake, so what is being tested is exactly the controller's own job: which node
runs next, what a rejected review sends back to the architect, how a paused run
resumes, and where the bounded loops stop. That separation matters - the role
agents already have their own contract tests, and a test that needed a live LLM
could not assert deterministic routing anyway.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Sequence

import pytest
from langgraph.graph import END

from app.agents.approval import approve_write_decision, reject_write_decision
from app.agents.architecture_reviewer import ArchitectureReviewFinding, ArchitectureReviewOutput
from app.agents.principal_architect import TechnicalSpecificationOutput
from app.agents.product_manager import ProductManagerOutput
from app.agents.scrum_master import SprintDefinition, SprintPlanOutput
from app.agents.specialists import ReportedDefect, SpecialistOutput
from app.agents.technical_lead import MilestonePlanOutput, SpecialistTask
from app.agents.tools_models import ToolsAndModelsOutput
from app.documents import DocumentContent
from app.graph import workflow as workflow_module
from app.graph.checkpointing import build_checkpointer
from app.graph.workflow import (
    MAX_ARCHITECTURE_REVISIONS,
    MAX_SPECIFICATION_REPAIRS,
    SPECIFICATION_REVIEW,
    SPRINT_REVIEW,
    _entry_router,
    _route_from_stage,
    approve_decision,
    build_workflow_graph,
    request_changes_decision,
    resume_pending_approval,
    resume_pending_review,
    skip_decision,
    start_workflow,
)
from app.state import RepositoryContext, ReviewRequestStatus

# --------------------------------------------------------------------------
# Scripted fakes standing in for the role agents
# --------------------------------------------------------------------------


class _FakeInterrupt:
    """Minimal stand-in for a LangGraph interrupt payload.

    `app.agents.approval.extract_pending_approval` reads only `.id` and
    `.value["action_requests"][0]`, so reproducing that shape is enough to
    exercise the real approval-extraction path without a real agent pausing.
    """

    def __init__(self, relative_path: str, content: str) -> None:
        self.id = f"interrupt-{relative_path}"
        self.value = {
            "action_requests": [
                {"name": "write_artifact", "args": {"relative_path": relative_path, "content": content}}
            ]
        }


def pause_for_approval(relative_path: str = "intake.md", content: str = "draft") -> dict[str, Any]:
    """Build a fake agent result meaning 'I paused, a human must approve a write'."""
    return {"__interrupt__": [_FakeInterrupt(relative_path, content)]}


def responds_with(structured: Any) -> dict[str, Any]:
    """Build a fake agent result meaning 'I finished, here is my structured output'."""
    return {"structured_response": structured}


class ScriptedAgents:
    """A registry of canned responses and a record of what each role was asked.

    Tests declare, per role, the sequence of results its agent should return.
    Every request the controller sends is recorded, which is how the tests below
    assert that a rejected specification actually carries the reviewer's
    findings back to the architect rather than silently re-sending the original
    brief.
    """

    def __init__(self) -> None:
        self.scripts: dict[str, list[dict[str, Any]]] = {}
        self.requests: dict[str, list[Any]] = defaultdict(list)

    def script(self, role: str, responses: list[dict[str, Any]]) -> None:
        self.scripts[role] = list(responses)

    def agent(self, role: str) -> "_FakeAgent":
        return _FakeAgent(role, self)

    def last_request_text(self, role: str) -> str:
        """Return the text of the most recent `{"messages": [...]}` request for a role.

        Every message of it: a stage's opening request can be preceded by the
        project snapshot, which an empty project now carries too.
        """
        payload = self.requests[role][-1]
        return "\n\n".join(str(message["content"]) for message in payload["messages"])


class _FakeAgent:
    """One role's fake agent: records the request, returns the next scripted result."""

    def __init__(self, role: str, registry: ScriptedAgents) -> None:
        self.role = role
        self.registry = registry

    def invoke(self, payload: Any, config: Any = None) -> dict[str, Any]:  # noqa: ARG002
        self.registry.requests[self.role].append(payload)
        script = self.registry.scripts.get(self.role)
        if not script:
            raise AssertionError(f"Role '{self.role}' was invoked with no scripted response left.")
        return script.pop(0)


@pytest.fixture
def agents(monkeypatch: pytest.MonkeyPatch) -> ScriptedAgents:
    """Replace every role-agent factory in the controller with a scripted fake."""
    registry = ScriptedAgents()

    simple_roles = {
        "create_product_manager_agent": "product_manager",
        "create_tools_models_agent": "tools_models",
        "create_principal_architect_agent": "principal_architect",
        "create_architecture_reviewer_agent": "architecture_review",
        "create_scrum_master_agent": "scrum_master",
        "create_technical_lead_agent": "technical_lead",
        "create_milestone_reviewer_agent": "milestone_reviewer",
        "create_security_reviewer_agent": "security_reviewer",
        "create_stack_selector_agent": "stack_selector",
        "create_suite_dispute_agent": "suite_dispute",
    }
    for factory_name, role in simple_roles.items():
        monkeypatch.setattr(
            workflow_module,
            factory_name,
            lambda *args, _role=role, **kwargs: registry.agent(_role),
        )

    monkeypatch.setattr(
        workflow_module,
        "create_specialist_agent",
        lambda role, *args, **kwargs: registry.agent(f"specialist_{role}"),
    )
    
    # The stages between the architecture and the sprint plan - scaffold, QA
    # writing the acceptance suite, its review - have tests of their own
    # (`test_acceptance_stages.py`). Here they pass straight through, so these
    # tests keep exercising what they were written for.
    from app.graph import acceptance_nodes

    monkeypatch.setattr(acceptance_nodes, "scaffold", lambda state, config, ctx: {"stage": "acceptance_author"})
    monkeypatch.setattr(acceptance_nodes, "acceptance_author", lambda state, config, ctx: {"stage": "scrum_master"})
    # And the specialists consulted before the specification: nobody here, so
    # the stage passes straight to the architect. It has tests of its own
    # (`test_the_specialists_advise_before_the_specification.py`).
    from app.agents import specialist_advice

    monkeypatch.setattr(specialist_advice, "roles_to_consult", lambda *args, **kwargs: [])
    return registry


# --------------------------------------------------------------------------
# Sample structured outputs
# --------------------------------------------------------------------------


def _intake() -> ProductManagerOutput:
    return ProductManagerOutput(product_name="Acme Scheduling")


def _tools() -> ToolsAndModelsOutput:
    return ToolsAndModelsOutput()


def _spec(scope: str = "MVP booking flow", **overrides) -> TechnicalSpecificationOutput:
    """A specification complete enough to pass the architecture gate.

    Every required section is populated. The architect node now routes a
    specification with empty required sections straight back for repair, because
    in practice the agent writes a full document to disk and then returns a
    structured response covering only part of it - so a fixture with empty
    sections no longer models a valid architect output.
    """
    fields = {
        "product_scope": scope,
        "component_boundaries": ["api", "worker"],
        "api_and_event_contracts": ["POST /bookings"],
        "data_flows": ["request -> api -> db"],
        "security_and_privacy": ["tokens are scoped per tenant"],
        "reliability_and_observability": ["health endpoint and request logs"],
        "testing": ["unit and integration"],
        "deployment": ["containers behind a load balancer"],
        "acceptance_criteria": ["a booking can be created and read back"],
    }
    fields.update(overrides)
    return TechnicalSpecificationOutput(**fields)


def _approved_review() -> ArchitectureReviewOutput:
    return ArchitectureReviewOutput(status="approved")


#: A finding its check confirms while the specification lacks what it names: a reviewer's finding no check confirms
#: blocks one round only (L6, `app.graph.confirmed_findings`).
CONFIRMED_REJECTION = "No authentication described: the specification has no `session_model` entry"


def _rejected_review(description: str = CONFIRMED_REJECTION) -> ArchitectureReviewOutput:
    return ArchitectureReviewOutput(
        status="changes_required",
        findings=[
            ArchitectureReviewFinding(
                severity="blocking",
                description=description,
                evidence="Security and privacy section is empty.",
                required_remediation="Describe the authentication and session model.",
            )
        ],
    )


from app.agents.milestone_reviewer import MilestoneReviewFinding, MilestoneReviewOutput
from app.agents.security_reviewer import SecurityFinding, SecurityReviewOutput

def _milestone_review() -> MilestoneReviewOutput:
    return MilestoneReviewOutput(
        status="accepted",
        findings=[],
        acceptance_evidence="All good",
        documentation_reviewed=True,
        tests_reviewed=True,
    )

def _security_review() -> SecurityReviewOutput:
    return SecurityReviewOutput(
        status="passed",
        findings=[],
        local_only_exceptions=[]
    )


def _sprint_plan(advice: Sequence[str] = ()) -> SprintPlanOutput:
    """One sprint; `advice` the adopted advice ids it places (SP.2)."""
    return SprintPlanOutput(sprints=[
        SprintDefinition(goal="Sprint 1: booking", user_value="Patients can book", advice=list(advice)),
    ])


def _milestone(*roles: str, assignments: list[str] | None = None) -> MilestonePlanOutput:
    return MilestonePlanOutput(
        selected_sprint_goal="Sprint 1: booking",
        delegated_tasks=[
            SpecialistTask(specialist_role=role, task_description=f"do {role} work", acceptance_criteria=["works"])
            for role in roles
        ],
        # A plan produced *after* a review must name the task that takes each
        # requested change; one that assigns nothing is refused. Defaulting to a
        # populated list keeps every first-plan fixture working, and the
        # assignment rule has its own tests.
        review_task_assignments=assignments if assignments is not None else ["change -> task 1"],
    )


def _specialist(
    blockers: list[str] | None = None,
    *,
    defects: list[ReportedDefect] | None = None,
    tests: list[str] | None = None,
    changed_files: list[str] | None = None,
) -> SpecialistOutput:
    return SpecialistOutput(
        blockers=blockers or [],
        defects=defects or [],
        tests=tests or [],
        changed_files=changed_files or [],
    )


def _defect(owner: str = "backend", description: str = "Booking API returns 500") -> ReportedDefect:
    return ReportedDefect(
        description=description,
        severity="blocking",
        reproduction_steps="POST /bookings with a valid payload.",
        expected_behavior="201 Created",
        actual_behavior="500 Internal Server Error",
        affected_files=["src/api/bookings.py"],
        owner=owner,
    )


def _document() -> DocumentContent:
    return DocumentContent(
        source_path="brief.md",
        source_type="markdown",
        text="Clinics need online booking.",
        truncated=False,
    )


def _repository(tmp_path: Any) -> RepositoryContext:
    return RepositoryContext(root_path=str(tmp_path), branch="main", commit="0000000", status="clean")


def _graph() -> Any:
    """Compile the controller with a shared in-memory checkpointer."""
    from langgraph.checkpoint.memory import MemorySaver
    from app.graph.checkpointing import build_serializer
    return build_workflow_graph(model="fake-model", checkpointer=MemorySaver(serde=build_serializer()))


from app.agents.stack_selector import StackSelectorOutput
from app.agents.tools_models import TechnologyStack

def _stack_selector() -> StackSelectorOutput:
    return StackSelectorOutput(
        technology_stack=TechnologyStack(
            language="Python",
            framework="FastAPI",
            database="PostgreSQL",
            testing_framework="pytest",
            additional_tools=["Docker"]
        ),
        rationale="Standard Python stack."
    )


def _script_intake(agents: ScriptedAgents, *first_product_manager_results: dict[str, Any]) -> None:
    """Script the three stages before the architect: product manager, tools and stack."""
    agents.script("product_manager", [*first_product_manager_results, responds_with(_intake())])
    agents.script("tools_models", [responds_with(_tools())])
    agents.script("stack_selector", [responds_with(_stack_selector())])


def _script_through_architecture(agents: ScriptedAgents, review: ArchitectureReviewOutput) -> None:
    """Script the four stages that run before sprint planning."""
    _script_intake(agents)
    agents.script("principal_architect", [responds_with(_spec())])
    agents.script("architecture_review", [responds_with(review)])


def _script_through_sprint(agents: ScriptedAgents, advice: Sequence[str] = ()) -> None:
    """Script sprint planning plus a clean implementation and verification round.

    The testing specialist is invoked twice on the happy path: once for its
    delegated implementation task, then again for the dedicated verification
    round that triages failures into defects (Step 5.4). `advice`: the adopted
    advice ids the sprint plan places, so it is not sent back for them.
    """
    agents.script("scrum_master", [responds_with(_sprint_plan(advice))])
    agents.script("technical_lead", [responds_with(_milestone("testing"))])
    agents.script("specialist_testing", [responds_with(_specialist()), responds_with(_specialist())])
    agents.script("milestone_reviewer", [responds_with(_milestone_review())])
    agents.script("security_reviewer", [responds_with(_security_review())])


# --------------------------------------------------------------------------
# Pure router behavior
# --------------------------------------------------------------------------


@pytest.mark.parametrize("stage, node", [
    ("awaiting_approval:tools_models", "tools_models"),
    # Specialist, test-round and fix stages are named per item, so they are not graph nodes themselves.
    ("awaiting_approval:specialist_backend_0", "specialist_dispatch"),
    ("awaiting_approval:specialist_database_4", "specialist_dispatch"),
    ("awaiting_approval:test_round_3", "test_and_triage"),
    ("awaiting_approval:defect_fix_1_2", "defect_remediation"),
    ("awaiting_user_review:technical_specification", "user_review_specification"),
    ("awaiting_user_review:sprint", "user_review_sprint"),
    # An unrecognised pause fails closed rather than falling through to an unrelated stage.
    ("awaiting_user_review:not_a_review_point", "failed"),
    ("awaiting_approval:not_a_real_stage", "failed"),
])
def test_a_resumed_run_enters_at_the_node_that_owns_its_pause(stage: str, node: str) -> None:
    assert _entry_router({"stage": stage}) == node


@pytest.mark.parametrize("stage, route", [
    ("awaiting_approval:principal_architect", END),
    ("awaiting_user_review:sprint", END),
    ("scrum_master", "scrum_master"),
])
def test_a_paused_stage_ends_the_invoke_and_any_other_routes_to_its_node(stage: str, route: str) -> None:
    assert _route_from_stage({"stage": stage}) == route


# --------------------------------------------------------------------------
# End-to-end routing with scripted agents
# --------------------------------------------------------------------------


def test_happy_path_runs_every_stage_in_order_and_completes(agents: ScriptedAgents, tmp_path: Any) -> None:
    _script_through_architecture(agents, _approved_review())
    _script_through_sprint(agents)

    state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-happy")

    assert state["stage"] == "complete", state.get("error")
    assert state["product_intake"].product_name == "Acme Scheduling"
    assert state["architecture_review"].status == "approved"
    assert state["sprint_plan"].sprints[0].goal == "Sprint 1: booking"
    assert "specialist_testing_0" in state["specialist_outputs"]
    # Reviews are opt-in: a default run is gated only by approvals and architecture.
    assert not state.get("reviews")
    # Even a clean sprint leaves a test-run record behind as evidence.
    cycle = state["remediation"]
    assert cycle.attempt == 0 and cycle.defects == []
    assert [run.passed for run in cycle.test_runs] == [True]


def test_a_stage_reporting_a_change_nothing_made_is_recorded_without_it(
    agents: ScriptedAgents, tmp_path: Any
) -> None:
    """A work order answered with `changed_files` that nothing in the stage
    wrote has them dropped from the record - deterministically, with no model
    call asking about them (Initiative Q.4: the clarification was itself a
    full model call, eleven a day, and two measured stages doubled down)."""
    _script_through_architecture(agents, _approved_review())
    _script_through_sprint(agents)
    agents.script("specialist_testing", [
        responds_with(_specialist(changed_files=["tests/test_bookings.py"])),
        responds_with(_specialist()),
    ])

    state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-claimed")

    assert state["stage"] == "complete", state.get("error")
    kept = state["specialist_outputs"]["specialist_testing_0"]
    assert kept.changed_files == []
    # The work order and the test round, and nothing between them: no
    # clarification turn was sent to the stage about its claim.
    assert len(agents.requests["specialist_testing"]) == 2
    asked = "\n".join(
        str(message.get("content", ""))
        for request in agents.requests["specialist_testing"]
        for message in request["messages"]
    )
    assert "nothing in this conversation wrote" not in asked


def test_a_completed_run_leaves_nothing_uncommitted(agents: ScriptedAgents, tmp_path: Any) -> None:
    """The release decision, its evidence and the last sprint's record are
    written after the release's own commit. Three finished runs ended with
    them uncommitted: a history whose release was never decided."""
    import subprocess

    from app.tools.version_control import initialise_repository

    assert initialise_repository(tmp_path)
    _script_through_architecture(agents, _approved_review())
    _script_through_sprint(agents)

    state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-committed")

    assert state["stage"] == "complete", state.get("error")
    left = subprocess.run(["git", "status", "--porcelain"], cwd=tmp_path, capture_output=True, text=True).stdout
    assert left == "", left
    last = subprocess.run(["git", "log", "-1", "--format=%s"], cwd=tmp_path, capture_output=True, text=True).stdout
    assert last.startswith("Run complete:")
    tracked = subprocess.run(["git", "ls-files"], cwd=tmp_path, capture_output=True, text=True).stdout
    assert "docs/sprint_1_summary.md" in tracked and "docs/decision_log.md" in tracked


def test_a_specification_missing_sections_goes_straight_back_to_the_architect(
    agents: ScriptedAgents, tmp_path: Any
) -> None:
    """A structured response that dropped sections is repaired before review.

    Observed on a real run: the architect wrote a complete 215-line
    specification to disk, then returned a structured response with seven
    required sections empty. The reviewer reads the structured output, so it
    correctly reported them as empty - and the run spent its entire revision
    budget and died at the gate on a defect no amount of reviewing could fix.
    """
    _script_intake(agents)
    agents.script(
        "principal_architect",
        [
            responds_with(_spec("draft", security_and_privacy=[], testing=[], deployment=[])),
            responds_with(_spec("repaired")),
        ],
    )
    agents.script("architecture_review", [responds_with(_approved_review())])
    _script_through_sprint(agents)

    state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-repair")

    assert state["stage"] == "complete"
    # The reviewer was never asked to adjudicate the incomplete draft, so no
    # revision was charged against the architecture budget.
    assert state.get("architecture_revision_count", 0) == 0
    assert state["specification_repair_count"] == 0

    repair_request = agents.requests["principal_architect"][1]["messages"][-1]["content"]
    for section in ("security_and_privacy", "testing", "deployment"):
        assert section in repair_request


def test_the_repair_loop_gives_up_and_lets_the_reviewer_judge(
    agents: ScriptedAgents, tmp_path: Any
) -> None:
    """An architect that keeps dropping sections must not spin forever."""
    incomplete = _spec("still missing", testing=[], deployment=[])
    _script_intake(agents)
    agents.script(
        "principal_architect",
        [responds_with(incomplete) for _ in range(MAX_SPECIFICATION_REPAIRS + 1)],
    )
    agents.script("architecture_review", [responds_with(_approved_review())])
    _script_through_sprint(agents)

    state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-repair-limit")

    assert len(agents.requests["principal_architect"]) == MAX_SPECIFICATION_REPAIRS + 1
    assert state["specification_repair_count"] == MAX_SPECIFICATION_REPAIRS
    # It reached the reviewer rather than looping.
    assert agents.requests["architecture_review"]


def test_rejected_architecture_returns_to_the_architect_with_the_findings_once(
    agents: ScriptedAgents, tmp_path: Any
) -> None:
    """The reviewer's findings reach the architect with the rejected specification, and are applied once.

    Routing rejected work back is only half of Step 4.3: re-sent the original brief, the architect has no idea
    what was wrong and will very likely reproduce the specification that was just rejected.

    Measured live: the architect's own check sent a review-driven revision back
    for one section, and the repair pass was handed the review's findings again
    beside "return only" that section - it rewrote ten sections a second time.
    """
    _script_intake(agents)
    agents.script(
        "principal_architect",
        [
            responds_with(_spec("first draft")),
            responds_with(_spec("revised with auth", testing=["Manually verify the booking page in a browser"])),
            responds_with(_spec("revised with auth")),
        ],
    )
    agents.script(
        "architecture_review",
        [responds_with(_rejected_review("No authentication described")), responds_with(_approved_review())],
    )
    _script_through_sprint(agents)

    state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-repair-after-review")

    assert state["stage"] == "complete", state.get("error")
    assert state["architecture_revision_count"] == 1
    revision, repair = (
        "\n\n".join(str(m["content"]) for m in request["messages"])
        for request in agents.requests["principal_architect"][1:3]
    )
    assert "No authentication described" in revision
    assert "Describe the authentication and session model." in revision
    assert "first draft" in revision, "the rejected specification comes back for revision"
    assert "Manually verify the booking page" in repair
    assert "No authentication described" not in repair
    assert "MUST FIX" not in repair


def _script_rejections(agents: ScriptedAgents) -> None:
    _script_intake(agents)
    agents.script("principal_architect", [responds_with(_spec())] * MAX_ARCHITECTURE_REVISIONS)
    agents.script("architecture_review", [responds_with(_rejected_review())] * MAX_ARCHITECTURE_REVISIONS)


def test_repeated_rejection_is_decided_instead_of_looping(
    agents: ScriptedAgents, tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Auto mode in fast delivery builds from the latest specification and records what is open.

    The run used to fail here. The acceptance suite, written from the brief,
    decides whether the product works, so open design points are a risk to
    record rather than a reason to stop - and the reviewer's words must survive
    into that record, not just "reached the limit". Thorough delivery waits for
    a person instead (the test below).
    """
    monkeypatch.setenv("DELIVERY_MODE", "fast")
    _script_rejections(agents)
    _script_through_sprint(agents)

    state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-loop")

    assert state["stage"] == "complete", state.get("error")
    assert state["architecture_revision_count"] == 2
    decision = next(d for d in state["decisions"] if d["point"] == "technical_specification"
                    and "known risks" in d["decision"])
    assert decision["decided_by"] == "auto"
    assert "No authentication described" in decision["rationale"]
    assert any("No authentication described" in issue for issue in state["known_issues"])


def test_repeated_rejection_in_thorough_delivery_waits_for_a_person_though_none_was_asked_for(
    agents: ScriptedAgents, tmp_path: Any
) -> None:
    """Thorough delivery starts no development with a gating design finding open (`app.graph.design_gate`)."""
    graph = _graph()
    _script_rejections(agents)
    _script_through_sprint(agents)

    state = start_workflow(graph, _document(), _repository(tmp_path), "run-loop-held")

    assert state["stage"] == "awaiting_user_review:escalation"
    assert state["architecture_revision_count"] == MAX_ARCHITECTURE_REVISIONS
    waits = state["decisions"][-1]
    assert waits["decision"].startswith("wait for a person") and "No authentication described" in waits["rationale"]

    state = resume_pending_review(graph, "run-loop-held", approve_decision("Build it"))

    assert state["stage"] == "complete", state.get("error")
    assert any(d["decision"] == "approved by the person at the escalation gate" and d["decided_by"] == "user"
               for d in state["decisions"])


def test_repeated_rejection_asks_the_person_who_asked_to_be_asked(agents: ScriptedAgents, tmp_path: Any) -> None:
    from app.graph.escalation import ESCALATION_REVIEW

    graph = _graph()
    _script_rejections(agents)
    _script_through_sprint(agents)

    state = start_workflow(
        graph, _document(), _repository(tmp_path), "run-loop-ask", review_policy={ESCALATION_REVIEW: True},
    )

    assert state["stage"] == "awaiting_user_review:escalation"
    page = (tmp_path / "docs" / "reviews" / "escalation.md").read_text()
    assert "did not converge" in page and "No authentication described" in page

    state = resume_pending_review(graph, "run-loop-ask", approve_decision("Build it"))

    assert state["stage"] == "complete", state.get("error")
    decision = next(d for d in state["decisions"] if "known risks" in str(d.get("decision")))
    assert decision["decided_by"] == "user"


def test_the_person_s_guidance_goes_back_to_the_architect(agents: ScriptedAgents, tmp_path: Any) -> None:
    from app.graph.escalation import ESCALATION_REVIEW

    graph = _graph()
    _script_intake(agents)
    agents.script("principal_architect", [responds_with(_spec())] * (MAX_ARCHITECTURE_REVISIONS + 1))
    agents.script(
        "architecture_review",
        [responds_with(_rejected_review())] * MAX_ARCHITECTURE_REVISIONS + [responds_with(_approved_review())],
    )
    _script_through_sprint(agents)
    start_workflow(graph, _document(), _repository(tmp_path), "run-guided", review_policy={ESCALATION_REVIEW: True})

    state = resume_pending_review(graph, "run-guided", request_changes_decision("Use signed session cookies."))

    assert "Use signed session cookies." in agents.last_request_text("principal_architect")
    assert state["stage"] == "complete", state.get("error")
    assert state["architecture_revision_count"] == 0


def test_the_architecture_revision_budget_is_bounded_and_configurable(monkeypatch) -> None:
    """Slow convergence is not the same failure as an architect that loops.

    Three rounds was too tight: observed runs died at the cap with one finding
    outstanding and a usable specification already written. It still has to be
    bounded, because a reviewer and an architect that disagree never converge
    and each round costs two model calls.
    """
    from app.graph.workflow import _max_architecture_revisions

    assert 3 < _max_architecture_revisions() <= 10

    monkeypatch.delenv("WORKFLOW_MAX_ARCHITECTURE_REVISIONS", raising=False)
    default = _max_architecture_revisions()

    monkeypatch.setenv("WORKFLOW_MAX_ARCHITECTURE_REVISIONS", "9")
    assert _max_architecture_revisions() == 9

    # A typo must not disable the bound; it falls back to the default.
    monkeypatch.setenv("WORKFLOW_MAX_ARCHITECTURE_REVISIONS", "several")
    assert _max_architecture_revisions() == default


def test_gating_findings_are_separated_from_advisory_ones() -> None:
    """The architect must be able to tell what actually blocks approval.

    Only `blocking` and `major` force `changes_required`. Handed one flat list,
    the architect spread a revision evenly between a missing authorization model
    and a note about naming, and a real run reached the revision limit with the
    blocking findings still open.
    """
    from app.graph.workflow import _collect_required_changes

    review = ArchitectureReviewOutput(
        status="changes_required",
        findings=[
            ArchitectureReviewFinding(
                severity="minor", description="Naming is inconsistent.",
                evidence="Section 3.", required_remediation="Rename the field.",
            ),
            ArchitectureReviewFinding(
                severity="blocking", description="No authorization model.",
                evidence="Section 7.", required_remediation="Define role to permission mapping.",
            ),
        ],
    )

    changes = _collect_required_changes({"architecture_review": review})
    joined = "\n".join(changes)

    assert changes[0].startswith("MUST FIX")
    assert "No authorization model." in changes[1]
    assert joined.index("No authorization model.") < joined.index("Naming is inconsistent.")
    assert "Optional improvements" in joined


def test_an_approved_review_asks_for_no_changes() -> None:
    """Findings on an approved review are not revision instructions."""
    from app.graph.workflow import _collect_required_changes

    assert _collect_required_changes({"architecture_review": _approved_review()}) == []


def test_specialist_dispatch_runs_every_delegated_task(agents: ScriptedAgents, tmp_path: Any) -> None:
    _script_through_architecture(agents, _approved_review())
    agents.script("scrum_master", [responds_with(_sprint_plan())])
    agents.script("technical_lead", [responds_with(_milestone("backend", "ui_ux", "testing"))])
    agents.script("specialist_backend", [responds_with(_specialist())])
    agents.script("specialist_ui_ux", [responds_with(_specialist())])
    agents.script("specialist_testing", [responds_with(_specialist()), responds_with(_specialist())])
    agents.script("milestone_reviewer", [responds_with(_milestone_review())])
    agents.script("security_reviewer", [responds_with(_security_review())])

    state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-dispatch")

    assert state["stage"] == "complete", state.get("error")
    assert set(state["specialist_outputs"]) == {
        "specialist_backend_0",
        "specialist_ui_ux_1",
        "specialist_testing_2",
    }


def test_a_fix_stage_whose_replies_are_all_cut_off_leaves_its_defect_open(
    agents: ScriptedAgents, tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One run failed 4 h 45 min in because one defect fix lost its reply to
    the output limit, and then the reply after it. A fix not made has an
    outcome - the defect stays open for the next round - so the run goes on."""
    from langchain_core.messages import AIMessage

    from app.observability import defect_ledger

    events: list[tuple[str, dict[str, Any]]] = []
    monkeypatch.setattr(defect_ledger, "note", lambda event, stage, **fields: events.append((event, fields)))
    cut_off = {"messages": [AIMessage(content="", response_metadata={"finish_reason": "length"})]}
    _script_through_architecture(agents, _approved_review())
    agents.script("scrum_master", [responds_with(_sprint_plan())])
    agents.script("technical_lead", [responds_with(_milestone("backend"))])
    agents.script("specialist_backend", [
        responds_with(_specialist()),
        cut_off,
        cut_off,
        responds_with(_specialist(tests=["tests/test_bookings_regression.py"])),
    ])
    agents.script("specialist_testing", [
        responds_with(_specialist(defects=[_defect(owner="backend")])),
        responds_with(_specialist()),
        responds_with(_specialist()),
    ])
    agents.script("milestone_reviewer", [responds_with(_milestone_review())])
    agents.script("security_reviewer", [responds_with(_security_review())])

    state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-cut-off-fix")

    assert state["stage"] == "complete", state.get("error")
    left = [fields for event, fields in events if event == "left open"]
    assert left and "changed nothing" in left[0]["detail"] and "output limit" in left[0]["detail"]
    # Nothing measures the second fix: unverified, and the green round after it closes the defect.
    assert [event for event, _ in events][-2:] == ["unverified", "closed by the round's measurement"]


def test_a_defect_that_never_gets_fixed_escalates_instead_of_looping(
    agents: ScriptedAgents, tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A defect the owner cannot fix consumes attempts and then escalates.

    A sprint that exhausts its remediation attempts is now re-planned rather
    than failing the run outright, so "escalates instead of looping" means
    something stronger than it did: the re-plan is itself bounded, by the same
    `MAX_MILESTONE_REVISIONS` as every other revision. An unfixable defect
    therefore costs one plan plus that many re-plans and then reaches a human,
    instead of exhausting a fresh remediation cycle forever.

    The scripts are sized for every attempt the bound allows. They are
    deliberately longer than the run needs: a script that runs dry fails with
    "no scripted response left", which says nothing about whether the routing
    was right.

    The same run holds three more facts: a fix that names no regression test
    does not close its defect (the fixer here names none); the defect ledger
    closes each story an ended attempt leaves open, so an audit can tell it from
    a round cut short; and an optional sprint review never rubber-stamps a
    sprint whose tests never passed.
    """
    from app.observability import defect_ledger

    events: list[tuple[str, str, dict[str, Any]]] = []
    monkeypatch.setattr(defect_ledger, "note", lambda event, stage, **fields: events.append((event, stage, fields)))
    _script_through_architecture(agents, _approved_review())
    agents.script("scrum_master", [responds_with(_sprint_plan())])
    attempts_allowed = workflow_module.MAX_MILESTONE_REVISIONS + 1
    agents.script("technical_lead", [responds_with(_milestone("backend"))] * (attempts_allowed + 2))
    agents.script("specialist_backend", [responds_with(_specialist())] * 60)
    # Every verification round keeps finding the same failure.
    agents.script("specialist_testing", [responds_with(_specialist(defects=[_defect()]))] * 60)

    state = start_workflow(
        _graph(), _document(), _repository(tmp_path), "run-blocked", review_policy={SPRINT_REVIEW: True},
    )

    assert state["stage"] == "failed"
    assert not state.get("reviews")
    assert state["remediation"].escalated is True
    assert state["remediation"].defects[0].status == "open"
    assert state["remediation"].attempt == workflow_module.MAX_REMEDIATION_ATTEMPTS
    assert "remediation attempts" in state["error"]
    assert "Booking API returns 500" in state["error"], "the defect report is the sprint evidence"
    assert len(agents.requests["technical_lead"]) == attempts_allowed, (
        "the sprint is re-planned up to the revision limit and then escalated, "
        "not re-planned indefinitely"
    )
    # The record of the failed sprint includes the round that ended it. It was
    # written from the cycle as it stood before that round, so it reported one
    # round and one defect fewer, and a sprint that "exhausted remediation
    # attempts" with nothing open.
    # And the lead planning it again is told what stopped the attempt before.
    second = agents.requests["technical_lead"][1]
    replan = "\n".join(str(m.get("content", "")) for m in second["messages"])
    assert "already been attempted and was not accepted" in replan
    assert "Booking API returns 500" in replan
    cycle = state["remediation"]
    last = state["sprint_attempts"][-1]
    assert last["status"] == "Failed"
    assert last["rounds"] == len(cycle.test_runs)
    assert len(last["defects"]) == len(cycle.defects)
    assert [d["status"] for d in last["defects"]].count("open") == sum(
        1 for d in cycle.defects if d.status == "open"
    ) > 0
    left = [fields for event, stage, fields in events if event == "left open" and stage.startswith("test_round_")]
    assert len(left) >= attempts_allowed, "each ended attempt closes the stories it leaves open"
    assert all("remediation attempts" in fields["detail"] for fields in left)
    assert "planned again" in left[0]["detail"]
    assert "escalated to a person" in left[-1]["detail"]


def test_a_defect_only_about_a_locked_test_beyond_repair_goes_to_no_fixer(
    agents: ScriptedAgents, tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Once the suite may not be repaired again, the round is told which locked
    tests cannot pass, and a defect about them alone is set aside: a fixer
    would only answer that it may not change the locked suite."""
    from app.graph import acceptance_nodes

    broken = "`acceptance/a.spec.js` line 9: `[AC-1] books` looks for `second`, a value the test made itself"
    monkeypatch.setattr(acceptance_nodes, "acceptance_for_round", lambda state: ("", [broken]))
    # The suite's repairs spent for that test.
    monkeypatch.setattr(acceptance_nodes, "may_repair", lambda state, broken: False)
    _script_through_architecture(agents, _approved_review())
    _script_through_sprint(agents)
    unfixable = _defect(owner="testing", description="AC-1 locked test looks for a value it never entered")
    agents.script("specialist_testing", [responds_with(_specialist()), responds_with(_specialist(defects=[unfixable]))])

    state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-unrepairable")

    assert state["stage"] == "complete", state.get("error")
    verification = "\n".join(str(m.get("content", "")) for m in agents.requests["specialist_testing"][1]["messages"])
    assert "cannot pass whatever is built (AC-1)" in verification and broken in verification
    assert not (state.get("remediation") and state["remediation"].defects)


# --------------------------------------------------------------------------
# Mandatory approval gate (Step 3.2) driven through the controller
# --------------------------------------------------------------------------


def test_a_paused_write_is_a_typed_request_and_its_approval_lands_though_every_invoke_carries_the_run_id(
    agents: ScriptedAgents, tmp_path: Any
) -> None:
    """A write pauses the run with a typed approval request, and the resume applies its input even though the
    run id never changes.

    The runner passes the same `run_id` to `start_workflow` and to every
    `resume_pending_approval` that follows. LangGraph reserves the config key
    `run_id`: it copies the value into checkpoint metadata, and an invoke whose
    run id equals the checkpoint's is treated as re-entry into an already
    running invocation, so its input is discarded without a node running.

    Keying our id as `app_run_id` is what keeps that from happening. Every other
    test here omits `run_id` entirely, which is why the workflow could ship for
    weeks with every approval silently dropped: an unattended run re-answered
    one gate until MAX_GATES_PER_STAGE failed it, and a supervised run sat back
    down at the gate the human had just released.
    """
    graph = _graph()
    _script_intake(agents, pause_for_approval())
    agents.script("principal_architect", [responds_with(_spec())])
    agents.script("architecture_review", [responds_with(_approved_review())])
    _script_through_sprint(agents)

    run_id = "run-carried-id"
    state = start_workflow(
        graph, _document(), _repository(tmp_path), "run-carried", run_id=run_id
    )
    assert state["stage"] == "awaiting_approval:product_manager"
    approval = state["pending_approval"]
    assert (approval.artifact_path, approval.requested_by, approval.risk_level) == ("intake.md", "product_manager", "low")
    assert state["pending_inner_thread_id"].startswith("run-carried:product_manager")

    state = resume_pending_approval(
        graph, "run-carried", approve_write_decision(), run_id=run_id
    )

    assert state["stage"] != "awaiting_approval:product_manager", (
        "the approval was dropped: the graph came back on the same gate having "
        "run no node, which is the loop that exhausts MAX_GATES_PER_STAGE"
    )
    assert state["stage"] == "complete"
    assert state["pending_approval"] is None
    assert state["product_intake"].product_name == "Acme Scheduling"


def test_rejecting_a_write_still_lets_the_agent_finish_without_the_artifact(
    agents: ScriptedAgents, tmp_path: Any
) -> None:
    """Rejection blocks the file, not the workflow; the agent continues, told why."""
    graph = _graph()
    _script_intake(agents, pause_for_approval())
    agents.script("principal_architect", [responds_with(_spec())])
    agents.script("architecture_review", [responds_with(_approved_review())])
    _script_through_sprint(agents)

    start_workflow(graph, _document(), _repository(tmp_path), "run-reject-write")
    state = resume_pending_approval(graph, "run-reject-write", reject_write_decision("Not accurate yet"))

    assert state["stage"] == "complete", state.get("error")


def test_a_specialist_can_pause_for_approval_and_resume_on_the_right_task(
    agents: ScriptedAgents, tmp_path: Any
) -> None:
    """A per-task specialist pause must resume that task, not restart the milestone."""
    graph = _graph()
    _script_through_architecture(agents, _approved_review())
    agents.script("scrum_master", [responds_with(_sprint_plan())])
    agents.script("technical_lead", [responds_with(_milestone("backend", "testing"))])
    agents.script("specialist_backend", [pause_for_approval("api.md", "API draft"), responds_with(_specialist())])
    agents.script("specialist_testing", [responds_with(_specialist()), responds_with(_specialist())])
    agents.script("milestone_reviewer", [responds_with(_milestone_review())])
    agents.script("security_reviewer", [responds_with(_security_review())])

    state = start_workflow(graph, _document(), _repository(tmp_path), "run-specialist-pause")
    assert state["stage"] == "awaiting_approval:specialist_backend_0"
    assert state["pending_inner_thread_id"].startswith("run-specialist-pause:specialist_backend_0")

    state = resume_pending_approval(graph, "run-specialist-pause", approve_write_decision())

    assert state["stage"] == "complete", state.get("error")
    assert set(state["specialist_outputs"]) == {"specialist_backend_0", "specialist_testing_1"}


# --------------------------------------------------------------------------
# Optional user review sessions (Step 3.3) driven through the controller
# --------------------------------------------------------------------------


def test_specification_review_pauses_after_the_architecture_gate_passes(
    agents: ScriptedAgents, tmp_path: Any
) -> None:
    """An optional review runs only after the mandatory reviewer already approved."""
    _script_through_architecture(agents, _approved_review())

    state = start_workflow(
        _graph(),
        _document(),
        _repository(tmp_path),
        "run-spec-review",
        review_policy={SPECIFICATION_REVIEW: True},
        reviewer="alice",
    )

    assert state["stage"] == "awaiting_user_review:technical_specification"
    review = state["pending_review"]
    assert review.status is ReviewRequestStatus.PENDING
    assert review.reviewer == "alice"
    assert review.revision == 1
    assert review.thread_id == "run-spec-review"


@pytest.mark.parametrize("decision, status, comments", [
    (approve_decision("Looks good"), ReviewRequestStatus.APPROVED, ["Looks good"]),
    # A skip must never look like an approval was given.
    (skip_decision(), ReviewRequestStatus.SKIPPED, []),
])
def test_an_answered_specification_review_continues_and_records_the_answer(
    agents: ScriptedAgents, tmp_path: Any, decision: dict[str, Any], status: ReviewRequestStatus, comments: list[str]
) -> None:
    graph = _graph()
    _script_through_architecture(agents, _approved_review())
    _script_through_sprint(agents)
    start_workflow(graph, _document(), _repository(tmp_path), "run-spec", review_policy={SPECIFICATION_REVIEW: True})

    state = resume_pending_review(graph, "run-spec", decision)

    assert state["stage"] == "complete", state.get("error")
    assert state["reviews"][SPECIFICATION_REVIEW].status is status
    assert state["reviews"][SPECIFICATION_REVIEW].comments == comments


def test_requested_changes_send_the_comment_back_to_the_architect(
    agents: ScriptedAgents, tmp_path: Any
) -> None:
    graph = _graph()
    _script_intake(agents)
    agents.script(
        "principal_architect",
        [responds_with(_spec("first draft")), responds_with(_spec("second draft"))],
    )
    agents.script("architecture_review", [responds_with(_approved_review())] * 2)
    _script_through_sprint(agents)

    start_workflow(
        graph,
        _document(),
        _repository(tmp_path),
        "run-spec-changes",
        review_policy={SPECIFICATION_REVIEW: True},
    )
    state = resume_pending_review(
        graph, "run-spec-changes", request_changes_decision("Add a data retention policy")
    )

    # The second review round opens against revision 2 of the artifact.
    assert state["stage"] == "awaiting_user_review:technical_specification"
    assert state["reviews"][SPECIFICATION_REVIEW].revision == 2

    revision_request = agents.last_request_text("principal_architect")
    assert "Add a data retention policy" in revision_request
    assert "first draft" in revision_request


@pytest.mark.parametrize("decision, error", [
    # A role agent cannot revise anything from an empty change request.
    ({"type": "request_changes", "comment": ""}, "needs a comment"),
    # An unknown decision is not treated as an approval.
    ({"type": "looks_fine_to_me"}, "Unknown review decision"),
])
def test_a_review_answer_nothing_can_act_on_fails_the_run(
    agents: ScriptedAgents, tmp_path: Any, decision: dict[str, Any], error: str
) -> None:
    graph = _graph()
    _script_through_architecture(agents, _approved_review())
    start_workflow(graph, _document(), _repository(tmp_path), "run-bad", review_policy={SPECIFICATION_REVIEW: True})

    state = resume_pending_review(graph, "run-bad", decision)

    assert state["stage"] == "failed"
    assert error in state["error"]


def test_repeated_change_requests_stop_at_the_rerun_limit(agents: ScriptedAgents, tmp_path: Any) -> None:
    """A review that never converges must escalate instead of rerunning forever."""
    graph = _graph()
    _script_intake(agents)
    agents.script("stack_selector", [responds_with(_stack_selector())] * 4)
    agents.script("principal_architect", [responds_with(_spec())] * 4)
    agents.script("architecture_review", [responds_with(_approved_review())] * 4)

    start_workflow(
        graph,
        _document(),
        _repository(tmp_path),
        "run-review-limit",
        review_policy={SPECIFICATION_REVIEW: True},
    )

    state = resume_pending_review(graph, "run-review-limit", request_changes_decision("first pass"))
    assert state["stage"] == "awaiting_user_review:technical_specification"

    state = resume_pending_review(graph, "run-review-limit", request_changes_decision("second pass"))
    assert state["stage"] == "awaiting_user_review:technical_specification"

    state = resume_pending_review(graph, "run-review-limit", request_changes_decision("third pass"))
    assert state["stage"] == "failed"
    # The message now names the stage and how to lift the limit, rather
    # than the phrase "automatic reruns".
    assert "the configured limit" in state["error"]
    assert "WORKFLOW_MAX_REVIEW_RERUNS" in state["error"]


def test_a_changes_required_with_no_findings_is_re_reviewed_not_acted_on(
    agents: ScriptedAgents, tmp_path: Any
) -> None:
    """A review that asks for changes but names no structured finding is sent back.

    `findings` is the only field the revision loop can gate on, so a reviewer
    that buries a blocking defect in `acceptance_evidence` hands the technical
    lead free text: no severity, no required remediation, and nothing for
    `_findings_that_block` to see. Observed on one run, where the
    deterministic cross-file checks told the reviewer a module script tag was
    loading a CommonJS file, the reviewer wrote that in `acceptance_evidence`
    and left `findings` empty, and three revisions later the file was unchanged
    because no task was ever pointed at it.

    The review is re-run on a fresh conversation first. Only when the reviewer
    still produces no findings does the free text become the revision request -
    and that fallback is covered by the tests on
    `_milestone_changes_requested`.
    """
    graph = _graph()
    _script_through_architecture(agents, _approved_review())
    agents.script("scrum_master", [responds_with(_sprint_plan())])
    agents.script("technical_lead", [responds_with(_milestone("testing"))] * 4)
    agents.script("specialist_testing", [responds_with(_specialist())] * 12)
    # First review: changes_required, but the defect is only in the evidence.
    # Second review: the same verdict, now with a real finding. Every review
    # after that accepts, so the revised sprint passes and the run ends.
    agents.script(
        "milestone_reviewer",
        [
            responds_with(
                MilestoneReviewOutput(
                    status="changes_required",
                    findings=[],
                    acceptance_evidence="index.html loads app.js as a module but app.js is CommonJS.",
                    documentation_reviewed=True,
                    tests_reviewed=True,
                )
            ),
            responds_with(
                MilestoneReviewOutput(
                    status="changes_required",
                    findings=[
                        MilestoneReviewFinding(
                            severity="blocking",
                            category="correctness",
                            description="app.js is CommonJS but loaded as a module.",
                            affected_files=["index.html", "app.js"],
                            required_remediation="Load app.js as a classic script.",
                        )
                    ],
                    acceptance_evidence="Re-checked the script tag.",
                    documentation_reviewed=True,
                    tests_reviewed=True,
                )
            ),
        ]
        + [responds_with(_milestone_review())] * 6,
    )
    agents.script("security_reviewer", [responds_with(_security_review())] * 4)

    state = start_workflow(
        graph, _document(), _repository(tmp_path), "run-no-findings",
    )

    # The reviewer was asked again rather than the lead being sent free text.
    assert len(agents.requests["milestone_reviewer"]) >= 2
    # The first hand-back to the lead carried the structured finding, not the
    # evidence prose alone: without the re-review the lead's first request would
    # contain the module/commonjs sentence from `acceptance_evidence` and no
    # remediation instruction at all.
    lead_requests = agents.requests["technical_lead"]
    assert "classic script" in lead_requests[1]["messages"][-1]["content"]


def test_sprint_review_pauses_after_tests_pass_and_can_be_approved(
    agents: ScriptedAgents, tmp_path: Any
) -> None:
    graph = _graph()
    _script_through_architecture(agents, _approved_review())
    _script_through_sprint(agents)

    state = start_workflow(
        graph,
        _document(),
        _repository(tmp_path),
        "run-sprint-review",
        review_policy={SPRINT_REVIEW: True},
    )
    assert state["stage"] == "awaiting_user_review:sprint"
    assert state["remediation"].attempt == 0

    state = resume_pending_review(graph, "run-sprint-review", approve_decision())

    assert state["stage"] == "complete", state.get("error")
    assert state["reviews"][SPRINT_REVIEW].status is ReviewRequestStatus.APPROVED


def test_sprint_review_changes_replan_the_milestone_with_the_comment(
    agents: ScriptedAgents, tmp_path: Any
) -> None:
    graph = _graph()
    _script_through_architecture(agents, _approved_review())
    agents.script("scrum_master", [responds_with(_sprint_plan())])
    agents.script("technical_lead", [responds_with(_milestone("testing"))] * 2)
    agents.script("specialist_testing", [responds_with(_specialist())] * 4)
    agents.script("milestone_reviewer", [responds_with(_milestone_review())] * 2)
    agents.script("security_reviewer", [responds_with(_security_review())] * 2)

    start_workflow(
        graph,
        _document(),
        _repository(tmp_path),
        "run-sprint-changes",
        review_policy={SPRINT_REVIEW: True},
    )
    state = resume_pending_review(graph, "run-sprint-changes", request_changes_decision("Add an audit log"))

    assert state["stage"] == "awaiting_user_review:sprint"
    assert "Add an audit log" in agents.last_request_text("technical_lead")


# --------------------------------------------------------------------------
# Per-sprint test and bug-remediation loop (Step 5.4)
# --------------------------------------------------------------------------


def test_a_reported_failure_becomes_a_tracked_defect_routed_to_its_owner(
    agents: ScriptedAgents, tmp_path: Any
) -> None:
    """The core of Step 5.4: a failure is tracked, owned, fixed, and re-tested."""
    _script_through_architecture(agents, _approved_review())
    agents.script("scrum_master", [responds_with(_sprint_plan())])
    agents.script("technical_lead", [responds_with(_milestone("backend"))])
    agents.script(
        "specialist_backend",
        [
            responds_with(_specialist(changed_files=["src/api/bookings.py"])),
            # A scripted answer reports a file nothing wrote; the claim is
            # dropped from the record with no model call about it (Q.4).
            responds_with(_specialist(tests=["tests/test_bookings_regression.py"])),
        ],
    )
    agents.script(
        "specialist_testing",
        [
            responds_with(_specialist(defects=[_defect(owner="backend")])),
            responds_with(_specialist()),
        ],
    )
    agents.script("milestone_reviewer", [responds_with(_milestone_review())])
    agents.script("security_reviewer", [responds_with(_security_review())])

    state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-defect-loop")

    assert state["stage"] == "complete", state.get("error")

    cycle = state["remediation"]
    assert len(cycle.defects) == 1
    defect = cycle.defects[0]
    assert defect.owner == "backend"
    assert defect.status == "fixed"
    assert defect.regression_test == "tests/test_bookings_regression.py"
    assert [run.passed for run in cycle.test_runs] == [False, True]

    # The defect was routed to the owner with enough detail to act on.
    fix_request = agents.last_request_text("specialist_backend")
    assert "Booking API returns 500" in fix_request
    assert "500 Internal Server Error" in fix_request
    assert "regression test" in fix_request


def test_multiple_defects_are_each_routed_to_their_own_owner(agents: ScriptedAgents, tmp_path: Any) -> None:
    """Every defect gets worked; none is skipped as the open set shrinks."""
    _script_through_architecture(agents, _approved_review())
    agents.script("scrum_master", [responds_with(_sprint_plan())])
    agents.script("technical_lead", [responds_with(_milestone("backend"))])
    agents.script("specialist_backend", [responds_with(_specialist()), responds_with(_specialist(tests=["t1"]))])
    agents.script("specialist_database", [responds_with(_specialist(tests=["t2"]))])
    agents.script("specialist_ui_ux", [responds_with(_specialist(tests=["t3"]))])
    agents.script(
        "specialist_testing",
        [
            responds_with(
                _specialist(
                    defects=[
                        _defect(owner="backend", description="API 500"),
                        _defect(owner="database", description="Missing index").model_copy(update={"actual_behavior": "Query took 1200ms without index"}),
                        _defect(owner="ui_ux", description="Broken layout").model_copy(update={"actual_behavior": "Text clipped at small viewport"}),
                    ]
                )
            ),
            responds_with(_specialist()),
        ],
    )
    agents.script("milestone_reviewer", [responds_with(_milestone_review())])
    agents.script("security_reviewer", [responds_with(_security_review())])

    state = start_workflow(_graph(), _document(), _repository(tmp_path), "run-multi-defect")

    assert state["stage"] == "complete", state.get("error")
    cycle = state["remediation"]
    assert len(cycle.defects) == 3
    assert all(defect.status == "fixed" for defect in cycle.defects), "no defect was skipped"
    assert [defect.regression_test for defect in cycle.defects] == ["t1", "t2", "t3"]


def test_a_defect_fix_can_pause_for_approval_and_resume_on_the_same_defect(
    agents: ScriptedAgents, tmp_path: Any
) -> None:
    """A pause mid-remediation must resume that defect, not restart the round."""
    graph = _graph()
    _script_through_architecture(agents, _approved_review())
    agents.script("scrum_master", [responds_with(_sprint_plan())])
    agents.script("technical_lead", [responds_with(_milestone("backend"))])
    agents.script(
        "specialist_backend",
        [
            responds_with(_specialist()),
            pause_for_approval("fix.md", "Proposed fix"),
            responds_with(_specialist(tests=["tests/test_fix.py"])),
        ],
    )
    agents.script(
        "specialist_testing",
        [responds_with(_specialist(defects=[_defect()])), responds_with(_specialist())],
    )
    agents.script("milestone_reviewer", [responds_with(_milestone_review())])
    agents.script("security_reviewer", [responds_with(_security_review())])

    state = start_workflow(graph, _document(), _repository(tmp_path), "run-fix-pause")
    assert state["stage"] == "awaiting_approval:defect_fix_1_0"

    state = resume_pending_approval(graph, "run-fix-pause", approve_write_decision())

    assert state["stage"] == "complete", state.get("error")
    assert state["remediation"].defects[0].status == "fixed"


def test_a_verification_round_can_pause_for_approval_and_resume(
    agents: ScriptedAgents, tmp_path: Any
) -> None:
    """The test round's own artifact write is gated like any other."""
    graph = _graph()
    _script_through_architecture(agents, _approved_review())
    agents.script("scrum_master", [responds_with(_sprint_plan())])
    agents.script("technical_lead", [responds_with(_milestone("testing"))])
    agents.script(
        "specialist_testing",
        [responds_with(_specialist()), pause_for_approval("results.md", "Test results"), responds_with(_specialist())],
    )
    agents.script("milestone_reviewer", [responds_with(_milestone_review())])
    agents.script("security_reviewer", [responds_with(_security_review())])

    state = start_workflow(graph, _document(), _repository(tmp_path), "run-test-pause")
    assert state["stage"] == "awaiting_approval:test_round_0"

    state = resume_pending_approval(graph, "run-test-pause", approve_write_decision())

    assert state["stage"] == "complete", state.get("error")


# ---------------------------------------------------------------------------
# Anything that sets `stage` must name a node
#
# `_route_from_stage` returns the value verbatim and the edge map is keyed by
# `_NODE_NAMES`, so a stage that is not a node is a KeyError that kills the run.
# The structured-response retry set `stage` to the stage's own name
# (`specialist_ui_ux_0`) and took down the run it existed to rescue.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("stage, node", [
    ("specialist_ui_ux_0", "specialist_dispatch"), ("specialist_testing_11", "specialist_dispatch"),
    ("test_round_7", "test_and_triage"), ("defect_fix_3_12", "defect_remediation"),
    ("principal_architect", "principal_architect"), ("scrum_master", "scrum_master"),
    # Better a failed run than a KeyError that kills the process.
    ("something_invented", "failed"),
])
def test_every_stage_resolves_to_a_real_node(stage: str, node: str) -> None:
    from app.graph.workflow import _NODE_NAMES, _owning_node

    assert _owning_node(stage) == node and node in _NODE_NAMES


def test_the_structured_retry_targets_a_routable_node():
    """The exact regression: the retry's stage must be dispatchable."""
    from types import SimpleNamespace

    from app.graph.workflow import _NODE_NAMES, _run_gated_agent

    class _NoStructured:
        def invoke(self, request, config=None):
            return {"messages": [SimpleNamespace(type="ai", content="prose")]}

    for stage in ("specialist_ui_ux_0", "test_round_1", "principal_architect"):
        update = _run_gated_agent(
            {"stage": stage, "repository": SimpleNamespace(root_path="/w")},
            {"configurable": {"thread_id": "t"}},
            stage_name=stage,
            agent=_NoStructured(),
            initial_request={"messages": []},
            output_key="out",
            next_stage="complete",
        )
        assert update["stage"] in _NODE_NAMES, f"retry from {stage} routes nowhere"


def _review_asking_for_changes() -> MilestoneReviewOutput:
    return MilestoneReviewOutput(
        status="changes_required",
        findings=[MilestoneReviewFinding(
            severity="major", category="correctness",
            description="Two concurrent deletes of one note both answer 204.",
            affected_files=["src/app.py"], required_remediation="Answer 404 to the second.",
        )],
        acceptance_evidence="The tests pass; one defect no test checks.",
        documentation_reviewed=True, tests_reviewed=True,
    )


@pytest.mark.parametrize("fast", [True, False])
def test_a_review_still_asking_for_changes_at_the_limit(agents: ScriptedAgents, tmp_path: Any, monkeypatch: pytest.MonkeyPatch, fast: bool) -> None:
    """Owner, 2026-10-15: in fast delivery the findings become recorded risks and the run goes on.

    One run's reviews found new, different findings each round while every
    test passed; the third would have stopped the run for a person.
    """
    monkeypatch.setattr(workflow_module, "_fast_delivery", lambda: fast)
    _script_through_architecture(agents, _approved_review())
    agents.script("scrum_master", [responds_with(_sprint_plan())])
    agents.script("technical_lead", [responds_with(_milestone("testing"))] * 6)
    agents.script("specialist_testing", [responds_with(_specialist())] * 20)
    agents.script("milestone_reviewer", [responds_with(_review_asking_for_changes())] * 6)
    agents.script("security_reviewer", [responds_with(_security_review())] * 6)

    state = start_workflow(_graph(), _document(), _repository(tmp_path), f"run-review-limit-{fast}")

    if fast:
        assert state["stage"] == "complete", state.get("error")
        risked = [d for d in state.get("decisions") or [] if "record the findings as risks" in str(d.get("decision"))]
        assert risked
        # One send-back, as the architecture review allows in fast delivery.
        assert "after 1 revision(s)" in str(risked[0].get("question")), risked[0]
    else:
        assert state["stage"] != "complete"
        assert "still required changes" in str(state.get("error") or "")
