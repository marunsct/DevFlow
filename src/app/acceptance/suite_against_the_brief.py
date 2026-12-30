"""The suite read against the brief before it is locked (behind `SUITE_JUDGED_AGAINST_THE_BRIEF`).

Measured on six runs of three families: a behaviour the brief states was lost by a delivered product because the
locked suite did not hold it correctly, and no verdict named it.

- A library's suite asserted `slugify("ABC 123") == "abc123"`, copied from the specification's example, while the
  brief's rule says each run of any other characters becomes a single hyphen. A fixer then bent the product to the
  wrong locked test.
- A parser's brief allows small differences in spacing; its suite varied the spacing around some separators of the
  brief's example and not around the hyphen between two times, and the product refused `sat  10:00 - 14:00`.
- A page's brief says entries are still there after closing the browser and opening the page again; its locked test
  reloaded the page, which keeps what only the open tab keeps. The QA lead named that weakness at its last round, the
  suite was locked with it "still open" as a note, and the product kept its entries in per-tab storage.

So once the suite would otherwise be locked, one model call reads the brief, the suite and the findings that would be
locked open, and names (1) each literal call and result a test asserts that the brief does not give and a rule of the
brief contradicts, and (2) each rule of the brief that states a tolerance or a persistence over a reopen or restart
that no locked test's method can tell apart - a QA-lead finding of that kind included. The harness keeps only what it
can confirm in the texts: the brief's words are in the brief, an asserted result is in the suite and not in the brief.
A rule quoted as two of the brief's sentences joined by the reply's own words is the brief's when the runs the brief
holds make up most of it, and the line quotes only those runs: measured, the one verdict that named a lost edge (a
locked result the brief's own meaning of a word contradicts) was dropped twice for quoting its rule that way. What is
kept goes back to the suite's writers before the lock while repair rounds remain (`MOST_SEND_BACKS`), and is
locked open, as before, after that. The verdict is kept by the texts it read, so an unchanged suite is not asked about
twice. A model's judgement can be wrong, so a switch until measured.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Any, Callable, Sequence

from pydantic import BaseModel, Field, field_validator

from app.switches import BUILT_SWITCHES_GO_ON, declare_switch, is_on

logger = logging.getLogger(__name__)

#: Off in code like every switch; the compose file says whether it is on.
ON_BY_DEFAULT = False

#: The opening of each line sent back, which the audit's switch-firing check reads.
SAID = "Held to the brief's own rule"
#: What a contradiction's line says of the result a test asserts: a test it names is locked contested (LF.2430).
NEVER_GIVES = "a result the brief never gives"
#: Said first, with the lines sent back.
HEADING = (
    "Before the suite is locked it was read against the brief. Repair only what each line below names: correct the "
    "expectation the brief contradicts, or add or change the test that tells the brief's cases apart. Keep every "
    "other test as it is."
)
#: The stage its model call is recorded under.
STAGE = "acceptance"
#: The most tokens the verdict's reply may take, its reasoning included.
REPLY_TOKENS = 8_000
#: The most of the brief and of the open findings the model is sent; briefs are short, these are ceilings.
MOST_BRIEF_CHARS = 12_000
MOST_FINDINGS_CHARS = 6_000
#: The most lines one verdict may send back; any past them are left out.
MOST_LINES = 6
#: The times one suite is sent back for these lines before it is locked with them open.
MOST_SEND_BACKS = 2
#: The suite's state key that counts them; cleared at the lock (`suite.ONCE_AT_THE_LIMIT`).
SENT_KEY = "brief_rules_sent"
#: The verdict kept by the texts it read.
KEPT = ".harness/suite-against-the-brief.json"
#: A quote of the brief shorter than this is too short to say which rule it is.
SHORTEST_QUOTE = 12
#: A reply may quote a rule as two of the brief's sentences joined by words of its own ("... as it was" with the brief's
#: own meaning of a word: "..."), which the brief does not hold as one quote. Such a quote is the brief's when runs of
#: at least `LEAST_RUN` words, each held by the brief word for word, make up `HELD_SHARE` of its words.
LEAST_RUN = 4
HELD_SHARE = 0.75

SYSTEM = ("You compare a product's acceptance tests with the product's brief, the customer's own words. The brief is "
          "the authority: the tests, the specification and the plan were written from it and may be wrong.")

KINDS = ("tolerance", "persistence")


class Contradiction(BaseModel):
    """A literal call and result a test asserts that a rule of the brief contradicts."""

    test: str = ""
    asserted: str = Field(default="", description="the call and result as the test writes them")
    result: str = Field(default="", description="the result the test expects, exactly as written in the test")
    brief_rule: str = Field(default="", description="the brief's rule, quoted word for word")
    brief_result: str = Field(default="", description="what the brief's rule gives for the test's own input")

    @field_validator("test", "asserted", "result", "brief_rule", "brief_result", mode="before")
    @classmethod
    def _text(cls, value: Any) -> Any:
        return "" if value is None else str(value)


class Unpinned(BaseModel):
    """A rule of the brief that states a tolerance or a persistence no locked test tells apart."""

    brief_rule: str = Field(default="", description="the brief's rule, quoted word for word")
    #: "tolerance" or "persistence"; any other word is not sent back.
    kind: str = "tolerance"
    cases: str = Field(default="", description="the cases of the rule no locked test tells apart")
    how: str = Field(default="", description="a test method that tells them apart")
    open_finding: int | None = Field(default=None, description="the number of the open finding it repeats, if any")

    @field_validator("kind", mode="before")
    @classmethod
    def _lower(cls, value: Any) -> Any:
        return str(value or "").strip().lower()

    @field_validator("brief_rule", "cases", "how", mode="before")
    @classmethod
    def _text(cls, value: Any) -> Any:
        return "" if value is None else str(value)

    @field_validator("open_finding", mode="before")
    @classmethod
    def _number(cls, value: Any) -> Any:
        try:
            return int(value)
        except (TypeError, ValueError):
            return None


class Verdict(BaseModel):
    """What the brief's rules find in the suite."""

    contradictions: list[Contradiction] = Field(default_factory=list)
    unpinned: list[Unpinned] = Field(default_factory=list)


#: Given the brief, the suite's text and the findings that would be locked open: the verdict, or None.
Judge = Callable[[str, str, Sequence[str]], "Verdict | None"]


def enabled() -> bool:
    return is_on("SUITE_JUDGED_AGAINST_THE_BRIEF", ON_BY_DEFAULT)


def request(brief: str, suite_text: str, open_findings: Sequence[str] = ()) -> str:
    """What the model is asked about one suite."""
    findings = "\n".join(f"{number}. {' '.join(str(item).split())}" for number, item in enumerate(open_findings, 1))
    return (
        f"The brief:\n\n{brief.strip()[:MOST_BRIEF_CHARS]}\n\n"
        f"The acceptance suite as it would be locked:\n\n{suite_text}\n\n"
        + (f"Findings the suite's reviewers would leave open at the lock, numbered:\n\n"
           f"{findings[:MOST_FINDINGS_CHARS]}\n\n" if findings else "")
        + "Answer two questions, from the brief's own words only.\n\n"
        "1. Contradictions. For each literal call and literal result a test asserts (an argument list and the value "
        "it must give, in a table of cases or in one assertion), is the result one the brief itself gives word for "
        "word? If it is not, work out what the brief's rule gives for that same input. Name the case only when a rule "
        "the brief states gives a different result. A case the brief says nothing about is not a contradiction.\n\n"
        "2. Rules no test tells apart. Find each rule of the brief that states a tolerance (input written in more "
        "than one way must be read the same: spacing, capital letters, leading zeros, other forms) or a persistence "
        "(something kept over closing and opening again, a restart, a new session). For each, read the tests that "
        "hold it and ask whether their method can tell a product that keeps the rule from one that does not. For a "
        "tolerance, every place of the input's form where the difference can occur is its own case: spaces around "
        "each separator of the form (between groups, between the two ends of a range, between the items of a list), "
        "each part that may change case, each value that may be written shorter. A suite that spaces some separators "
        "and not others does not hold a spacing rule; nor does one that counts kinds of whitespace in one place. "
        "Where the specification's own form or grammar refuses a case the brief allows, the brief decides. For "
        "a persistence, reloading the same open page or reusing the same session or process is not closing and "
        "opening again: a product that keeps the data only for the open page or tab passes such a test. Name the "
        "rule when no test's method tells the cases apart, and say which cases are missing and a method that tells "
        "them apart. When an open finding above says the same, give its number.\n\n"
        "Quote the brief's rule exactly as the brief writes it. Name nothing the brief leaves open, and nothing a "
        "test already holds correctly.\n\n"
        'Reply with one JSON object and nothing else: {"contradictions": [{"test": "the test\'s name", '
        '"asserted": "the call and result as the test writes them", "result": "the result exactly as the test '
        'writes it", "brief_rule": "the brief\'s words", "brief_result": "what the brief\'s rule gives"}], '
        '"unpinned": [{"brief_rule": "the brief\'s words", "kind": "tolerance or persistence", "cases": "the cases '
        'no test tells apart", "how": "a method that tells them apart", "open_finding": null or its number}]}. '
        "Empty lists when there is nothing to name."
    )


def judge_with(model_for: Callable[[], Any]) -> Judge:
    """A judge that asks the model `model_for()` builds, built at its first question. Never raises."""
    built: list[Any] = []

    def judge(brief: str, suite_text: str, open_findings: Sequence[str]) -> Verdict | None:
        try:
            if not built:
                built.append(model_for())
            model = built[0]
            if model is None:
                return None
            from langchain_core.messages import HumanMessage, SystemMessage

            from app.agents.answered_in_parts import _read
            from app.models.reply_text import reply_text
            from app.observability.direct_calls import config_for_this_run

            reply = model.invoke([SystemMessage(content=SYSTEM),
                                  HumanMessage(content=request(brief, suite_text, open_findings))],
                                 max_tokens=REPLY_TOKENS, **config_for_this_run(STAGE))
            found = _read(reply_text(reply), Verdict)
            return found if isinstance(found, Verdict) else None
        except Exception:  # noqa: BLE001 - no verdict: the suite is locked as before
            logger.warning("Could not read the suite against the brief", exc_info=True)
            return None

    return judge


_QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "`": "", '"': "", "'": ""})


def _plain(text: str) -> str:
    """`text` as compared: quotes and backquotes dropped, whitespace as one space, lower case."""
    return " ".join(str(text or "").translate(_QUOTES).split()).lower()


def _held_whole(quote: str, brief: str) -> bool:
    """Whether the brief holds `quote` word for word (quotes, spacing and case aside); a quote cut with an ellipsis is
    held when each of its parts is, in order."""
    parts = [_plain(part) for part in re.split(r"\.\.\.|…", str(quote or ""))]
    parts = [part.strip(" .,;:") for part in parts if part.strip(" .,;:")]
    if not parts or sum(len(part) for part in parts) < SHORTEST_QUOTE:
        return False
    plain, at = _plain(brief), 0
    for part in parts:
        found = plain.find(part, at)
        if found < 0:
            return False
        at = found + len(part)
    return True


#: What is trimmed from either end of a run of the brief's words: quotes, closing punctuation and dashes.
_RUN_ENDS = " \"'`‘’“”.,;:—–-"


def _plain_with_places(text: str) -> tuple[str, list[int]]:
    """`_plain(text)` and, for each of its characters, the place in `text` it comes from."""
    plain: list[str] = []
    places: list[int] = []
    for at, char in enumerate(str(text or "")):
        char = char.translate(_QUOTES)
        if not char:
            continue
        if char.isspace():
            if plain and plain[-1] != " ":
                plain.append(" ")
                places.append(at)
            continue
        for lower in char.lower():
            plain.append(lower)
            places.append(at)
    while plain and plain[-1] == " ":
        plain.pop()
        places.pop()
    return "".join(plain), places


def _held_runs(quote: str, brief: str) -> str:
    """The runs of `quote` the brief holds word for word, as the brief writes them and joined by an ellipsis, when
    they make up most of the quote; else "". Each run is the longest one from where it starts, of `LEAST_RUN` words or
    more."""
    words = [_plain(word) for word in str(quote or "").split()]
    words = [word for word in words if word]
    brief = str(brief or "")
    plain, places = _plain_with_places(brief)

    def as_written(found: re.Match[str]) -> str:
        """The brief's own text of a match, with the quotes around its ends that the comparison left out."""
        first, last = places[found.start()], places[found.end() - 1] + 1
        while first > 0 and not brief[first - 1].translate(_QUOTES):
            first -= 1
        while last < len(brief) and not brief[last].translate(_QUOTES):
            last += 1
        return " ".join(brief[first:last].split())

    def held(start: int, end: int) -> re.Match[str] | None:
        text = " ".join(words[start:end]).strip(_RUN_ENDS)
        return re.search(rf"(?<!\w){re.escape(text)}(?!\w)", plain) if text else None

    runs: list[str] = []
    covered = start = 0
    while start < len(words):
        end, found = start, None
        while end < len(words) and (longer := held(start, end + 1)):
            end, found = end + 1, longer
        if found is not None and end - start >= LEAST_RUN:
            runs.append(as_written(found))
            covered += end - start
            start = end
        else:
            start += 1
    text = " ... ".join(runs)
    if not words or covered < HELD_SHARE * len(words) or len(text) < SHORTEST_QUOTE:
        return ""
    return text


def the_brief_s_words(quote: str, brief: str) -> str:
    """The brief's own words in `quote`, as a line may quote them: the quote itself when the brief holds it (see
    `_held_whole`); else the runs of it the brief holds, when they make up most of it - a reply that joins two of the
    brief's sentences with words of its own; else "" (the rule is not the brief's)."""
    if _held_whole(quote, brief):
        return " ".join(str(quote).split())
    return _held_runs(quote, brief)


def in_the_brief(quote: str, brief: str) -> bool:
    """Whether `quote` is the brief's own words (`the_brief_s_words`)."""
    return bool(the_brief_s_words(quote, brief))


def _bare(literal: str) -> str:
    """A literal without the quotes around it."""
    text = str(literal or "").strip()
    while len(text) >= 2 and text[0] == text[-1] and text[0] in "'\"`":
        text = text[1:-1]
    return text


def _given_by_the_brief(result: str, brief: str) -> bool:
    """Whether the brief writes `result` itself, as a whole word or value."""
    bare = _bare(result)
    return bool(bare) and re.search(rf"(?<![\w-]){re.escape(bare)}(?![\w-])", brief) is not None


def lines_from(verdict: Verdict | None, brief: str, suite_text: str, open_findings: Sequence[str] = ()) -> list[str]:
    """The lines sent back for `verdict`: only what the texts confirm. A contradiction is kept when the brief holds
    its rule, the suite writes its result, the brief does not, and the brief's result differs; a rule no test tells
    apart when the brief holds it and its cases are named. At most `MOST_LINES`."""
    if verdict is None or not str(brief or "").strip():
        return []
    lines: list[str] = []
    for item in verdict.contradictions:
        result, given = _bare(item.result), _bare(item.brief_result)
        words = the_brief_s_words(item.brief_rule, brief)
        if (not result or result not in suite_text or _given_by_the_brief(result, brief)
                or not words or not given or given == result):
            continue
        test = f"the test {item.test.strip()} " if item.test.strip() else "a test "
        asserted = " ".join(item.asserted.split()) or result
        lines.append(f"{SAID}: {test}asserts {asserted}, {NEVER_GIVES}; the brief says "
                     f"\"{words}\", which gives {item.brief_result.strip()} for that "
                     "input. Work the expected value out from the brief's words for the test's own input, never from "
                     "an example of the specification or the plan, and change only that expectation.")
    for item in verdict.unpinned:
        words = the_brief_s_words(item.brief_rule, brief)
        if item.kind not in KINDS or not item.cases.strip() or not words:
            continue
        number = item.open_finding
        repeated = (f" (an open finding said so: {' '.join(str(open_findings[number - 1]).split())[:400]})"
                    if isinstance(number, int) and 0 < number <= len(open_findings) else "")
        how = f" A method that does: {' '.join(item.how.split())}" if item.how.strip() else ""
        rule = (" Reloading the same open page or reusing the same session or process is not closing and opening "
                "again." if item.kind == "persistence" else
                " Every place of the input's form where the difference can occur is its own case, such as spaces "
                "around each separator. Keep a case the brief allows even where the specification's form, or a "
                "stand-in product built from it, refuses it: the brief decides.")
        lines.append(f"{SAID} ({item.kind}): the brief says \"{words}\", and no locked "
                     f"test's method tells these cases apart: {' '.join(item.cases.split())}.{rule}{how} Add or "
                     f"change a test so that one does{repeated}.")
    return list(dict.fromkeys(lines))[:MOST_LINES]


def _key(*texts: Any) -> str:
    return hashlib.sha256(json.dumps([str(text) for text in texts]).encode("utf-8")).hexdigest()[:24]


def _kept(root: Path) -> dict[str, Any]:
    try:
        data = json.loads((root / KEPT).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def read_against_the_brief(root: str | Path, brief: str, open_findings: Sequence[str], judge: Judge | None,
                           suite_text: str | None = None) -> list[str]:
    """The lines to send back for the suite at `root` as it would be locked; [] when the switch is off, there is no
    brief or judge, or nothing is confirmed. Asked once for the same brief, suite and open findings. Never raises."""
    if judge is None or not str(brief or "").strip() or not enabled():
        return []
    try:
        root = Path(root)
        if suite_text is None:
            from app.acceptance import requests

            suite_text = requests.suite_text(root)
        findings = [str(item) for item in open_findings]
        key = _key(brief, suite_text, findings)
        kept = _kept(root)
        if kept.get("key") == key and isinstance(kept.get("lines"), list):
            return [str(line) for line in kept["lines"]]
        lines = lines_from(judge(str(brief), suite_text, findings), str(brief), suite_text, findings)
        try:
            (root / KEPT).parent.mkdir(parents=True, exist_ok=True)
            (root / KEPT).write_text(json.dumps({"key": key, "lines": lines}, indent=2) + "\n", encoding="utf-8")
        except OSError:
            logger.debug("Could not keep the suite's reading against the brief", exc_info=True)
        return lines
    except Exception:  # noqa: BLE001 - nothing read: the suite is locked as before
        logger.debug("Could not read the suite against the brief", exc_info=True)
        return []


def may_send_back(sent: int, rounds: int, ceiling: int) -> bool:
    """Whether lines found now go back to the writers: fewer than `MOST_SEND_BACKS` sent for this lock, and a round
    below `ceiling` (the review's last round the suite may still be sent back at)."""
    return sent < MOST_SEND_BACKS and rounds < ceiling


__all__ = ["Contradiction", "HEADING", "KINDS", "MOST_SEND_BACKS", "NEVER_GIVES", "ON_BY_DEFAULT", "SAID", "SENT_KEY", "SYSTEM",
           "Unpinned", "Verdict", "enabled", "in_the_brief", "judge_with", "lines_from", "may_send_back",
           "read_against_the_brief", "request", "the_brief_s_words"]


declare_switch("SUITE_JUDGED_AGAINST_THE_BRIEF", "Acceptance criteria", on=BUILT_SWITCHES_GO_ON, signal=SAID,
               review_by="2027-01-15")
