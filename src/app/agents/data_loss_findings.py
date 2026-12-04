"""A review finding that the product destroys what a person stored is never filtered below its severity.

Measured on one run: the page sent an unspecified delete-everything request on each fresh visit, to clear what the
run's own tests had left behind, so opening the product on a second computer erased the person's whole list. The
milestone review raised it as blocking; a filter made it minor because every test passed and it named no criterion;
the security review graded it medium; and the reviewer, shown it as "recorded as a risk", called it minor itself in
the next two rounds. Nothing in the release said it, and the product was delivered.

Every test passing says nothing about a destructive step no test asked for, so no filter of a review's findings may
weigh it on that ground. A finding of this kind keeps the severity its reviewer gave it through every filter
(`kept_through`), and one still open at the end reaches the release with the severity it was first raised at
(`app.graph.delivery`).

What counts is read from the finding's own words, one sentence at a time: something destructive (deletes, clears,
wipes, overwrites, loses) done to the whole of what is stored, or to the person's stored records, or a sentence that
names data loss outright. A sentence about the product's tests, their fixtures or their set-up is not about the
product, and is never read as one. Nothing here names a language, a framework or a kind of product.
"""
from __future__ import annotations

import re
from typing import Any

#: Severities that hold a sprint; the same set the milestone gate reads.
GATING = frozenset({"blocking", "major", "critical", "high"})

#: A plain verb, never part of a name in code (`deleteNote()`, `delete_item`): a word on its own, not followed by `(`.
_DESTROYS = (r"(?<![\w.])(?:delet(?:e|es|ed|ing)|clear(?:s|ed|ing)?|wip(?:e|es|ed|ing)|eras(?:e|es|ed|ing)"
             r"|truncat(?:e|es|ed|ing)|drop(?:s|ped|ping)?|overwrit(?:e|es|ing|ten)|overwrote|destroy(?:s|ed|ing)?"
             r"|purg(?:e|es|ed|ing)|reset(?:s|ting)?|los(?:e|es|ing)|lost)(?![\w(])")
#: The whole of what is stored, or the person's own: "ALL books", "the entire table", "every record", "their notes".
_WHOLE = (r"(?:all(?: of)?(?: the)?(?!\s+its\b)|every|each and every|the (?:entire|whole)|entire|whole"
          r"|(?:the )?(?:user|person|people|visitor|customer|owner)(?:'s|s'|s)?|their|(?:the )?existing)")
#: What is stored, in any product's words, at most one word after the whole of it ("ALL books", "all persisted data").
_STORED = (r"(?:\s+[a-z][\w'-]*)?\s+(?:data|records?|entries|rows?|lists?|tables?|database|store|collection|documents?"
           r"|[a-z][a-z'-]*s)\b")
#: What is not stored data, though a plural: the page's controls and the code's own parts.
_NOT_STORED = re.compile(
    r"\b(?:buttons?|controls?|links?|fields?|inputs?|elements?|nodes?|styles?|classes?|types?|exceptions?|errors?"
    r"|warnings?|tests?|specs?|filters?|selections?|listeners?|handlers?|timers?|caches?|logs?|messages?|spaces?"
    r"|whitespace|lines?|characters?|tokens?|sessions?|cookies?|headers?|options?|settings?|changes?|edits?"
    r"|times?|requests?|calls?|starts?|runs?|visits?|loads?|renders?|keystrokes?)\s*$", re.I)

_PATTERNS = (
    # "clears ALL books from the database", "deletes the entire table", "wipes their notes".
    re.compile(rf"{_DESTROYS}(?:\s+(?:out|away|from|of|up))?\s+{_WHOLE}{_STORED}", re.I),
    # "will lose every book", "wipes every saved entry": one of anything, every one of them.
    re.compile(rf"{_DESTROYS}(?:\s+(?:out|away|from|of|up))?\s+(?:every|each and every)"
               r"(?:\s+(?:saved|stored|single|existing|one of the))?\s+[a-z][\w'-]*", re.I),
    # Named outright: "data destruction", "destroys user data". Not a bare "data loss": in stored reviews it named a
    # risk (writes in flight at a shutdown, a read error) far more often than a product destroying what it stores.
    re.compile(r"\bdata[- ](?:destruction|wipe)\b|\b(?:destroys?|destroying|erases?|wipes?)\s+(?:the\s+)?"
               r"(?:user|person|people|customer|stored|saved|existing)(?:'s|s'|s)?\s+data\b", re.I),
)

#: Where data is stored and kept: a finding about the product's own store, not about text it transforms.
_KEPT = re.compile(
    r"\b(?:data(?:base)?|stored|saved|persist\w*|server|storage|table|records?|list|user|person|people|visitor"
    r"|customer|every\s+\w+|all\s+\w+)\b", re.I)
#: A sentence about the product's tests, not the product.
_ABOUT_THE_TESTS = re.compile(
    r"\b(?:tests?|spec|specs|suite|fixtures?|beforeEach|afterEach|beforeAll|afterAll|setUp|tearDown|teardown"
    r"|test (?:run|data|database|isolation))\b", re.I)
#: A sentence that names where a person meets it: a visit, a page load, a second device; read even beside test words.
_A_PERSON_MEETS_IT = re.compile(
    r"\b(?:visit\w*|page (?:load|open)\w*|opens? the (?:page|app\w*|product)|new (?:tab|browser|device|computer|session)"
    r"|second (?:device|computer|browser)|(?:the )?(?:user|person|people|visitor|customer)(?:'s|s'|s)?\b)", re.I)
_SENTENCES = re.compile(r"(?<=[.!?])\s+|\n+")


def says_stored_data_is_destroyed(text: Any) -> bool:
    """Whether a finding's words say the product deletes, overwrites or loses what a person stored."""
    for sentence in _SENTENCES.split(str(text or "")):
        if not sentence.strip() or not _KEPT.search(sentence):
            continue
        if _ABOUT_THE_TESTS.search(sentence) and not _A_PERSON_MEETS_IT.search(sentence):
            continue
        for pattern in _PATTERNS:
            if any(not _NOT_STORED.search(found.group(0)) for found in pattern.finditer(sentence)):
                return True
    return False


def _words_of(finding: Any) -> str:
    return " ".join(str(getattr(finding, key, "") or "") for key in ("description", "required_remediation", "evidence"))


def _same(one: Any, other: Any) -> bool:
    """Whether `other` is `one` after a filter: the same description, or one that holds it whole (a filter's prefix)."""
    mine = str(getattr(one, "description", "") or "")
    theirs = str(getattr(other, "description", "") or "")
    return bool(mine) and (mine == theirs or mine in theirs)


def kept_through(before: Any, after: Any) -> Any:
    """`after`, with each gating finding of `before` that says stored data is destroyed kept as `before` had it.

    A filter that moved such a finding below the gating severities has it back at its own; one that dropped it has it
    back in its place. Everything else is left as the filter made it, the verdict included. Never raises.
    """
    try:
        guarded = [finding for finding in list(getattr(before, "findings", None) or [])
                   if str(getattr(finding, "severity", "")).lower() in GATING
                   and says_stored_data_is_destroyed(_words_of(finding))]
        if not guarded or after is None:
            return after
        findings = list(getattr(after, "findings", None) or [])
        changed = False
        for finding in guarded:
            at = next((i for i, kept in enumerate(findings) if _same(finding, kept)), None)
            if at is None:
                findings.append(finding)
                changed = True
            elif str(getattr(findings[at], "severity", "")).lower() not in GATING:
                findings[at] = finding
                changed = True
        return after.model_copy(update={"findings": findings}) if changed else after
    except Exception:  # noqa: BLE001 - the filter's answer stands
        return after


__all__ = ["GATING", "kept_through", "says_stored_data_is_destroyed"]
