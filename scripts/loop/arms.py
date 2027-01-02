"""The frozen week's arms: a balanced queue of switch settings, the start's check of switch names, and the paired
analysis per switch (combined plan 2026-12-22, items 1 and section 4).

    scripts/loop/loop.sh arms queue --switches A,B,C,D,E [--families all|a,b] [--per-family 8] [--seed 1]
    scripts/loop/loop.sh arms queue --switches "Judging=A+B,Pass=C+D" ...   groups: each one's switches move together
    scripts/loop/loop.sh arms analyse [--commit SHA] [--write]
    ARM_QUEUE=1 scripts/loop/loop.sh bench [family]      takes the next line of the queue
    scripts/loop/loop.sh arms status                     lines taken, started and left

Nothing measured the loop's changes at a size that could show an effect: 365 runs over 41 harness versions, "two runs
per family on and off". The week instead runs one version, and each start takes the next line of a queue written and
committed before the first run. Each line names a family and sets every arm switch on or off, so that:

- every switch is on in exactly half of each family's runs (a family's runs come in complementary pairs);
- every pair of switches meets in all four on/off combinations equally often over the queue (the pairs are taken in
  turn from a strength-2 orthogonal array of eight rows and its fold-over, so each combination of two switches is met
  four times in sixteen rows);
- two factors (switches or groups) meet in all four combinations within each family of four runs, so neither's effect is
  read from families in which the other always moved with it;
- the families are taken in rotation, in a seeded order within each round.

A group is a set of switches set on or off together and compared as one: what one of its switches did alone is not
measured, only how often each acted.

`check` is what `loop.sh start` asks first: a name in SWITCHES_ON or SWITCHES_OFF that is no switch, a built-in fix
(no longer switchable) or set both ways is refused, where before it was silently ignored and an off arm ran on.

`analyse` compares each arm switch on against off over the queue's own runs only (the taken ledger names them; a run
from before or beside the queue is never an "off" run), within each family and harness version block: for each
measure (`COMPARED`) the difference of the means, weighted by stratum (n_on * n_off / (n_on + n_off)), with a 95%
interval from the pooled within-stratum spread; and the must-hold check, that the share of runs passing every hidden
and quality test is not more than 5 points lower with the switch on. Beside the minutes, which move with the shared
model's load, it reads output tokens and model calls, which do not. For each switch it prints how many on-runs it
acted in (the ledger's `switches_fired`). Interactions: clean delivery in the four combinations of each pair. A run's
switches are the ones its queue line set; a run on more than one version is kept, in the block it started on, unless
`--commit` asks for one version alone.

The queue is committed (`reports/arms/arm-queue.json`); which lines were taken is the loop's state
(`data/loop/arm-queue-taken.json`, under a lock). No model, no network.
"""
from __future__ import annotations

import argparse
import csv
import fcntl
import json
import math
import os
import random
import shlex
import sys
from collections import defaultdict
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import headline  # noqa: E402
import starts  # noqa: E402

QUEUE = ROOT / "reports" / "arms" / "arm-queue.json"
TAKEN = ROOT / "data" / "loop" / "arm-queue-taken.json"
JST = timezone(timedelta(hours=9))
#: The most a switch may cost the share of runs passing every hidden and quality test (plan section 4).
MUST_HOLD_POINTS = 0.05
#: A strength-2 orthogonal array of eight rows for up to seven two-level factors (columns A, B, C, AB, AC, BC, ABC):
#: any two columns meet in each of the four combinations twice.
_BASE = [(a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1)]
_ARRAY = [(a, b, c, a ^ b, a ^ c, b ^ c, a ^ b ^ c) for a, b, c in _BASE]
MOST_SWITCHES = len(_ARRAY[0])


# --- switch names ----------------------------------------------------------------------------------------------------

def _registry() -> tuple[set[str], set[str]]:
    """(the names a run may set, the built-in fixes) from the switch declarations in `src/app`."""
    sys.path.insert(0, str(ROOT / "src"))
    from app import switches

    settable = {name for name in switches.DECLARED if name not in switches.BUILT_IN} | set(switches.BUNDLE_NAMES)
    return settable, set(switches.BUILT_IN)


def refusals(on: list[str], off: list[str], settable: set[str] | None = None,
             built_in: set[str] | None = None) -> list[str]:
    """Why these per-run switch settings cannot be honoured; [] when every name is a switch a run may set."""
    if settable is None or built_in is None:
        settable, built_in = _registry()
    out = []
    for name in dict.fromkeys([*on, *off]):
        if name in built_in:
            out.append(f"{name} is built in: it is always on and no run setting changes it")
        elif name not in settable:
            out.append(f"{name} is no switch (not declared in src/app)")
    for name in sorted(set(on) & set(off)):
        out.append(f"{name} is set both on and off")
    return out


# --- the queue -------------------------------------------------------------------------------------------------------

def _families(benchmarks: Path = ROOT / "benchmarks") -> list[str]:
    return sorted(folder.name for folder in benchmarks.iterdir() if (folder / "brief.md").is_file())


def pairs(switches: list[str]) -> list[tuple[tuple[int, ...], tuple[int, ...]]]:
    """The eight complementary pairs of on/off settings, one per row of the orthogonal array."""
    if not 1 <= len(switches) <= MOST_SWITCHES:
        raise ValueError(f"between 1 and {MOST_SWITCHES} switches, not {len(switches)}")
    rows = [row[: len(switches)] for row in _ARRAY]
    if len(switches) == 2:
        rows = [(0, 0), (0, 1)] * (len(_ARRAY) // 2)  # each two pairs in turn hold all four combinations
    return [(row, tuple(1 - bit for bit in row)) for row in rows]


def queue(families: list[str], switches: list[str], per_family: int, seed: int = 1) -> list[dict]:
    """The queue's lines: `per_family` runs of each family (even), families in rotation, each line setting every switch.

    A family's runs are complementary pairs taken in turn from `pairs`, the next pair after the last one used, so each
    switch is on in half of each family's runs and, over every eight pairs, each two switches meet in all four
    combinations equally often."""
    if per_family < 2 or per_family % 2:
        raise ValueError("runs per family must be even and at least 2: a family's runs come in complementary pairs")
    chooser = random.Random(seed)
    settings = pairs(switches)
    next_pair = 0
    by_family: dict[str, list[tuple[int, ...]]] = {}
    for family in families:
        rows: list[tuple[int, ...]] = []
        for _ in range(per_family // 2):
            first, second = settings[next_pair % len(settings)]
            next_pair += 1
            rows += [first, second] if chooser.random() < 0.5 else [second, first]
        by_family[family] = rows
    lines = []
    for turn in range(per_family):
        order = list(families)
        chooser.shuffle(order)
        for family in order:
            row = by_family[family][turn]
            lines.append({"line": len(lines) + 1, "family": family,
                          "on": [name for name, bit in zip(switches, row) if bit],
                          "off": [name for name, bit in zip(switches, row) if not bit]})
    return lines


def factors(text: str) -> dict[str, list[str]]:
    """What `--switches` names, each with its switches: "A, Judging=B+C" is switch A alone and the group Judging."""
    found: dict[str, list[str]] = {}
    for item in _names(text):
        name, is_group, members = item.partition("=")
        switches = [member for member in members.split("+") if member] if is_group else [name]
        if not name or not switches:
            raise ValueError(f"{item}: a group is written Name=SWITCH+SWITCH")
        if name in found:
            raise ValueError(f"{name} is named twice")
        found[name] = switches
    every = [switch for switches in found.values() for switch in switches]
    if twice := sorted({switch for switch in every if every.count(switch) > 1}):
        raise ValueError(f"{', '.join(twice)}: in more than one group")
    return found


def with_switches(lines: list[dict], named: dict[str, list[str]]) -> list[dict]:
    """The queue's lines with each factor written as the switches it sets."""
    return [{**line, "on": [switch for name in line["on"] for switch in named[name]],
             "off": [switch for name in line["off"] for switch in named[name]]} for line in lines]


def in_groups(runs: list[dict], groups: dict[str, list[str]]) -> list[dict]:
    """The runs with each group named beside its switches: on when they are, acted or reached when one of them was."""
    def also(names: set[str], which) -> set[str]:
        return names | {group for group, members in groups.items() if which(member in names for member in members)}

    return [{**run, "on": also(run["on"], all), "acted": also(run["acted"], any), "reached": also(run["reached"], any)}
            for run in runs]


def balance(lines: list[dict], switches: list[str]) -> dict:
    """What the queue holds: per switch and family, runs on and off; per pair of switches, runs in each combination."""
    per_family: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    combos: dict[tuple[str, str], dict[tuple[int, int], int]] = {}
    for line in lines:
        state = {name: name in line["on"] for name in switches}
        for name in switches:
            per_family[name][line["family"]][0 if state[name] else 1] += 1
        for i, a in enumerate(switches):
            for b in switches[i + 1:]:
                key = (int(state[a]), int(state[b]))
                combos.setdefault((a, b), {(1, 1): 0, (1, 0): 0, (0, 1): 0, (0, 0): 0})[key] += 1
    return {"per_family": {k: dict(v) for k, v in per_family.items()}, "pairs": combos}


def write_queue(path: Path, lines: list[dict], switches: list[str], families: list[str], per_family: int,
                seed: int, groups: dict[str, list[str]] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "written": datetime.now(JST).isoformat(timespec="minutes"), "switches": switches, "families": families,
        "per_family": per_family, "seed": seed, **({"groups": groups} if groups else {}), "lines": lines}, indent=1) + "\n", encoding="utf-8")


# --- taking a line ---------------------------------------------------------------------------------------------------

@contextmanager
def _locked(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path.with_suffix(path.suffix + ".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def _read(path: Path) -> dict:
    try:
        found = json.loads(path.read_text(encoding="utf-8"))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(path: Path, taken: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(taken, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    temporary.replace(path)


#: How long a claimed line with no run is held for its start. A start takes a few minutes at most (the operator's
#: refill gives it ten); a claim older than this, or one whose holder process has ended, was left by a start that was
#: killed before it could give the line back.
LEASE_MINUTES = 20


def _alive(pid: int) -> bool:
    """Whether process `pid` still runs on this host."""
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def named_runs(text: str, written: str = "") -> dict[int, tuple[str, str]]:
    """Queue line -> (family, run id) of the runs named for a line ("ARM <line> <family>"), from rows of
    `run name|run id|created (epoch seconds)`; a run made before the queue was `written` belongs to an earlier queue."""
    since = 0.0
    if written:
        try:
            since = datetime.fromisoformat(written).timestamp()
        except ValueError:
            since = 0.0
    found: dict[int, tuple[str, str]] = {}
    for row in text.splitlines():
        parts = row.strip().split("|")
        if len(parts) != 3:
            continue
        name, run, created = parts
        words = name.split()
        if len(words) < 3 or words[0] != "ARM" or not words[1].isdigit() or not run:
            continue
        try:
            if float(created) < since:
                continue
        except ValueError:
            continue
        found[int(words[1])] = (words[2], run)
    return found


def take(queue_path: Path, taken_path: Path, family: str = "", *, holder: int = 0,
         runs: dict[int, tuple[str, str]] | None = None, lease_minutes: float = LEASE_MINUTES,
         now: datetime | None = None) -> dict | None:
    """Claim the next line not yet taken (of `family`, when given) and return it; None when none is left.

    A claim is a lease: one with no run whose `holder` process has ended, or older than `lease_minutes`, is offered
    again, so a start killed before it gave its line back does not keep the line for ever (and the next start does
    not silently take a different one). A claimed line a run is already named for (`runs`, from the runs' names) is
    recorded as that run's, never offered again: the start was killed after its run began."""
    lines = json.loads(queue_path.read_text(encoding="utf-8"))["lines"]
    families = {str(line["line"]): line["family"] for line in lines}
    moment = now or datetime.now(JST)
    with _locked(taken_path):
        taken = _read(taken_path)
        changed = False
        for key, entry in list(taken.items()):
            if entry.get("run"):
                continue
            named = (runs or {}).get(int(key)) if key.isdigit() else None
            if named and named[0] == families.get(key, entry.get("family")):
                entry["run"] = named[1]
                changed = True
                continue
            try:
                age = (moment - datetime.fromisoformat(entry.get("at") or "")).total_seconds() / 60
            except (TypeError, ValueError):
                age = lease_minutes + 1
            if age > lease_minutes or ("holder" in entry and not _alive(int(entry.get("holder") or 0))):
                del taken[key]
                changed = True
        for line in lines:
            if str(line["line"]) in taken or (family and line["family"] != family):
                continue
            named = (runs or {}).get(int(line["line"]))
            if named and named[0] == line["family"]:
                # Started by a start that was killed before it claimed the line as begun, and the claim since lapsed.
                taken[str(line["line"])] = {"run": named[1], "family": line["family"], "on": line["on"],
                                            "off": line["off"], "at": moment.isoformat(timespec="seconds")}
                changed = True
                continue
            claim = {"run": "", "family": line["family"], "on": line["on"], "off": line["off"],
                     "at": moment.isoformat(timespec="seconds")}
            if holder:
                claim["holder"] = holder
            taken[str(line["line"])] = claim
            _write(taken_path, taken)
            return line
        if changed:
            _write(taken_path, taken)
    return None


def started(taken_path: Path, line: int, run: str) -> None:
    """Name the run a claimed line started."""
    with _locked(taken_path):
        taken = _read(taken_path)
        if str(line) in taken:
            taken[str(line)]["run"] = run
            _write(taken_path, taken)


def release(taken_path: Path, line: int) -> None:
    """Give back a line whose start was refused before any run existed: the next start takes it again."""
    with _locked(taken_path):
        taken = _read(taken_path)
        if str(line) in taken and not taken[str(line)].get("run"):
            del taken[str(line)]
            _write(taken_path, taken)


def assigned(taken_path: Path) -> dict[str, set[str]]:
    """Run -> the switches its queue line set on."""
    return {entry["run"]: set(entry.get("on") or ()) for entry in _read(taken_path).values() if entry.get("run")}


# --- the paired analysis ---------------------------------------------------------------------------------------------

def stratified(groups: dict[str, tuple[list[float], list[float]]]) -> tuple[float | None, float | None, float | None,
                                                                             int, int, int]:
    """(on - off, low, high, families, runs on, runs off): the difference of means within each family, weighted by
    n_on * n_off / (n_on + n_off), with a 95% interval from the spread pooled within every family and arm."""
    weights, differences, squares, cells, runs = [], [], 0.0, 0, 0
    on_runs = off_runs = 0
    for on, off in groups.values():
        for values in (on, off):
            if values:
                mean = sum(values) / len(values)
                squares += sum((v - mean) ** 2 for v in values)
                cells += 1
                runs += len(values)
        on_runs += len(on)
        off_runs += len(off)
        if on and off:
            weights.append(len(on) * len(off) / (len(on) + len(off)))
            differences.append(sum(on) / len(on) - sum(off) / len(off))
    if not weights:
        return None, None, None, 0, on_runs, off_runs
    estimate = sum(w * d for w, d in zip(weights, differences)) / sum(weights)
    df = runs - cells
    if df < 1:
        return estimate, None, None, len(weights), on_runs, off_runs
    half = headline.t975(df) * math.sqrt(squares / df) / math.sqrt(sum(weights))
    return estimate, estimate - half, estimate + half, len(weights), on_runs, off_runs


#: The measures compared per switch: (key, label, a point's unit for printing). Minutes move with the load on the one
#: shared model (ten runs at once wait on each other); output tokens and model calls do not, so they stand beside them.
COMPARED = (
    ("hidden", "hidden score", "share"),
    ("full_pass", "every hidden and quality test passed", "share"),
    ("clean", "clean delivery", "share"),
    ("cuts", "verdict delivered with cuts", "share"),
    ("silent_loss", "silent loss", "share"),
    ("false_acceptance", "false acceptance", "share"),
    ("false_alarm", "false alarm", "share"),
    ("mutation", "locked-suite mutation score", "score"),
    ("closed", "defects closed (per run)", "share"),
    ("open", "defects left open per run", "count"),
    ("active", "active minutes", "count"),
    ("first_pass", "first-pass minutes", "count"),
    ("second_pass", "second-pass minutes", "count"),
    ("output_tokens", "output tokens (load-free)", "whole"),
    ("model_calls", "model calls (load-free)", "whole"),
)


def _value(measure: dict, key: str) -> float | None:
    value = measure.get(key)
    return None if value is None else float(value)


def _number(value) -> float | None:
    try:
        return None if value in (None, "", "None") else float(value)
    except (TypeError, ValueError):
        return None


def measures(record: dict, row: dict | None = None) -> dict:
    """The headline measures (`headline.measures`) and the ones the arms are also read by: the hidden score, the
    verdict's honesty flags and its cuts (on finished runs the hidden tests scored), and the time and load-free cost."""
    row = row or {}
    found = headline.measures(record, row)
    scored = (not record.get("unscored") and not record.get("brief_mismatch") and record.get("score") is not None
              and not found["rig_miss"])
    judged = scored and starts.status_of(record) == "completed"
    verdict = starts.verdict_of(record)

    def flag(key: str) -> bool | None:
        return bool(record.get(key)) if judged and key in record else None

    found.update(
        hidden=float(record["score"]) if scored else None,
        cuts=(verdict == "delivered_with_cuts") if judged and verdict else None,
        silent_loss=flag("silent_loss"), false_acceptance=flag("false_acceptance"), false_alarm=flag("false_alarm"),
        active=_number(row.get("active_minutes")), first_pass=_number(row.get("first_pass_minutes")),
        output_tokens=_number(row.get("output_tokens")), model_calls=_number(row.get("model_calls")))
    return found


def _switch_names(text) -> set[str]:
    return {name for name in str(text or "").split() if name != "none"}


def _ledger(ledger: Path) -> dict[str, dict]:
    try:
        with ledger.open(encoding="utf-8", newline="") as handle:
            return {row.get("run", ""): row for row in csv.DictReader(handle) if row.get("run")}
    except OSError:
        return {}


def runs_of(bench: Path, ledger: Path, commit: str = "", taken: dict[str, set[str]] | None = None) -> list[dict]:
    """The arm queue's own runs that have a scored record: {run, family, on, block, mixed, acted, reached, recorded,
    measures}.

    Only the runs a queue line started (`taken`, run -> the switches its line set on): read over every scored record,
    the "off" groups held the runs from before the queue too (650 of them) and every switch showed a difference that was
    the period, not the switch. `block` is the harness version the run started on, so a comparison can be made within
    each version as well as within each family; a run that ran on more than one is `mixed` and kept, in the block it
    started on. With `commit` (a prefix), only the runs that ran on that version alone. `acted` and `reached` are the
    ledger's record of which switches acted and were reached in the run; `recorded` is whether the row has that record.
    """
    rows = _ledger(ledger)
    out = []
    for run, on in (taken or {}).items():
        record = starts.read_record(bench / f"{run}.json")
        if not isinstance(record, dict):
            continue
        row = rows.get(run) or {}
        commits = str(row.get("harness_commits") or "").split()
        if not commits and record.get("harness_sha"):
            commits = [str(record["harness_sha"])]
        mixed = len(commits) > 1 or str(row.get("mixed_versions") or "") == "True" or record.get("mixed_versions") is True
        if commit and (mixed or not commits or not commits[0].lower().startswith(commit.lower())):
            continue
        out.append({"run": run, "family": str(record.get("benchmark") or row.get("benchmark") or "?"), "on": set(on),
                    "block": commits[0][:8] if commits else "unknown", "mixed": mixed,
                    "acted": _switch_names(row.get("switches_fired")), "reached": _switch_names(row.get("switches_reached")),
                    "recorded": bool(str(row.get("switches_fired") or "").strip()), "measures": measures(record, row)})
    return sorted(out, key=lambda r: r["run"])


def not_scored(bench: Path, taken: dict[str, set[str]]) -> list[str]:
    """The queue's started runs with no scored record: failed starts no figure counts."""
    return sorted(run for run in taken if not (bench / f"{run}.json").is_file())


def compare(runs: list[dict], switch: str) -> dict[str, tuple]:
    """{measure key: `stratified`} for one switch over these runs, within each family and harness version block."""
    out = {}
    for key, _, _ in COMPARED:
        groups: dict[tuple[str, str], tuple[list[float], list[float]]] = defaultdict(lambda: ([], []))
        for run in runs:
            value = _value(run["measures"], key)
            if value is not None:
                groups[(run["family"], run.get("block", ""))][0 if switch in run["on"] else 1].append(value)
        out[key] = stratified(dict(groups))
    return out


def acted(runs: list[dict], switch: str) -> dict[str, int]:
    """How often the switch acted where it was on: a switch on that never acts pulls its measured effect toward zero.

    `on`: on-runs; `recorded`: of those, with the ledger's record of what acted; `acted`, `reached`: of those;
    `acted_off`: off-runs with a record where it acted anyway (none, when the off arm was truly off)."""
    on = [r for r in runs if switch in r["on"]]
    recorded = [r for r in on if r.get("recorded")]
    return {"on": len(on), "recorded": len(recorded), "acted": sum(switch in r["acted"] for r in recorded),
            "reached": sum(switch in r["reached"] for r in recorded),
            "acted_off": sum(switch in r["acted"] for r in runs if switch not in r["on"] and r.get("recorded"))}


def must_hold(figures: dict[str, tuple]) -> str:
    """`holds`, `FAILS` or `not measured`: the share of runs passing every hidden and quality test is no more than
    `MUST_HOLD_POINTS` lower with the switch on."""
    estimate = figures["full_pass"][0]
    if estimate is None:
        return "not measured"
    return "holds" if estimate >= -MUST_HOLD_POINTS else "FAILS"


def _difference(figure: tuple, unit: str) -> str:
    estimate, low, high, strata, on, off = figure
    if estimate is None:
        return f"- (on {on}, off {off})"
    scale, digits, suffix = {"share": (100, 1, " pts"), "whole": (1, 0, "")}.get(unit, (1, 2, ""))
    said = f"{estimate * scale:+.{digits}f}{suffix}"
    if low is not None:
        clear = " clear of zero" if low > 0 or high < 0 else ""
        said += f" ({low * scale:+.{digits}f} to {high * scale:+.{digits}f}{clear})"
    return f"{said}; {strata} strata, on {on}, off {off}"


def interactions(runs: list[dict], switches: list[str]) -> list[str]:
    """Clean delivery in the four combinations of each pair of switches."""
    out = ["| Pair | both on | first only | second only | both off |", "|---|---|---|---|---|"]
    for i, a in enumerate(switches):
        for b in switches[i + 1:]:
            cells = []
            for want in ((True, True), (True, False), (False, True), (False, False)):
                group = [r["measures"]["clean"] for r in runs
                         if ((a in r["on"]), (b in r["on"])) == want and r["measures"]["clean"] is not None]
                cells.append(f"{sum(group)}/{len(group)}" if group else "-")
            out.append(f"| `{a}` x `{b}` | " + " | ".join(cells) + " |")
    return out


def blocks(runs: list[dict]) -> str:
    """"57de4b64 22 (10 mixed), c25e5891 65": the runs per harness version block, in the order they first appear."""
    counted: dict[str, list[int]] = {}
    for run in runs:
        seen = counted.setdefault(run.get("block", "unknown"), [0, 0])
        seen[0] += 1
        seen[1] += bool(run.get("mixed"))
    return ", ".join(f"{block} {n}" + (f" ({mixed} mixed)" if mixed else "") for block, (n, mixed) in counted.items())


def analysis(runs: list[dict], switches: list[str], commit: str = "", unscored: list[str] | tuple = (),
             groups: dict[str, list[str]] | None = None) -> list[str]:
    """The report. `groups`: those among `switches` that are a group, with the switches it sets."""
    groups = groups or {}
    runs = in_groups(runs, groups)
    where = (f"on commit {commit} alone, mixed runs left out" if commit
             else "of every harness version, each in the block it started on")
    out = [f"# Arms, {datetime.now(JST).date().isoformat()}", "",
           f"{len(runs)} scored runs of the arm queue, {where}; no run from outside the queue. Version blocks: "
           f"{blocks(runs) or 'none'}. Each figure is on minus off within family and version block (shares in "
           "points), with its 95% interval. Minutes move with the shared model's load; output tokens and model calls "
           f"do not. Must hold: every hidden and quality test passed is no more than {MUST_HOLD_POINTS * 100:.0f} "
           "points lower with the switch on.", ""]
    if unscored:
        out += [f"{len(unscored)} run(s) the queue started have no scored record (failed starts, in no figure): "
                + ", ".join(run[:12] for run in unscored), ""]
    for switch in switches:
        figures = compare(runs, switch)
        did = acted(runs, switch)
        out += [f"## `{switch}`", "", f"Must hold: {must_hold(figures)}", "",
                f"Acted in {did['acted']} of {did['recorded']} on-runs with a record of what acted ({did['on']} on-runs; "
                f"reached in {did['reached']}); off-runs where it acted: {did['acted_off']}.", ""]
        for member in groups.get(switch, []):
            its = acted(runs, member)
            out.append(f"- `{member}`, in this group: acted in {its['acted']}, reached in {its['reached']}, "
                       f"acted in {its['acted_off']} off-runs")
        out += [f"- {label}: {_difference(figures[key], unit)}" for key, label, unit in COMPARED]
        out.append("")
    if len(switches) > 1:
        out += ["## Clean delivery by pair", "", *interactions(runs, switches), ""]
    return out


# --- command line ----------------------------------------------------------------------------------------------------

def _names(text: str) -> list[str]:
    return [name for name in text.replace(",", " ").split() if name]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    made = sub.add_parser("queue", help="write the balanced queue")
    made.add_argument("--switches", required=True, help="A,B or groups: Name=A+B,Other=C+D")
    made.add_argument("--families", default="all")
    made.add_argument("--per-family", type=int, default=8)
    made.add_argument("--seed", type=int, default=1)
    made.add_argument("--out", type=Path, default=QUEUE)
    sub.add_parser("check", help="refuse unknown or built-in names in SWITCHES_ON / SWITCHES_OFF")
    took = sub.add_parser("take", help="claim the next line; prints shell assignments")
    took.add_argument("family", nargs="?", default="")
    took.add_argument("--queue", type=Path, default=QUEUE)
    took.add_argument("--taken", type=Path, default=TAKEN)
    took.add_argument("--holder", type=int, default=0, help="the process the claim is held for (the starting shell)")
    took.add_argument("--named-runs", type=Path, default=None,
                      help="rows of 'run name|run id|created epoch' for the runs named 'ARM <line> <family>'")
    for name in ("started", "release"):
        step = sub.add_parser(name)
        step.add_argument("line", type=int)
        if name == "started":
            step.add_argument("run")
        step.add_argument("--taken", type=Path, default=TAKEN)
    status = sub.add_parser("status")
    status.add_argument("--queue", type=Path, default=QUEUE)
    status.add_argument("--taken", type=Path, default=TAKEN)
    read = sub.add_parser("analyse", help="each arm switch on against off, within family")
    read.add_argument("--switches", default="")
    read.add_argument("--commit", default="")
    read.add_argument("--bench", type=Path, default=ROOT / "data" / "bench")
    read.add_argument("--ledger", type=Path, default=ROOT / "data" / "kpi" / "ledger.csv")
    read.add_argument("--queue", type=Path, default=QUEUE)
    read.add_argument("--taken", type=Path, default=TAKEN)
    read.add_argument("--write", action="store_true", help="also write reports/arms/<JST date>-analysis.md")
    args = parser.parse_args(argv)

    if args.command == "check":
        problems = refusals(_names(os.environ.get("SWITCHES_ON", "")), _names(os.environ.get("SWITCHES_OFF", "")))
        for line in problems:
            print(f"refused: {line}", file=sys.stderr)
        return 2 if problems else 0
    if args.command == "queue":
        try:
            named = factors(args.switches)
        except ValueError as wrong:
            print(f"refused: {wrong}", file=sys.stderr)
            return 2
        switches = [switch for members in named.values() for switch in members]
        groups = {name: members for name, members in named.items() if members != [name]}
        problems = refusals(switches, [])
        if problems:
            print("\n".join(f"refused: {p}" for p in problems), file=sys.stderr)
            return 2
        families = _families() if args.families == "all" else _names(args.families)
        lines = with_switches(queue(families, list(named), args.per_family, args.seed), named)
        write_queue(args.out, lines, switches, families, args.per_family, args.seed, groups)
        print(f"{len(lines)} lines for {len(families)} families x {args.per_family} runs, {len(switches)} switches: "
              f"{args.out}")
        return 0
    if args.command == "take":
        runs = None
        if args.named_runs is not None:
            try:
                written = str(json.loads(args.queue.read_text(encoding="utf-8")).get("written") or "")
                runs = named_runs(args.named_runs.read_text(encoding="utf-8", errors="replace"), written)
            except (OSError, ValueError):
                runs = None
        line = take(args.queue, args.taken, args.family, holder=args.holder, runs=runs)
        if line is None:
            print("the arm queue has no line left" + (f" for {args.family}" if args.family else ""), file=sys.stderr)
            return 1
        print(f"arm_line={line['line']} arm_family={shlex.quote(line['family'])} "
              f"arm_on={shlex.quote(' '.join(line['on']))} arm_off={shlex.quote(' '.join(line['off']))}")
        return 0
    if args.command == "started":
        started(args.taken, args.line, args.run)
        return 0
    if args.command == "release":
        release(args.taken, args.line)
        return 0
    if args.command == "status":
        lines = json.loads(args.queue.read_text(encoding="utf-8"))["lines"]
        taken = _read(args.taken)
        begun = sum(1 for entry in taken.values() if entry.get("run"))
        print(f"{len(lines)} lines: {begun} started, {len(taken) - begun} claimed and not started, "
              f"{len(lines) - len(taken)} left")
        return 0
    switches, groups = _names(args.switches), {}
    if not switches:
        written = _read(args.queue)
        groups = dict(written.get("groups") or {})
        grouped = {switch for members in groups.values() for switch in members}
        switches = [*groups, *(name for name in written.get("switches") or [] if name not in grouped)]
    if not switches:
        print("name the switches (--switches) or write the queue first", file=sys.stderr)
        return 2
    taken = assigned(args.taken)
    text = "\n".join(analysis(runs_of(args.bench, args.ledger, args.commit, taken), switches, args.commit,
                              not_scored(args.bench, taken), groups))
    print(text)
    if args.write:
        target = ROOT / "reports" / "arms" / f"{datetime.now(JST).date().isoformat()}-analysis.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text + "\n", encoding="utf-8")
        print(f"written: {target}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
