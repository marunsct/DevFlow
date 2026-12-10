"""The product's own start is not run again on code that has not changed since it last ran (behind a switch).

After every green run of the locked suite the harness starts the product with its own start command, as a customer
would, and lets it run until the `start` limit ends it (`suite._the_product_s_own_start`, `start_output.what_it_wrote`):
a service never exits by itself, so each check costs the whole limit. Measured over seven service runs after the
harness's steps were timed (2026-11-29): 97 such starts, 4-10.5 minutes a run, every one still running when its limit
ended it (nothing found); the CI gate's run and the test round's run straight after it start the same product twice.

So, with `OWN_START_REUSED_ON_UNCHANGED_CODE` on, what the check said is kept with the product's fingerprint
(`unstable.fingerprint`: the product's files as git would commit them), the harness's commit and the pack; a later
check on the same key says the same without starting anything. Nothing is kept running between checks and nothing is
shared: each start that does run is fresh, in its own data folder and home, as before. A check that learnt nothing
(the start could not run) is not kept. Never raises: the check runs as before.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Callable

from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

SWITCH = "OWN_START_REUSED_ON_UNCHANGED_CODE"
#: `OWN_START_REUSED_ON_UNCHANGED_CODE` set to on or off overrides this.
ON_BY_DEFAULT = False
#: Where the last check's answer is kept, in the run's workspace (left out of the fingerprint with all of `.harness/`).
KEPT = ".harness/own-start.json"
#: The transcript record of a check answered from the kept one, and what it says (the switch's firing signal).
RECORD_KIND = "own_start_reused"
SAID = "The product's own start was not run again: its code is unchanged since it last ran"


def enabled() -> bool:
    return is_on(SWITCH, ON_BY_DEFAULT)


def _key(repo_root: str | Path) -> str:
    """The product as it is now, with the harness and the pack that check it; "" when the product cannot be told."""
    from app.acceptance.unstable import fingerprint
    from app.stacks import contract

    product = fingerprint(repo_root)
    if not product:
        return ""
    found = contract.the_pack(repo_root)
    return "|".join((product, os.environ.get("HARNESS_COMMIT", "unknown"), found[0].name if found else ""))


def checked(repo_root: str | Path, check: Callable[[], tuple[str, str]]) -> tuple[str, str]:
    """`check()`'s (how its use fails, what its start wrote), or with the switch on and the product, harness and pack
    as when it last ran, what it said then. Never raises beyond `check`'s own."""
    if not enabled():
        return check()
    path = Path(repo_root) / KEPT
    try:
        key = _key(repo_root)
    except Exception:  # noqa: BLE001 - an untold product is checked again
        logger.debug("Could not tell the product apart for its own start", exc_info=True)
        key = ""
    if key:
        try:
            kept = json.loads(path.read_text(encoding="utf-8"))
            if kept.get("key") == key:
                _record(repo_root)
                return str(kept.get("unusable") or ""), str(kept.get("wrote") or "")
        except (OSError, ValueError, AttributeError):
            pass
    unusable, wrote = check()
    if key and (unusable or wrote):
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({"key": key, "unusable": unusable, "wrote": wrote}), encoding="utf-8")
        except OSError:
            logger.debug("Could not keep the own start's answer", exc_info=True)
    return unusable, wrote


def _record(repo_root: str | Path) -> None:
    try:
        from app.models.model_pin import current_run_id
        from app.observability.log_context import current_run
        from app.observability.transcript import record

        run = current_run_id()
        if run:
            record(run, current_run()[1] or "", RECORD_KIND, message=SAID)
    except Exception:  # noqa: BLE001 - a record is evidence, never control flow
        logger.debug("Could not record the reused own start", exc_info=True)


__all__ = ["KEPT", "ON_BY_DEFAULT", "RECORD_KIND", "SAID", "SWITCH", "checked", "enabled"]


declare_switch(
    "OWN_START_REUSED_ON_UNCHANGED_CODE", "Efficiency",
    signal="The product's own start was not run again: its code is unchanged",
    record=RECORD_KIND,
    review_by="2027-01-15",
)
