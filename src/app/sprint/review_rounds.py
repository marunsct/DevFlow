"""Which of a sprint's review findings a later review of a changed product has already answered.

A sprint's findings are kept in one list (`sprint_findings`), each with its round: the revision it was raised at. A
sprint sent round again - a release held, an escalation that planned it again - counts its revisions from nothing, so
the findings of its first pass and of its second are all "round 1", and a review that raised nothing left no trace.
Measured on five delivered products: a major finding was fixed by the work a release hold ordered, the next review
said so or raised nothing, and the release still listed it as open, "delivered with known defects" the product did
not have.

So each milestone review leaves a mark (`mark`): how many findings the sprint had once it was done, its round, and the
product it read. A finding is answered when a later review read a product that has changed since the finding's own
review, or was a later round of the same pass (the review that sends a sprint back is shown its own findings again).
A hold that changed nothing answers nothing: its finding is still open. Without marks (a sprint begun before they were
kept) the round alone decides, as it did.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence


def mark(findings: Sequence[Any] | None, round_number: int, product: str) -> dict[str, Any]:
    """What one milestone review leaves: the findings the sprint has after it, its round, the product it read."""
    return {"findings": len(findings or ()), "round": int(round_number), "product": str(product or "")}


def from_the_last_review(findings: Sequence[Mapping[str, Any]],
                         reviews: Sequence[Mapping[str, Any]] | None = None) -> list[bool]:
    """For each finding, whether no later review has answered it: it stands as the sprint ends."""
    def round_of(item: Mapping[str, Any]) -> int:
        return int(item.get("round", 0) or 0)

    marks = [m for m in reviews or () if isinstance(m, Mapping)]
    if not marks:
        last = max((round_of(f) for f in findings), default=0)
        return [round_of(f) == last for f in findings]
    latest = marks[-1]
    standing = []
    for index, finding in enumerate(findings):
        own = next((n for n, m in enumerate(marks) if int(m.get("findings", 0) or 0) > index), None)
        if own is None or own == len(marks) - 1:
            standing.append(True)  # raised at the last review, or since
            continue
        read, now = str(marks[own].get("product") or ""), str(latest.get("product") or "")
        changed = bool(read and now) and read != now  # unknown answers nothing (LF.2569)
        standing.append(not changed and round_of(finding) >= round_of(latest))
    return standing


__all__ = ["from_the_last_review", "mark"]
