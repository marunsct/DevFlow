"""What a run ran on: the harness version, the served model and the switches on (plan MF.1).

No run recorded the harness commit or the model the server served; the
transcript names the client class (`CompatibleChatOpenAI`), not the model. And
no run has ever run on one harness version: 8 to 17 deploys and up to 11
rewinds each, every deploy a worker restart. So each segment of a run - its
start and every resume after a restart - writes one `provenance` record, and
the run's KPIs say which commits it ran on and whether it ran on more than one
(`mixed_versions`), so a comparison can leave mixed runs out.
"""

from __future__ import annotations

import importlib
import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

#: The switches group 2's items ship behind, by environment name and the module that reads it.
SWITCHES: dict[str, str] = {
    "SHARED_FACTS": "app.agents.shared_facts",
    "DECISION_LEDGER": "app.agents.ledger",
    "FIX_CYCLE": "app.graph.bounded_fixes",
    "WHERE_THINGS_STAND": "app.agents.where_things_stand",
    "STATE_AT_DISPATCH": "app.agents.where_things_stand:state_at_dispatch",
    "RELEASE_DOCS_REQUIRED": "app.stacks.release_docs",
    "RELEASE_AUDITS": "app.stacks.release_audits",
    "ASSUMPTIONS_GATE": "app.agents.assumptions",
    "CHANGE_REQUEST_RUNS": "app.server.change_request_runs",
    "PULL_REQUEST_DELIVERY": "app.server.repository_delivery",
    "SCREENSHOT_RUBRIC": "app.acceptance.screenshot_rubric",
    "VERIFY_AFTER_WRITE": "app.graph.verify_after_write",
    "DEFECT_CALL_CAP": "app.graph.defect_budget",
    "LOCALISE_FIRST": "app.graph.localisation",
    "STABLE_TOOLS": "app.agents.stable_tools",
    "CANONICAL_MEMORY": "app.agents.canonical_memory",
    "STEERING_AT_THE_TAIL": "app.plugins.steering_at_the_tail",
    "INTERFACE_CLASH_CHECK": "app.agents.interface_clashes",
    "ASK_SPECIFICATION": "app.agents.ask_specification",
    "INTERFACE_CHANGES_NAMED": "app.agents.interface_changes",
    "PROJECT_GRAPH_FIXES": "app.analysis.project_graph:fixes_switch",
    "PROJECT_GRAPH_BUILDERS": "app.analysis.project_graph:builders_switch",
    "REGRESSION_CONTRACT": "app.acceptance.regression_contract",
    "LESSON_DISTILLER": "app.plugins.lesson_distiller",
    "MUTATION_GUIDED_TESTS": "app.acceptance.mutation_guided",
    "OBSERVATION_FOLDING": "app.agents.observation_folding",
    "SETUP_SCOPE_GUARD": "app.stacks.setup_scope",
    "MILESTONE_EVIDENCE_GATE": "app.graph.milestone_evidence",
    "REPLY_SALVAGE": "app.models.reply_salvage",
    "MODEL_GUIDANCE": "app.models.model_guidance",
    "STRUCTURED_EXTRACTION": "app.agents.structured_extraction",
    "BATCH_ACCEPTANCE_AUTHOR": "app.graph.acceptance_batches",
    "RELEASE_WITH_FAILING_UNIT_TESTS": "app.graph.release_with_failing_unit_tests",
    "KEEP_THE_BEST_ATTEMPT": "app.graph.best_attempt",
    "KEEP_NET_GAINS": "app.graph.net_gain",
    "PACKAGE_EXPORTS_NAMED": "app.analysis.package_exports",
    "PACK_ENTRY_EXPORTS_KEPT": "app.stacks.entry_exports",
    "HONO_NATIVE_TEST_RUNNER": "app.stacks.packs.node_hono_native_api",
    "START_DEFECT_NAMES_COMPILER_ERRORS": "app.stacks.compiler_errors",
    "SETTLE_WHEN_ACCEPTANCE_IS_GREEN": "app.graph.settle_when_green",
    "STALL_RULE": "app.graph.stalled_sprint",
    "BUILDER_FACTS": "app.graph.builder_facts",
    "MEASURE_ONCE": "app.acceptance.measured_once",
    "KEEP_THE_BEST_ON_A_REPLAN": "app.graph.best_attempt:keep_on_a_replan_switch",
    "FIRST_REREAD_ANSWERED": "app.agents.project_memory:first_reread_switch",
    "FIX_STAGE_CALL_CAP": "app.agents.settled_answer:fix_stage_call_cap",
    "FIX_STAGE_REPLY_CAP": "app.models:fix_stage_reply_cap_switch",
    "PLAN_REVIEW_REPLY_CAP": "app.models:plan_review_reply_cap_switch",
    "SALVAGED_REPLIES_TURN_THINKING_OFF": "app.agents.settled_answer:salvaged_replies_switch",
    "SALVAGED_PLANNING_THINKING_OFF": "app.agents.settled_answer:salvaged_planning_switch",
    "HARNESS_FINDINGS_RECHECKED": "app.graph.workflow:harness_findings_rechecked",
    "NEAR_GREEN_REPLANNED_ONCE": "app.graph.near_green_once",
    "ONE_DESIGN_REVIEW": "app.graph.one_design_review",
    "SPRINT_TIME_BUDGET": "app.graph.sprint_time_budget",
    "CONCURRENT_WRITE_PROBE": "app.acceptance.concurrent_write_probe",
    "WRONG_SHAPE_BODY_PROBE": "app.acceptance.wrong_shape_body_probe",
    "EDGE_PROBE": "app.acceptance.edge_probe",
    "PAGE_PROBE": "app.acceptance.page_probe",
    "UNIT_TEST_QUARANTINE": "app.graph.unit_test_quarantine",
    "DRAFTING_IN_WAVES": "app.graph.drafting_waves",
    "DIAGNOSE_A_RECURRING_CAUSE": "app.graph.cause_journal:diagnosis_switch",
    "WEB_LOOKUP_WHEN_STUCK": "app.graph.stuck_lookup",
    "STUCK_LOOKUP_CONDENSED": "app.graph.stuck_research:condensed_switch",
    "DOCUMENTATION_EXCERPTS_BOUNDED": "app.agents.research_brief:bounded_excerpts_switch",
    "OPENING_ROOM_FOR_REVIEWS": "app.agents.opening_room:for_reviews_switch",
    "INTERFACE_STATES_AS_CRITERIA": "app.agents.interface_states:interface_states_switch",
    "PRODUCT_RESEARCH": "app.agents.product_research:research_switch",
    "API_CARDS_FOR_NEWER_RELEASES": "app.stacks.api_cards:cards_switch",
    "FRAMEWORK_GUIDANCE_FOR_ADVISERS": "app.stacks.framework_guidance:guidance_switch",
    "WEB_TOOLS_BY_MEASURED_TIER": "app.tools.research_tool:by_measured_tier_switch",
    "LOOKUP_AT_FIRST_SIGHT": "app.graph.stuck_lookup:first_sight_switch",
    "USAGE_NOTES_FROM_THE_INSTALLED_PACKAGE": "app.analysis.installed_usage:usage_notes_switch",
    "DOMAIN_CRAFT_CHECKLISTS": "app.agents.domain_craft:craft_switch",
    "ADVICE_SIZED_TO_THE_BRIEF": "app.agents.advice_sized",
    "MEASURED_ROUND_WHEN_RED": "app.graph.measured_round",
    "FIXERS_HOLD_WHAT_THEY_READ": "app.agents.fixers_hold_what_they_read",
    "READS_PER_FILE_IN_READ_ONLY_STAGES": "app.agents.read_only_stages_read_per_file:switch",
    "DEFINITIONS_BEFORE_FILES": "app.agents.definitions_before_files",
    "GRAPH_IN_SEARCH_ANSWERS": "app.agents.graph_in_search_answers",
    "USES_NAMED_AT_THE_WRITE": "app.tools.uses_named_at_the_write",
    "REVIEWS_HOLD_THE_CHANGE_AND_ITS_USES": "app.agents.reviews_hold_the_change",
    "CANDIDATE_FIXES_WHEN_STUCK": "app.graph.candidate_fixes_when_stuck",
    "THIRD_ATTEMPT_NEEDS_SOMETHING_NEW": "app.graph.third_attempt",
    "FIRST_TRY_CANDIDATES": "app.graph.first_try_candidates",
    "TESTS_REACHED_FIRST": "app.graph.tests_reached_first",
    "RANGES_CHOSEN_BEFORE_A_READING_STAGE": "app.agents.ranges_chosen_first",
    "FIX_STAGES_STUB_OLD_READS": "app.agents.old_reads_stubbed",
    "SPECIALIST_DOMAIN_REVIEW": "app.agents.specialist_domain_review",
    "FAST_DESIGN_GATE_ON_PRODUCT_BREAKING": "app.graph.fast_design_gate",
    "WEB_TOOLS_OFFERED": "app.tools.web_search:web_tools_offered_switch",
    "PRODUCT_PREVIEW": "app.server.preview:preview_switch",
    "CO_DEVELOPMENT": "app.server.edit_session:co_development_switch",
    "WEB_TOOLS_AFTER_TWO_FAILED_FIXES": "app.graph.web_tools_after_two_failed_fixes:web_tools_after_two_failed_fixes_switch",
    "STABLE_MEMORY_ORDER": "app.agents.stable_memory_order",
    "NEAR_GREEN_REPAIR_TO_ROUND": "app.graph.near_green_repair",
    "FIX_STAGES_THAT_CLOSE_NOTHING": "app.graph.unchanged_fix_round",
    "DESIGN_REVISION_CROSS_CHECKED": "app.graph.design_revision_cross_checked",
    "THINKING_OFF_REPLY_CAP": "app.models:thinking_off_reply_cap_switch",
    "TARGETED_SUITE_REPAIR": "app.acceptance.suite:targeted_repair_switch",
    "STRUCTURED_DISPUTE_VERDICT": "app.agents.suite_dispute:structured_verdict_switch",
    "AGENT_LOOP_FIX_LIMITS": "app.graph.agent_loop_fix_limits",
    "SURRENDER_TO_REWRITE": "app.graph.surrender_to_rewrite",
    "KEPT_FIX_CANDIDATES": "app.graph.kept_fix_candidates",
    "CO_DEFECT_FAILURES_IN_REWRITES": "app.graph.co_defect_failures",
    "REPEATED_REWRITE_PROMPT_STOP": "app.graph.repeated_rewrite_prompts",
    "STABLE_STAGE_PREFIX": "app.agents.stable_prefix:stable_stage_prefix_switch",
    "LEAN_TOOL_LISTS": "app.agents.stage_tools:lean_tool_lists_switch",
    "TOOL_LISTS_BY_ROLE_KIND": "app.agents.role_tool_lists:by_role_kind_switch",
    "SLICED_MEMORY": "app.agents.memory_slices:sliced_memory_switch",
    "LEAN_PROMPTS_FOR_STRONG_MODELS": "app.agents.lean_prompts:lean_prompts_switch",
    "QA_PROMPT_TRIMMED": "app.agents.prompt_size:qa_prompt_trimmed_switch",
    "REVIEWER_SHAPED_PLUGIN_CONTENT": "app.agents.prompt_size:reviewer_shaped_switch",
    "LEAD_REPLAN_REQUEST_SMALLER": "app.agents.prompt_size:lead_replan_smaller_switch",
    "REQUEST_BUDGET_FOR_EVERY_STAGE": "app.agents.request_budget:for_every_stage_switch",
    "READS_SIZED_TO_THE_ROOM": "app.agents.room_for_reads:reads_sized_switch",
    "READ_WINDOWS_SIZED_TO_THE_ROOM": "app.agents.read_windows:read_windows_switch",
    "REASONING_BUDGET": "app.models.reasoning_budget:reasoning_budget_switch",
    "STEP_SIZED_REASONING_BUDGET": "app.models.step_budget:step_sized_switch",
    "PROFILE_FROM_DIAGNOSIS": "app.models.diagnosis_profile:profile_switch",
    "INTAKE_ASKS_FIRST": "app.agents.assumptions:intake_asks_first_switch",
    "REASONING_KEPT_AFTER_AN_ANSWER": "app.models.reasoning_kept:reasoning_kept_switch",
    "NAMED_TEST_REWRITE": "app.graph.rewritten_tests:named_test_rewrite_switch",
    "TESTS_ONLY_WRITES": "app.tools.tests_only_writes",
    "UNIT_TEST_FIX_BY_FAILURE": "app.analysis.unit_failure_side",
    "MUTANT_CHECK_IN_THE_FIX_STAGE": "app.acceptance.mutant_check_in_stage",
    "MUTATION_TEST_RETENTION": "app.acceptance.mutation_retention",
    "MUTATION_GAPS_BUNDLED": "app.graph.mutation_gaps_bundled",
    "OWN_START_REUSED_ON_UNCHANGED_CODE": "app.acceptance.own_start_reused",
    "FIX_ORDER_CRITERIA_FIRST": "app.graph.order_of_fixes",
    "SUMMARISE_LATER_WITH_HEADROOM": "app.agents.summarise_later",
    "REPLY_ROOM_SIZED_PER_ROLE": "app.agents.reply_room",
    "LONG_REASONING_BEFORE_A_READ": "app.agents.deliberated_reads:long_reasoning_switch",
    "EQUIVALENT_MUTANTS_REMEMBERED": "app.acceptance.mutation_equivalents",
    "REVIEWS_WITHOUT_REASONING": "app.agents.reviews_without_reasoning",
    "DISPUTE_QUOTES_THE_CRITERION": "app.agents.suite_dispute:criterion_quoted_switch",
    "SPEC_DRY_RUN": "app.acceptance.spec_dry_run",
    "ORDER_PROBE": "app.acceptance.order_probe",
    "IDS_READ_WITHOUT_A_CREATE": "app.acceptance.ids_read_without_a_create",
    "CONTRACT_SERVER_ERRORS_AT_A_ROUND": "app.acceptance.interface_contract:server_errors_at_a_round_switch",
    "CONTRACT_LINE_COVERAGE": "app.acceptance.contract_coverage",
    "CONTRACT_PROBE_AT_LOCK": "app.acceptance.interface_contract:probe_at_lock_switch",
    "CONTRACT_UNREAD_LINES_AT_REVIEW": "app.acceptance.interface_contract:unread_at_review_switch",
    "CONTRACT_NON_NUMERIC_IDS": "app.acceptance.interface_contract:named_ids_switch",
    "CONTRACT_PROBE_WITH_A_RECORD": "app.acceptance.interface_contract:record_first_switch",
    "CONTRACT_PROBE_WITH_A_BAD_BODY": "app.acceptance.interface_contract:bad_body_switch",
    "SETTLE_SPEC_CONTRADICTIONS": "app.agents.specification_rulings",
    "BRIEF_OVER_SPEC_ADDITIONS": "app.agents.brief_over_spec",
    "TESTS_OF_ACTIONS_WITHIN_A_VIEW": "app.acceptance.actions_within_a_view",
    "NAMING_FINDING_BEFORE_DEFERRAL": "app.graph.acceptance_nodes:naming_finding_switch",
    "QA_SAYS_THE_PRODUCT_IS_AT_FAULT": "app.graph.product_at_fault",
    "CONTESTED_TESTS_CONFIRMED": "app.graph.contested_tests",
    "UNIT_TESTS_YIELD_TO_THE_LOCKED_SUITE": "app.graph.unit_tests_disagree",
    "LAST_TRY_ON_DEFERRED": "app.graph.last_try_on_deferred",
    "START_PROBE": "app.acceptance.start_probe",
    "DEPENDENCY_GATE": "app.tools.dependency_gate",
    "REGISTRY_VERSIONS_BEFORE_A_MANIFEST": "app.graph.registry_versions",
    "STACK_FACTS": "app.stacks.stack_facts",
    "EXTENSIONS_BEFORE_A_RUN": "app.stacks.imports_before_a_run",
    "NAMING_STANDARD": "app.stacks.naming",
    "REFUSALS_FOLDED": "app.agents.refusal_folding",
    "GUIDE_ANSWER_IN_SCHEMA": "app.models.guidance:answer_in_schema_switch",
    "GUIDE_STOP_WHEN_DONE": "app.models.guidance:stop_when_done_switch",
    "GUIDE_NO_REPETITION": "app.models.guidance:no_repetition_switch",
    "GUIDE_KEEP_TO_ROLE": "app.models.guidance:keep_to_role_switch",
    "GUIDE_EXACT_ARGUMENTS": "app.models.guidance:exact_arguments_switch",
    "GUIDE_ONE_PROGRAM_A_COMMAND": "app.models.guidance:one_program_a_command_switch",
    "GUIDE_PATHS_AS_GIVEN": "app.models.guidance:paths_as_given_switch",
    "GUIDE_HEED_REFUSALS": "app.models.guidance:heed_refusals_switch",
}

UNKNOWN = "unknown"


def harness_commit() -> str:
    """The commit this worker's image was built from (`HARNESS_COMMIT`, set by the build), or "unknown"."""
    return str(os.environ.get("HARNESS_COMMIT") or "").strip() or UNKNOWN


def switch(spec: str) -> Any:
    """The object a `SWITCHES` entry names - a module, or `module:attribute` for one of several in a module."""
    module, _, attribute = spec.partition(":")
    loaded = importlib.import_module(module)
    return getattr(loaded, attribute) if attribute else loaded


def switches_on() -> list[str]:
    """The group 2 switches that are on in this process, by name."""
    on = []
    for name, module in SWITCHES.items():
        try:
            if switch(module).enabled():
                on.append(name)
        except Exception:  # noqa: BLE001 - a switch that cannot be read is not on
            continue
    return on


def the_segment(record: Any = None, profile: Any = None) -> dict[str, Any]:
    """This segment's provenance, every value a plain scalar or list. Never raises."""
    segment: dict[str, Any] = {"harness_commit": harness_commit(), "switches_on": switches_on()}
    try:
        from app.models import _runtime_settings

        settings = _runtime_settings()
        segment["model_setting"] = str(getattr(settings, "model_name", "") or "")
        segment["max_output_tokens"] = getattr(settings, "model_max_output_tokens", None)
        segment["thinking_mode"] = str(getattr(settings, "thinking_mode", "") or "")
        segment["execution_mode"] = str(getattr(settings, "execution_mode", "") or "")
    except Exception:  # noqa: BLE001 - the rest stands
        logger.debug("Could not read the settings for the provenance record", exc_info=True)
    if profile is not None:
        segment["served_model"] = str(getattr(profile, "model", "") or "")
        segment["quantisation"] = str(getattr(profile, "quantisation", "") or "")
        segment["slots"] = getattr(profile, "slots", None)
        segment["slot_context"] = getattr(profile, "slot_context", None)
    if record is not None:
        segment["delivery_mode"] = str(getattr(record, "delivery_mode", "") or "")
        segment["local_only"] = bool(getattr(record, "local_only", False))
    return segment


def record_the_segment(run_id: str, record: Any = None, profile: Any = None) -> None:
    """Write this segment's provenance into the run's transcript. Never raises."""
    try:
        from app.observability.transcript import record as transcript_record

        from app.models.model_pin import as_the_run

        # The switches as this run sees them: its own settings first (HR2.E.1), so its KPI row names its arm.
        with as_the_run(run_id):
            segment = the_segment(record, profile)
        try:
            from app.server.run_store import RunStore

            overrides = RunStore.shared().switch_overrides(run_id)
            if overrides:
                segment["switch_overrides"] = [f"{name}={'on' if on else 'off'}" for name, on in sorted(overrides.items())]
        except Exception:  # noqa: BLE001 - the switches on are recorded either way
            pass
        transcript_record(run_id, "", "provenance", **segment)
    except Exception:  # noqa: BLE001 - a record must never cost the run
        logger.debug("Could not record the run's provenance", exc_info=True)


def summary(records: list[dict]) -> dict[str, Any]:
    """The run's provenance from its transcript records, as the KPI row keeps it: scalars only."""
    segments = [r for r in records if r.get("kind") == "provenance"]
    commits = list(dict.fromkeys(str(r.get("harness_commit") or UNKNOWN) for r in segments))
    # Model calls before the first segment ran on a version nothing recorded - a run begun
    # before provenance existed, or a segment that failed to write - so it is not one version.
    first = next((i for i, r in enumerate(records) if r.get("kind") == "provenance"), len(records))
    if any(r.get("kind") in ("model_request", "model_response") for r in records[:first]):
        commits = list(dict.fromkeys([UNKNOWN, *commits]))
    last = segments[-1] if segments else {}
    switches = sorted({name for r in segments for name in (r.get("switches_on") or [])})
    return {
        "harness_commits": " ".join(commits),
        "mixed_versions": len(commits) > 1,
        "served_model": str(last.get("served_model") or ""),
        "quantisation": str(last.get("quantisation") or ""),
        "switches_on": " ".join(switches),
        "segments": len(segments),
    }


__all__ = ["SWITCHES", "harness_commit", "record_the_segment", "summary", "switches_on", "the_segment"]
