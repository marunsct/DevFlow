"""The model's pace across runs: a rolling profile per model name and address, and the pace an operator declares.

Measured over the frozen week that ended 2026-12-30 (317 runs on one server): the paced clock (`app.graph.paced_clock`)
took each run's own fastest tenth of calls as the model's pace, and that pace ran from 3.9 to 16.6 ms an output token
for one model on one server - a run that never met an idle server called the load its own speed. About 65% of all
model-call time was the server being shared; the clock took off 31%. Three runs were stopped for their budget after
the clock went live, two of them products that passed every hidden test.

So the pace is kept across runs. Each run whose KPIs are written leaves its own paces here (`note`): per model, the
output and input pace of its fastest tenth, under the model's name (as its answers carry it), the address the run's
calls went to and, for the run's own model, the model file its server named (`provenance`). The profile's pace of a
model (`profile_pace`) is the fastest tenth of the paces of its last `KEPT_RUNS` runs inside `WINDOW_DAYS` - a run
that waited is not the measure, as a call that waited is not - once it has `LEAST_RUNS` of them. A run's clock is
then measured against it (`known`), so a run whose every call is slow on a loaded day has that slowness counted as
waiting, not as a slower model.

An operator may declare the pace (`DECLARATION`: output tokens a second the server gives one call alone, a bare number
for the default endpoint or `address=number` entries, comma-separated). A declared pace wins over the profile and the
run's own, for the run's own model at that address. No engine is named or read: a server's own timings are not in the
transcript, and the one rate the diagnosis reads (a short counting reply, `speed_profile`) measured 512 tokens a
second where the same server gave real work about 196 alone, so it is not taken as the model's pace.

Kept in `DATA_DIR/pace-profile.json`, written whole beside itself and moved over it, under a lock. Never raises: a
profile that cannot be read or written leaves the run's own pace, as before.
"""
from __future__ import annotations

import contextlib
import json
import logging
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

from app.graph import paced_clock

logger = logging.getLogger(__name__)

#: The file under `DATA_DIR` the profile is kept in.
PROFILE_FILE = "pace-profile.json"
#: Runs a model needs in the profile before the profile gives its pace: with five, the fastest of them.
LEAST_RUNS = 5
#: The most runs kept for one model and address, the newest; older ones are dropped.
KEPT_RUNS = 200
#: Runs older than this, counted back from the moment measured, are not the model's pace now.
WINDOW_DAYS = 14
#: The operator's declaration of the model's pace, output tokens a second for one call alone.
DECLARATION = "MODEL_SERVER_LONE_TOKENS_PER_SECOND"
#: Providers that are hosted APIs: a bare declared number is for the operator's own server, never for one of these.
_HOSTED = frozenset({"anthropic", "gemini"})


def address_of(text: Any) -> str:
    """An address as the profile keys it: trimmed, without a trailing slash, lower case."""
    return str(text or "").strip().rstrip("/").lower()


def key(model: str, address: str, served: str = "") -> str:
    """The profile's key for a model by its name, the file its server named (for the run's own model) and address."""
    return " | ".join((str(model or ""), str(served or ""), address_of(address)))


def path() -> Path:
    return Path(os.environ.get("DATA_DIR") or "data") / PROFILE_FILE


def _when(text: Any) -> datetime | None:
    try:
        moment = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _read() -> dict[str, dict]:
    try:
        found = json.loads(path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


@contextlib.contextmanager
def _locked():
    """The profile's lock, held while it is read and written again; no lock where the platform has none."""
    target = path()
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        import fcntl
    except ImportError:  # pragma: no cover - not on the worker's platform
        yield
        return
    with open(target.with_name(target.name + ".lock"), "a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def note(run: str, address: str, found: Mapping[str, paced_clock.Pace], at: datetime, *, run_model: str = "",
         served: str = "") -> None:
    """Keep the run's own paces (`found`, each model's, read from its calls alone) in the profile, as of `at`.

    A run already kept is replaced, so writing a run's KPIs again changes nothing. Never raises.
    """
    own = {model: pace for model, pace in found.items() if pace.source == paced_clock.OWN and pace.output > 0}
    if not run or not own:
        return
    try:
        with _locked():
            profile = _read()
            for model, pace in own.items():
                where = key(model, address, served if model == run_model else "")
                runs = {name: sample for name, sample in ((profile.get(where) or {}).get("runs") or {}).items()
                        if isinstance(sample, dict)}
                runs[run] = {"output": pace.output, "input": pace.input, "calls": pace.calls, "at": at.isoformat()}
                newest = max((_when(s.get("at")) or at) for s in runs.values())
                kept = sorted(((name, s) for name, s in runs.items()
                               if (_when(s.get("at")) or at) >= newest - timedelta(days=WINDOW_DAYS)),
                              key=lambda item: str(item[1].get("at")), reverse=True)[:KEPT_RUNS]
                profile[where] = {"runs": dict(kept)}
            target = path()
            temporary = target.with_name(target.name + ".tmp")
            temporary.write_text(json.dumps(profile, indent=1, sort_keys=True), encoding="utf-8")
            temporary.replace(target)
    except Exception:  # noqa: BLE001 - a profile not kept leaves the next runs on their own pace
        logger.debug("Could not keep the run's pace in the profile", exc_info=True)


def _fastest(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[max(-(-len(ordered) // 10) - 1, 0)]


def profile_pace(samples: Mapping[str, Mapping[str, Any]], now: datetime, run: str = "") -> paced_clock.Pace | None:
    """The profile's pace from its kept runs (`run`'s own left out), those inside `WINDOW_DAYS` up to `now`: the
    fastest tenth of their output paces and of their input paces; None with fewer than `LEAST_RUNS`."""
    inside = []
    for name, sample in samples.items():
        moment = _when(sample.get("at"))
        if name == run or moment is None or not now - timedelta(days=WINDOW_DAYS) <= moment <= now:
            continue
        try:
            inside.append((float(sample["output"]), float(sample.get("input") or 0.0)))
        except (KeyError, TypeError, ValueError):
            continue
    outputs = [output for output, _ in inside if output > 0]
    if len(outputs) < LEAST_RUNS:
        return None
    inputs = [given for _, given in inside if given > 0]
    return paced_clock.Pace(_fastest(outputs), _fastest(inputs) if inputs else 0.0, 0, paced_clock.PROFILE)


def _default_endpoint() -> str:
    """The operator's default endpoint, as the settings page names it; "" for a hosted provider or none."""
    try:
        from app.server.runtime_settings import effective_environment

        environment = effective_environment(ignore_run=True)
    except Exception:  # noqa: BLE001 - the process environment
        environment = dict(os.environ)
    if str(environment.get("LLM_PROVIDER") or "").strip().lower() in _HOSTED:
        return ""
    return address_of(environment.get("OPENAI_BASE_URL"))


def declared(address: str, environment: Mapping[str, str] | None = None) -> float | None:
    """The pace the operator declared for `address`, seconds an output token; None when none is declared for it."""
    raw = str((os.environ if environment is None else environment).get(DECLARATION) or "").strip()
    if not raw or not address_of(address):
        return None
    for entry in raw.split(","):
        where, _, number = entry.strip().rpartition("=")
        try:
            rate = float(number)
        except ValueError:
            continue
        if rate <= 0:
            continue
        if (address_of(where) if where else _default_endpoint()) == address_of(address):
            return 1.0 / rate
    return None


def known(models: Iterable[str], address: str, *, run_model: str = "", served: str = "", run: str = "",
          now: datetime | None = None) -> dict[str, paced_clock.Pace]:
    """The paces known from outside the run for its `models`: the operator's for the run's own model, else the
    profile's. Never raises."""
    found: dict[str, paced_clock.Pace] = {}
    try:
        now = now or datetime.now(timezone.utc)
        mine = declared(address) if run_model else None
        profile = _read()
        for model in models:
            if model == run_model and mine is not None:
                found[model] = paced_clock.Pace(mine, 0.0, 0, paced_clock.DECLARED)
                continue
            samples = (profile.get(key(model, address, served if model == run_model else "")) or {}).get("runs")
            pace = profile_pace(samples, now, run) if isinstance(samples, dict) else None
            if pace is not None:
                found[model] = pace
    except Exception:  # noqa: BLE001 - the run's own pace, as before
        logger.debug("Could not read the pace profile", exc_info=True)
    return found


def where_it_ran(provenance_line: str) -> tuple[str, str, str]:
    """(the run, the address its calls went to, the model file its server named) from its last `provenance` record's
    line; empty strings for what it does not say."""
    try:
        record = json.loads(provenance_line) if provenance_line else {}
    except ValueError:
        return "", "", ""
    if not isinstance(record, dict):
        return "", "", ""
    return (str(record.get("run_id") or ""), address_of(record.get("model_address")),
            str(record.get("served_model") or ""))


__all__ = ["DECLARATION", "KEPT_RUNS", "LEAST_RUNS", "PROFILE_FILE", "WINDOW_DAYS", "address_of", "declared", "key",
           "known", "note", "path", "profile_pace", "where_it_ran"]
