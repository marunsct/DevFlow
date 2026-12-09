"""The plan gate (plan WS.3): the sprint plan waits for the owner's go before any sprint is built.

A run's review policy holds it (`sprint_plan`, chosen per run with the other reviews, and changeable while the run is
live). With it on, the scrum master's plan goes to `user_review_sprint_plan` instead of straight to the technical
lead. The owner answers with a go, or with a direction: the scrum master then plans again with the owner's words in
its request. Nobody answering is an answer too: after the gate's time the run goes on by itself, and its decision
record says so (`app.server.approval_timeouts`).

Before the gate, whether or not it is on, the plan's first sprint is kept a walking skeleton (LF.2112): the planner is
told what sprint 1 holds (`SKELETON_RULE`), and adopted advice it places there is moved to sprint 2
(`with_the_skeleton_bare`).
"""

from __future__ import annotations

import logging
import os
import re
from typing import Any

#: How long the plan gate waits for the owner before the run goes on by itself, when the run sets no time of its own.
DEFAULT_PLAN_GATE_MINUTES = 15
#: The stage a run waiting at the plan gate is in.
PLAN_GATE_STAGE = "awaiting_user_review:sprint_plan"


def plan_gate_minutes() -> int:
    """Minutes the plan gate waits: `PLAN_GATE_MINUTES`, else `DEFAULT_PLAN_GATE_MINUTES`; never less than 1."""
    raw = os.environ.get("PLAN_GATE_MINUTES", "").strip()
    try:
        return max(1, int(raw)) if raw else DEFAULT_PLAN_GATE_MINUTES
    except ValueError:
        return DEFAULT_PLAN_GATE_MINUTES


def _status_of(review: Any) -> str:
    status = review.get("status") if isinstance(review, dict) else getattr(review, "status", "")
    return str(getattr(status, "value", status) or "")


def owners_changes_to_the_plan(state: Any) -> list[str]:
    """What the owner asked to change at the plan gate, when the plan was sent back; [] otherwise.

    Only while the gate's review stands at "changes requested": a revision comment from any other review never
    reaches the scrum master through here.
    """
    from app.graph.workflow import SPRINT_PLAN_REVIEW

    review = (state.get("reviews") or {}).get(SPRINT_PLAN_REVIEW)
    if review is None or _status_of(review) != "changes_requested":
        return []
    return [str(comment).strip() for comment in state.get("revision_comments") or [] if str(comment).strip()]


def the_owners_direction(changes: list[str], previous_plan: str) -> str:
    """What the scrum master's request adds when the owner sent the plan back at the plan gate."""
    if not changes:
        return ""
    asked = "\n".join(f"- {change}" for change in changes)
    earlier = f"\n\nThe plan the owner read:\n{previous_plan.strip()}" if previous_plan.strip() else ""
    return (
        "\n\nTHE OWNER'S DIRECTION AT THE PLAN GATE\n"
        "The owner read your sprint plan before any sprint was built and asked for these changes:\n"
        f"{asked}\n"
        "Plan the sprints again so that every change asked for is made. Keep each part of the plan the owner "
        "did not ask to change, and keep every acceptance criterion in exactly one sprint."
        f"{earlier}"
    )


#: What the sprint planner is told of sprint 1 (LF.2112), beside the criteria it plans against.
SKELETON_RULE = (
    "In a plan of more than one sprint, sprint 1 is the thinnest whole path through every layer of the product, and "
    "nothing more: the product starts; it serves its page when it has one; an account is made and signs in when it "
    "has accounts; one record is made and read back; the store's first migration and the container file are written "
    "when the specification names them. Sprint 1 builds none of the specialists' adopted advice: each advice id goes "
    "in the `advice` of a later sprint. What later sprints build on is never left failing past sprint 1, so keep "
    "sprint 1 small enough to make every one of its criteria pass.\n\n"
)


def with_the_skeleton_bare(plan: Any) -> tuple[Any, list[str]]:
    """`plan` with the adopted advice its first sprint holds moved to the second, and a note of what moved.

    Measured on a medium run: sprint 1 (sign-up and sign-in) carried 15 adopted specialist items - a rate limit, token
    rotation, a key file - beside its six criteria, ran 307 active minutes against a budget of 234, and ended with
    sign-up deferred; the rate limit it carried later made the suite unable to pass as a whole. The first sprint of a
    plan of more than one sprint is the walking skeleton later sprints build on, so its advice is built in the next
    sprint, which owes it from then on. A scope line naming a moved id and no criterion moves with it; one that names a
    criterion too stays, without the id, since the criterion is sprint 1's. A plan of one sprint is unchanged.
    """
    import re

    from app.agents.advice_review import ITEM_ID, placed_in
    from app.acceptance.junit import tags_in

    sprints = list(getattr(plan, "sprints", None) or [])
    if len(sprints) < 2:
        return plan, []
    first, second = sprints[0], sprints[1]
    moving = placed_in(first)
    if not moving:
        return plan, []
    scope = [str(line) for line in getattr(first, "in_scope", None) or []]
    moved_lines = [line for line in scope if ITEM_ID.search(line) and not tags_in(line)]
    kept_lines = [" ".join(re.sub(r"[(\[]?\s*" + ITEM_ID.pattern + r"\s*[)\],;]?", " ", line).split())
                  if ITEM_ID.search(line) else line for line in scope if line not in moved_lines]
    sprints[0] = first.model_copy(update={"advice": [], "in_scope": kept_lines})
    held = list(getattr(second, "advice", None) or [])
    sprints[1] = second.model_copy(update={
        "advice": held + [ident for ident in moving if ident not in held],
        "in_scope": list(getattr(second, "in_scope", None) or []) + moved_lines})
    return plan.model_copy(update={"sprints": sprints}), [
        f"Sprint 1 is the walking skeleton later sprints build on: its adopted advice {', '.join(moving)} is built "
        "in sprint 2."]


#: What a skeleton sprint builds when the specification has it, how the specification names it, and how sprint 1's own
#: words name it (LF.2133). A sprint 1 that names it in any of these words keeps it; only a clear absence is sent back.
_SKELETON_PARTS = (
    ("the first migration of the store",
     re.compile(r"\bmigrations?\b", re.I),
     re.compile(r"\bmigrat\w*|\bschema\b|\btables?\b|\bdatabase (?:setup|set up|initiali[sz]\w*)", re.I)),
    ("the container file",
     re.compile(r"\bdockerfile\b|\bdocker[- ]?compose\b|\bcompose\.ya?ml\b|\bcontainer (?:file|image)s?\b"
                r"|\bdocker image\b", re.I),
     re.compile(r"\bdocker\w*|\bcompose\b|\bcontaineri?\w*", re.I)),
)


#: Sprint 1's own words naming a page it serves.
_SERVES_A_PAGE = (r"\bpages?\b|\bui\b|\bfront[- ]?end\b|\bhtml\b|\bscreens?\b|\bspa\b|\bindex\.html\b|\bbrowser\b"
                  r"|\bweb app\b|\bserved at `?/`?(?![\w/])")


#: The product kinds whose page a service serves beside its interface, so a sprint can build the one without the other.
#: A browser app is its page: every one of its sprints builds it.
_A_PAGE_BESIDE_A_SERVICE = frozenset({"fullstack"})


def _the_page_kinds() -> frozenset[str]:
    from app.acceptance.foundation_smoke import PAGE_BY_KIND

    return frozenset(PAGE_BY_KIND) & _A_PAGE_BESIDE_A_SERVICE


def _the_product_kind(state: Any) -> str:
    """The product's kind: the scaffolded pack's, else the chosen stack's; "" when neither is known."""
    try:
        from app.stacks import contract

        found = contract.the_pack(state["repository"].root_path)
        if found is not None and getattr(found[0], "kind", ""):
            return str(found[0].kind)
    except Exception:  # noqa: BLE001 - the stack's word instead
        pass
    stack = getattr(state.get("stack_selection"), "technology_stack", None)
    return str(getattr(stack, "product_kind", "") or "")


def _the_specification_s_own_text(specification: Any) -> str:
    if specification is None:
        return ""
    if hasattr(specification, "model_dump"):
        specification = specification.model_dump()
    if not isinstance(specification, dict):
        return str(specification)
    skipped = {"specialist_advice_decisions", "open_questions"}

    def flat(value: Any) -> str:
        if isinstance(value, dict):
            return "\n".join(flat(item) for item in value.values())
        if isinstance(value, (list, tuple)):
            return "\n".join(flat(item) for item in value)
        return str(value or "")

    return "\n".join(flat(value) for key, value in specification.items() if key not in skipped)


def what_the_skeleton_misses(state: Any, plan: Any) -> list[str]:
    """What sprint 1 of a plan of more than one sprint leaves out of the walking skeleton the specification asks for:
    a served page when the product has a page, the store's first migration when the specification names migrations,
    the container file when it names one; [] for a plan of one sprint, or a sprint 1 that names each (LF.2133).

    Measured on a medium run: the plan left the page, the migrations and the container to the last sprint; the page was
    never served in 30 hours, and every page test failed from sprint 1 to the end. Read from sprint 1's own words and
    its criteria's texts, so only a clear absence is named. Never raises.
    """
    try:
        sprints = list(getattr(plan, "sprints", None) or [])
        if len(sprints) < 2:
            return []
        first = sprints[0]
        texts = {str(c.id): str(c.text) for c in _the_criteria(state)}
        words = "\n".join([
            str(getattr(first, "goal", "") or ""), str(getattr(first, "user_value", "") or ""),
            *(str(line) for name in ("in_scope", "acceptance_criteria", "test_strategy")
              for line in getattr(first, name, None) or []),
            *(texts.get(str(ident), "") for ident in getattr(first, "criteria", None) or []),
        ])
        missing: list[str] = []
        if _the_product_kind(state) in _the_page_kinds() and not re.search(_SERVES_A_PAGE, words, re.I):
            missing.append("the product's page served at its address")
        specification = _the_specification_s_own_text(state.get("technical_specification"))
        for what, named, built in _SKELETON_PARTS:
            if named.search(specification) and not built.search(words):
                missing.append(what)
        return missing
    except Exception:  # noqa: BLE001 - the plan goes on as planned
        logging.getLogger(__name__).debug("Could not read what the skeleton sprint misses", exc_info=True)
        return []


def _the_criteria(state: Any) -> list[Any]:
    try:
        from app.acceptance import suite

        return list(suite.criteria(state["repository"].root_path))
    except Exception:  # noqa: BLE001 - sprint 1's own words alone
        return []


def the_skeleton_s_missing_parts(missing: list[str]) -> str:
    """What the scrum master's request adds when its plan's sprint 1 left part of the walking skeleton out (LF.2133)."""
    if not missing:
        return ""
    return (
        "\n\nTHE WALKING SKELETON IS NOT WHOLE\n"
        "Your last plan's sprint 1 leaves out what the specification asks the thinnest whole path to hold: "
        + "; ".join(missing) + ". Plan the sprints again with each of these in sprint 1's `in_scope`, built and "
        "passing there, and keep every other part of the plan as it was.\n"
    )


def after_the_plan(update: dict[str, Any], gate_on: bool, answered_the_owner: bool) -> dict[str, Any]:
    """The scrum master's finished update, sent to the plan gate when it is on.

    Only a plan handed to the technical lead goes to the gate: a planner asked once more, or a run failed for a plan
    that assigns nothing, goes where it was going. The owner's direction, once planned with, is cleared so the
    technical lead does not read it as a revision of its own plan.
    """
    if update.get("stage") != "technical_lead":
        return update
    if answered_the_owner:
        update["revision_comments"] = []
    if gate_on:
        update["stage"] = "user_review_sprint_plan"
    return update
