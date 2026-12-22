"""A whole run of the compiled graph, intake to its end, on a scripted model (plan item 10, 2026-12-22).

The two unmanaged dependencies of a run are stood in for at their edges, and everything else is the product's own:

- **The model endpoint** is `ScriptedModel`: each stage's conversation is answered with the turns written for that
  stage in a `Script` - files written through the stage's own tools, then the stage's answer through its answer tool,
  in the stage's schema. The stage is read from the conversation the harness opened for it (its thread names the
  stage), never from which of our functions called the model.
- **The package registry** is stood in for by `offline_installs`: the scaffold's virtual environment is made from the
  test interpreter's own packages and a dependency install fetches nothing. Every other command - the product's unit
  tests, its acceptance suite, git - runs for real, in the run's workspace (the sandbox's in-container mode).

`drive` plays the person who started the run with automatic approval: it approves every write gate and every review
gate the run stops at, as the runner does for such a run, until the run ends or stops on something only a person can
decide (an escalation). The run goes as the product ships: every built-in fix on (`app.switches.BUILT_IN`), not off
as the rest of the suite holds them; switches at their code defaults; thorough delivery; linear execution.

A stage's turns are what its model says on each call of its conversation: a list of tool calls (`writes`, `edits`),
or a dict, the stage's answer in its schema. A plain question with no tools (a summary, a one-call review) is
answered "none", as an unhelpful model would.
"""
from __future__ import annotations

import itertools
import json
import os
import re
import subprocess
import sys
import time
import venv
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.utils.function_calling import convert_to_openai_tool

THREAD = "scripted-run"
RUN = "scripted"


def writes(files: dict[str, str]) -> list[tuple[str, dict[str, Any]]]:
    """One turn writing `files` (path -> content) through the stage's `write_artifact` tool."""
    return [("write_artifact", {"relative_path": path, "content": content}) for path, content in files.items()]


def edits(path: str, find: str, replace: str) -> list[tuple[str, dict[str, Any]]]:
    """One turn replacing `find` with `replace` in an existing file through the stage's `edit_artifact` tool."""
    return [("edit_artifact", {"relative_path": path, "find": find, "replace": replace})]


@dataclass
class Script:
    """What each stage answers, by the stage's name; `heard` records (stage, answer tool) per model call.

    `stages` maps a stage name, or the name of a stage's answer schema, to its turns: a list (turn n of the stage's
    conversation is entry n; past the end, the last entry again) or a callable `(messages, visit) -> list`, where
    `visit` counts this stage's earlier conversations in the run.
    """

    stages: dict[str, Any]
    heard: list[tuple[str, str]] = field(default_factory=list)
    #: The last tool result each call was given (an answer refused, a write's outcome), for a failure's message.
    told: list[tuple[str, str]] = field(default_factory=list)
    visits: dict[str, int] = field(default_factory=dict)
    _threads: dict[str, int] = field(default_factory=dict)

    def turns_for(self, stage: str, answer: str, thread: str, messages: list[BaseMessage]) -> list[Any]:
        if thread not in self._threads:
            self._threads[thread] = self.visits.get(stage, 0)
            self.visits[stage] = self.visits.get(stage, 0) + 1
        key = next((k for k in (stage, _family(stage), answer) if k in self.stages), None)
        if key is None:
            raise AssertionError(f"the script has no turns for stage {stage!r} (answer {answer!r})")
        turns = self.stages[key]
        return turns(messages, self._threads[thread]) if callable(turns) else turns


def _family(stage: str) -> str:
    """`specialist_backend_0` -> `specialist_backend`, `defect_fix_1_0` -> `defect_fix`: a stage repeated per work
    order, per round or per part."""
    return re.sub(r"(?:_\d+)+$", "", stage)


class ScriptedModel(BaseChatModel):
    """The model endpoint: answers each stage's conversation from a `Script`."""

    script: Any
    offered: tuple[str, ...] = ()
    calls: list[int] = []

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools: Any, **kwargs: Any) -> "ScriptedModel":
        names = tuple(convert_to_openai_tool(tool)["function"]["name"] for tool in tools)
        return self.model_copy(update={"offered": names})

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):  # noqa: ARG002
        from langgraph.config import get_config

        self.calls.append(1)
        if not self.offered:
            # A plain question with no tools (a summary, a list of documentation topics): nothing to add.
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content="none"))])
        try:
            thread = str(((get_config() or {}).get("configurable") or {}).get("thread_id") or "")
        except RuntimeError:
            thread = ""
        parts = thread.split(":")
        stage = parts[1] if len(parts) >= 3 else ""
        answer = next((name for name in self.offered if name[:1].isupper()), "")
        self.script.heard.append((stage, answer))
        last = next((m for m in reversed(messages) if isinstance(m, ToolMessage)), None)
        self.script.told.append((stage, str(last.content)[:1500] if last is not None else ""))
        turns = self.script.turns_for(stage, answer, thread, messages)
        made = sum(1 for message in messages if isinstance(message, AIMessage))
        turn = turns[min(made, len(turns) - 1)]
        if isinstance(turn, str):
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=turn))])
        calls = [(answer, turn)] if isinstance(turn, dict) else list(turn)
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content="", tool_calls=[
            {"name": name, "args": args, "id": f"call-{len(self.calls)}-{n}"} for n, (name, args) in enumerate(calls)
        ]))])


def the_environment_of_this_interpreter(target: Path) -> None:
    """A virtual environment at `target` that imports what this interpreter imports (pytest among it)."""
    venv.create(target, with_pip=False, symlinks=True)
    python = target / "bin" / "python"
    purelib = subprocess.run([str(python), "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"],
                             capture_output=True, text=True, check=True).stdout.strip()
    ours = [path for path in sys.path if path.endswith("-packages")]
    (Path(purelib) / "_the_test_interpreter_s.pth").write_text("\n".join(ours) + "\n")


def offline_installs(monkeypatch) -> None:
    """The package registry, stood in for: a virtual environment gets the test interpreter's packages, and an install
    of dependencies fetches nothing. Every other command runs as the sandbox runs it, a real process in the workspace
    (`_run_and_watch_the_tree` is where the sandbox starts it in its in-container mode)."""
    from app.tools import sandbox

    real = sandbox._run_and_watch_the_tree

    def run(argv, *, cwd, env, timeout, **kwargs):
        command = [str(part) for part in argv]
        if command[1:3] == ["-m", "venv"]:
            the_environment_of_this_interpreter(Path(cwd) / command[3])
            return subprocess.CompletedProcess(command, 0, "", "")
        if command[1:4] == ["-m", "pip", "install"]:
            return subprocess.CompletedProcess(command, 0, "", "")
        return real(argv, cwd=cwd, env=env, timeout=timeout, **kwargs)

    monkeypatch.setattr(sandbox, "_run_and_watch_the_tree", run)


@dataclass
class Run:
    """How a scripted run ended: its last state, the nodes it went through (from its checkpoints), the gates it was
    approved through, which stage each model call answered and the last tool result it had, its workspace."""

    state: dict[str, Any]
    path: list[str]
    gates: list[str]
    heard: list[tuple[str, str]]
    told: list[tuple[str, str]]
    root: Path
    seconds: float

    def transcript(self) -> list[dict[str, Any]]:
        """The run's transcript: every record the run wrote, in order."""
        path = self.root.parent / "data" / "transcripts" / f"{RUN}.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []

    @property
    def stages(self) -> list[str]:
        """Each stage the model was asked in, once per run of the stage, in order."""
        return [stage for stage, _ in itertools.groupby(stage for stage, _ in self.heard)]


def drive(script: Script, root: Path, brief: str, monkeypatch, *, a_person_decides: tuple[str, ...] = (),
          most_gates: int = 60) -> Run:
    """Run the graph from intake on `brief` in `root`, approving every gate, until it ends.

    `a_person_decides`: review points the run is asked to put to a person (its review policy); the run is left
    waiting at the first of them it reaches, as it would wait for that person.
    """
    from langgraph.checkpoint.memory import MemorySaver

    from app.agents.approval import approve_write_decision
    from app.documents import DocumentContent
    from app.graph.checkpointing import build_serializer
    from app.graph.workflow import (
        APPROVAL_PAUSE_PREFIX, REVIEW_PAUSE_PREFIX, approve_decision, build_workflow_graph,
        resume_pending_approval, resume_pending_review, start_workflow,
    )
    from app.state import RepositoryContext
    from app.switches import BUILT_IN

    for name in BUILT_IN:
        if os.environ.get(name) == "off":
            monkeypatch.delenv(name)
    # Every stage on the scripted model, whatever a developer's `.env` names: no judgement model is built.
    monkeypatch.setenv("JUDGEMENT_MODEL", "")
    monkeypatch.setenv("EXECUTION_MODE", "linear")
    monkeypatch.setenv("DELIVERY_MODE", "thorough")
    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "in-container")
    # The scaffold, builds and suites run for real: this run's own setting, not one a developer's `.env` lends it.
    monkeypatch.setenv("ALLOW_COMMAND_EXECUTION", "true")
    offline_installs(monkeypatch)
    monkeypatch.setenv("DATA_DIR", str(root.parent / "data"))
    model = ScriptedModel(script=script, calls=[])
    graph = build_workflow_graph(model=model, checkpointer=MemorySaver(serde=build_serializer()),
                                 repo_root=str(root))
    started = time.monotonic()
    gates: list[str] = []
    state = start_workflow(
        graph, DocumentContent(source_path="brief.md", source_type="markdown", text=brief, truncated=False),
        RepositoryContext(root_path=str(root), branch="main", commit="", status="clean"), THREAD, run_id=RUN,
        review_policy={point: True for point in a_person_decides},
    )
    for _ in range(most_gates):
        stage = str(state.get("stage") or "")
        if stage.startswith(REVIEW_PAUSE_PREFIX) and stage.split(":", 1)[1] in a_person_decides:
            break
        if stage.startswith(APPROVAL_PAUSE_PREFIX):
            gates.append(stage)
            state = resume_pending_approval(graph, THREAD, approve_write_decision(), run_id=RUN)
        elif stage.startswith(REVIEW_PAUSE_PREFIX):
            gates.append(stage)
            state = resume_pending_review(graph, THREAD, approve_decision(), run_id=RUN)
        else:
            break
    history = list(graph.get_state_history({"configurable": {"thread_id": THREAD}}))
    path = [node for snapshot in reversed(history) for node in snapshot.next]
    return Run(state=state, path=path, gates=gates, heard=list(script.heard), told=list(script.told), root=root,
               seconds=time.monotonic() - started)


def dump(run: Run) -> str:
    """The run in a few lines, for a failing assertion's message."""
    return json.dumps({"stage": run.state.get("stage"), "error": str(run.state.get("error") or "")[:2000],
                       "path": run.path, "stages": run.stages, "gates": run.gates,
                       "last_told": [f"{stage}: {text[:300]}" for stage, text in run.told[-5:] if text]}, indent=1)


__all__ = ["Run", "Script", "ScriptedModel", "drive", "dump", "edits", "offline_installs", "writes"]
