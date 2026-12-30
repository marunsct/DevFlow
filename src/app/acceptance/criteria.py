"""The numbered acceptance criteria: what "done" means for this product.

Taken from the brief, the customer's own words, wherever it states them: an
acceptance-criteria section, and the features its requirements list. The intake's
success measures are the fallback for a brief that states neither; they are the
product manager's restatement and include measures no test can check ("user
feedback indicates ease of use"), so they are not mixed in when the brief speaks
for itself.

An interface section is criteria too, line by line: what the product shows,
what each control is called, what it refuses. It is what the customer checks, and
it was not numbered: one run's brief said "A task cannot be added without a
title" there, QA's test of it was refused as naming no criterion, the product
disabled its add control instead, and the customer's check timed out on it.

Constraints - the stack, the storage, a line budget, "no authentication" - are not
criteria: they are checked by the cross-file checks and the reviews, not by a test
that drives the product.

But a requirement line or a constraint that names something the product must have -
an interface a person uses, database migrations, a container definition, an API
documentation page, a CI pipeline - is a criterion when no criterion already carries
it (`brief_requirements`, plan PQ.1). Measured on a medium brief: its "User
Interface: Modern web application", "Frontend: React or Vue.js", "Database
migrations required" and "Docker containerization" became no criterion, the sprint
plan put the interface out of scope in every sprint, and the product had none. A
brief that already numbers what it asks for (an interface section, "Responsive
design for mobile and desktop") gets nothing added; the decision log records what
was added and what already carried each line, and a criterion the release cannot
prove ships named as a scope cut.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable

from app.switches import declare_switch

#: Headings whose bullets are things the product must do.
_CRITERIA_HEADING = re.compile(
    r"acceptance criteria|definition of done|features?|functional requirements|"
    r"user stories|capabilities|must[- ]haves?|requirements|scope|what it (?:must )?do|"
    r"interface",
    re.I,
)
#: Headings whose bullets are not, even when the words above also appear.
_NOT_CRITERIA_HEADING = re.compile(
    r"constraint|non[- ]functional|technical|out of scope|deferred|future|later|"
    r"nice[- ]to[- ]have|assumption|risk|question|background|overview|context",
    re.I,
)
#: Headings whose items are requirements or constraints, not behaviours: read for what the product must have (PQ.1).
_HOLDS_REQUIREMENTS = re.compile(r"constraint|non[- ]functional|technical", re.I)
#: Headings whose items the product need not have, whatever else the heading says.
_NEVER_REQUIRED = re.compile(
    r"out of scope|deferred|future|later|nice[- ]to[- ]have|optional|assumption|risk|question|background|overview|"
    r"context|non[- ]goals?", re.I)
#: Under a broad heading ("Requirements"), a labelled item is a group of
#: criteria only when its label says so; "**Data Storage**: local storage" is a
#: constraint, "**Features**:" a list of things to do.
_A_FEATURE_LABEL = re.compile(r"feature|function|capabilit|user stor|behaviou?r|workflow|must", re.I)
_STRONG_HEADING = re.compile(
    r"acceptance criteria|definition of done|features?|user stories|capabilities|interface", re.I
)

_HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
_BULLET = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+(.*\S)\s*$")
_LABEL = re.compile(r"^\*\*([^*]+)\*\*\s*:?\s*(.*)$")
_ANNOTATION = re.compile(r"\s*\((?:a success measure|an MVP feature)[^)]*\)\s*$", re.I)


@dataclass(frozen=True)
class Criterion:
    id: str
    text: str
    source: str  # "brief" | "intake" | "specification"
    #: The brief's feature lines this criterion carries as well (`FEWER_OVERLAPPING_CRITERIA`): each is proven by its
    #: tests, so it is traced here rather than numbered again.
    covers: tuple[str, ...] = ()


#: A criterion that only restates the others: "Every operation works as the interface says", "all above criteria pass".
#: No test can carry it, so it is neither raised as failing nor deferred (measured on three runs: PHP 8, Go 11 and
#: C# 14 had one, and it lowered the verdict to "delivered with cuts" for nothing). It names every or all of the others
#: (operations, the above, the criteria, the requirements) and says they work or pass.
_AN_AGGREGATE = re.compile(
    r"\b(?:every|each|all)\b[^.]*\b(?:operations?|above|criteria|criterion|requirements?)\b[^.]*"
    r"\b(?:works?|pass(?:es)?|satisf(?:y|ies)|met|correct(?:ly)?)\b", re.I)


def is_an_aggregate(text: str) -> bool:
    """Whether a criterion only says that all the others hold."""
    return bool(_AN_AGGREGATE.search(str(text or "")))


#: A criterion about the whole interface rather than one behaviour: "All endpoints have proper error handling",
#: "Every route needs a signed-in user", "The interface works on a phone". Its tests reach whatever routes and pages
#: exist, so in a sprint plan it is due a sprint at a time (`sprint_scope`, `CROSS_CUTTING_CRITERIA_BY_SPRINT`).
_CROSS_CUTTING = re.compile(
    r"\b(?:all|every|each|any)\s+(?:of\s+the\s+)?(?:[\w-]+\s+){0,2}?"
    r"(?:end-?points?|routes?|pages?|screens?|views?|requests?|responses?|operations?|commands?|forms?|api\s+calls?)\b"
    r"|\bthe\s+(?:whole\s+|entire\s+)?(?:interface|api|ui)\b"
    r"|\bthroughout\s+the\s+(?:app|application|api|product|interface|site)\b", re.I)


def is_cross_cutting(text: str) -> bool:
    """Whether a criterion speaks of every endpoint, route or page, or of the interface as a whole."""
    return bool(_CROSS_CUTTING.search(str(text or "")))


#: How the harness starts every service, as the brief's interface line states it: the project's `start.sh`, with the
#: port in `PORT` (and the data folder in `DATA_DIR`). Upper case: the variables, not the words "port" or "data".
_THE_HARNESS_S_START = re.compile(r"\bstart\.sh\b|\bPORT\b")
#: What the harness's start does not prove: data kept between two starts is the suite's to prove (its restart helper).
_BETWEEN_TWO_STARTS = re.compile(r"\brestart|\bsurviv|\bpersist|\bacross\b.{0,20}\bstarts?\b|\bkept between\b", re.I)


def is_about_how_it_starts(text: str) -> bool:
    """Whether a criterion states how the product is started - its start script, the port it is given - and nothing
    the start itself cannot show, such as data kept across a restart.

    Every benchmark brief has the interface line "The project directory has a `start.sh` that starts the service on
    127.0.0.1 at the port in the `PORT` environment variable, keeping its data under the directory in `DATA_DIR`", and
    it becomes a criterion. The harness starts every service that way itself (`start_output.what_proves_the_start`);
    measured on three runs, a locked test of it could not pass or no test was allowed to run the file, and the criterion
    shipped as a cut on products that passed every hidden test.
    """
    said = str(text or "")
    return bool(_THE_HARNESS_S_START.search(said)) and not _BETWEEN_TWO_STARTS.search(said)


def _plain(text: str) -> str:
    text = _ANNOTATION.sub("", text)
    text = re.sub(r"\*\*|__|`", "", text)
    return re.sub(r"\s+", " ", text).strip(" .;")


def _key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def from_brief(brief: str) -> list[str]:
    """The behaviours the brief lists, in its own words and order."""
    return _read(brief)[0]


def requirement_lines(brief: str) -> list[str]:
    """The brief's requirement and constraint lines that are not criteria as they stand, in its own words and order.

    A labelled item under a broad heading that is not a group of features ("**User Interface**: ...", "**Data
    Storage**: ...") with its sub-items, and every item under a constraints heading ("Technical Constraints",
    "Non-functional requirements"). Never an out-of-scope, deferred or future list."""
    return _read(brief)[1]


def _read(brief: str) -> tuple[list[str], list[str]]:
    """(the behaviours the brief lists, its other requirement and constraint lines)."""
    found, other, _ = _read_with_headings(brief)
    return found, other


def _read_with_headings(brief: str) -> tuple[list[str], list[str], list[str]]:
    """(the behaviours the brief lists, its other requirement and constraint lines, the heading of each behaviour)."""
    found: list[str] = []
    under: list[str] = []
    other: list[str] = []
    heading = ""
    # The open labelled item under a broad heading, and whether it is a group of
    # features: (indent, is_features).
    group: tuple[int, bool] | None = None

    def behaviour(text: str) -> None:
        found.append(text)
        under.append(heading)

    for line in brief.splitlines():
        match = _HEADING.match(line)
        if match:
            heading = match.group(2)
            group = None
            continue
        bullet = _BULLET.match(line)
        if not bullet or not heading:
            continue
        if _HOLDS_REQUIREMENTS.search(heading) and not _NEVER_REQUIRED.search(heading):
            other.append(_labelled_plain(bullet.group(2)))
            continue
        if _NOT_CRITERIA_HEADING.search(heading) or not _CRITERIA_HEADING.search(heading):
            continue
        indent = len(bullet.group(1).expandtabs(4))
        body = bullet.group(2)
        label = _LABEL.match(body)
        if group is not None and indent > group[0]:
            (behaviour if group[1] else other.append)(_plain(body))
            continue
        group = None
        if _STRONG_HEADING.search(heading) and not _NOT_CRITERIA_HEADING.search(heading):
            if (label and not label.group(2)) or body.rstrip().endswith(":"):
                # "**Features**:" under "Features", or "The service's JSON
                # interface:" over its endpoints - a group header.
                group = (indent, True)
                continue
            behaviour(_plain(body))
            continue
        # A broad heading such as "Requirements".
        if label:
            name, rest = label.group(1), label.group(2)
            if _A_FEATURE_LABEL.search(name):
                if rest:
                    behaviour(_plain(rest))
                group = (indent, True)
            else:
                other.append(_labelled_plain(body))
                group = (indent, False)
            continue
        behaviour(_plain(body))
    kept = [index for index, item in enumerate(found) if item]
    return [found[i] for i in kept], [item for item in other if item], [under[i] for i in kept]


def _labelled_plain(body: str) -> str:
    """"**User Interface**: Modern web app" as "User Interface: Modern web app"."""
    label = _LABEL.match(body)
    if not label:
        return _plain(body)
    name, rest = _plain(label.group(1)).rstrip(":"), _plain(label.group(2))
    return f"{name}: {rest}" if rest else name


def number(brief: str, intake: Any = None) -> list[Criterion]:
    """AC-1..n from the brief, or from the intake's success measures when the
    brief lists fewer than two behaviours.

    With `FEWER_OVERLAPPING_CRITERIA` on, a feature line that an interface line states again is not numbered on its
    own: the interface line carries it (`Criterion.covers`)."""
    texts = from_brief(brief or "")
    source = "brief"
    carried: dict[str, list[str]] = {}
    if len(texts) < 2:
        measures: Iterable[Any] = getattr(intake, "success_measures", None) or []
        texts = [_plain(str(item)) for item in measures if str(item).strip()]
        source = "intake"
    elif overlap_switch.enabled():
        texts, carried = _with_overlaps_carried(brief or "")
    seen: dict[str, int] = {}
    criteria: list[Criterion] = []
    for text in texts:
        key = _key(text)
        if not key:
            continue
        covers = tuple(carried.get(text, ()))
        if key in seen:
            if covers:
                held = criteria[seen[key]]
                criteria[seen[key]] = Criterion(held.id, held.text, held.source,
                                                tuple(dict.fromkeys((*held.covers, *covers))))
            continue
        seen[key] = len(criteria)
        criteria.append(Criterion(id=f"AC-{len(criteria) + 1}", text=text, source=source, covers=covers))
    # What a requirement or constraint line asks the product to have, when no criterion carries it yet (PQ.1).
    from app.acceptance.brief_requirements import to_add

    held_texts = [criterion.text for criterion in criteria] + [line for c in criteria for line in c.covers]
    for text in to_add(brief or "", held_texts):
        key = _key(text)
        if key and key not in seen:
            seen[key] = len(criteria)
            criteria.append(Criterion(id=f"AC-{len(criteria) + 1}", text=text, source="brief"))
    return criteria


#: A specification's own label on a criterion: "AC-3:", "**AC-3** -", "AC-3." at the start of its line.
_ITS_OWN_ID = re.compile(r"^\s*\**\s*(AC-\d+)\s*\**\s*[:.)\u2013\u2014-]?\s*", re.I)


def from_specification(lines: Iterable[Any]) -> list[Criterion]:
    """AC-1..n from the approved specification's own acceptance criteria, for a brief and an intake that give none.

    Measured on two runs (a prose brief with no list under a heading, an intake with no success measures): nothing was
    numbered, the author handed straight on to sprint planning, and the run shipped with no suite locked while its
    specification held AC-1..AC-13. The specification's ids are kept when every line carries one and none repeats -
    its interface contract names criteria by them - else its lines are numbered in order."""
    texts: list[tuple[str, str]] = []
    for line in lines or ():
        text = " ".join(str(line or "").split())
        if not text:
            continue
        found = _ITS_OWN_ID.match(text)
        texts.append((found.group(1).upper() if found else "", _plain(text[found.end():] if found else text)))
    texts = [(given, text) for given, text in texts if _key(text)]
    ids = [given for given, _ in texts]
    keep = all(ids) and len(set(ids)) == len(ids)
    return [Criterion(id=given if keep else f"AC-{index}", text=text, source="specification")
            for index, (given, text) in enumerate(texts, start=1)]


# --- FEWER_OVERLAPPING_CRITERIA (review 2026-12-09, small item 8) -------------------------------------------------------
#
# A brief often says one behaviour twice: once as a feature ("Delete a note") and once, exactly, in its interface
# section ("`DELETE /notes/{id}` answers 204, or 404"). Each became a criterion, each got its own tests, and one wrong
# expected value then sat in two files: measured on a library brief, two behaviours were numbered twice, tested in two
# files each, and a repair fixed one copy of a mistyped value and left the other. With the switch on, the interface
# line - the more exact of the two - is kept and records the feature as covered by it. A feature no interface line
# states stays a criterion of its own.

#: Headings whose lines are the brief's interface: exact statements a feature line may repeat.
_INTERFACE_HEADING = re.compile(r"interface", re.I)
#: Headings whose lines are the customer's own acceptance checks: never folded into another line.
_ACCEPTANCE_HEADING = re.compile(r"acceptance criteria|definition of done", re.I)
#: Words that say nothing of the behaviour.
_FILLER = frozenset(
    "a an the of to in into on onto by for with and or its it is are be as at from that this these those each every "
    "all any one some their your his her our my new own up out off via per".split())
#: An interface line that states a refusal: never the line a feature's verb and object are matched to.
_A_REFUSAL = re.compile(r"\b(?:refus\w*|reject\w*|cannot|can't|not allowed|forbidden|without)\b", re.I)
#: A function or command an interface line names as called: `textkit.word_count(text)`.
_A_CALLED_NAME = re.compile(r"([A-Za-z_]\w*)\s*\(")
#: Endings that leave a word the same word: "notes" is "note", "creates" is "create", "turned" is "turn".
_ENDINGS = ("s", "es", "d", "ed", "ing", "ify", "ifies", "er", "ers")


def _words(text: str) -> list[str]:
    """`text`'s words in lower case, a name's parts as words: `word_count` and `wordCount` are "word", "count"."""
    split = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(text or ""))
    return [word for word in re.findall(r"[a-z0-9]+", split.lower().replace("_", " ")) if len(word) > 1]


def _content(text: str) -> list[str]:
    return [word for word in _words(text) if word not in _FILLER and not word.isdigit()]


def _same_word(one: str, other: str) -> bool:
    # "entries" is "entry", "categories" is "category".
    one, other = (re.sub(r"(?<=\w\w)ies$", "y", word) for word in (one, other))
    shorter, longer = sorted((one, other), key=len)
    if shorter == longer:
        return True
    if longer.startswith(shorter) and longer[len(shorter):] in _ENDINGS:
        return True
    return len(shorter) >= 4 and longer.startswith(shorter)


def _has(words: list[str], word: str) -> bool:
    return any(_same_word(word, other) for other in words)


#: How many words may stand between a verb and its object: "creates a note", "DELETE /notes/{id}".
_VERB_TO_OBJECT = 3


def _verb_then_object(line: list[str], verb: str, thing: str) -> bool:
    """Whether `line` says `verb` and then `thing` close after it, as "creates a note" does; "<word> <count>" does not
    say "count the words"."""
    verbs = [at for at, word in enumerate(line) if _same_word(verb, word)]
    things = [at for at, word in enumerate(line) if _same_word(thing, word)]
    return any(0 < there - here <= _VERB_TO_OBJECT for here in verbs for there in things)


def states_the_same_behaviour(feature: str, interface_line: str) -> bool:
    """Whether `interface_line` states the behaviour of the feature line `feature`.

    The feature's words are all in the line; or the line, not a refusal, holds the feature's verb and object (its
    first two words that say something: "Delete a note" in "`DELETE /notes/{id}` answers 204"); or the line names a
    function every part of whose name the feature says ("Put a text in title case" and `title_case(text)`).
    """
    wanted = _content(feature)
    if not wanted:
        return False
    line = _words(interface_line)
    if len(wanted) >= 2 and all(_has(line, word) for word in wanted):
        return True
    if len(wanted) >= 2 and not _A_REFUSAL.search(interface_line) and _verb_then_object(line, *wanted[:2]):
        return True
    for name in _A_CALLED_NAME.findall(interface_line):
        parts = _words(name)
        if parts and all(_has(wanted, part) for part in parts):
            return True
    return False


def _with_overlaps_carried(brief: str) -> tuple[list[str], dict[str, list[str]]]:
    """The brief's behaviours without the feature lines an interface line states again, and the feature lines each
    interface line carries."""
    texts, _, headings = _read_with_headings(brief)
    interface = [text for text, heading in zip(texts, headings) if _INTERFACE_HEADING.search(heading)]
    kept: list[str] = []
    carried: dict[str, list[str]] = {}
    for text, heading in zip(texts, headings):
        if not _INTERFACE_HEADING.search(heading) and not _ACCEPTANCE_HEADING.search(heading):
            line = next((line for line in interface if states_the_same_behaviour(text, line)), None)
            if line is not None:
                carried.setdefault(line, []).append(text)
                continue
        kept.append(text)
    return kept, carried


class _FewerOverlappingCriteria:
    """`FEWER_OVERLAPPING_CRITERIA` as the switch registry reads one: off in code until measured."""

    ON_BY_DEFAULT = False
    #: What the admin page says this switch does.
    explanation = ("A feature line the brief's interface section states again is carried by that interface line, not "
                   "numbered as a criterion of its own. Measure: hidden score unchanged, minutes, locked tests, "
                   "suite send-backs.")

    @staticmethod
    def enabled() -> bool:
        from app.switches import is_on

        return is_on("FEWER_OVERLAPPING_CRITERIA", _FewerOverlappingCriteria.ON_BY_DEFAULT)


overlap_switch = _FewerOverlappingCriteria()

#: Written into the criteria file beside an interface line that carries a feature line: the switch's firing signal.
CARRIES = "also carries the brief's feature"


def render(criteria: list[Criterion], deferred: dict[str, str] | None = None) -> str:
    """`docs/acceptance_criteria.md`: the list every stage reads."""
    deferred = deferred or {}
    lines = [
        "# Acceptance criteria",
        "",
        "What \"done\" means for this product. Each criterion is proven by the tests in the "
        "acceptance suite whose names carry its id; the harness runs that suite and a sprint is "
        "accepted only when the criteria it delivers pass.",
        "",
    ]
    for criterion in criteria:
        line = f"- **{criterion.id}** {criterion.text}"
        covers = getattr(criterion, "covers", ())
        if covers:
            line += " (" + CARRIES + ": " + "; ".join(f'"{feature}"' for feature in covers) + ")"
        if criterion.id in deferred:
            line += f" - *deferred: {deferred[criterion.id]}*"
        lines.append(line)
    return "\n".join(lines) + "\n"


def as_records(criteria: list[Criterion]) -> list[dict[str, Any]]:
    return [{"id": c.id, "text": c.text, "source": c.source, **({"covers": list(c.covers)} if getattr(c, "covers", ()) else {})}
            for c in criteria]


def from_records(records: Any) -> list[Criterion]:
    out: list[Criterion] = []
    for record in records or []:
        if isinstance(record, Criterion):
            out.append(record)
        elif isinstance(record, dict) and record.get("id"):
            covers = record.get("covers")
            out.append(Criterion(id=str(record["id"]), text=str(record.get("text", "")),
                                 source=str(record.get("source", "")),
                                 covers=tuple(str(item) for item in covers) if isinstance(covers, list) else ()))
    return out


declare_switch("FEWER_OVERLAPPING_CRITERIA", "Acceptance criteria", reader="overlap_switch", signal=CARRIES,
               review_by="2027-01-15")
