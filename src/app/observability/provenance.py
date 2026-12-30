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

from app.switches import DECLARED, listing

logger = logging.getLogger(__name__)

#: Every switch, by environment name, and the module that reads it (`module:attribute` for one of several in a module):
#: each module declares its own (`app.switches.declare_switch`).
SWITCHES: dict[str, str] = {name: declared.spec for name, declared in DECLARED.items()}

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
    """The group 2 switches that are on in this process, by name. Listing them reaches none (`switches.listing`)."""
    on = []
    with listing():
        for name, module in SWITCHES.items():
            try:
                if switch(module).enabled():
                    on.append(name)
            except Exception:  # noqa: BLE001 - a switch that cannot be read is not on
                continue
    return on


def with_the_overrides(on: list[str], overrides: list[str] | None) -> list[str]:
    """`on` with the run's own settings (`NAME=on` / `NAME=off`, as a segment records them) applied over it.

    Measured: five queue runs' KPI rows listed none of their arms though each segment's `switch_overrides` named them
    and the arms acted - the switches were read without the run's settings. The run's own settings are what it ran
    with, so they win over what the process read. A built-in fix is always on and stays listed.
    """
    from app.switches import BUILT_IN

    found = list(on or [])
    for entry in overrides or []:
        name, _, state = str(entry).partition("=")
        name, state = name.strip(), state.strip().lower()
        if not name or state not in ("on", "off"):
            continue
        if state == "on" and name not in found:
            found.append(name)
        elif state == "off" and name in found and name not in BUILT_IN:
            found.remove(name)
    return sorted(found)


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
            # Where the run's own model calls go: the pace across runs is kept per model and address (LF.2434).
            try:
                from app.models.model_pin import destination

                where = destination("default", run_id)
                segment["model_address"] = str(getattr(where, "base_url", "") or "") if where is not None else ""
            except Exception:  # noqa: BLE001 - the rest stands
                pass
        try:
            from app.server.run_store import RunStore

            overrides = RunStore.shared().switch_overrides(run_id)
            if overrides:
                segment["switch_overrides"] = [f"{name}={'on' if on else 'off'}" for name, on in sorted(overrides.items())]
                segment["switches_on"] = with_the_overrides(segment.get("switches_on") or [], segment["switch_overrides"])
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
    switches = sorted({name for r in segments
                       for name in with_the_overrides(r.get("switches_on") or [], r.get("switch_overrides"))})
    return {
        "harness_commits": " ".join(commits),
        "mixed_versions": len(commits) > 1,
        "served_model": str(last.get("served_model") or ""),
        "quantisation": str(last.get("quantisation") or ""),
        "switches_on": " ".join(switches),
        # Whether product commands ran in sealed containers or in the worker (U2): no column could tell them apart.
        "execution_mode": str(last.get("execution_mode") or ""),
        # Where its own model calls went: the pace profile's address (LF.2434).
        "model_address": str(last.get("model_address") or ""),
        "segments": len(segments),
    }


__all__ = ["SWITCHES", "harness_commit", "record_the_segment", "summary", "switches_on", "the_segment",
           "with_the_overrides"]
