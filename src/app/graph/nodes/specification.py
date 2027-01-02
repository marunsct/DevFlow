"""The specification: the principal architect writes it and the architecture review reads it.

    principal_architect -> architecture_review -> (user_review_specification) -> scaffold

See `app.graph.nodes` for how these are registered and why their helpers are
imported from `app.graph.workflow` when they run.
"""

from __future__ import annotations

import logging
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.runnables import RunnableConfig

from app.graph.context import GraphContext
from app.graph.workflow import WorkflowGraphState

#: The workflow's logger: the nodes log as they did inside the builder.
logger = logging.getLogger("app.graph.workflow")


def principal_architect_node(state: WorkflowGraphState, config: RunnableConfig, ctx: GraphContext) -> dict[str, Any]:
    from app.graph.workflow import (
        MAX_SPECIFICATION_REPAIRS, _a_model_to_revise_with, _as_text, _collect_required_changes,
        _fast_delivery, _hand_back, _incomplete_specification_sections, _missing_upstream,
        _record_document, _run_gated_agent, _settings_it_cannot_start_without, _the_layout_repair,
        _the_review_s_findings_are_open, _the_scaffold_s_layout, _the_served_files_the_plan_leaves_out,
        _the_startup_repair, _with_the_sections_it_dropped, build_architecture_request,
        build_architecture_revision_request, create_principal_architect_agent, render_specification,
    )

    missing = _missing_upstream(state, "product_intake", "tools_models")
    if missing is not None:
        return missing

    # A rejected specification must come back with the reasons attached,
    # otherwise the architect reproduces the version that was rejected.
    required_changes = _collect_required_changes(state)
    previous_specification = state.get("technical_specification")
    if required_changes and previous_specification is not None:
        request = build_architecture_revision_request(
            previous_specification_text=previous_specification.model_dump_json(indent=2) if hasattr(previous_specification, "model_dump_json") else __import__("json").dumps(previous_specification, indent=2),
            required_changes=required_changes,
            product_intake_text=_as_text(state.get("product_intake")),
            tools_and_models_text=_as_text(state.get("tools_models")),
            stack_selection_text=_as_text(state.get("stack_selection")),
            repository=state["repository"],
            document=state["document"],
            advice=state.get("specialist_advice"),
        )
    else:
        request = build_architecture_request(
            _as_text(state.get("product_intake")),
            _as_text(state.get("tools_models")),
            _as_text(state.get("stack_selection")),
            state["repository"],
            state["document"],
            advice=state.get("specialist_advice"),
        )
        # A seeded codebase's map: the specification extends what exists (plan WS.7).
        from app.agents.code_map import with_the_map

        request = with_the_map(request, state["repository"].root_path)

    # The open questions' assumed answers, recorded at intake (plan IN.1).
    from app.agents import assumptions, interface_states

    request["messages"][-1]["content"] += assumptions.block(state)
    # A page's empty, busy and failed states as lines a test can find (PQ.8, `INTERFACE_STATES_AS_CRITERIA`).
    request["messages"][-1]["content"] += interface_states.rule_for(state)
    # A library's contract lines are calls; no other product is offered that form (OR.21).
    from app.acceptance import contract_calls

    request["messages"][-1]["content"] += contract_calls.rule_for(state)
    # The specification's size follows the brief's measured size (Fable review S10, `SPECIFICATION_SIZED_TO_THE_BRIEF`).
    from app.agents import spec_sized

    request["messages"][-1]["content"] += spec_sized.rule_for(state)
    # Fast delivery: the architect writes the core and the other sections
    # are written from it at once. See `app.graph.specification_parts`.
    in_parts = _fast_delivery() and not (required_changes and previous_specification is not None)
    if in_parts:
        from app.graph.specification_parts import CORE_NOTE

        request["messages"][-1]["content"] += CORE_NOTE
    # One naming standard, before any name is written (NAMING_STANDARD).
    from app.stacks.naming import standard_for

    naming = standard_for(getattr(state.get("stack_selection"), "technology_stack", None))
    if naming:
        request["messages"][-1]["content"] += "\n\n" + naming
    # The layout the scaffold will set up, before the file plan is written:
    # cheaper than the repair after it, which on one run never ran. A revision is
    # told too: measured, sent back over the harness's files, it had nothing to answer from.
    request["messages"][-1]["content"] += _the_scaffold_s_layout(state)
    # The design tokens the pack ships, which the interface design names (SK.2 with PQ.6, off until measured).
    from app.agents.domain_craft import tokens_note

    tokens = tokens_note(state.get("stack_pack"))
    if tokens:
        request["messages"][-1]["content"] += "\n\n" + tokens.rstrip() + "\n"
    # The reading done first, by the harness and the build model, and
    # handed over: the architect's reasoning goes on the specification,
    # not on which page to read next. See `app.agents.research_brief`.
    research = str(state.get("architect_research") or "")
    if not research:
        try:
            from app.agents.research_brief import research_notes

            research = research_notes(
                getattr(state.get("stack_selection"), "technology_stack", None),
                getattr(state.get("document"), "text", "") or "",
                ctx.building_model if isinstance(ctx.building_model, BaseChatModel) else None,
                root=state["repository"].root_path,
            )
        except Exception:  # noqa: BLE001 - the architect reads for itself, as before
            logger.warning("Could not do the architect's reading before it began", exc_info=True)
            research = ""
    if research:
        request["messages"][-1]["content"] += "\n\n" + research
    from app.tools.research import researched

    def parts_context() -> str:
        # The advice numbered with its ids and the rule for answering it, as the architect's own request has it
        # (HR2.D.1): as raw JSON it carried no ids, and 224 rounds over 120 runs were spent asking for them.
        from app.agents.specialist_advice import advice_block

        advice = advice_block(state.get("specialist_advice")) if state.get("specialist_advice") else ""
        # The section writers and the settling call are shown the `error_catalogue` description, which states the
        # harness's rule on required values: where the brief gives a result for a blank input, it is the standard
        # (LF.2295). "" otherwise.
        from app.agents.principal_architect import blank_results_note

        blank_results = blank_results_note(getattr(state.get("document"), "text", "") or "").strip()
        return "\n\n".join([
            *(f"--- {title} ---\n{_as_text(state.get(key))[:20_000]}"
              for title, key in (("Product intake", "product_intake"), ("Stack", "stack_selection"))
              if state.get(key)),
            *([blank_results] if blank_results else []),
            *([advice[:20_000]] if advice else []),
            # The pack's design tokens, for the section calls that write the interface design (SK.2 with PQ.6).
            *([tokens.rstrip()] if tokens else []),
        # These calls write the sections that name the runner, the start and the files, and the interface design.
        ]) + interface_states.rule_for(state) + contract_calls.rule_for(state) + spec_sized.rule_for(state) \
            + _the_scaffold_s_layout(state)

    update = None
    how_revised, by_edits = "", False
    # Fast delivery revises in place: only the sections the review's
    # changes touch are rewritten. See `specification_parts.revised_in_place`.
    # No model named means the deployment's own, as the parts writer below
    # already resolves it. Measured live on a local-only run: with none
    # named this path never ran, and the architect's whole-document
    # revision was cut at the output cap three times running.
    revision_model = (
        _a_model_to_revise_with(ctx.judgement_model) if _fast_delivery() and required_changes else ctx.judgement_model
    )
    if (
        _fast_delivery() and required_changes and previous_specification is not None
        and hasattr(previous_specification, "model_dump") and isinstance(revision_model, BaseChatModel)
    ):
        from app.graph import specification_edits
        from app.graph.specification_parts import revised_in_place

        changes = "\n".join(f"- {change}" for change in required_changes)
        revised = None
        # A review's findings are settled by edits; a repair that names its own section is written as before (LF.2604).
        if specification_edits.enabled() and _the_review_s_findings_are_open(state):
            revised, how_revised = specification_edits.revised_by_edits(
                previous_specification, changes, revision_model, parts_context(),
                of_the_brief=[criterion.id for criterion in _the_numbered_criteria(state)])
            by_edits = revised is not None
        if revised is None:
            revised = revised_in_place(previous_specification, changes, revision_model, parts_context())
        if revised is not None:
            update = {"technical_specification": revised, "stage": "architecture_review"}
    if update is None:
        # Built once its reading is known: a stage whose reading was done is offered no lookup, and told of none.
        agent = create_principal_architect_agent(
            model=ctx.judgement_model, checkpointer=ctx.checkpointer, repo_root=ctx.repo_root,
            allow_subdirectories=ctx.allow_subdirectories, researched=bool(research))
        with researched(bool(research)):
            update = _run_gated_agent(
                state,
                config,
                stage_name="principal_architect",
                agent=agent,
                initial_request=request,
                output_key="technical_specification",
                next_stage="architecture_review",
            )
    if research and isinstance(update, dict):
        update["architect_research"] = research
    if not _hand_back(update, "technical_specification") and in_parts:
        from app.graph.specification_parts import with_the_parts_written

        update["technical_specification"] = with_the_parts_written(
            update["technical_specification"], ctx.judgement_model, parts_context(),
        )
    if not _hand_back(update, "technical_specification") and not (required_changes and previous_specification is not None):
        # The first draft's sections compared before its first review; one call settles only the lines that
        # disagree (plan PA.7). See `app.graph.specification_consistency`.
        from app.graph.specification_consistency import settled
        from app.stacks.contract import owned_by_the_harness

        root = state["repository"].root_path
        update["technical_specification"] = settled(
            update["technical_specification"], lambda: _a_model_to_revise_with(ctx.judgement_model), parts_context(),
            state.get("specialist_advice"), kept=lambda path: bool(owned_by_the_harness(root, path)),
            brief=getattr(state.get("document"), "text", "") or "",
        )
    elif not _hand_back(update, "technical_specification"):
        # A revision is held to the harness's rule on required values too: a line accepting one of only whitespace
        # is settled to a refusal, at no call when there is none (LF.2092). Read whole: the sections a revision left
        # empty are the previous specification's below, so they are put back first and held to the rule too (LF.2096).
        # Not where the brief gives a result for a blank input: the brief is the standard (LF.2295).
        from app.graph.specification_consistency import settled

        update["technical_specification"] = settled(
            _with_the_sections_it_dropped(update["technical_specification"], previous_specification),
            lambda: _a_model_to_revise_with(ctx.judgement_model), parts_context(), only_the_harness_rule=True,
            brief=getattr(state.get("document"), "text", "") or "",
        )
    if not _hand_back(update, "technical_specification"):
        # Every contract line one the readers can check, while the specification can still change (Fable deep review
        # 2026-12-10, B8): a line no reader can check is asked for once more as fields, then moved out of the contract.
        from app.acceptance import contract_calls, contract_lines

        update["technical_specification"] = contract_lines.with_the_contract_readable(
            update["technical_specification"], lambda: _a_model_to_revise_with(ctx.judgement_model),
            library=contract_calls.is_a_library(state),
        )
        # An item beyond the brief adopted with no line of the brief quoted is declined (ADVICE_SIZED_TO_THE_BRIEF).
        from app.agents.advice_sized import with_items_beyond_the_brief_declined

        update["technical_specification"] = with_items_beyond_the_brief_declined(
            update["technical_specification"], state.get("specialist_advice"),
            getattr(state.get("document"), "text", "") or "",
        )
        # Past the measured envelope, an item naming behaviour the brief does not name waits until after the brief's
        # criteria (LF.2113): declined, so no sprint owes it and no test is written for it.
        from app.agents import held_to_the_brief

        if held_to_the_brief.held(state):
            update["technical_specification"] = held_to_the_brief.with_advice_beyond_the_brief_held(
                update["technical_specification"], state.get("specialist_advice"),
                getattr(state.get("document"), "text", "") or "",
            )
        # An item asking only for a change to a file the harness keeps is declined, the reason named (LF.1733): no
        # work order may change that file, so adopted it is owed work nobody can do. After the settling pass, so a
        # setting the item also names (`DATA_DIR`) is never taken out of the lines that carry the brief's own ask.
        from app.agents.specialist_advice import with_items_about_kept_files_declined

        update["technical_specification"] = with_items_about_kept_files_declined(
            update["technical_specification"], state.get("specialist_advice"), _the_files_the_harness_keeps(state),
        )
    if not _hand_back(update, "technical_specification"):
        if how_revised:
            from app.graph import specification_edits

            specification_edits.record_the_revision(state, update, by_edits, how_revised)
        # Consumed: the revision request above already delivered them, so
        # a later rerun must not re-apply stale comments.
        update["revision_comments"] = []
        if _the_review_s_findings_are_open(state):
            update["architecture_review_applied"] = state.get("architecture_revision_count", 0)

        # And after a review: a revision sends the sections it changes, and
        # the rest are the previous specification's. One run's architect,
        # sent back on a 60,000-character specification, spent its revision
        # reading that specification out of its own saved conversation to
        # write all of it again.
        if (state.get("specification_repair_count", 0) or required_changes) and previous_specification is not None:
            update["technical_specification"] = _with_the_sections_it_dropped(
                update.get("technical_specification"), previous_specification
            )

        # Each contract line's criterion id checked against the criterion it names, before the line is handed on
        # "word for word" and titles a release probe (deep review 2026-11-25, item 1). See `app.acceptance.contract_ids`.
        from app.acceptance.contract_ids import with_the_ids_checked

        update["technical_specification"] = with_the_ids_checked(
            update.get("technical_specification"), _the_numbered_criteria(state))

        # Each decision naming a candidate records the evidence row it relied on (HK.8).
        from app.stacks.stack_evidence import with_the_rows_relied_on

        update["technical_specification"] = with_the_rows_relied_on(
            update.get("technical_specification"), state["repository"].root_path)
        # Rendered from the decision the pipeline routes on, so the
        # document and the structured answer cannot disagree. See
        # `app.agents.specification_document`.
        rendered = render_specification(
            update["technical_specification"],
            getattr(state.get("product_intake"), "product_name", ""),
        )
        _record_document(state, "docs/technical_specification.md", rendered)

        missing = _incomplete_specification_sections(update.get("technical_specification"))
        repairs = state.get("specification_repair_count", 0)
        # The layout first, on a budget of its own: a file plan that puts the
        # product where the scaffold serves nothing dooms every stage after
        # it. Measured live: this check came last in a chain sharing two
        # repairs, both went to earlier problems, and a specification
        # planning `backend/app/` and `frontend/src/` against a scaffold
        # serving the package's `main.py` and `src/App.tsx` was approved -
        # 28 files were drafted where nothing served them.
        served = [] if missing else _the_served_files_the_plan_leaves_out(update.get("technical_specification"), state)
        layout_repairs = state.get("layout_repair_count", 0) or 0
        required = [] if (missing or served) else _settings_it_cannot_start_without(
            update.get("technical_specification")
        )
        from app.stacks import database_driver

        driverless = [] if (missing or served or required) else database_driver.not_in_the_specification(
            update.get("technical_specification"), state)
        if served and layout_repairs < MAX_SPECIFICATION_REPAIRS:
            update["layout_repair_count"] = layout_repairs + 1
            update["stage"] = "principal_architect"
            update["revision_comments"] = [_the_layout_repair(served, state)]
        elif required and repairs < MAX_SPECIFICATION_REPAIRS:
            update["specification_repair_count"] = repairs + 1
            update["stage"] = "principal_architect"
            update["revision_comments"] = [_the_startup_repair(required)]
        elif driverless and repairs < MAX_SPECIFICATION_REPAIRS:
            update["specification_repair_count"] = repairs + 1
            update["stage"] = "principal_architect"
            update["revision_comments"] = [database_driver.the_repair(driverless)]
        elif missing and repairs < MAX_SPECIFICATION_REPAIRS:
            # Straight back to the architect with the exact field names,
            # without spending an architecture-review cycle on it.
            update["specification_repair_count"] = repairs + 1
            update["stage"] = "principal_architect"
            update["revision_comments"] = [
                "Your structured response left these required sections empty: "
                + ", ".join(missing)
                + ". The document `docs/technical_specification.md` on disk already holds the completed sections. "
                "Do not repeat the existing sections or return the whole document. "
                "Return only the missing fields: "
                + ", ".join(missing)
                + ". Unchanged sections are automatically preserved."
            ]
        elif not missing:
            # Testing nobody here can carry out: a person's check, or an
            # assertion that exits 0 whatever it finds. Same bounded repair
            # path, same reason - the architect can fix it in one pass, and
            # a review cycle would only relay it.
            from app.agents.principal_architect import testing_nobody_can_run

            from app.agents.specialist_advice import what_the_specification_owes

            unrunnable = testing_nobody_can_run(update.get("technical_specification"))
            owed = what_the_specification_owes(
                update.get("technical_specification"), state.get("specialist_advice")
            )
            states_missing = (interface_states.missing(update.get("technical_specification"))
                              if interface_states.applies(state) else [])
            if owed and not unrunnable and repairs < MAX_SPECIFICATION_REPAIRS:
                # The specialists were asked; an answer that ignores them
                # leaves the advice where nobody reads it.
                update["specification_repair_count"] = repairs + 1
                update["stage"] = "principal_architect"
                update["revision_comments"] = [
                    "The specification does not answer the specialists' advice:\n"
                    + "\n".join(f"- {problem}" for problem in owed)
                    + "\nThe document `docs/technical_specification.md` on disk already holds the completed sections. "
                    "Do not return the whole specification from the beginning or repeat unchanged sections. "
                    "Return only `specialist_advice_decisions` answering those items; unchanged sections are automatically preserved."
                ]
            elif not unrunnable and states_missing and repairs < MAX_SPECIFICATION_REPAIRS:
                # A page's empty, busy and failed states, each a line a test can find (PQ.8).
                update["specification_repair_count"] = repairs + 1
                update["stage"] = "principal_architect"
                update["revision_comments"] = [interface_states.repair(states_missing)]
            elif unrunnable and repairs < MAX_SPECIFICATION_REPAIRS:
                update["specification_repair_count"] = repairs + 1
                update["stage"] = "principal_architect"
                update["revision_comments"] = [
                    "The `testing` section plans checks nothing in this environment "
                    "can carry out:\n"
                    + "\n".join(f"- {entry}" for entry in unrunnable)
                    + "\nNo person watches the workspace and there is no display, so a "
                    "manual or visual check never happens, and an assertion written "
                    "to a console or log exits 0 whatever it finds. Every check must be "
                    "an automated test run by the runner the technology stack names, "
                    "which fails the command when a test fails. "
                    "The document `docs/technical_specification.md` on disk already holds the completed sections. "
                    "Do not return the whole specification from the beginning. "
                    "Return only `testing` with those checks corrected; unchanged sections are automatically preserved."
                ]
            else:
                update["specification_repair_count"] = 0
        if update.get("stage") == "architecture_review":
            _the_rendered_file_checked(state, update, rendered, missing)
    return update


#: What the architect is told when the rendered specification has a section that says nothing or holds tool-call
#: markup (LF.2114).
RENDERED_REPAIR = (
    "The specification as rendered to `docs/technical_specification.md`, which every later stage and the person "
    "reviewing the run read, has these faults:\n{faults}\nReturn each of those sections written out in full, as plain "
    "text with no tool-call markup in it (no `<function=...>`, `<parameter=...>` or `</tool_call>` tags). Unchanged "
    "sections are automatically preserved."
)


def _the_rendered_file_checked(state: Any, update: dict[str, Any], rendered: str, missing: list[str]) -> None:
    """The rendered specification held to having something in each required section and no leaked markup (LF.2114).

    Measured on one medium run: the workspace's file held 349 words, 19 headings with nothing under them and a leaked
    tool-call marker, and nobody noticed. Sent back to the architect once; found again after that, the run goes on
    with the fault recorded in the decision log, since the structured answer, not the file, is what the stages route on.
    A section the structured answer left empty (`missing`) has its own bounded repair and is not asked about twice.
    """
    from app.agents.specification_document import hollow_sections
    from app.graph.workflow import _REQUIRED_SPECIFICATION_SECTIONS

    required = tuple(f for f in ("product_scope", *_REQUIRED_SPECIFICATION_SECTIONS) if f not in set(missing or []))
    faults = hollow_sections(rendered, required)
    if not faults:
        return
    if not state.get("rendered_specification_sent_back"):
        logger.warning("The rendered specification is hollow; sending it back once: %s", "; ".join(faults))
        update["rendered_specification_sent_back"] = True
        update["stage"] = "principal_architect"
        update["revision_comments"] = [RENDERED_REPAIR.format(faults="\n".join(f"- {f}" for f in faults))]
        return
    from app.decisions import record_decision

    logger.warning("The rendered specification is still hollow after one send-back; going on: %s", "; ".join(faults))
    record_decision(
        state, update, point="technical_specification",
        question="The rendered specification still has empty sections or leaked markup: how does the run go on?",
        options=["go on to the review, the fault recorded", "send it back again"],
        decision="go on to the review, the fault recorded",
        rationale=("Sent back once already; the stages read the structured specification, not the file. Still wrong: "
                   + "; ".join(faults))[:1500],
    )


def the_approved_specification_written(state: Any, update: dict[str, Any]) -> None:
    """`docs/technical_specification.md` written again from the specification as approved (LF.2114).

    Measured on one medium run: the file was last written at 00:33 and the specification approved at 01:02 after seven
    more review rounds, so the file every later reader saw was a stale draft. Never raises.
    """
    from app.graph.workflow import _record_document, render_specification

    try:
        specification = update.get("technical_specification") or state.get("technical_specification")
        if specification is None:
            return
        _record_document(state, "docs/technical_specification.md", render_specification(
            specification, getattr(state.get("product_intake"), "product_name", "")))
    except Exception:  # noqa: BLE001 - the approval stands without its file
        logger.warning("Could not write the approved specification", exc_info=True)


def _the_files_the_harness_keeps(state: Any) -> tuple[str, ...]:
    """The files the chosen pack's scaffold writes and keeps (`StackPack.kept_files`); () when no pack fits.

    Read from the pack the stack chose, not from disk: the scaffold is set up after the specification. Never raises.
    """
    try:
        from app.stacks import choose_pack, pack_named

        pack = pack_named(state.get("stack_pack")) if state.get("stack_pack") else None
        if pack is None:
            stack = getattr(state.get("stack_selection"), "technology_stack", None)
            pack = choose_pack(stack, getattr(state.get("document"), "text", "") or "") if stack is not None else None
        return tuple(getattr(pack, "kept_files", ()) or ()) if pack is not None else ()
    except Exception:  # noqa: BLE001 - nothing is set aside
        logger.debug("Could not read the files the harness keeps", exc_info=True)
        return ()


def _the_numbered_criteria(state: Any) -> list[Any]:
    """The acceptance criteria as the suite and the release number them: the saved list, else numbered as QA will
    number them from the brief and the intake (`acceptance.criteria.number`); [] when neither can be read."""
    try:
        from app.acceptance import suite
        from app.acceptance.criteria import number

        saved = suite.criteria(state["repository"].root_path)
        if saved:
            return list(saved)
        return number(getattr(state.get("document"), "text", "") or "", state.get("product_intake"))
    except Exception:  # noqa: BLE001 - nothing to check the ids against
        logger.debug("Could not read the numbered criteria", exc_info=True)
        return []


#: The stages an approved specification goes on to.
_APPROVED_ON_TO = frozenset({"user_review_specification", "scaffold"})


def architecture_review_node(state: WorkflowGraphState, config: RunnableConfig, ctx: GraphContext) -> dict[str, Any]:
    update = _architecture_review(state, config, ctx)
    # Approved, by the reviewer or by the harness: the file is written again from what was approved (LF.2114).
    if isinstance(update, dict) and update.get("stage") in _APPROVED_ON_TO:
        the_approved_specification_written(state, update)
    return update


def _architecture_review(state: WorkflowGraphState, config: RunnableConfig, ctx: GraphContext) -> dict[str, Any]:
    from app.graph.workflow import (
        SPECIFICATION_REVIEW, _GATING_SEVERITIES, _a_brief_feature_the_specification_defers,
        _a_pass_over_its_own_findings, _a_success_measure_the_specification_drops,
        _approved_once_the_harness_s_findings_are_settled, _as_text,
        _a_kept_signature_the_specification_calls_otherwise, _a_limit_the_brief_never_sets,
        _a_bound_the_brief_never_states, _a_route_the_specification_moves, _behaviour_the_brief_never_names,
        _an_open_point_the_specification_decides,
        _free_moves_held_to_an_order,
        _behaviour_the_specification_gives_kept_files, _contract_lines_nothing_can_read,
        _decided_after_one_revision, _findings_that_block, _format_finding, _hand_back, _missing_upstream,
        _record_document, _review_enabled, _run_gated_agent, _the_harness_s_findings_now, _the_revision_limit,
        _the_same_command_in_another_order, _the_setup_for_the_review, build_architecture_review_request,
        create_architecture_reviewer_agent, render_architecture_review,
    )

    from app.graph import design_gate

    missing = _missing_upstream(state, "technical_specification")
    if missing is not None:
        return missing
    spec_text = _as_text(state.get("technical_specification"))
    settled = _approved_once_the_harness_s_findings_are_settled(state, spec_text)
    if settled is not None:
        return settled
    # `ONE_DESIGN_REVIEW` (LR.42): after one revision the deterministic gates decide, not a second review.
    once = _decided_after_one_revision(state, spec_text)
    if once is not None:
        return once
    agent = create_architecture_reviewer_agent(model=ctx.judgement_model, checkpointer=ctx.checkpointer, repo_root=ctx.repo_root, allow_subdirectories=ctx.allow_subdirectories)
    previous_review = state.get("architecture_review")
    request = build_architecture_review_request(
        spec_text,
        state["repository"].root_path,
        getattr(state.get("document"), "text", "") or "",
        earlier=list(
            (previous_review.get("findings") if isinstance(previous_review, dict) else getattr(previous_review, "findings", None))
            or []
        ),
        # After a person asked for changes at the escalation gate the count starts again, and the findings still open
        # are what the review is asked about first (thorough delivery, `app.graph.design_gate`).
        revision=max(state.get("architecture_revision_count", 0), 1 if design_gate.holds(state) else 0),
        environment=_the_setup_for_the_review(state),
    )
    # The size the architect was given, so a short section is not sent back as thin (Fable review S10).
    from app.agents import spec_sized

    if (size_note := spec_sized.review_note(state)) and request.get("messages"):
        request["messages"][-1]["content"] += size_note
    update = _run_gated_agent(
        state,
        config,
        stage_name="architecture_review",
        agent=agent,
        initial_request=request,
        output_key="architecture_review",
        next_stage="scrum_master",  # placeholder; always overridden below
    )
    if _hand_back(update, "architecture_review"):
        return update

    review: ArchitectureReviewOutput = update["architecture_review"]
    # Past the measured envelope, a reviewer's finding asking for behaviour the brief never names is declined, as a
    # note that asks for no revision (LF.2131).
    from app.agents import held_to_the_brief

    review = held_to_the_brief.review_held_to_the_brief(state, update, review)
    # And one asking the specification to accept a value of only whitespace is held to the harness's rule (LF.2136),
    # unless the brief gives a result for a blank input (LF.2295).
    from app.graph.specification_consistency import review_held_to_the_harness_rule

    review = review_held_to_the_harness_rule(state, update, review)
    update["architecture_review"] = review
    reviewer_approved = review.status == "approved"
    fired: list[str] = []

    coverage_finding = _a_success_measure_the_specification_drops(state, spec_text)
    if coverage_finding is not None:
        review = review.model_copy(
            update={"findings": [*review.findings, coverage_finding], "status": "changes_required"}
        )
        update["architecture_review"] = review
        update["specification_coverage_checked"] = True
        fired.append("coverage")
    deferral_finding = _a_brief_feature_the_specification_defers(state, spec_text)
    if deferral_finding is not None:
        review = review.model_copy(
            update={"findings": [*review.findings, deferral_finding], "status": "changes_required"}
        )
        update["architecture_review"] = review
        update["specification_deferrals_checked"] = True
        fired.append("deferrals")
    unread_finding = _contract_lines_nothing_can_read(state)
    if unread_finding is not None:
        review = review.model_copy(
            update={"findings": [*review.findings, unread_finding], "status": "changes_required"}
        )
        update["architecture_review"] = review
        update["specification_contract_lines_checked"] = True
        fired.append("contract")
    order_finding = _the_same_command_in_another_order(state, spec_text)
    if order_finding is not None:
        review = review.model_copy(
            update={"findings": [*review.findings, order_finding], "status": "changes_required"}
        )
        update["architecture_review"] = review
        update["specification_command_order_checked"] = True
        fired.append("order")
    kept_finding = _behaviour_the_specification_gives_kept_files(state, spec_text)
    if kept_finding is not None:
        review = review.model_copy(
            update={"findings": [*review.findings, kept_finding], "status": "changes_required"}
        )
        update["architecture_review"] = review
        update["specification_kept_files_checked"] = True
        fired.append("kept")
    signature_finding = _a_kept_signature_the_specification_calls_otherwise(state, spec_text)
    if signature_finding is not None:
        review = review.model_copy(
            update={"findings": [*review.findings, signature_finding], "status": "changes_required"}
        )
        update["architecture_review"] = review
        update["specification_signatures_checked"] = True
        fired.append("signature")

    # A most length the brief never sets, read as the release's round-trip check reads it (OR.22).
    limits_finding = _a_limit_the_brief_never_sets(state, spec_text)
    if limits_finding is not None:
        review = review.model_copy(
            update={"findings": [*review.findings, limits_finding], "status": "changes_required"}
        )
        update["architecture_review"] = review
        update["specification_limits_checked"] = True
        fired.append("limits")

    # Behaviour the specification's own text adds that a brief past the envelope never names (LF.2131).
    beyond_finding = _behaviour_the_brief_never_names(state, spec_text)
    if beyond_finding is not None:
        review = review.model_copy(
            update={"findings": [*review.findings, beyond_finding], "status": "changes_required"}
        )
        update["architecture_review"] = review
        update["specification_beyond_the_brief_checked"] = True
        fired.append("beyond_the_brief")

    # Values the brief lets a thing move between freely, gone through in a fixed order (LF.2063).
    free_moves_finding = _free_moves_held_to_an_order(state, spec_text)
    if free_moves_finding is not None:
        review = review.model_copy(
            update={"findings": [*review.findings, free_moves_finding], "status": "changes_required"}
        )
        update["architecture_review"] = review
        update["specification_free_moves_checked"] = True
        fired.append("free_moves")

    # A lossy numeric bound - a rounding rule, a search window, a cut - the brief never states (LF.2253).
    bounds_finding = _a_bound_the_brief_never_states(state, spec_text)
    if bounds_finding is not None:
        review = review.model_copy(
            update={"findings": [*review.findings, bounds_finding], "status": "changes_required"}
        )
        update["architecture_review"] = review
        update["specification_bounds_checked"] = True
        fired.append("bounds")

    # A route the brief names, served at another path - a mount prefix added or taken away (plan item 30).
    routes_finding = _a_route_the_specification_moves(state, spec_text)
    if routes_finding is not None:
        review = review.model_copy(
            update={"findings": [*review.findings, routes_finding], "status": "changes_required"}
        )
        update["architecture_review"] = review
        update["specification_routes_checked"] = True
        fired.append("routes")

    # A point the intake left open, decided with a refusal, a rule or a changed value the brief does not state
    # (OPEN_POINTS_HELD_TO_THE_BRIEF, LF.2451).
    open_points_finding = _an_open_point_the_specification_decides(state, spec_text)
    if open_points_finding is not None:
        review = review.model_copy(
            update={"findings": [*review.findings, open_points_finding], "status": "changes_required"}
        )
        update["architecture_review"] = review
        update["specification_open_points_checked"] = True
        fired.append("open_points")

    raised_by_checks = {
        "coverage": coverage_finding, "deferrals": deferral_finding, "contract": unread_finding,
        "order": order_finding, "kept": kept_finding, "signature": signature_finding, "limits": limits_finding,
        "free_moves": free_moves_finding, "beyond_the_brief": beyond_finding, "bounds": bounds_finding,
        "routes": routes_finding, "open_points": open_points_finding,
    }
    if design_gate.applies():
        # Thorough delivery: each of the workflow's own checks is asked again on every review, so one it raised is open
        # until it no longer finds it, and one first found on the last revision is not left unasked.
        for name, found in _the_harness_s_findings_now(state, spec_text, [n for n in raised_by_checks if n not in fired]):
            review = review.model_copy(update={"findings": [*review.findings, found], "status": "changes_required"})
            raised_by_checks[name] = found
            fired.append(name)
    from app.graph import fast_design_gate

    # Fast delivery: the checks that raised a finding held as product-breaking are asked again (LF.1524).
    for name, found in _the_harness_s_findings_now(state, spec_text, fast_design_gate.checks_to_ask_again(state, fired)):
        review = review.model_copy(update={"findings": [*review.findings, found], "status": "changes_required"})
        raised_by_checks[name] = found
        fired.append(name)
    review = _a_pass_over_its_own_findings(
        review, state["repository"].root_path, "approved", "architecture_review"
    )
    # Fast delivery: which gating findings say the product cannot work, and which held ones this review settled.
    fast_design_gate.after_a_review(
        state, update, review, raised_by_checks, _findings_that_block(review, state["repository"].root_path))
    if design_gate.applies():
        review = design_gate.after_a_review(
            state, update, review, raised_by_checks, _findings_that_block(review, state["repository"].root_path))
    update["architecture_review"] = review
    # The reviewer approved and only the workflow's checks sent it back: the revision is checked by them alone.
    update["approved_but_for_the_harness"] = fired if reviewer_approved and fired else []

    # Rendered from the decision, not written by the reviewer as a second
    # copy that can disagree with it. See `app.agents.review_document`.
    _record_document(state, "docs/architecture_review.md", render_architecture_review(review))

    blocking = _findings_that_block(review, state["repository"].root_path)
    if review.status != "approved" and review.findings and not blocking:
        # Findings, but none of them gate. See `_findings_that_block`.
        logger.info(
            "Stage architecture_review asked for changes over %d finding(s), none "
            "above %s; recording them and continuing",
            len(review.findings),
            "/".join(sorted(_GATING_SEVERITIES)),
        )

    from app.graph import specification_edits

    # None of the gating findings is held as product-breaking: kept as notes for the builders, not revised for (LF.2603).
    built_with_notes = specification_edits.after_a_review(state, update, review, blocking)
    if built_with_notes:
        # Approved with its findings still in it, so its conditions are carried on and its document names them all.
        review = review.model_copy(update={"status": "approved"})
        update["architecture_review"] = review
        _record_document(state, "docs/architecture_review.md", render_architecture_review(review))
    if review.status == "approved" or (review.findings and not blocking):
        from app.decisions import record_decision

        record_decision(
            state, update, point="technical_specification",
            question="Is the specification ready to build from?",
            options=["approve", "send it back to the architect"],
            decision="approve",
            rationale=(
                f"None of the review's {len(blocking)} gating finding(s) is held as product-breaking: the "
                "specification is built from as it is, and they are kept as notes for the builders."
                if built_with_notes
                else "The architecture reviewer approved it."
                if review.status == "approved"
                else f"Approved with {len(review.findings)} finding(s), none of them blocking."
            ),
        )
        # The mandatory gate passed. Only now may an optional human review
        # session run; it can never substitute for this gate.
        update["stage"] = (
            "user_review_specification" if _review_enabled(state, SPECIFICATION_REVIEW) else "scaffold"
        )
    else:
        revision_count = state.get("architecture_revision_count", 0) + 1
        update["architecture_revision_count"] = revision_count
        # Fast delivery revises once: blocking findings still open after
        # that are decided as risks, as they are after the full count.
        limit = _the_revision_limit()
        # A finding held as product-breaking gets one revision more in fast delivery (LF.1524); never a loop.
        extra = fast_design_gate.another_revision(state, update, revision_count, limit)
        if revision_count >= limit and not extra:
            # Decided, not stopped: see `app.graph.escalation`. The run used
            # to fail here - one stored run after six revisions - although
            # the acceptance suite, written from the brief, is what decides
            # whether the product works. Open design points are a risk to
            # record, or a question for the person who asked to be asked.
            outstanding = [_format_finding(f) for f in blocking]
            update["stage"] = "escalation"
            update["error"] = None
            update["escalation"] = {
                "kind": "design",
                "findings": outstanding,
                "error": (
                    f"The architecture reviewer still asked for changes to the specification "
                    # The count the run stopped at: fast delivery's two, not the full limit (review D8).
                    f"after {revision_count} revision{'s' if revision_count != 1 else ''}."
                ),
            }
        else:
            update["stage"] = "principal_architect"
    return update
