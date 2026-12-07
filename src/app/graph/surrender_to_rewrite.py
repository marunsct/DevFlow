"""A fix stage that gave up goes to the rewrite path once before its defect is left open (behind `SURRENDER_TO_REWRITE`).

Measured over ten runs: the five costliest agent-loop fix stages (36-40 calls, 1.1-1.9M input tokens each) ended in
a surrender - an answer with no changed file, "we can't fix all" in its blockers - and the defect was left open for
the next test round to raise again. The harness's own rewrite (`rewritten_fixes.fix_by_rewriting`: it gathers the
failure and the files it points at and asks for each file whole) was never tried on a defect the agent loop gave up
on, only on one it was tried on first (fast delivery) or after a failed fix (candidates).

With the switch on, an answer that changed no file is replaced by the rewrite's, when the rewrite writes one. It is
asked once per fix attempt, and its change is measured and reverted like any other fix. When it writes nothing the
agent loop's answer stands and the defect is left open as before.
"""

from __future__ import annotations

import logging
from typing import Any, Callable

from app.observability.degraded import degraded
from app.switches import BUILT, declare_switch, is_on

logger = logging.getLogger(__name__)

#: `SURRENDER_TO_REWRITE` set to on or off overrides this.
ON_BY_DEFAULT = False
#: The transcript record of the rewrite asked after a surrender, and its words: the switch's firing signal (LF.2090).
RECORD_KIND = "rewrite_after_surrender"
SAID = "The agent loop changed no file, and the harness's rewrite was asked once"


def enabled() -> bool:
    return is_on("SURRENDER_TO_REWRITE", ON_BY_DEFAULT)


def surrendered(output: Any) -> bool:
    """Whether a fix stage's answer changed no file: it gave up, or found nothing to change."""
    return output is not None and not list(getattr(output, "changed_files", None) or [])


def _recorded(stage: str, outcome: str) -> None:
    """The switch's firing record (`RECORD_KIND`) in this run's transcript. Never raises; nothing in the run reads it."""
    try:
        from app.observability.transcript import _run_id_from_config, _stage_from_config, record

        record(_run_id_from_config(), stage or _stage_from_config(""), RECORD_KIND, message=f"{SAID}: {outcome}",
               outcome=outcome)
    except Exception:  # noqa: BLE001 - the record never changes the fix
        logger.debug("Could not record the rewrite after a surrender", exc_info=True)


def after_a_surrender(output: Any, rewrite: Callable[[], Any | None], note: Callable[[str], None] | None = None,
                      stage: str = "") -> Any:
    """`output`, or the rewrite's answer when `output` changed no file and the rewrite wrote one. Never raises.

    `note` is told what happened - "wrote <files>" or "declined" - so the mechanism is seen firing (harness review F2:
    on for two days, eight surrendered stages left open, and nothing said whether the rewrite had run). The same
    outcome is the switch's firing record (`RECORD_KIND`, LF.2090), under `stage` (else the stage the config names).
    """
    if not enabled() or not surrendered(output):
        return output

    def said(outcome: str) -> None:
        _recorded(stage, outcome)
        if note is not None:
            try:
                note(outcome)
            except Exception:  # noqa: BLE001 - the record never changes the fix
                pass

    try:
        rewritten = rewrite()
    except Exception as error:  # noqa: BLE001 - the stage's own answer stands and the defect stays open
        degraded("rewrite_after_surrender", error)
        said("declined")
        return output
    if rewritten is None or surrendered(rewritten):
        said("declined")
        return output
    said("wrote " + ", ".join(rewritten.changed_files))
    logger.info("The agent loop changed nothing; the harness rewrote %s", ", ".join(rewritten.changed_files))
    return rewritten


__all__ = ["ON_BY_DEFAULT", "RECORD_KIND", "SAID", "after_a_surrender", "enabled", "surrendered"]


#: Measured and kept: it changes what a run proves or how it repairs, so it is quality, not an option (owner,
#: 2026-11-05: bug fixes and changes that affect quality are always on, with no switch).
declare_switch("SURRENDER_TO_REWRITE", BUILT, signal=SAID, record=RECORD_KIND)
