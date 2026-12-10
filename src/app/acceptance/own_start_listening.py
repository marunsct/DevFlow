"""The product's own start ends once it has listened on its port and kept running a while (behind a switch).

After every green run of the locked suite the harness starts the product with its own start command, as a customer
would (`start_output.what_it_wrote`), and a service never exits by itself: each check ran until the sandbox's `start`
limit ended it. That limit is scaled to the toolchain's compile pace (`sandbox.TOOLCHAIN_TIMEOUT_SCALE`: 80 seconds for
Rust, 60 for Java, 50 for C#, 30 for Go and Ruby, 20 for JavaScript, Python and PHP), because the start may build.
Measured over the 14 service runs with timed steps (2026-11-27 to 29, eight stacks): 176 own starts, 75 minutes; 164
ran to their limit, and the 12 that failed each stopped by itself within 28 seconds (a compile or start error). On a
Rust run the ten that ran to the limit were 13 of its 21 idle minutes; what compiled in them was the project's own
crate only, and the rest was the service waiting to be ended.

So, with `OWN_START_ENDS_WHEN_IT_LISTENS` on, the start runs under a watcher (`own_start_watch.cjs`, in the command's
own container like every start) that ends it `HOLD_SECONDS` after it first accepts a connection on the `PORT` it was
given: the whole time a JavaScript service is watched today, counted from when it listens, so no stack's product is
watched for less time after it is up than that. What the start proves stays: it is the same command, as a stranger,
from the delivered copy; a product that stops by itself is reported as before with its exit code; one that never
listens on its port runs to the limit as before. A start that listened is reported as still running, with when it
listened. Off until measured (docs/measuring.md): it could miss a product that fails later than that after listening.
"""

from __future__ import annotations

import logging
import os
import re
import shutil
from pathlib import Path

from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

SWITCH = "OWN_START_ENDS_WHEN_IT_LISTENS"
#: `OWN_START_ENDS_WHEN_IT_LISTENS` set to on or off overrides this.
ON_BY_DEFAULT = False
#: Seconds the product keeps running after it first listens: the `start` limit before any toolchain scale.
HOLD_SECONDS = 20
#: Where the watcher is copied for the start's container to see it, from the workspace root.
WATCHER = ".harness/own_start_watch.cjs"
#: The line the watcher prints when it ended a product that listened, before the seconds until it did and the hold.
MARK = "HARNESS_OWN_START_LISTENED"
_MARKED = re.compile(rf"^{MARK} (?P<after>\d+(?:\.\d+)?) (?P<held>\d+)\s*$", re.M)
#: The transcript record of a start ended this way, and what it says (the switch's firing signal).
RECORD_KIND = "own_start_ended_when_listening"
SAID = "The product's own start was ended once it had listened on its port"


def enabled() -> bool:
    return is_on(SWITCH, ON_BY_DEFAULT)


def watched(repo_root: str | Path, argv: list[str], where: str, limit: int) -> list[str]:
    """`argv` run under the watcher from the project folder `where`, with the watcher copied into the workspace."""
    root = Path(repo_root)
    watcher = root / WATCHER
    watcher.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(__file__).with_name("own_start_watch.cjs"), watcher)
    return ["node", os.path.relpath(watcher, root / where), str(HOLD_SECONDS), str(int(limit)), MARK, "--", *argv]


def done(repo_root: str | Path) -> None:
    (Path(repo_root) / WATCHER).unlink(missing_ok=True)


def listened(wrote: str) -> tuple[str, float, int] | None:
    """(what the product wrote, the seconds until it listened, the seconds it ran on) when the watcher ended it after
    it listened; None otherwise."""
    found = _MARKED.search(str(wrote or ""))
    if found is None:
        return None
    _record()
    return _MARKED.sub("", str(wrote)).strip(), float(found["after"]), int(found["held"])


def _record() -> None:
    try:
        from app.models.model_pin import current_run_id
        from app.observability.log_context import current_run
        from app.observability.transcript import record

        run = current_run_id()
        if run:
            record(run, current_run()[1] or "", RECORD_KIND, message=SAID)
    except Exception:  # noqa: BLE001 - a record is evidence, never control flow
        logger.debug("Could not record the own start ended when it listened", exc_info=True)


__all__ = ["HOLD_SECONDS", "MARK", "ON_BY_DEFAULT", "RECORD_KIND", "SAID", "SWITCH", "WATCHER", "done", "enabled",
           "listened", "watched"]


declare_switch(
    "OWN_START_ENDS_WHEN_IT_LISTENS", "Efficiency",
    signal="The product's own start was ended once it had listened on its port",
    record=RECORD_KIND,
    review_by="2027-01-15",
)
