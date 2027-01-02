"""The text a specification fixes for a named control of the page, held against a locked test and what ships (LF.2471).

Measured on a page product: the specification fixed a region's text as a word and the number, and the first build showed
it. Locked tests demanded the number alone, so a fixer took the word out and the page shipped with a lone figure. Every
reading after that named it, and the release called it plainly delivered.

Read with no model, and narrowly: one sentence naming the control in quotes and then "whose text is" (or "reads") with
the text in quotes, and that text a template - at least one fixed word beside what is filled in (`Total: N`,
`{n} left`). A text with nothing to fill in, or given for a moment ("when the list is empty"), is a state the control
passes through and is not read.

- `judged_first`: a failing locked test that got the specification's text and wanted one without its words goes to the
  dispute before a fixer is sent; the brief decides, for it may itself ask for the bare value.
- `at_release`: the page as last seen shows the control without those words: a known defect, named.
Pure but for `at_release`. Never raises there.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, NamedTuple

logger = logging.getLogger(__name__)

#: How the gap opens (`completion_verdict` reads it as a known defect).
NOT_AS_FIXED = "At release the page does not show a text the specification fixes:"
MOST_GAPS = 5

_A_NAME = re.compile(r"\b(?:accessible name|named|labelled|labeled)\s+(?:is\s+|of\s+|exactly\s+)*([\"'`])(?P<name>[^\"'`\n]{2,80})\1")
_ITS_TEXT = re.compile(r"\b(?:text(?: content)?\s+(?:is|reads|must be|must read)|reads)\s+(?:always\s+|exactly\s+)*([\"'`])(?P<text>[^\"'`\n]{3,80})\1")
#: Characters between a control's name and its text at most, all in one sentence.
MOST_BETWEEN = 200
_A_SENTENCE_ENDS = re.compile(r"[.;]\s|\n")
_FOR_A_MOMENT = re.compile(r"\b(?:when|if|after|before|while|until|once|then|unless|during|as soon as)\b", re.I)
_FILLED_IN = re.compile(r"\$?\{[^{}]*\}|<[^<>]*>|(?<![^\W_])[A-Z](?![^\W_])")
_A_WORD = re.compile(r"[^\W\d_]{3,}")
_GOT = re.compile(r"^\W*(?:received|actual|got)\b[^:\n]*:\s*[\"'](?P<value>.*)[\"']\s*$", re.I | re.M)
_WANTED = re.compile(r"^\W*expected\b[^:\n]*:\s*[\"'](?P<value>.*)[\"']\s*$", re.I | re.M)


class FixedText(NamedTuple):
    """A control by its name, and the template the specification fixes for its text, as written there."""

    name: str
    text: str


def _words(text: str) -> list[str]:
    """The fixed words of a template, what is filled in aside."""
    return [word.casefold() for word in _A_WORD.findall(_FILLED_IN.sub(" ", text))]


def _shows(template: str, text: str) -> bool:
    """Whether `text` is the template with something filled in."""
    pattern = ".+?".join(re.escape(part) for part in _FILLED_IN.split(" ".join(template.split())))
    return re.fullmatch(pattern, " ".join(text.split()), re.I) is not None


def _without_its_words(template: str, text: str) -> bool:
    """Whether `text` holds something, and none of the template's fixed words."""
    said = {word.casefold() for word in _A_WORD.findall(text)}
    return bool(text.strip()) and not said & set(_words(template))


def fixed(specification: str) -> list[FixedText]:
    """Each named control whose text the specification fixes as a template; a control given two templates is left out."""
    found: dict[str, set[str]] = {}
    for match in _ITS_TEXT.finditer(specification):
        template = match.group("text").strip()
        if not _FILLED_IN.search(template) or not _words(template):
            continue
        before = _A_SENTENCE_ENDS.split(specification[max(0, match.start() - MOST_BETWEEN):match.start()])[-1]
        after = _A_SENTENCE_ENDS.split(specification[match.end():match.end() + 60])[0]
        names = list(_A_NAME.finditer(before))
        if names and not _FOR_A_MOMENT.search(f"{before} {after}"):
            found.setdefault(names[-1].group("name").strip(), set()).add(template)
    return [FixedText(name, next(iter(texts))) for name, texts in found.items() if len(texts) == 1]


def judged_first(specification: str, message: str) -> str:
    """Why a failing locked test is judged before a fixer is sent: the control its failure names shows the text the
    specification fixes, and the test wants it without that text's words. "" when that is not what failed."""
    got, wanted = _GOT.search(message or ""), _WANTED.search(message or "")
    if not got or not wanted:
        return ""
    for control in fixed(specification):
        if (re.search(rf"[\"'`]{re.escape(control.name)}[\"'`]", message)
                and _shows(control.text, got.group("value")) and _without_its_words(control.text, wanted.group("value"))):
            return (f"the specification fixes the text of \"{control.name}\" as `{control.text}`; the product shows "
                    f"`{got.group('value')}`, which is that text, and the test wants `{wanted.group('value')}`. Unless "
                    "the brief itself gives the text the test wants, the specification's text stands")
    return ""


def _shown(page: str, name: str) -> list[str]:
    """The text the page's tree gives each element named `name`, where it is written on the element's own line."""
    line = re.compile(rf"^\s*-\s+[\w-]+\s+\"{re.escape(name)}\"(?:\s+\[[^\]]*\])*:\s*(?P<text>\S.*)$", re.M)
    return [match.group("text").strip().strip("\"'") for match in line.finditer(page)]


def departures(specification: str, page: str) -> list[str]:
    """Each named control the page shows without the words of the text the specification fixes for it."""
    found = []
    for control in fixed(specification):
        shown = _shown(page, control.name)
        if shown and all(_without_its_words(control.text, text) for text in shown):
            found.append(f"{NOT_AS_FIXED} \"{control.name}\" is to read `{control.text}` and reads `{shown[0][:80]}`")
    return found[:MOST_GAPS]


def at_release(repo_root: str | Path, specification: Any) -> list[str]:
    """The gaps of the page as the locked suite last saw it. Never raises."""
    try:
        from app.acceptance import suite
        from app.agents.specification_rulings import _the_specification

        page = str((suite.last_result(repo_root) or {}).get("shows") or "")
        return departures(_the_specification(specification, repo_root), page) if page else []
    except Exception:  # noqa: BLE001 - the release says what it said before
        logger.debug("Could not hold the page against the texts the specification fixes", exc_info=True)
        return []


__all__ = ["FixedText", "NOT_AS_FIXED", "at_release", "departures", "fixed", "judged_first"]
