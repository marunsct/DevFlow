"""Whether a re-plan's work order on a file the best attempt keeps asks for something new of it.

On a re-plan a file the best product already has is not drafted again, and a work order whose files are all such is
recorded as done: the specification's work is in them (`best_attempt.files_the_best_attempt_already_has`). That is
wrong of an order that adds to the file. Measured on five runs: a re-plan ordered a contrast test, or a change a
review had asked for, in a file that was kept; the order was recorded as done with no builder started, and the next
review raised the same thing, or the product shipped without it.

An order is new work when one of its sentences is mostly words that neither an earlier plan of this sprint used of that
file nor the file itself holds. With no earlier plan on record nothing is claimed. Pure: no file is read here but
what the caller gives.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

#: A sentence of fewer telling words than this says too little to be called new.
LEAST_WORDS = 3
#: The share of a sentence's telling words, unseen before, from which it asks for something new.
MOSTLY_NEW = 0.5

_SENTENCE = re.compile(r"(?<=[.;!?])\s+|\n+")
_WORD = re.compile(r"[^\W\d_]{4,}")
#: What every work order says, whatever it asks for.
_SAYS_NOTHING = frozenset(
    "that this with from into have been must should when each every them they their will make sure only also then than "
    "where which while file files code product sprint work order existing implement ensure change changes update add "
    "keep using used does given".split())


def words(text: str) -> set[str]:
    """The telling words of `text`, names written together (`maxLength`, `max_length`) split into theirs."""
    split = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", str(text or "")).replace("_", " ").lower()
    return {word for word in _WORD.findall(split) if word not in _SAYS_NOTHING}


def what_a_task_asks(task: Any) -> str:
    return "\n".join(str(part) for part in (
        getattr(task, "title", "") or "", getattr(task, "task_description", "") or "",
        *(getattr(task, "acceptance_criteria", None) or [])) if str(part).strip())


def orders_by_file(tasks: Iterable[Any]) -> dict[str, str]:
    """What a plan asks of each file, for the sprint's record (`sprint_plan_orders`)."""
    asked: dict[str, str] = {}
    for task in tasks or ():
        for path in getattr(task, "files", None) or []:
            asked[str(path)] = "\n".join(part for part in (asked.get(str(path), ""), what_a_task_asks(task)) if part)
    return asked


def asks_for_something_new(asked: str, before: Iterable[str]) -> bool:
    """Whether a sentence of `asked` is mostly words that none of `before` holds."""
    known: set[str] = set()
    for text in before:
        known |= words(text)
    for sentence in _SENTENCE.split(str(asked or "")):
        telling = words(sentence)
        if len(telling) >= LEAST_WORDS and len(telling - known) > MOSTLY_NEW * len(telling):
            return True
    return False


def files_with_new_work(root: str | Path, tasks: Iterable[Any], kept: Iterable[str],
                        earlier_plans: Sequence[Mapping[str, str]]) -> set[str]:
    """The files of `kept` a work order asks something new of; empty with no earlier plan of the sprint on record."""
    kept = {str(path) for path in kept or ()}
    if not kept or not earlier_plans:
        return set()
    found: set[str] = set()
    for task in tasks:
        for path in {str(p) for p in getattr(task, "files", None) or []} & kept:
            try:
                holds = (Path(root) / path).read_text(encoding="utf-8", errors="replace")
            except OSError:
                holds = ""
            if asks_for_something_new(what_a_task_asks(task), [*(p.get(path, "") for p in earlier_plans), holds]):
                found.add(path)
    return found


__all__ = ["LEAST_WORDS", "MOSTLY_NEW", "asks_for_something_new", "files_with_new_work", "orders_by_file",
           "what_a_task_asks", "words"]
