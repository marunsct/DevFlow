"""A measurement the harness could not take is not a product failure.

Deep review 2026-11-18 (A1): a measurement record held test outcomes and a free-text problem, and nothing for "the
harness could not measure". Measured: the sandbox's own memory refusal ("Not enough memory is free in this container")
failed all 18 acceptance criteria of one round, a fix was reverted as "broke 32 tests" and the sprint was planned again;
a registry the build needed could not be resolved ("Could not resolve host: index.crates.io"), was raised as a product
defect, and cost 17 model calls.

A runner's outcome carries `UNMEASURED` (the reason) where its source knows the cause: the sandbox's refusal to start a
command for want of memory. Where the source cannot carry a type - a build or an install whose network could not
resolve a registry, or a run whose address another process held (`ADDRESS_TAKEN`), read from what it printed - a small
recogniser stands in, and only for a run that reached no test: a test that ran and failed on its own network call is
the product's.

An unmeasured measurement raises no defect, reverts nothing, charges no round and replaces no baseline; it is tried once
more after a short wait, and when still unmeasured it is recorded (log, transcript) for the operator.
"""

from __future__ import annotations

import json
import logging
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, TypeVar

from app.stacks import contract

logger = logging.getLogger(__name__)

#: The key of a runner's outcome that says the command was not measured, and why.
UNMEASURED = "unmeasured"

#: How a note of a measurement not taken begins: an install the network or the container stopped.
NOT_INSTALLED = "The project's dependencies could not be installed for a reason outside the product"

#: Where the last measurement the harness could not take is kept, until one is taken.
RECORD_FILE = f"{contract.HARNESS_DIR}/unmeasured.json"

#: Seconds before the one retry: long enough for a neighbour's command to end and free its memory.
RETRY_AFTER_SECONDS = 30.0

#: The harness's own memory refusal (`tools.resources.enough_headroom`), for an outcome that lost its type.
_THE_HARNESS_REFUSED = "Not enough memory is free in this container"

#: A network that could not resolve a host's name: curl, git and cargo's wording, glibc's, and Node's.
_NAME_RESOLUTION = re.compile(
    r"Could not resolve host\b[^\n]*|Temporary failure in name resolution[^\n]*|\bEAI_AGAIN\b[^\n]*"
)

#: An address the run needs that something else already holds: a browser runner's wording ("http://localhost:3000 is
#: already used"), Node's, the C library's and a container engine's. Measured on a web run: a server a timed-out probe
#: left running held the product's port, and every later run of the suite ended in half a second with no test - read as
#: every test that passed before now broken, so each fix of the sprint was reverted for tests that never ran. A run
#: that reached a test and failed on it is the product's (`suite._NEVER_STARTED` reads that case).
ADDRESS_TAKEN = re.compile(
    r"[^\n]*(?:(?:https?://|\b(?:localhost|127\.0\.0\.1|0\.0\.0\.0)?:)\S* is already (?:used|in use)\b|\bEADDRINUSE\b|"
    r"\baddress already in use\b|\bport (?:\d+ )?is already (?:allocated|in use|used|taken)\b)[^\n]*",
    re.I,
)

#: A fetch the network cut off, as installers and the tools they call print it, whatever the toolchain: a connection
#: refused, reset, timed out or unreachable (the C library's and Node's error names, curl's wording), a proxy that
#: refused the tunnel, and a fetch the runtime cancelled. Measured on a guestbook service (9 of 9 hidden tests, "not
#: deliverable"): the release's fresh install of a native module fetched its runtime's headers through the egress
#: proxy, the proxy refused the host, the build printed only "Request was cancelled", and the install exiting 1 was
#: read as the product failing to install.
_A_FETCH_CUT_OFF = re.compile(
    r"[^\n]*(?:\b(?:ECONNREFUSED|ECONNRESET|ETIMEDOUT|ENETUNREACH|EHOSTUNREACH|ENOTFOUND|ESOCKETTIMEDOUT|"
    r"UND_ERR_CONNECT_TIMEOUT|UND_ERR_SOCKET)\b|\bfetch failed\b|\bRequest was cancell?ed\b|"
    r"\bmakeAppropriateNetworkError\b|Tunnel connection failed|tunneling socket could not be established|"
    r"CONNECT tunnel failed|Proxy CONNECT aborted|\bProxyError\b|from proxy after CONNECT|Connection reset by peer|"
    r"Network is unreachable|Failed to connect to \S+ port \d+|Connection timed out)[^\n]*",
    re.I,
)
#: A connection to the machine the command runs on: the product's own install script reaching for a service of its
#: own, not the network cutting a fetch off.
_THIS_MACHINE = re.compile(r"\b(?:localhost|127\.0\.0\.1|0\.0\.0\.0)\b|\[::1\]")
#: A URL an install prints as it fetches it: `GET https://...`, `Downloading https://...`, `Fetching https://...`.
_A_FETCHED_URL = re.compile(r"\b(?:GET|Downloading(?: from [\w.-]+:)?|Download|Fetching|fetch)\s+(https?://[^\s'\"`<>]+)",
                            re.I)

T = TypeVar("T")


def a_fetch_cut_off(outcome: Any) -> str:
    """Why an install that failed failed on its network rather than on the product, with the fetch it was making when
    it printed one; "" when its output shows no fetch cut off, or the command had no network. The name-resolution case
    is `why`'s."""
    if not isinstance(outcome, dict) or str(outcome.get("network") or "") == "none":
        return ""
    said = "\n".join(str(outcome.get(key) or "") for key in ("error", "stdout", "stderr"))
    cut = next((found.group(0).strip() for found in _A_FETCH_CUT_OFF.finditer(said)
                if not _THIS_MACHINE.search(found.group(0))), "")
    if not cut:
        return ""
    fetched = _A_FETCHED_URL.findall(said)
    while_ = f" while fetching {fetched[-1][:200]}" if fetched else ""
    return f"a fetch the install needed was cut off by the network{while_}: {cut[:200]}"


def why(outcome: Any, *, reached_tests: bool = False) -> str:
    """Why `outcome` (a runner's answer) measured nothing about the product; "" when it measured it."""
    if not isinstance(outcome, dict):
        return ""
    typed = str(outcome.get(UNMEASURED) or "").strip()
    if typed:
        return typed
    if reached_tests:
        return ""
    said = "\n".join(str(outcome.get(key) or "") for key in ("error", "stdout", "stderr"))
    if _THE_HARNESS_REFUSED in said:
        return next(line for line in said.splitlines() if _THE_HARNESS_REFUSED in line).strip()[:300]
    resolved = _NAME_RESOLUTION.search(said)
    # Only a command that had a network can be stopped by it. Measured on a Rust run: the product's manifest asked for a
    # feature its dependency does not have, so the networked install failed (cargo exit 101) and every offline test
    # build then "could not resolve" the registry - read as unmeasured, five measurements judged nothing.
    if resolved and str(outcome.get("network") or "") != "none":
        return "the network could not resolve a host the build needs: " + resolved.group(0).strip()[:200]
    taken = ADDRESS_TAKEN.search(said)
    if taken:
        return "an address the run needs was already held by another process, so no test ran: " + taken.group(0).strip()[:200]
    return ""


#: The exit codes of a program stopped by a signal from outside (kill, terminate), as a shell and as Python give them.
_STOPPED_BY_A_SIGNAL = frozenset({"137", "143", "-9", "-15"})


def stopped_from_outside(outcome: Any, *, reached_tests: bool = False) -> str:
    """Why a test run a signal stopped before it reported any test measured nothing; "" for any other run.

    Measured on one release: the containers were stopped while the unit tests ran, their output ended partway with no
    report, and the product was called not deliverable for unit tests that "did not compile or start"; all 75 passed.
    A command the harness itself ended, at its time or memory limit, says so in `error`: that is the product's.
    """
    if not isinstance(outcome, dict) or reached_tests or outcome.get("error"):
        return ""
    code = str(outcome.get("returncode", "")).strip()
    return f"the run was stopped by a signal (exit {code}) before it reported a test" \
        if code in _STOPPED_BY_A_SIGNAL else ""


def in_the_repairs(repairs: Any) -> str:
    """The note of an install not taken among a measurement's repairs; ""."""
    return next((str(note) for note in repairs or () if str(note).startswith(NOT_INSTALLED)), "")


def once_more(measure: Callable[[], T], reason: Callable[[T], str], wait: float | None = None) -> T:
    """`measure()`, and when it could not measure, once more after a short wait. Never sleeps when it measured."""
    first = measure()
    said = reason(first)
    if not said:
        return first
    logger.warning("The harness could not measure the product (%s); trying once more", said[:200])
    from app.observability import harness_steps

    with harness_steps.step("wait before measuring again"):  # LF.1670
        time.sleep(RETRY_AFTER_SECONDS if wait is None else wait)
    return measure()


def record(root: str | Path, stage: str, said: str) -> None:
    """Keep that a measurement could not be taken, in the workspace and the run's transcript. Never raises."""
    logger.error("The harness could not measure the product at %s, twice: %s. Nothing is judged on it; "
                 "the operator may pause the run.", stage, said[:300])
    try:
        path = Path(root) / RECORD_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"stage": stage, "why": said[:1000],
                                    "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}) + "\n",
                        encoding="utf-8")
    except OSError:
        pass
    from app.observability import defect_ledger

    defect_ledger.note("not measured", stage, detail=said)


def taken(root: str | Path) -> None:
    """A measurement was taken: the record of one that was not is cleared. Never raises."""
    try:
        (Path(root) / RECORD_FILE).unlink(missing_ok=True)
    except OSError:
        pass


def last(root: str | Path, stage: str = "") -> str:
    """Why the last measurement could not be taken, when no measurement has been taken since; "". With `stage`, only
    when it was that stage's."""
    try:
        kept = json.loads((Path(root) / RECORD_FILE).read_text(encoding="utf-8"))
        return str(kept.get("why") or "") if not stage or kept.get("stage") == stage else ""
    except (OSError, ValueError, AttributeError):
        return ""
