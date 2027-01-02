"""One transcript record per step the harness takes itself, with its seconds (deep review 2026-11-29, item 4).

The transcript records every model call and every tool a stage calls. What the harness runs on its own between them -
the unit and acceptance runs, the installs and builds they set off, the start and release probes, the foundation
smoke, the mutation probe, the security audits, a wait before measuring again - left no record. Measured on 13 runs:
248 of 1,489 minutes passed with neither a model call nor a tool in flight, and which step held them could not be
told; one run lost 65 of 194 minutes in 8 such gaps of 3-5 minutes.

Two sources write `harness_step` records:

- `command` - every command the harness runs itself (`SandboxExecutor.execute(..., for_the_harness=True)`), so a new
  probe is timed without a call site of its own. It carries the command's category, its exit, the seconds it waited
  for the workspace's command lock, and `within`: what ran it, read from the calling code (`WHAT_RAN`) and the named
  steps open around it.
- `step` - a named step's whole span, for the time spent between its commands (`acceptance run`, a wait).

Each record holds `started` and its own `at` (the end), so `scripts/loop/run_timing.py` can say which step held the
time no model call or tool did. Cheap, and never fails a run: every entry point swallows and logs, and a step's own
exception is re-raised untouched.
"""

from __future__ import annotations

import contextvars
import logging
import re
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator, Sequence

logger = logging.getLogger(__name__)

#: The transcript kind of every record written here.
KIND = "harness_step"

#: What ran a command or a step, read from the code that called it: `module:function` patterns, the outermost match
#: names it (a mutation probe that runs the acceptance suite is the mutation probe's). Modules and functions, not
#: stacks: a new pack is named the same way.
WHAT_RAN: tuple[tuple[str, str], ...] = (
    (r"agents\.compaction:", "history summary"),
    (r"mutation", "mutation probe"),
    (r"release_audits", "security audit"),
    (r"probes_at_release|interface_contract|round_trip_probe|edge_probe|order_probe|wrong_shape_body_probe"
     r"|concurrent_write_probe|kept_connection_probe", "release probe"),
    (r"production_build", "production build"),
    (r"foundation_smoke", "foundation smoke"),
    (r"page_probe|page_view", "page check"),
    (r"start_probe|start_output", "start probe"),
    (r"spec_dry_run", "suite dry run"),
    (r"compiler_check|compiler_errors|language_service", "compile check"),
    (r"custom_setup|scaffold:(?!run$)", "stack setup"),
    (r"app\.ci:", "CI gate"),
    (r"runner_repair", "runner repair"),
    (r"contested_tests|first_failure|tests_reached_first", "fix check"),
    (r"builder_facts", "builder facts"),
    (r"_run_unit_tests|unit_test", "unit run"),
    (r"acceptance\.suite:", "acceptance run"),
    (r"stacks\.contract:install", "install"),
)

_COMPILED = tuple((re.compile(pattern), name) for pattern, name in WHAT_RAN)

#: Frames that only carry a command to the sandbox: never what ran it.
_CARRIERS = re.compile(r"^app\.(observability\.harness_steps|tools\.sandbox|acceptance\.unmeasured):|^app\.stacks\.scaffold:run$")

#: The named steps open around the caller, outermost first.
_OPEN: contextvars.ContextVar[tuple[str, ...]] = contextvars.ContextVar("harness_steps_open", default=())

#: Characters of a command kept in its record: what it was, not its whole argument list.
COMMAND_CHARS = 160


def what_ran(frames: Sequence[str]) -> str:
    """The name of what ran, from `module:function` frames outermost first; "" when none is known."""
    for frame in frames:
        if _CARRIERS.search(frame):
            continue
        for pattern, name in _COMPILED:
            if pattern.search(frame):
                return name
    return ""


def _callers() -> list[str]:
    """The harness's own frames above this call, outermost first."""
    frames: list[str] = []
    try:
        frame = sys._getframe(2)
        while frame is not None and len(frames) < 64:
            module = str(frame.f_globals.get("__name__") or "")
            if module.startswith("app."):
                frames.append(f"{module}:{frame.f_code.co_name}")
            frame = frame.f_back
    except Exception:  # noqa: BLE001 - a record with no callers is still a record
        return []
    return frames[::-1]


def _within(frames: Sequence[str], own: str = "") -> str:
    """What ran this, then the named steps open around it, without repeats or `own`: `mutation probe > acceptance run`."""
    parts: list[str] = []
    for part in (what_ran(frames), *_OPEN.get()):
        if part and part != own and part not in parts:
            parts.append(part)
    return " > ".join(parts)


def _run_and_stage() -> tuple[str, str]:
    try:
        from app.models.model_pin import current_run_id
        from app.observability.log_context import current_run

        run = current_run_id()
        _, stage = current_run()
        if not stage:
            from langgraph.config import get_config

            stage = ((get_config() or {}).get("metadata") or {}).get("langgraph_node")
        return run, str(stage or "")
    except Exception:  # noqa: BLE001 - outside a graph there is no stage
        try:
            from app.models.model_pin import current_run_id

            return current_run_id(), ""
        except Exception:  # noqa: BLE001 - outside any run
            return "", ""


def _write(started_at: float, seconds: float, step: str, within: str, **fields: Any) -> None:
    try:
        run, stage = _run_and_stage()
        if not run:
            return
        from app.observability.transcript import record

        record(run, stage, KIND, step=step, within=within, seconds=round(max(seconds, 0.0), 2),
               started=datetime.fromtimestamp(started_at, timezone.utc).isoformat(), **fields)
    except Exception:  # noqa: BLE001 - a timing record is evidence, never control flow
        logger.debug("Could not record a harness step", exc_info=True)


@contextmanager
def step(name: str, **fields: Any) -> Iterator[dict[str, Any]]:
    """Time a named step of the harness's own and record it on exit, raised or not.

    Yields a dict the step may fill with what it found (`said["passed"] = 12`); it joins the record. The step's own
    exception is re-raised untouched, after the record (`ok: false`).
    """
    said: dict[str, Any] = {}
    started_at, began = time.time(), time.monotonic()
    try:
        within = _within(_callers(), own=name)
    except Exception:  # noqa: BLE001 - untold is no reason to stop
        within = ""
    token = None
    try:
        token = _OPEN.set((*_OPEN.get(), name))
    except Exception:  # noqa: BLE001 - nested steps then read as top-level ones
        token = None
    ok = False
    try:
        yield said
        ok = True
    finally:
        if token is not None:
            try:
                _OPEN.reset(token)
            except Exception:  # noqa: BLE001 - a reset across contexts is not this step's to fail on
                pass
        _write(started_at, time.monotonic() - began, name, within, ok=ok, **fields, **said)


def command(argv: Sequence[Any], category: str, seconds: float, outcome: Any, *, waited: float = 0.0) -> None:
    """Record one command the harness ran itself, `seconds` after it was asked for. Never raises.

    `waited` is the part spent waiting for the workspace's command lock - another command of the same run.
    """
    try:
        shown = " ".join(str(part) for part in argv)
        exit_code: Any = None
        timed_out = False
        if isinstance(outcome, dict):
            exit_code = outcome.get("returncode")
            if exit_code is None and outcome.get("error"):
                exit_code = "error"
            timed_out = "timed out" in str(outcome.get("error") or "").lower()
        _write(time.time() - seconds, seconds, str(category or "default"), _within(_callers()),
               command=shown[:COMMAND_CHARS], exit=exit_code, waited=round(max(waited, 0.0), 2),
               **({"timed_out": True} if timed_out else {}))
    except Exception:  # noqa: BLE001 - a timing record is evidence, never control flow
        logger.debug("Could not record a harness command", exc_info=True)


#: The step name of a model call's own record (`model_call`).
MODEL_CALL = "model call"


def model_call(seconds: float) -> None:
    """Record a model call's span as it returns, from the call gate every call passes. Never raises.

    The transcript's `model_request`/`model_response` pair comes from a stage's callbacks; a call made by middleware on
    a model of its own (a history summary) may have none, and its minutes read as idle. Measured on one C# run: six
    gaps of 0.6-4.5 minutes inside fix and builder stages, between a tool's result and the stage's next request, with
    nothing recorded - two of the longest before a request whose history had just been shortened.
    """
    try:
        _write(time.time() - seconds, seconds, MODEL_CALL, _within(_callers()))
    except Exception:  # noqa: BLE001 - a timing record is evidence, never control flow
        logger.debug("Could not record a model call", exc_info=True)


def label(entry: dict[str, Any]) -> str:
    """How a report names a record's step: what it ran within, then the step (`acceptance run > test`)."""
    within, own = str(entry.get("within") or ""), str(entry.get("step") or "")
    return " > ".join(part for part in (within, own) if part) or "harness step"


__all__ = ["COMMAND_CHARS", "KIND", "MODEL_CALL", "WHAT_RAN", "command", "label", "model_call", "step", "what_ran"]
