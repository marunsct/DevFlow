"""Which switches acted in a run, read from what they leave in its transcript (plan item 22).

`switches_on` in a KPI row says a switch was deployed, not that it did anything: of 66 switches on in the last measured
run, a handful ever reach their condition. A switch that was on and never acted cannot have moved a KPI, so the gate
(`scripts/loop/switch_gate.py`) must tell "never acted" from "acted and changed nothing". A switch is told apart by
text of its own in a request or a tool's answer, or by a `switch_fired` record its code writes where it acts
(`firing_signatures`); any other is reported as having no signature, never as idle. Whether a switch was asked while
on at all is its `switch_reached` record (`reached`).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from app.switches import BUNDLES, DECLARED, FIRED_RECORD, REACHED_RECORD

#: Switch -> text only that switch puts in a model request, a tool's answer or a harness record: the `signal` of its
#: declaration in its own module (`app.switches.declare_switch`).
SIGNALS: dict[str, str] = {name: declared.signal for name, declared in DECLARED.items() if declared.signal}
#: Transcript records the harness writes of what it did itself, with no model reading it: kind -> the field whose
#: text a switch's signal is looked for in. Each kind a declaration's `record` names, in its `message`; and each
#: decision the run took, with its rationale (`app.decisions.record_decision`): switches whose acts are decisions say
#: so only there.
HARNESS_RECORDS: dict[str, str] = {
    **{declared.record: "message" for declared in DECLARED.values() if declared.record}, "decision": "text"}


@dataclass(frozen=True)
class Chance:
    """When a switch should have acted: what held, and how the run's decision log shows that it did."""

    condition: str
    in_the_decisions: re.Pattern[str]


#: Switch -> its chance to act. A switch joins with one row here and its own `signal` in its declaration.
CHANCES: dict[str, Chance] = {
    # Decided by the harness, with findings named: a person's approval asks for no ruling, by design.
    "SETTLE_SPEC_CONTRADICTIONS": Chance(
        "the design review ended with findings open",
        re.compile(r"\*\*Decision:\*\* build from the latest specification, recording the open points as known risks\n"
                   r"- \*\*Decided by:\*\* auto\b.*\n(?:- \*\*Options:\*\*.*\n)?- \*\*Why:\*\*[^\n]* Open: "),
    ),
}


def _text(value: Any) -> str:
    return value if isinstance(value, str) else json.dumps(value, default=str)


def fired(records: Iterable[Any], decisions: str = "") -> list[str]:
    """The switches in `SIGNALS` whose text appears in these transcript records, or in the run's decision log
    `decisions` (`docs/decision_log.md`), sorted.

    A switch whose act is a decision writes its words to the decision log, and a run recorded before decisions were
    kept in the transcript has them nowhere else: measured, `ONE_DESIGN_REVIEW` acted in 33 of 40 decision logs and
    this register counted it in none of 29 runs, so the switch gate read it as never acting.
    """
    seen: set[str] = {name for name, needle in SIGNALS.items() if needle in (decisions or "")}
    for record in records:
        if not isinstance(record, dict):
            continue
        kind = record.get("kind")
        if kind == FIRED_RECORD:
            # Said by the switch's own code where it acts (`app.switches.switch_fired`).
            seen.add(str(record.get("switch") or ""))
            continue
        if kind == "model_request":
            text = _text(record.get("messages"))
        elif kind == "tool_result":
            text = _text(record.get("content") or record.get("result") or record.get("output"))
        elif kind in HARNESS_RECORDS:
            text = _text(record.get(HARNESS_RECORDS[kind]))
        else:
            continue
        seen.update(name for name, needle in SIGNALS.items() if name not in seen and needle in text)
    return sorted(seen - {""})


#: `app.switches.switch_fired("NAME"` in the source: a switch that says where it acts.
_SAYS_IT_FIRED = re.compile(r"""\bswitch_fired\(\s*["']([A-Z][A-Z0-9_]*)["']""")


def firing_signatures(package: Path | None = None) -> frozenset[str]:
    """The switches whose acting a run's records can show: a text of their own (`SIGNALS`), a chance in the decision log
    (`CHANCES`), or a `switch_fired` call in the source; and each premium bundle with a member among them (a bundle
    acts through its members). Read from the source once per process."""
    global _SIGNATURES
    if _SIGNATURES is not None and package is None:
        return _SIGNATURES
    root = package or Path(__file__).resolve().parents[1]
    said: set[str] = set()
    for path in root.rglob("*.py"):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        if "switch_fired(" in text:
            said.update(_SAYS_IT_FIRED.findall(text))
    found = {*SIGNALS, *CHANCES, *(said & set(DECLARED))}
    found |= {bundle for bundle, members in BUNDLES.items() if found & set(members)}
    if package is None:
        _SIGNATURES = frozenset(found)
    return frozenset(found)


_SIGNATURES: frozenset[str] | None = None


def on_throughout(records: Iterable[Any]) -> list[str]:
    """The switches every provenance record of the run lists; [] with none. On for part of a run says nothing of the rest."""
    segments = [set(r.get("switches_on") or ()) for r in records if isinstance(r, dict) and r.get("kind") == "provenance"]
    return sorted(set.intersection(*segments)) if segments else []


def silent(on: Iterable[str], records: Iterable[Any], decisions: str) -> list[tuple[str, str]]:
    """(switch, condition) for each of `on` whose chance came in this run and that left no sign of acting."""
    acted = set(fired(records, decisions))
    return [(name, CHANCES[name].condition) for name in on
            if name in CHANCES and name not in acted and CHANCES[name].in_the_decisions.search(decisions or "")]


def chance_lines(records: Iterable[Any], decisions: str) -> list[str]:
    """One report line per switch in `CHANCES` that was on throughout: acted, never acted though it could, or no chance."""
    records = list(records)
    on = [name for name in on_throughout(records) if name in CHANCES]
    never = dict(silent(on, records, decisions))
    acted = set(fired(records, decisions))
    lines = []
    for name in on:
        if name in never:
            lines.append(f"    !!  {name}: NEVER ACTED, though it was on throughout and {never[name]}: look for a bug")
        elif name in acted:
            lines.append(f"  acted  {name}")
        else:
            lines.append(f"     -  {name}: on, its condition did not arise ({CHANCES[name].condition})")
    return lines


def reached(records: Iterable[Any]) -> list[str]:
    """The operated switches the run's code asked while they were on (`app.switches.REACHED_RECORD`), sorted: each
    reached the place where it acts, whether or not it then changed anything."""
    return sorted({str(r.get("switch") or "") for r in records
                   if isinstance(r, dict) and r.get("kind") == REACHED_RECORD} - {""})


def without_a_signal(records: Iterable[Any]) -> list[str]:
    """The switches on throughout the run that have no firing signal here at all, sorted: whether they acted cannot be
    told from the run's records, so the switch gate can say nothing of them (90 of 125 when measured)."""
    signatures = firing_signatures()
    return sorted(name for name in on_throughout(records) if name not in signatures)


def no_signal_line(records: Iterable[Any]) -> str:
    """The report line naming the switches on throughout with no firing signal of their own - those the run's code
    reached while on, and those it never asked; "" when there are none."""
    records = list(records)
    names = without_a_signal(records)
    if not names:
        return ""
    asked = set(reached(records))
    were = [name for name in names if name in asked]
    never = [name for name in names if name not in asked]
    return (f"  {len(names):>4}  switches on throughout with no firing signal, so whether they acted cannot be told: "
            f"reached while on {len(were)}" + (f" ({' '.join(were)})" if were else "") + f"; never asked {len(never)}"
            + (f" ({' '.join(never)})" if never else ""))


__all__ = ["CHANCES", "Chance", "HARNESS_RECORDS", "SIGNALS", "chance_lines", "fired",
           "firing_signatures", "no_signal_line", "on_throughout", "reached", "silent", "without_a_signal"]
