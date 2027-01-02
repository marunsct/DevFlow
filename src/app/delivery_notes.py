"""The delivery notes a reader gets: no praise read as a problem, each line once, in three sections (LF.2155).

Measured on the fifteen releases of one frozen version: 5 to 34 notes a run on products that passed every hidden test.
One run listed five remarks of the suite's review as "locked with this still open" that were praise ("This is
comprehensive and well-designed", "This is a strong test", "No issue here"); another repeated one deferral sentence
for fourteen criteria; a full-stack run's one real gating finding was the third of eleven notes.

- **Praise is not a finding.** A review remark that states no issue ("No issue.", "No finding.", "not a test
  defect"), that closes on praise ("This is thorough"), or that praises the test ("correctly verifies") and names no
  shortcoming, asks for no change and is no open problem (`is_a_finding`).
- **Each line once.** Lines that differ only in the criterion they name are one line naming each criterion
  (`collapsed`).
- **Three sections** (`sections`): the criteria shipped unproven (cuts); the open risks (a gating finding still open,
  a known defect, unit tests short of a full run, a gap that blocks); and the rest, for information.
- **At most five shown** (`capped`, Fable review 2026-12-16, C3): ranked by how each was found, a note read from
  documents or judged by a review never among them; every note, shown or not, is in `ALL_NOTES` (`all_notes_page`),
  which the shown notes name (`pointer`).

Read from the notes' own text; no model.
"""
from __future__ import annotations

import re

#: A remark's own verdict that there is nothing to change.
_NO_ISSUE = re.compile(
    r"\bno (?:issue|issues|finding|problem|defect|change needed)\b(?: here)?\s*[.!]?\s*$|"
    r"\bnot an? (?:test |design |real )*(?:defect|flaw|finding|problem|issue)\b", re.I | re.M)
#: A remark that itself says it asks for nothing: "No change needed", "noted only so the next reader ..." (LF.2584).
_ASKS_FOR_NOTHING = re.compile(
    r"\bno (?:change|action|remediation)s? (?:is |are )?(?:needed|required|necessary)\b(?!,? (?:but|except|unless)\b| (?:to|in) the product)|"
    r"\b(?:noted|recorded)(?: only| once)?,? (?:only )?(?:so|because)\b|\bnoted only\b", re.I)
#: A change asked for after all.
_BUT_ASKS = re.compile(r"\b(?:but|however|otherwise|instead)\b[^.]*\b(?:add|assert|change|remove|replace|narrow|must|should)\b",
                       re.I)
#: Praise of the test or the suite.
_PRAISE = re.compile(
    r"\bthis is (?:a |an )?(?:very |both )?(?:comprehensive|thorough|well[- ]designed|strong|solid|sound|appropriate|"
    r"correct|good|clever|sufficient|adequate)\b|\bcorrectly (?:verifies|checks|refuses|uses|tests|covers|proves)\b|"
    r"\bare solid\b|\bis (?:comprehensive|thorough|well[- ]designed)\b", re.I)
#: A shortcoming named: what a remark that asks for a change says.
_A_SHORTCOMING = re.compile(
    r"\b(?:never|does not|doesn't|do not|don't|cannot|can't|not (?:verify|check|prove|test|cover)\w*|only (?:checks|"
    r"tests|verifies|asserts|proves)|too weak|weak|flaw|would pass|could pass|passes before|missing|lacks?|should|must|"
    r"add (?:a|an|one|the)|is wrong|fails?)\b", re.I)


def is_a_finding(remark: str) -> bool:
    """Whether a review remark names something to change; False for praise or a stated "no issue". Pure."""
    text = str(remark or "").strip()
    if _NO_ISSUE.search(text):
        return False
    sentences = [part for part in re.split(r"(?<=[.!?])\s+", text) if part.strip()]
    if _ASKS_FOR_NOTHING.search(" ".join(sentences[-2:])) and not _BUT_ASKS.search(" ".join(sentences[-2:])):
        return False
    if sentences and _PRAISE.search(sentences[-1]):
        # A remark that closes on praise is the reviewer's verdict on it ("... This is comprehensive and well-designed").
        return False
    return not (_PRAISE.search(text) and not _A_SHORTCOMING.search(text))


#: A criterion or change request named in a note.
_AN_ID = re.compile(r"\b(?:AC|CR)-\d+\b")


def collapsed(notes: list[str]) -> list[str]:
    """`notes` with each repeated line once, in order of first appearance. Lines that differ only in the criteria they
    name become the first of them, followed by "(the same for AC-6, AC-19)". Pure."""
    groups: dict[str, list[str]] = {}
    for note in (str(n) for n in notes or []):
        groups.setdefault(_AN_ID.sub("#", note), []).append(note)
    out = []
    for lines in groups.values():
        first = lines[0]
        named = list(dict.fromkeys(m for line in lines[1:] for m in _AN_ID.findall(line)
                                   if m not in _AN_ID.findall(first)))
        out.append(first + (f" (the same for {', '.join(named)})" if named else ""))
    return out


CUTS, OPEN_RISKS, INFORMATIONAL = "cuts", "open_risks", "informational"


def sections(notes: list[str], blocking: list[str] | None = None) -> dict[str, list[str]]:
    """The notes, and any gaps that block, in three sections; each line once. Pure."""
    from app import completion_verdict

    cuts: list[str] = []
    risks: list[str] = [str(gap) for gap in blocking or []]
    rest: list[str] = []
    for note in (str(n) for n in notes or []):
        if completion_verdict.is_a_cut(note):
            cuts.append(note)
        elif completion_verdict.is_a_known_defect(note) or completion_verdict.is_a_unit_shortfall(note) \
                or completion_verdict.is_blocking(note):
            risks.append(note)
        else:
            rest.append(note)
    return {CUTS: collapsed(cuts), OPEN_RISKS: collapsed(risks), INFORMATIONAL: collapsed(rest)}


# --- at most five shown, the rest in a file (Fable review 2026-12-16, C3) -------------------------------------------
#
# Measured: a median of 11.5 notes a run, 13 on plain "delivered", and 121 escalation notes in 50 runs from a check
# measured false, so the one note that mattered was read among a dozen. A reader is shown at most five, ranked by how
# the note was found: a run of the product that failed first, then what was cut or is a known defect, then a proof
# that was not made, then any other fact; a note read from documents or judged by a review is never among them, since
# no run backs it. Every note, shown or not, is written to `ALL_NOTES` in the workspace, and the shown notes name it.

#: The most notes a reader is shown.
SHOWN_AT_MOST = 5
#: The file in the workspace root that holds every note, shown or not.
ALL_NOTES = "DELIVERY-NOTES-ALL.md"
#: The kinds, in the order they are shown.
RUN_FAILED, CUT_OR_KNOWN_DEFECT, PROOF_NOT_MADE, OTHER_FACT, READ_OR_JUDGED, OF_AN_EARLIER_PRODUCT = range(6)
KIND_NAMES = {
    RUN_FAILED: "A run of the product failed",
    CUT_OR_KNOWN_DEFECT: "Cut from the scope, or a known defect",
    PROOF_NOT_MADE: "A proof that was not made",
    OTHER_FACT: "Other facts about the product",
    READ_OR_JUDGED: "Read from documents or judged by a review, not shown by a run",
    OF_AN_EARLIER_PRODUCT: "Said earlier, not checked again: no part of the verdict",
}
#: Notes about documents or a reviewer's judgement: the specification, the plan, the suite's review, an escalation.
_READ_OR_JUDGED = re.compile("|".join((
    r"An escalation left this open",
    r"Design review",
    r"Review note, not confirmed",
    r"The plan was dispatched with this noted against it",
    r"The suite was locked with this still open",
    r"The locked suite did not notice the product changed",
    r"No test holds the product to a behaviour",
    r"The specification's example",
    r"\d+ locked test\(s\) were reclassified under dispute",
    r"Assumed at intake",
    r"A milestone review's findings were recorded as risks",
    r"A code review's major finding (?:had one fix pass|after the escalation is about)",
    r"The sprint plan is ",
)))
#: A proof that was not made: something not checked, not asked or not run.
_PROOF_NOT_MADE = re.compile(r"\bnot (?:checked|asked|proven|run|measured)\b|\bNo review read\b|"
                             r"\bships no unit tests\b", re.I)


def kind_of(note: str, blocking: bool = False) -> int:
    """The note's kind (`RUN_FAILED` .. `READ_OR_JUDGED`); `blocking` marks a gap the verdict already holds as blocking.
    Pure."""
    from app import completion_verdict

    text = str(note or "").lstrip()
    if blocking or completion_verdict.is_blocking(text):
        return RUN_FAILED
    if text.startswith(completion_verdict.OF_AN_EARLIER_PRODUCT):
        return OF_AN_EARLIER_PRODUCT
    if completion_verdict.is_a_cut(text) or completion_verdict.is_a_known_defect(text):
        return CUT_OR_KNOWN_DEFECT
    if completion_verdict.is_a_unit_shortfall(text):
        return PROOF_NOT_MADE
    if _READ_OR_JUDGED.match(text):
        return READ_OR_JUDGED
    if _PROOF_NOT_MADE.search(text):
        return PROOF_NOT_MADE
    return OTHER_FACT


def _ranked(notes: list[str] | None, blocking: list[str] | None) -> list[tuple[int, str]]:
    """[(kind, line)] for every note and blocking gap, each line once, in the order they are shown. Pure."""
    held = [str(gap) for gap in blocking or []]
    lines = collapsed([*held, *(str(n) for n in notes or [])])
    held_lines = set(collapsed(held))
    ranked = [(kind_of(line, line in held_lines), line) for line in lines]
    from app import completion_verdict

    # Within its kind, a unit test failing on the product as it ships comes first (LF.2589).
    return sorted(ranked, key=lambda item: (item[0], not completion_verdict.is_a_failing_unit_test(item[1])))


def capped(notes: list[str] | None, blocking: list[str] | None = None,
           most: int = SHOWN_AT_MOST) -> dict[str, list[str]]:
    """{"shown": at most `most` lines, ranked by kind; "filed": every other line}. A note read from documents or judged
    by a review is never shown: no run backs it (the escalation notes were measured false). No line is lost: shown and
    filed together are every note, each once. Pure."""
    ranked = _ranked(notes, blocking)
    shown = [line for kind, line in ranked if kind < READ_OR_JUDGED][:most]
    taken = set(shown)
    return {"shown": shown, "filed": [line for _, line in ranked if line not in taken]}


def pointer(filed: int) -> str:
    """The line the shown notes end with when some are not shown; "" when every note is shown."""
    if filed <= 0:
        return ""
    return (f"{filed} more note(s) are not shown here; `{ALL_NOTES}` in the product's folder lists every note this "
            f"release recorded, by kind.")


def all_notes_page(notes: list[str] | None, blocking: list[str] | None = None) -> str:
    """`ALL_NOTES`: every note and blocking gap, each once, under its kind; "" when there is none. Pure."""
    ranked = _ranked(notes, blocking)
    if not ranked:
        return ""
    lines = ["# Every delivery note", "",
             f"Every note the release recorded, by kind. At most {SHOWN_AT_MOST} are shown with the delivery; "
             f"none is left out here.", ""]
    for kind, title in KIND_NAMES.items():
        mine = [line for found, line in ranked if found == kind]
        if mine:
            lines += [f"## {title}", "", *[f"- {' '.join(line.split())}" for line in mine], ""]
    return "\n".join(lines).rstrip() + "\n"


__all__ = ["ALL_NOTES", "CUTS", "INFORMATIONAL", "KIND_NAMES", "OPEN_RISKS", "SHOWN_AT_MOST", "all_notes_page",
           "capped", "collapsed", "is_a_finding", "kind_of", "pointer", "sections"]
