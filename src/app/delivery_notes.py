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

Read from the notes' own text; no model.
"""
from __future__ import annotations

import re

#: A remark's own verdict that there is nothing to change.
_NO_ISSUE = re.compile(
    r"\bno (?:issue|issues|finding|problem|defect|change needed)\b(?: here)?\s*[.!]?\s*$|"
    r"\bnot an? (?:test |design |real )*(?:defect|flaw|finding|problem|issue)\b", re.I | re.M)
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


__all__ = ["CUTS", "INFORMATIONAL", "OPEN_RISKS", "collapsed", "is_a_finding", "sections"]
