"""A reviewer's gating finding about the acceptance suite or the specification blocks only while a check confirms it
(launch plan L6).

Measured before it: four blocking findings on one medium run's suite said a test looked for a value "never given to
the product" when the value came from the product's own answer; the specification's contradiction check was false in
31 of 31 sampled findings; the milestone review asked for changes on 5 of 8 sprints that went on to be delivered. Each
false finding held the work it was about, because the gates took a reviewer's word for it.

The rule is applied where the two thorough-delivery ledgers are brought up to date (`app.graph.design_gate` for the
specification, `app.graph.suite_gate` for the acceptance suite), to the findings a model reviewer raised there. The
harness's own checks raise findings that are machine checks already, and are left as they were.

1. A finding of a kind a deterministic check covers is put to that check. Confirmed, it blocks as before. Refuted, it
   becomes a note, recorded as "not confirmed by its check: <reason>".
2. A finding no check covers blocks for one round. Still open a round later - raised again, or said to be still open,
   after its writers have answered it - it becomes a note.
3. A note is not an open finding: neither gate holds on it. It is never dropped: it stays in the ledger, the decision
   log, the run's transcript and the release's gaps, as a review note, not confirmed (a note there, not a gap that
   blocks).
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Callable, Iterable

logger = logging.getLogger(__name__)

#: The ledger status of a finding no check confirmed.
NOTE = "note"
#: How the ledger and the decision log name a finding its check refuted, before the check's reason.
NOT_CONFIRMED = "not confirmed by its check"
#: How they name a finding no check covers, still open a round after it was raised.
HELD_ONE_ROUND = ("not confirmed: no check covers it, and it was still open a round after it was raised, once its "
                  "writers had answered it")
#: The start of the release's line for each such note (`app.completion_verdict` reads it as a note).
REVIEW_NOTE = "Review note, not confirmed"
#: The transcript event for each one.
EVENT = "review finding not confirmed"

#: A check's answer: True confirms, False refutes, None when no check covers the finding; and the check's reason.
Verdict = tuple[Any, str]


def weigh(
    entries: list[dict[str, Any]],
    this_round: int,
    *,
    sources: Iterable[str],
    check: Callable[[dict[str, Any]], Verdict],
    same: Callable[[str, str], bool],
    first_raised: Callable[[dict[str, Any]], int | None] | None = None,
) -> list[dict[str, Any]]:
    """Each open entry raised by one of `sources` brought under the rule, in place; the entries made notes.

    `check` answers for one entry; `same` says whether two findings' words are the same finding; `first_raised` gives
    the round a reviewer first raised it in, where the ledger was not kept then. A check that raises leaves the finding
    as one no check covers. Never raises.
    """
    sources = set(sources)
    made: list[dict[str, Any]] = []
    for entry in entries:
        try:
            if entry.get("status") != "open" or entry.get("source") not in sources:
                continue
            try:
                confirmed, reason = check(entry)
            except Exception as error:  # noqa: BLE001 - no check covers it
                from app.observability.degraded import degraded

                degraded("confirmed_findings.check", error)
                confirmed, reason = None, ""
            if confirmed is True:
                entry["confirmed"] = reason
                continue
            if confirmed is False:
                how = f"{NOT_CONFIRMED}: {reason}"
            elif _first_round(entry, entries, this_round, same, first_raised) < this_round:
                how = HELD_ONE_ROUND
            else:
                continue
            entry.update(status=NOTE, settled=f"round {this_round}", how=how)
            made.append(entry)
        except Exception as error:  # noqa: BLE001 - this entry stays as it was
            from app.observability.degraded import degraded

            degraded("confirmed_findings.weigh", error)
    return made


def _first_round(entry: dict[str, Any], entries: list[dict[str, Any]], this_round: int,
                 same: Callable[[str, str], bool], first_raised: Callable[[dict[str, Any]], int | None] | None) -> int:
    """The round the finding was first raised in: its own, an earlier entry's of the same words still open or made a
    note (one resolved and raised again is a new finding), or what `first_raised` knows."""
    text = str(entry.get("text") or "")
    rounds = [int(entry.get("raised") or this_round)]
    rounds += [int(other.get("raised") or this_round) for other in entries
               if other is not entry and other.get("source") == entry.get("source")
               and other.get("status") in ("open", NOTE) and same(text, str(other.get("text") or ""))]
    if first_raised is not None:
        earlier = first_raised(entry)
        if earlier is not None:
            rounds.append(int(earlier))
    return min(rounds)


def recorded(state: Any, update: dict[str, Any], made: list[dict[str, Any]], stage: str,
             record: Callable[..., None]) -> None:
    """Each entry made a note recorded in the gate's decision log (`record`) and the run's transcript. Never raises."""
    for entry in made:
        try:
            record(state, update, entry, f"made a note: {entry.get('how')}", str(entry.get("how") or ""),
                   decided_by="auto")
        except Exception as error:  # noqa: BLE001 - the ledger still holds it
            from app.observability.degraded import degraded

            degraded("confirmed_findings.recorded", error)
        try:
            from app.observability import defect_ledger

            defect_ledger.note(EVENT, stage, detail=f"{entry.get('how')}. The finding: {entry.get('text')}")
        except Exception:  # noqa: BLE001 - the decision log still says so
            pass
    if made:
        logger.info("%s: %d reviewer finding(s) of a gating severity made notes, not confirmed by a check", stage,
                    len(made))


# --- The acceptance suite's checks ----------------------------------------------------------------------------------
#
# Each kind of finding a deterministic check of the suite covers: the check's name in `app.acceptance.suite`, the stack
# pack's reader it needs (a stack without one has no check for it), and the words a reviewer uses for it. The words are
# narrow on purpose: a finding put to a check that does not read what it says would be refuted for nothing.

_SUITE_CHECKS: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    ("tests_that_expect_what_they_never_gave", "expects_what_it_never_gave", re.compile(
        r"\bnever (?:given|gave|gives|sent|sends|entered|enters|typed|passed|provided|supplied|submitted)\b"
        r"|\bnot (?:given|sent|entered|typed|passed|provided|supplied|submitted) to the (?:product|app\w*|api|service"
        r"|server|page|form)\b", re.I)),
    ("tests_that_assert_an_unstated_order", "positions_it_asserts", re.compile(
        r"\b(?:unstated|not stated|unspecified|no criterion (?:states|says|gives|names))\b[^.]{0,80}\border\b"
        r"|\border\b[^.]{0,80}\b(?:unstated|not stated|unspecified|(?:is|was) not (?:stated|specified|given)"
        r"|no criterion (?:states|says|gives|names))", re.I)),
)

#: What a finding names a test or a file by: a quoted name, or a test-like name.
_QUOTED = re.compile(r"`([^`\n]{3,200})`|\"([^\"\n]{6,200})\"|'([^'\n]{6,200})'")
_A_TEST_NAME = re.compile(r"\b(test_[A-Za-z0-9_]+|[A-Za-z0-9_./-]+\.(?:spec|test)\.[jt]sx?)\b")


def _named(root: Any, text: str) -> set[str]:
    names = {next(group for group in match.groups() if group).strip() for match in _QUOTED.finditer(text)}
    names |= set(_A_TEST_NAME.findall(text))
    try:
        from app.acceptance.suite import _the_tests_at

        names |= set(_the_tests_at(root, text))
    except Exception:  # noqa: BLE001 - known by what it quotes
        pass
    return {name for name in names if len(name) >= 3}


def suite_check(root: Any) -> Callable[[dict[str, Any]], Verdict]:
    """The check of a QA lead's finding about the suite in `root`: the deterministic check of its kind, run now."""
    def check(entry: dict[str, Any]) -> Verdict:
        from app.acceptance import suite
        from app.stacks import contract

        text = str(entry.get("text") or "")
        pack = contract.the_pack(root)
        for name, reader, words in _SUITE_CHECKS:
            if not words.search(text) or pack is None or getattr(pack[0], reader, None) is None:
                continue
            found = list(getattr(suite, name)(root))
            if not found:
                return False, f"`{name}` reads every test of the suite and finds none that does what it says"
            named = _named(root, text)
            if not named or any(item in problem for item in named for problem in found):
                return True, f"`{name}` finds it"
            return False, f"`{name}` finds it only in tests it does not name"
        return None, ""

    return check


def raised_before(root: Any, text: str, this_round: int, same: Callable[[str, str], bool],
                  by: str = "qa_lead") -> int | None:
    """The first round of this acceptance review in which `by` raised a finding of the same words before
    `this_round`, from the suite's record of findings (`app.acceptance.check_findings`); None when none did.

    Only the latest review counts: the record's rounds start again at a new sprint's suite. Never raises.
    """
    try:
        from app.acceptance.check_findings import FILE

        path = Path(root) / FILE
        if not root or not path.is_file():
            return None
        latest: list[dict[str, Any]] = []
        last = 0
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if not isinstance(row, dict):
                continue
            at = int(row.get("round") or 0)
            if at < last:
                latest = []
            last = at
            latest.append(row)
        rounds = [int(row.get("round") or 0) for row in latest
                  if row.get("check") == by and not row.get("kind") and 0 < int(row.get("round") or 0) < this_round
                  and same(text, str(row.get("text") or ""))]
        return min(rounds) if rounds else None
    except Exception:  # noqa: BLE001 - known from the ledger alone
        return None


# --- The specification's check --------------------------------------------------------------------------------------

def specification_check(state: Any) -> Callable[[dict[str, Any]], Verdict]:
    """The check of a reviewer's finding about the specification: whether what it says is missing is there
    (`app.graph.design_gate_check.what_the_check_finds`)."""
    def check(entry: dict[str, Any]) -> Verdict:
        from app.graph.design_gate_check import what_the_check_finds

        return what_the_check_finds(str(entry.get("text") or ""), state.get("technical_specification"),
                                    entry.get("absent"))

    return check


# --- At release -------------------------------------------------------------------------------------------------------

def at_release(state: Any) -> list[str]:
    """Each finding made a note, as a line of the release's gaps that `app.completion_verdict` reads as a note.
    Never raises."""
    lines: list[str] = []
    try:
        for key, what, mark in (("design_gate", "the specification", "G"), ("suite_gate", "the acceptance suite", "S")):
            ledger = state.get(key) if hasattr(state, "get") else None
            for entry in (ledger.get("findings") or []) if isinstance(ledger, dict) else []:
                if isinstance(entry, dict) and entry.get("status") == NOTE:
                    lines.append(f"{REVIEW_NOTE} ({what}, {mark}{entry.get('number')}): {entry.get('text')} - "
                                 f"{entry.get('how')}"[:700])
    except Exception:  # noqa: BLE001 - the ledgers and the decision log still hold them
        return lines
    return lines


__all__ = ["EVENT", "HELD_ONE_ROUND", "NOTE", "NOT_CONFIRMED", "REVIEW_NOTE", "at_release", "raised_before",
           "recorded", "specification_check", "suite_check", "weigh"]
