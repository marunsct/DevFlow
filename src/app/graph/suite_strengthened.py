"""The stage that strengthens the locked suite once before the release (LF.2347, `LOCKED_SUITE_STRENGTHENED_BEFORE_LOCK`).

The step itself is `app.acceptance.strengthened_before_lock`; this is its graph node. It is entered on the way to the
release (`wanted`), when the whole locked suite last measured passed in full and the step has not run on that
measurement, and it hands on to the release whatever it finds. The suite's writer is the testing role writing the
suite, on the model the suite is written with, each round its own conversation (`strengthen_locked_suite_<round>`).
"""
from __future__ import annotations

import logging
from typing import Any

from app.acceptance import strengthened_before_lock as step

logger = logging.getLogger(__name__)

#: The graph node's name, and the start of each round's stage name (each owned by the node).
NODE = "strengthen_locked_suite"
#: The node that comes after it, always.
NEXT = "release"
_OUTPUT = "__suite_strengthened__"


def _root(state: Any) -> str:
    return str(getattr(state.get("repository"), "root_path", "") or "")


def wanted(state: Any) -> bool:
    """Whether the run goes through the strengthening on its way to the release. Cheap; never raises.

    The switch on, the suite locked with no sprint's tests still being added, its last saved measurement passing in
    full, and the step neither done nor already started on that measurement (so a suite that turned out red when run
    again is not asked about twice on the same product).
    """
    try:
        if not step.enabled():
            return False
        root = _root(state)
        if not root:
            return False
        from app.acceptance import by_sprint, suite

        if not suite.is_locked(root) or by_sprint.addition(root) is not None or step.is_done(root):
            return False
        saved = suite.last_result(root) or {}
        green = bool(saved.get("ran")) and int(saved.get("failed") or 0) == 0 and int(saved.get("passed") or 0) > 0
        return green and step.tried_for(root) != _measured_as(root)
    except Exception:  # noqa: BLE001 - the release as before
        logger.debug("Could not tell whether to strengthen the suite", exc_info=True)
        return False


def _measured_as(root: str) -> str:
    from app.acceptance import suite

    saved = suite.last_result(root) or {}
    return str(saved.get("fingerprint") or saved.get("at") or "measured")


def _contract_lines(state: Any, root: str) -> list[str]:
    """The interface contract's lines: the specification's, and those recorded with the lock."""
    lines = [str(line) for line in getattr(state.get("technical_specification"), "interface_contract", None) or ()]
    try:
        from app.acceptance import interface_contract

        lines += [check.line for check in interface_contract.the_locked_contract(root)]
        lines += interface_contract.the_unreadable_lines(root)
    except Exception:  # noqa: BLE001 - the specification's lines alone
        logger.debug("Could not read the locked contract", exc_info=True)
    return list(dict.fromkeys(line.strip() for line in lines if str(line).strip()))


def strengthen_locked_suite_node(state: Any, config: Any, ctx: Any) -> dict[str, Any]:
    """Strengthen the locked suite once, by added tests only, then go on to the release. Never fails the run."""
    if not wanted(state) and not step.in_flight(_root(state)):
        return {"stage": NEXT}
    from app import delivery
    from app.agents.specialists import create_specialist_agent
    from app.graph import part_in_flight
    from app.graph.workflow import _run_gated_agent

    root = _root(state)
    writer_model = ctx.model if delivery.fast() else ctx.judgement_model
    agent = create_specialist_agent(
        "testing", model=writer_model, checkpointer=ctx.checkpointer,
        repo_root=ctx.repo_root, allow_subdirectories=ctx.allow_subdirectories, writing_the_suite=True,
    )
    handed: dict[str, Any] = dict(state)
    last: dict[str, Any] = {}

    def ask(text: str, round_: int) -> None:
        nonlocal handed, last
        done = _run_gated_agent(
            handed, config, stage_name=f"{NODE}_{round_}", agent=agent,
            initial_request={"messages": [{"role": "user", "content": text}]}, output_key=_OUTPUT, next_stage=NEXT,
        )
        if _OUTPUT not in done:
            raise step.StillVisiting(done)
        done.pop(_OUTPUT)
        last = done
        # The next round starts its own conversation: a decision answered this round's gate.
        handed = part_in_flight.without_the_pause(handed)

    try:
        record = step.strengthen(
            root, brief=getattr(state.get("document"), "text", "") or "", contract=_contract_lines(state, root),
            ask=ask, resuming=state.get("pending_decision") is not None, measured_as=_measured_as(root),
        )
    except step.StillVisiting as visiting:
        return visiting.update
    except Exception as error:  # noqa: BLE001 - the release goes on with the suite as last locked
        from app.models.call_gate import raise_if_the_run_stopped
        from app.observability.degraded import degraded

        raise_if_the_run_stopped(error)
        degraded("suite_strengthened", error)
        logger.warning("The suite could not be strengthened; the release goes on with it as last locked", exc_info=True)
        step.put_back_the_lock(root)
        return {"stage": NEXT, "pending_decision": None, "pending_inner_thread_id": None, "pending_approval": None}
    logger.info("Suite strengthening: %s", step.summary(record))
    return {**last, "stage": NEXT, "pending_decision": None, "pending_inner_thread_id": None, "pending_approval": None}


__all__ = ["NEXT", "NODE", "strengthen_locked_suite_node", "wanted"]
