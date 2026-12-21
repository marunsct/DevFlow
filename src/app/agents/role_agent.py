"""Shared Deep Agent factory for narrow, safe workflow role workers.

Every role agent in this workflow (Product Manager, Tools and Models Architect,
Principal Architect, Senior Architect Reviewer, Scrum Master, Technical Lead,
and each specialist) needs the same safety wiring:

- a bounded set of repository read tools plus one controlled artifact-write tool
- the inert built-in filesystem tools denied, so the model cannot rely on them
- a human-approval gate on every artifact write (see `app.agents.approval`)
- a checkpointer, so a paused approval can be resumed later

Centralizing that wiring here means each role module only supplies what makes
it different: its name, its system prompt, and its structured output schema.
Without this, every new role would copy the same ~30 lines of `create_deep_agent`
configuration, and any future safety fix would need to be applied in every copy.
"""

from __future__ import annotations

import logging

from langchain_core.language_models import BaseChatModel
from pathlib import Path
from typing import Any

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend

from app.agents.project_layout import PROJECT_LAYOUT
from app.agents.workspace_backend import WorkspaceBackend
from app.agents.settled_answer import build_settled_answer_middleware

#: `app.graph.workflow.INNER_AGENT_RECURSION_LIMIT` is the hard ceiling, in
#: supersteps, on a single `invoke`. It is not what a stage should be warned
#: about: with `auto_approve` every gated tool interrupts and resumes through a
#: fresh invoke, so that ceiling is re-armed each time and a stage crosses it
#: without ever meeting it. The budget worth warning about is the one that
#: actually accumulates - see `app.agents.settled_answer._model_calls_used`.
from app.agents.settled_answer import MODEL_CALLS_PER_STAGE
from app.agents.repeated_queries import build_repeated_query_middleware
from app.agents.task_list import build_task_list_middleware
from app.agents.text_tool_calls import build_text_tool_call_middleware
from app.observability.transcript import build_transcript_middleware
from app.agents.environment_contract import build_environment_contract_middleware
from app.agents.workspace_digest import build_workspace_digest_middleware
from app.agents.compaction import KEPT_TAIL_SHARE, RequestKeepingSummarization
from app.agents.project_memory import build_project_memory_middleware
from app.plugins.middleware import build_plugin_instructions_middleware
from app.agents.line_batches import build_line_batch_middleware
from app.agents.reply_order import build_reply_order_middleware
from app.agents.workspace_paths import build_workspace_path_middleware
from deepagents.middleware.filesystem import (
    FilesystemMiddleware,
    FilesystemPermission,
)
from dotenv import load_dotenv
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.tools import BaseTool
from langgraph.checkpoint.base import BaseCheckpointSaver
from pydantic import BaseModel

from app.agents import stage_tools
from app.agents.context_budget import MAX_TOOL_ARG_CHARS, ContextBudget
from app.agents.context_policy import ContextPolicy
from app.agents.context_store import build_context_backend
from app.models import build_default_chat_model
from app.tools.agent_toolkit import (
    HUMAN_APPROVAL_TOOLS,
    build_artifact_delete_tool,
    build_artifact_move_tool,
    build_artifact_edit_tool,
    build_artifact_write_tool,
    build_line_replace_tool,
    build_repository_read_tools,
    build_sprint_history_tool,
)


def default_repo_root() -> Path:
    """Return the repository root for this workspace.

    Computed relative to this file (four levels up: agents/ -> app/ -> src/ ->
    repo root) so every role agent shares one source of truth instead of each
    module hard-coding its own path.
    """
    return Path(__file__).resolve().parents[3]


def _clip_for_review(text: str, limit: int = 200) -> str:
    """Shorten a value for an approval description without losing its shape."""
    text = str(text or "")
    return text[:limit] + ("..." if len(text) > limit else "")


def describe_artifact_write(repo_root: str, agent_name: str, stage: str):
    """Build the interrupt description shown to a human before an artifact write.

    Binding `repo_root` in a closure lets us check whether the proposed file
    already exists, which is the signal used for risk level: overwriting an
    existing artifact is riskier than creating a brand new one. `agent_name`
    and `stage` are included so a reviewer looking at several paused approvals
    can tell which role and workflow stage each one came from.
    """

    def describe(tool_call: dict[str, Any], state: Any, runtime: Any) -> str:  # noqa: ARG001
        args = tool_call.get("args", {})
        relative_path = args.get("relative_path", "<unknown path>")
        target = (Path(repo_root) / relative_path).resolve()

        # `edit_artifact` carries `find`/`replace`, not `content`. Reading only
        # `content` showed a reviewer an empty summary for every edit, which is
        # the one case where seeing what changes matters most.
        if "find" in args or "replace" in args:
            change = (
                f"Replacing: {_clip_for_review(args.get('find', ''))}\n"
                f"With: {_clip_for_review(args.get('replace', '')) or '(deletes the passage)'}"
            )
            risk_level = "low (changes one passage, leaves the rest of the file intact)"
        else:
            change = f"Proposed content summary: {_clip_for_review(args.get('content', ''))}"
            risk_level = (
                "medium (replaces the whole of an existing file)"
                if target.exists()
                else "low (new file)"
            )

        return (
            f"Agent: {agent_name} (stage: {stage})\n"
            f"Proposed file path: {relative_path}\n"
            f"{change}\n"
            f"Risk level: {risk_level}\n"
            "Allowed decisions: approve, edit, reject"
        )

    return describe


def describe_tool_call(repo_root: str, agent_name: str, stage: str, tool_name: str):
    """Build the interrupt description shown to a human for a risky tool call."""

    def describe(tool_call: dict[str, Any], state: Any, runtime: Any) -> str:  # noqa: ARG001
        args = tool_call.get("args", {})
        command = args.get("command")
        # Not every approve/reject tool runs a command. `delete_artifact` names
        # a path, and describing it as "Command: None" tells the reviewer
        # nothing about what is being removed - which is the one fact that
        # matters for a deletion.
        if command is None and args.get("relative_path"):
            return (
                f"Agent: {agent_name} (stage: {stage})\n"
                f"Tool: {tool_name}\n"
                f"File: {args['relative_path']}\n"
                f"Workspace: {repo_root}\n"
                "This permanently removes the file. Approve only if it is a temporary\n"
                "helper and not part of the deliverable.\n"
                "Allowed decisions: approve, reject"
            )
        if isinstance(command, list):
            rendered = " ".join(str(part) for part in command)
        else:
            rendered = str(command)
        return (
            f"Agent: {agent_name} (stage: {stage})\n"
            f"Tool: {tool_name}\n"
            f"Command: {rendered}\n"
            f"Workspace: {repo_root}\n"
            f"Category: {args.get('category', 'default')}\n"
            "This executes code inside the workspace. Approve only if the command is expected.\n"
            "Allowed decisions: approve, reject"
        )

    return describe


def _answer_fields(response_format: Any) -> frozenset[str]:
    """Field names of a stage's response schema, for the write tool.

    Used to recognise the stage's own answer being written to disk instead of
    returned - see `agent_toolkit._is_the_stages_own_answer`. Returns an empty
    set for a stage with no schema, which switches the check off.
    """
    fields = getattr(response_format, "model_fields", None)
    if not isinstance(fields, dict):
        return frozenset()
    return frozenset(fields)


def writing_tools(
    repo_root: str, answer_fields: frozenset[str] = frozenset(), schema: Any = None
) -> list[BaseTool]:
    """The mutation tools a writing role gets - always as a set.

    Create, change and remove belong together. Handed the first two and told
    scratch files must not be kept, an agent improvises the third: on
     A named list is here so the invariant is one thing
    to test rather than one call site to remember.
    """
    from app.tools.agent_toolkit import line_edits_offered

    return [
        build_artifact_write_tool(repo_root, answer_fields, schema),
        build_artifact_edit_tool(repo_root),
        *([build_line_replace_tool(repo_root)] if line_edits_offered() else []),
        build_artifact_delete_tool(repo_root),
        build_artifact_move_tool(repo_root),
    ]


def without_line_edits(text: str) -> str:
    """`text` naming only the edit tools offered: `replace_lines` is off unless `LINE_EDITS=on`."""
    from app.tools.agent_toolkit import line_edits_offered

    if line_edits_offered() or "replace_lines" not in text:
        return text
    kept, skipping = [], False
    for line in text.split("\n"):
        if "`replace_lines`" in line and line.lstrip().startswith("change lines"):
            skipping = True
            continue
        if skipping and line.startswith(" " * 10) and line.strip():
            continue  # the entry's continuation lines
        skipping = False
        kept.append(line)
    return "\n".join(kept).replace("`edit_artifact` or `replace_lines`", "`edit_artifact`")


_SUBAGENT_PROFILE_REGISTERED = False
#: Every provider key a role agent's model reports (`a_chat_model`: the OpenAI-compatible client, Anthropic's and
#: Google's own). It was `openai` alone, so a role agent on a hosted Claude or Gemini model was still offered `task`.
_PROVIDERS_A_ROLE_AGENT_RUNS_ON = ("openai", "anthropic", "google_genai")


def _disable_the_general_purpose_subagent() -> None:
    """Take the `task` tool away from every role agent.

    `create_deep_agent` installs a general-purpose subagent spawner by default.
    No role here needs one: each is a single stage with one structured answer,
    and the tools it may use are chosen deliberately - the filesystem set is
    narrowed to `ls`, `read_file`, `glob` and `grep` a few lines below, and
    every mutating call is gated. `task` arrived with none of that.

    What it cost, measured on  The stage produced
    a valid sprint plan at 15:23:30, then in the same turn called `task`, and
    the subagent it spawned ran `glob {'pattern': '**/*'}` 835 times over
    eleven and a half minutes - 802 tool calls in one stage, against 21
    assistant messages. Zero globs occurred before the first `task` call.

    The parent's `recursion_limit` does not reach inside a subagent, so nothing
    bounded it: no GraphRecursionError was ever raised. The settled-answer
    middleware could not stop it either - it reads the LAST message, and by
    then the stage was writing prose about creating files it has no tools to
    create.

    Registered under the provider key rather than the model identifier, so it
    survives a change of model - which this deployment does regularly.
    """
    global _SUBAGENT_PROFILE_REGISTERED
    if _SUBAGENT_PROFILE_REGISTERED:
        return
    try:
        from deepagents.profiles.harness.harness_profiles import (
            GeneralPurposeSubagentProfile,
            HarnessProfile,
            register_harness_profile,
        )

        for provider in _PROVIDERS_A_ROLE_AGENT_RUNS_ON:
            register_harness_profile(
                provider,
                HarnessProfile(
                    general_purpose_subagent=GeneralPurposeSubagentProfile(enabled=False)
                ),
            )
        _SUBAGENT_PROFILE_REGISTERED = True
    except Exception:  # noqa: BLE001 - an agent without this is the old behaviour
        logger.warning(
            "Could not disable the general-purpose subagent; the `task` tool "
            "will be available and is not bounded by the stage recursion limit",
            exc_info=True,
        )


def _interrupt_config(
    tools: list[BaseTool], repo_root: str, agent_name: str, stage: str
) -> dict[str, dict[str, Any]]:
    """Map every risky tool this agent holds to its approval gate.

    Built from the tools actually attached rather than from a fixed literal, so
    adding a tool to an agent cannot silently add an ungated capability.
    """
    config: dict[str, dict[str, Any]] = {}
    for tool_obj in tools:
        tool_name = getattr(tool_obj, "name", None)
        if tool_name not in HUMAN_APPROVAL_TOOLS:
            continue
        if tool_name in ("write_artifact", "edit_artifact"):
            config[tool_name] = {
                "allowed_decisions": ["approve", "edit", "reject"],
                "description": describe_artifact_write(repo_root, agent_name, stage),
            }
        else:
            # Editing a command before it runs would let a reviewer approve one
            # thing and execute another, so execution gates are approve/reject.
            config[tool_name] = {
                "allowed_decisions": ["approve", "reject"],
                "description": describe_tool_call(repo_root, agent_name, stage, tool_name),
            }
    return config


logger = logging.getLogger(__name__)


_WORKSPACE_READ_TOOLS = ["ls", "read_file", "glob", "grep"]
"""The built-in filesystem tools a role agent is allowed to see.

Deliberately read-only. Writing is `write_artifact` and nothing else, because
that is the call the approval gate interrupts on.
"""


from app.agents.edits_together import build_edits_together_middleware  # noqa: E402


def _workspace_filesystem_middleware(repo_root: str, readers: list[str] | None = None) -> FilesystemMiddleware:
    """Point the built-in filesystem tools at the run's real workspace.

    `create_deep_agent` always installs `FilesystemMiddleware`, and by default it
    registers nine tools (`ls`, `read_file`, `glob`, `grep`, `write_file`,
    `edit_file`, `delete`, `execute`, plus `task`) over an in-memory
    `StateBackend` that has nothing to do with the repository.

    This used to be handled by denying read and write on every path. The tools
    stayed *advertised* though, so the model kept calling them and kept getting
    `permission denied`. In one run that was 10 of 24 tool calls, and it was not
    merely wasteful: the architect tried `write_file` for the specification,
    concluded from the denial that it had no way to write at all, and spent its
    remaining turns asking the human for permission instead of returning its
    structured response. The stage then failed with "failed to produce a
    structured response", which reads like a context-limit problem and is not.

    So instead of denying the tools, give them a backend that works. Rooting a
    `FilesystemBackend` at the workspace in virtual mode means `/docs/NAME.md` -
    exactly the path shape the middleware's own prompt teaches the model to use -
    resolves inside this run's directory and nowhere else.

    Only the read tools are registered, and they are the agent's only readers:
    reading grants nothing new, since any file under the root is the
    workspace's own (`allow_subdirectories` narrows *listing* depth, never read
    access).
    """
    from app.agents.reader_descriptions import DESCRIPTIONS, with_the_harness_s_arguments

    middleware = FilesystemMiddleware(
        # `WorkspaceBackend`, not `FilesystemBackend`: the run's own package
        # caches live inside the workspace because container mode mounts
        # nothing else, and without this they appear in every listing an agent
        # makes. See `app.agents.workspace_backend`.
        # `hold_notes`: `read_file` numbers the text it is given, so a note
        # written into it shifts every line - see `held_read_note`.
        backend=WorkspaceBackend(root_dir=repo_root, virtual_mode=True, hold_notes=True),
        # `readers`: none for a read-only role on a workspace that holds nothing yet (`app.agents.stage_tools`).
        tools=list(_WORKSPACE_READ_TOOLS if readers is None else readers),
        # Never the harness's own request. Over 50,000 tokens, deepagents moves
        # a human message to `conversation_history/<uuid>.md` and leaves a
        # pointer. Measured on three runs: every architect visit's opening
        # request - the brief, the research, the project memory - was moved,
        # and the architect read its own instructions back window by window
        # (one visit went from 35k to 72k tokens of context doing it). The
        # harness sizes these requests to the model's window itself.
        human_message_token_limit_before_evict=None,
        # The harness's own words for the four readers, not the library's (TR.4): see `app.agents.reader_descriptions`.
        custom_tool_descriptions=DESCRIPTIONS,
    )
    with_the_harness_s_arguments(middleware.tools)
    return middleware


def _batch_file_claims_middleware() -> Any:
    from app.graph.batch_file_claims import build_middleware

    return build_middleware()


def _foreign_file_handoff_middleware(repo_root: str) -> Any:
    from app.tools.foreign_file_handoffs import build_middleware

    return build_middleware(repo_root)


def _tool_result_bound_middleware(repo_root: str | None = None) -> Any:
    from app.agents.tool_result_bound import build_middleware

    return build_middleware(repo_root)


def _shell_read_middleware(repo_root: str) -> Any:
    from app.agents.shell_reads import build_shell_read_middleware

    return build_shell_read_middleware(repo_root)


def _reads_of_the_product_middleware(repo_root: str) -> Any:
    from app.agents.reads_of_the_product import build_middleware

    return build_middleware(repo_root)


def _verify_after_write_middleware() -> Any:
    from app.graph.verify_after_write import build_middleware

    return build_middleware()


def _uses_named_at_the_write_middleware(repo_root: str) -> Any:
    from app.tools.uses_named_at_the_write import build_middleware

    return build_middleware(repo_root)


def _compaction_middleware(agent_name: str, model: Any = None, role: str = "", repo_root: str | None = None) -> list:
    """Summarise this agent's history before it outgrows the model's window.

    Returns an empty list when compaction is disabled or cannot be built, so a
    failure here degrades to "no compaction" rather than "no agent".

    The thread id is not known at construction time - `_run_gated_agent` mints
    one per attempt - so the context directory is keyed by agent name. That is
    stable per role and adequate: the content is scratch space for the
    summariser, not run state.
    """
    # The stage's own model's window: a judgement model's may be far larger
    # than the default model's (`app.models.environment_of`).
    from app.models import environment_of

    own = environment_of(model)
    # A self-hosted server with a large window: compacted as for twice the window, folded in larger steps
    # (`FEWER_REWRITES_ON_A_LARGE_WINDOW`, off until measured; `app.agents.large_window`).
    from app.agents import large_window

    wider = large_window.applies(model)
    if wider:
        own = large_window.widened(own)
    policy = ContextPolicy.from_environment(dict(own) if own is not None else None)
    budget = ContextBudget.resolve(own)
    if not policy.enabled:
        return []
    if wider:
        large_window.note(agent_name, budget.window_tokens, large_window.fold_step())

    try:
        from app.config import load_settings
        from app.server.runtime_settings import effective_environment

        if policy.compaction_model:
            environment = dict(effective_environment())
            environment["OPENAI_MODEL"] = policy.compaction_model
            summariser = build_default_chat_model(load_settings(environment))
        else:
            # The run's own model. Never a hardcoded hosted model id: this
            # deployment may serve a local endpoint, where an OpenAI model name
            # with no base URL or key fails on every compaction.
            summariser = build_default_chat_model()

        from app.agents import summarise_later

        from app.agents import reply_room

        ceiling = min(policy.max_context_tokens, budget.input_ceiling_tokens)
        reserved = budget.max_output_tokens
        from app.agents.context_budget import _read_int, _the_deployment_s

        ceiling_is_set = _read_int(dict(own) if own is not None else _the_deployment_s(), "CTX_MAX_TOKENS") is not None
        # A fix stage's own trigger, from its own reply cap (`FIX_STAGES_STUB_OLD_READS`, LF.1420).
        from app.agents.old_reads_stubbed import fix_stage_trigger

        fix_trigger = fix_stage_trigger(ceiling, budget.max_output_tokens, policy.soft_trigger_ratio, ceiling_is_set)
        if not ceiling_is_set:
            # Only a ceiling derived from the window moves with the reply's room; a set one stays as set.
            reserved = reply_room.reservation(agent_name, budget.max_output_tokens)
            ceiling += budget.max_output_tokens - reserved
        usual = int(ceiling * policy.soft_trigger_ratio)
        trigger = summarise_later.trigger_tokens(usual, ceiling)
        return [
            RequestKeepingSummarization(
                summariser,
                backend=build_context_backend(agent_name),
                trigger=("tokens", trigger),
                usual_trigger_tokens=usual,
                reply_room=((agent_name, reserved, budget.max_output_tokens)
                            if reserved != budget.max_output_tokens else None),
                keep=("messages", policy.keep_recent_messages),
                most_kept_tokens=int(trigger * KEPT_TAIL_SHARE),
                # Whose work note a summary is (PA.2): the stage's role as its system prompt opens.
                role=role,
                repo_root=repo_root,
                fix_stage_trigger_tokens=fix_trigger,
                # The room a whole request has in the slot, past which it is compacted at once (LF.1500).
                reply_reserve_tokens=reserved,
                window_tokens=budget.window_tokens,
                # Past the stage's measured opening, a share of the room beside it (LF.1606).
                soft_trigger_ratio=policy.soft_trigger_ratio,
                trim_tokens_to_summarize=policy.trim_tokens_to_summarize,
                **({"fold_step": large_window.fold_step()} if wider else {}),
                # Shorten large tool-call arguments in older messages before
                # resorting to summarisation. Left unset - which it was - the
                # trigger defaults to None and this never fires at all, so the
                # only relief available was the expensive one.
                #
                # It is also the better-aimed relief for this pipeline. The
                # bulkiest thing in an agent's history is artifact content: a
                # `write_artifact` call carries the whole document in its
                # arguments, so one 51 KB specification occupies ~13k tokens of
                # every subsequent request for the rest of the stage. The file
                # is on disk the moment the call returns; the copy in the
                # transcript is redundant once the agent has moved past it.
                truncate_args_settings={
                    "trigger": ("tokens", budget.truncate_args_trigger_tokens),
                    "keep": ("messages", policy.keep_recent_messages),
                    "max_length": MAX_TOOL_ARG_CHARS,
                },
            )
        ]
    except Exception:  # noqa: BLE001 - see docstring
        logger.warning(
            "Could not build compaction middleware for %s; continuing without it",
            agent_name, exc_info=True,
        )
        return []


def _documents_the_workflow_owns() -> str:
    """The `docs/` filenames an agent must not write, named in the prompt.

    The writing rules used to tell every specialist to put its reports in
    `docs/`, and the workflow owns nine files in there - it renders each from
    the structured response of the stage that produces it and rewrites it
    whole every time. An agent that writes one is refused, correctly, but
    nothing had told it which names were taken, so it found out by spending a
    call.

    Measured across runs 60-67: 31 such calls, from 13 different stages - every
    kind of specialist, plus two test rounds. Not one stage's mistake; the
    instruction to write into `docs/` with no list of what is already claimed.

    Read from the manifest rather than restated, so the prompt cannot fall out
    of step with the refusal. See `app.analysis.document_manifest`.
    """
    from app.tools.repository import WORKFLOW_DOCUMENTS

    return ", ".join(f"`{name}`" for name in sorted(WORKFLOW_DOCUMENTS))


# Measured on two runs of one model: 75% of all output tokens were
# reasoning, 23 replies ran out of room while still reasoning, and one
# stage reasoned for 20,821 tokens and then reported edits it never made
# - it had made them in its reasoning. Left out for a model measured strong
# under `LEAN_PROMPTS_FOR_STRONG_MODELS` (`app.agents.lean_prompts`).
REASONING_IS_NOT_WORK = (
    "REASONING IS NOT WORK:\n"
    "- Keep your reasoning to deciding the next step. Write code, tests and file\n"
    "  contents in the write and edit calls themselves - never compose a whole\n"
    "  file in your reasoning first: a long draft there can use up the reply\n"
    "  before any call is made, and then none of it exists.\n"
    "- A change exists only when the call that made it succeeded. Report in your\n"
    "  structured response only what such calls did: a file you planned,\n"
    "  reasoned about or described has not changed.\n"
)
ARTIFACTS_ARE_NOT_THE_ANSWER = (
    "ARTIFACTS ARE NOT YOUR STRUCTURED RESPONSE:\n"
    "- Files hold content a person reads or a program runs. Your result is\n"
    "  returned by calling your answer tool - never written to a file, never\n"
    "  printed as JSON text.\n"
    # "Write each file once" stood here, in the prompt that also teaches replacing a whole file again and fixing
    # errors by rewriting (LR.54).
    "- A successful write is saved: never write a file again only to confirm it.\n"
)

#: Where a stage's own scratch files go, and that the harness's copies of command-line code are not among them. Measured
#: (per-role audit 2026-11-20): a suite writer called `delete_artifact` 31 times on the harness's own `tmp-inline-*`
#: copies, each answered "the harness removes it itself", because this rule said to remove scratch files when done.
SCRATCH_FILES_RULE = (
    "- Scratch files (debug scripts, probes) go in the project directory; remove\n"
    "  them with `delete_artifact` when done. A `tmp-inline-*` file is not yours:\n"
    "  the harness saves code passed on a command line there and removes it\n"
    "  itself, so leave it. NEVER write a script whose purpose is to delete\n"
    "  another script.\n"
)
#: The scratch rule's folder, for an agent that writes in one folder only (the acceptance suite's writer).
_IN_THE_PROJECT_DIRECTORY = "go in the project directory;"

_WRITING_RULES = (
    # One section per question, each said once. It had grown to about 9,000
    # characters: the directory rules twice (here and in PROJECT_LAYOUT, which
    # contradicted them - "Documents go in the workspace's `docs/`" beside
    # "Writing ANY file into `docs/` is refused"), the tool guide twice (a
    # bullet list and a table saying the same), and measurements meant for
    # the people maintaining this file rather than for the model reading it.
    # A small model given 91 rules follows fewer of them.
    "CRITICAL DIRECTORY RULES:\n"
    "- Application files go inside ONE top-level project folder: the one the\n"
    "  workspace listing names, spelled exactly as it is there. Never create a\n"
    "  second one.\n"
    "- `docs/` is the WORKFLOW's directory, not yours. It holds only these files,\n"
    "  each rendered from a stage's structured response: "
    + _documents_the_workflow_owns()
    + ".\n"
    "  Read them; writing anything into `docs/` is refused. What the next stage\n"
    "  needs from you goes in your structured response; documentation that\n"
    "  ships with the product goes in the project folder beside the code it\n"
    "  describes.\n"
    + SCRATCH_FILES_RULE
    + PROJECT_LAYOUT
    + "\n\n"
    "HOW TO WRITE - one tool for every file job:\n"
    "  list      `ls`, `glob`         what is there\n"
    "  search    `grep`               which file contains it\n"
    "  read all  `read_file`          a file; every line comes with its number\n"
    "  read part `read_file` + offset/limit, for long files over 400 lines\n"
    "  create    `write_artifact`     a new file\n"
    "  replace   `write_artifact`     a whole file, again\n"
    "  change lines `replace_lines`   lines by number, from a read you just made.\n"
    "                                 Pass `expect_start` (the first line as you\n"
    "                                 read it) and `expect_end` (the last line as\n"
    "                                 you read it, NOT the new text) so a range\n"
    "                                 that moved is still found\n"
    "  change    `edit_artifact`      one exact passage to its replacement\n"
    "  cut       `edit_artifact` with an empty replacement - that passage only\n"
    "  remove    `delete_artifact`    a whole file (tests are kept, not deleted)\n"
    "  relocate  `move_artifact`      rename or move, bytes unchanged\n"
    "- To revise a file, read the relevant file with `read_file`, then edit with\n"
    "  `edit_artifact` or `replace_lines`. For files under 400 lines, read the\n"
    "  entire file in one `read_file` call with no `limit`: it returns the whole\n"
    "  file up to 400 lines. Never rewrite it from memory,\n"
    "  and never save a revision under a new name (`spec_v2.md`): two versions\n"
    "  contradict each other.\n"
    "- You already have permission to write; approval is handled outside this\n"
    "  conversation. Never ask for it.\n"
    "\n"
    "PATHS - every path is inside the workspace:\n"
    "- `docs/NAME.md` and `/docs/NAME.md` are the same file.\n"
    "- Commands already run in the workspace directory: give them relative\n"
    "  paths, never ones starting with `/`.\n"
    "- A long absolute path quoted as the repository root is the HOST's path and\n"
    "  does not exist here. Never use it.\n"
    "\n"
    + REASONING_IS_NOT_WORK
    + "\n"
    + ARTIFACTS_ARE_NOT_THE_ANSWER
)

_READ_ONLY_RULES = (
    "YOUR OUTPUT:\n"
    "- You have no file-writing or editing tools, and need none. Everything you\n"
    "  produce travels in your structured response, and the workflow renders any\n"
    "  document from it. Do not look for a write tool, and do not report that one\n"
    "  is missing - nothing is missing.\n"
    "- Do not call tools to edit or write files. They are not offered and will fail.\n"
    "  A change to code or to its tests that you find is needed goes in your\n"
    "  structured response, for the stage that writes it.\n"
    "- You may read anything in the workspace with `ls`, `read_file`, `glob` and\n"
    "  `grep`. Read what your answer rests on - the files the request names or\n"
    "  points at, and what they lead to; a file the project memory below already\n"
    "  holds whole is not worth reading again.\n"
)


def _read_only_rules(readers: list[str]) -> str:
    """The read-only rules, saying no file listing or search is offered where none is (`app.agents.stage_tools`)."""
    if set(_WORKSPACE_READ_TOOLS) <= set(readers):
        return _READ_ONLY_RULES
    from app.agents.stage_tools import SAID

    head, _, _ = _READ_ONLY_RULES.partition("- You may read anything in the workspace")
    return head + SAID



#: What every stage's answer tool says about itself. It used to be the schema
#: class's docstring - notes for the people maintaining the class, such as
#: "Structured product-intake output returned by the Product Manager agent.
#: The schema deliberately mirrors ..." - so the one tool that ends a stage
#: never said that it does. On 2026-09-30, 35 failed calls were a stage writing
#: its answer into a file (`final_response.json`, `structured_response.json`).
ANSWER_TOOL_DESCRIPTION = (
    "Finish this stage: call this tool once, when your work is done, with your "
    "complete result as its arguments. It is the only way your result reaches the "
    "workflow - a file you write is not read as your result, and neither is JSON "
    "printed as text."
)


def build_research_share_middleware() -> Any:
    from app.tools.research import build_research_share_middleware as built

    return built()


def _fresh_conversation_middleware() -> Any:
    from app.agents.workspace_backend import build_fresh_conversation_middleware

    return build_fresh_conversation_middleware()


def _room_for_reads_middleware() -> Any:
    from app.agents.room_for_reads import build_room_for_reads_middleware

    return build_room_for_reads_middleware()


def _gathering(model: Any, response_format: Any) -> list[Any]:
    from app.agents.gathering import build_gathering_middleware, gatherer_for

    gatherer = gatherer_for(model)
    if gatherer is None or not isinstance(response_format, type):
        return []
    return [build_gathering_middleware(gatherer, response_format.__name__)]


def the_answer_tool(response_format: Any) -> Any:
    """`response_format` as a tool strategy whose tool describes what it is for.

    A tool strategy is what the agent built from a bare schema already - the
    answer arrives as a call to a tool named after the schema - so only the
    description changes. Anything that is not a schema class is returned as
    it came.
    """
    if not isinstance(response_format, type):
        return response_format
    from langchain.agents.structured_output import ToolStrategy

    from langchain.agents.factory import STRUCTURED_OUTPUT_ERROR_TEMPLATE

    from app.models.tool_arguments import cut_off_notice

    def refusal(exception: Exception) -> str:
        # A cut-off answer is told what was kept and what is still to send
        # (`app.models.tool_arguments`); any other refusal reads as before.
        return cut_off_notice(exception, response_format) or STRUCTURED_OUTPUT_ERROR_TEMPLATE.format(error=str(exception))

    strategy = ToolStrategy(schema=response_format, handle_errors=refusal)
    for spec in strategy.schema_specs:
        spec.description = ANSWER_TOOL_DESCRIPTION
    return strategy


def a_chat_model(model: Any) -> Any:
    """The chat model an agent is built on: a chain with fallbacks hands over its primary.

    Measured live: with a second model configured, the default model became a `RunnableWithFallbacks`; the agent
    library reads anything that is not a chat model as a model name, and every new run failed at its first stage.
    The fallback still serves direct calls; an agent binds its tools to one model.
    """
    if isinstance(model, BaseChatModel):
        return model
    inner = getattr(model, "runnable", None)
    if isinstance(inner, BaseChatModel):
        logger.warning("The agent is built on the primary model alone; its fallbacks serve direct calls only")
        return inner
    return model


def _framing_as_built(system_prompt: str, tools: list[Any], middleware: list[Any], response_format: Any) -> int:
    """The characters of an agent's system prompt and tool descriptions as it is built - its own tools, the tools its
    middleware registers (the workspace readers) and its answer tool. What middleware adds to the prompt at each call
    (the stack's guidance, the environment) is counted there (`opening_room.framing_of`). 0 when it cannot be read."""
    try:
        from types import SimpleNamespace

        from app.agents.opening_room import framing_of

        offered = [*tools, *(t for m in middleware for t in (getattr(m, "tools", None) or []))]
        if isinstance(response_format, type):
            offered.append(response_format)  # the answer tool is described by its schema
        return framing_of(SimpleNamespace(system_prompt=system_prompt, tools=offered))
    except Exception:  # noqa: BLE001 - not known
        return 0


def create_role_agent(
    *,
    name: str,
    stage: str,
    system_prompt: str,
    response_format: type[BaseModel],
    model: str | BaseChatModel | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
    repo_root: str | Path | None = None,
    allow_subdirectories: bool = True,
    extra_tools: list[BaseTool] | None = None,
    can_write: bool = True,
    kept_tools: tuple[str, ...] = (),
    suite_folder: str | None = None,
    only_tools: frozenset[str] | None = None,
    writing_rules: str | None = None,
    reads_the_product: bool = True,
) -> Any:
    """Create a narrow, safe Deep Agent for one workflow role.

    Args:
        name: stable role identifier (e.g. "product_manager"). Used as the
            compiled graph's name and shown in approval descriptions.
        stage: workflow stage this role operates in (e.g. "intake"). Shown in
            approval descriptions so a reviewer knows where a paused write
            came from.
        system_prompt: the role-specific instructions. Safety constraints
            (no source edits, gated writes) are the same for every role, so
            callers only need to describe the role's job here.
        response_format: the structured output schema this role must return.
        model: optional model override; defaults to the local dev model from
            `app.config.load_settings()` via `build_default_chat_model()`.
        checkpointer: optional shared checkpointer; defaults to a fresh
            `InMemorySaver()`. Pass the same instance across calls to let a
            paused run be resumed by a different agent object later.
        repo_root: optional repository root override, mainly for tests so they
            do not write into the real project's `docs/generated` directory.
        allow_subdirectories: whether the agent can read files from subdirectories.
        extra_tools: additional read-only or narrow tools specific to this
            role (e.g. a validation-runner tool for the testing specialist).
        kept_tools: names of seldom-called tools this stage's own request asks
            for, offered even when tool lists are lean (`app.agents.stage_tools`).
        suite_folder: for the acceptance suite's writer, the one folder it
            writes in ("" when not known yet): the layout and scratch rules
            say it in place of "tests live beside the code" and "the project
            directory". None for every other agent.
        only_tools: the names of the only tools offered, the built-in readers among them, beside the answer (a
            fixer's, `app.agents.lean_fixer`; a writing specialist's role kind's, `app.agents.role_tool_lists`); None
            for every tool the role is given.
        writing_rules: the rules a writing role is given in place of the general ones (a fixer's); None for those.

    Returns:
        A compiled LangGraph graph (the same shape `create_deep_agent` always
        returns), ready to `.invoke(...)`.
    """
    # `load_dotenv()` is idempotent and cheap; calling it here guarantees local
    # `.env` values are present even if this agent is constructed before any
    # other module has loaded the environment.
    load_dotenv()

    resolved_repo_root = str(repo_root) if repo_root is not None else str(default_repo_root())
    selected_model = model if model is not None else build_default_chat_model()

    # A role whose document the workflow generates has no reason to hold a
    # the architecture reviewer was told "do not write a review document",
    # kept `write_artifact`, and wrote `docs/architecture_review.md` five times
    # in a row - printing its structured response as prose between each write
    # and never returning it - until the repeat guard stopped the stage.
    # Taking the tool away settles it; arguing with the model in the prompt did
    # not.
    tools = [
        # No second reader. `inspect_repository` and `read_repository_file`
        # duplicated `ls`/`glob` and `read_file` under other parameter names
        # (start_line/line_count against offset/limit), and inspect ran a fixed
        # search for this harness's own vocabulary in every product. On
        # 2026-09-30 they took 90 of 2,604 calls; a small model choosing among
        # two tools that do one job is a choice it can get wrong.
        # Read-only, and the cheap answer to a question every stage otherwise
        # works out by re-reading the workspace.
        # Offered once a sprint has been accepted when tool lists are lean (`app.agents.stage_tools`).
        *([build_sprint_history_tool(resolved_repo_root)] if stage_tools.sprint_history_offered(resolved_repo_root) else []),
        *(writing_tools(resolved_repo_root, _answer_fields(response_format), response_format) if can_write else []),
        # Less the tools almost never called, but for those this stage's request asks for (`app.agents.stage_tools`).
        *stage_tools.without_the_seldom_called(extra_tools or [], keep=kept_tools),
    ]
    readers = stage_tools.workspace_readers(resolved_repo_root, can_write, system_prompt)
    if only_tools is not None:
        # A fixer's own few tools (FX.3): fewer descriptions on every call, and fewer for a small model to choose among.
        tools = [tool for tool in tools if str(getattr(tool, "name", "")) in only_tools]
        readers = [reader for reader in readers if reader in only_tools]

    # The directory and write-tool rules are only true for an agent that has
    # workflow now renders - was handed "CRITICAL DIRECTORY RULES: Write all
    # document artifacts ... inside `docs/`" alongside "Do not write a
    # document", went looking for the tool, and reported "I don't have a
    # `write_artifact` tool or any file-writing/editing tools available"
    # instead of returning its structured response. Contradictory instructions
    # cost a stage; withholding the irrelevant half costs nothing.
    full_system_prompt = without_line_edits(f"{system_prompt}\n\n" + (
        (_WRITING_RULES if writing_rules is None else writing_rules) if can_write else _read_only_rules(readers)))
    if only_tools is not None:
        # The writing rules name only the file tools a role's own list offers (`app.agents.role_tool_lists`, TR.7).
        from app.agents.role_tool_lists import rules_for_the_tools

        full_system_prompt = rules_for_the_tools(full_system_prompt, only_tools)
    from app.agents.project_layout import for_this_workspace

    full_system_prompt = for_this_workspace(full_system_prompt, resolved_repo_root)
    if suite_folder is not None and can_write:
        from app.agents.project_layout import for_the_suite_writer

        full_system_prompt = for_the_suite_writer(full_system_prompt, suite_folder).replace(
            _IN_THE_PROJECT_DIRECTORY, "go in the one folder you write in, named below;", 1)
    # Without the blocks written against a small model's failures, for a model measured strong (`app.agents.lean_prompts`).
    from app.agents.lean_prompts import for_the_model

    full_system_prompt = for_the_model(full_system_prompt, selected_model)

    # Compaction. Built here rather than at module scope so a policy change
    # takes effect on the next agent, not the next restart. The context
    # directory is keyed by agent name (not thread id), which is stable per
    # role; see `_compaction_middleware` for why that is deliberate.
    from app.agents.compaction import role_of

    middleware = _compaction_middleware(name, model, role=role_of(system_prompt), repo_root=resolved_repo_root)
    middleware = [
        *middleware,
        # Ahead of the filesystem middleware so the path is already
        # root-relative by the time its tools resolve it.
        # First, so it wraps every other middleware and records the result the
        # model is actually given - notices, refusals and rewrites included.
        # `on_tool_end` fires before any of that and sees only what the tool
        # returned. See `app.observability.transcript`.
        build_transcript_middleware(stage),
        # Next outermost, so a call refused further in still ends here: a reply's writes and commands keep the
        # reply's order against each other (a command after the writes sent before it). See `app.agents.reply_order`.
        build_reply_order_middleware(),
        # A stage that judges a suite never reads the product's own code (LF.1531, `agents/reads_of_the_product`).
        *([] if reads_the_product else [_reads_of_the_product_middleware(resolved_repo_root)]),
        # Inside the transcript, so it records the line this appends: a fix
        # stage's write followed by its defect's tests (plan AY step 3, off).
        _verify_after_write_middleware(),
        # Inside the transcript too: a write that changed what other files use names them (KG.7, off).
        _uses_named_at_the_write_middleware(resolved_repo_root),
        # Fixers of one batch never write the same file (LR.15): a pass-through outside a batch.
        _batch_file_claims_middleware(),
        # A stage on the judgement model gathers on the build model and writes
        # on the judgement model (fast delivery). Outside the text-tool-call
        # repair, so it judges the reply that repair produced. See
        # `app.agents.gathering`.
        # Outside gathering, so neither model is offered a lookup the stage
        # has used its share of. See `app.tools.research`.
        build_research_share_middleware(),
        # A new conversation of the stage holds none of what its reads gave: the read guard's record starts over.
        # See `app.agents.workspace_backend.build_fresh_conversation_middleware`.
        _fresh_conversation_middleware(),
        # A whole read the request has no room left for is answered with the file's outline (`READS_SIZED_TO_THE_ROOM`,
        # off until measured). Outside the path rewrite, which fills in a `limit`. See `app.agents.room_for_reads`.
        _room_for_reads_middleware(),
        *_gathering(model, response_format),
        # Outermost of the model-call wrappers, so a call the server failed to
        # parse becomes a real tool call before anything downstream looks for
        # one. See `app.agents.text_tool_calls`.
        build_text_tool_call_middleware(),
        build_workspace_path_middleware(resolved_repo_root),
        # After the path rewrite, so it groups a reply's edits by the path the
        # tool will resolve. See `app.agents.line_batches`.
        build_line_batch_middleware(resolved_repo_root),
        # After the path rewrite so both see the same request the model will.
        # The environment contract: the same derived, byte-stable facts on
        # every call, ahead of the listing that changes. Thirteen request
        # builders reach twelve of thirteen - middleware reaches all of them.
        # See `app.agents.environment_contract` (Initiative K.1).
        build_environment_contract_middleware(resolved_repo_root),
        build_workspace_digest_middleware(resolved_repo_root),
        # A change another work order was refused in this stage's files, handed to it while it runs (LF.1548).
        _foreign_file_handoff_middleware(resolved_repo_root),
        # The project's documents and files, current, at the start of every
        # call; a read of one it already holds is answered with a pointer.
        # After the path rewrite, so it sees the path the tool will resolve.
        # See `app.agents.project_memory`.
        build_project_memory_middleware(resolved_repo_root),
        # A command that only reads a file is decided as `read_file` is (LF.1525). Inside the memory, which it asks
        # what is held, and the path rewrite, so it sees the arguments the command runs with. See `app.agents.shell_reads`.
        _shell_read_middleware(resolved_repo_root),
        build_plugin_instructions_middleware(resolved_repo_root, name,
                                             writing_the_suite=suite_folder is not None and can_write),
        _workspace_filesystem_middleware(resolved_repo_root, readers),
        # A reply's edits to one file that parse only together are made one edit (`app.agents.edits_together`).
        build_edits_together_middleware(resolved_repo_root),
        # After the filesystem middleware, so it sees the tool results the
        # model will. `read_file` has its own, better notice in the backend;
        # this covers the listings and searches beside it, which had none.
        build_repeated_query_middleware(),
        # A single result that by itself would push the next request past the model's context is cut to its start
        # and end with a pointer (LF.1502). See `app.agents.tool_result_bound`.
        _tool_result_bound_middleware(resolved_repo_root),
        # Only where there is a schema to recognise an answer by. A stage with
        # no response format has nothing to be finished with, so there is
        # nothing for this to decide. See `app.agents.settled_answer`.
        *(
            [build_settled_answer_middleware(response_format, name, MODEL_CALLS_PER_STAGE, resolved_repo_root)]
            if response_format is not None
            else []
        ),
        # Last, so it cannot displace anything the rest of the chain depends
        # on, and empty unless `HARNESS_TASK_LIST` is on. See
        # `app.agents.task_list` for why it is opt-in and what would earn it a
        # default.
        *build_task_list_middleware(),
    ]

    _disable_the_general_purpose_subagent()
    agent = create_deep_agent(
        model=a_chat_model(selected_model),
        tools=tools,
        system_prompt=full_system_prompt,
        response_format=the_answer_tool(response_format),
        middleware=middleware,
        # Writes stay denied at the permission layer as well as absent from the
        # tool list. `write_artifact` is the only mutation path, and it is the
        # one the approval gate is wired to; a built-in write would slip past it.
        permissions=[
            FilesystemPermission(operations=["write"], paths=["/**"], mode="deny"),
        ],
        # Every high-risk tool call pauses for a human decision - not just the
        # artifact write. Gating is by what a call can do, so command execution
        # and validation runs are included: both can execute code, and both were
        # previously ungated while the far safer file write was not.
        interrupt_on=_interrupt_config(tools, resolved_repo_root, name, stage),
        checkpointer=checkpointer,
        name=name,
    )

    # Kept on the agent because the compiled graph does not expose it, and the
    # workflow needs it to recognise an answer the model wrote into the
    # conversation instead of returning. Set here, once, rather than threaded
    # through the fifteen places that build an agent - reaching fourteen of
    # fifteen is the mistake this codebase has made four times.
    agent.workflow_response_format = response_format
    # And the model it runs on, for the answer asked for in parts when whole
    # replies run out (`app.agents.answered_in_parts`).
    agent.workflow_model = selected_model
    # And what every call carries before its messages, as built here: the request's size target takes it off (FX.3).
    agent.workflow_framing = _framing_as_built(full_system_prompt, tools, middleware, response_format)
    return agent


__all__ = [
    "create_role_agent",
    "writing_tools",
    "default_repo_root",
    "describe_artifact_write",
    "describe_tool_call",
]
