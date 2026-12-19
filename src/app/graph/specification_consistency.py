"""The first draft of a specification checked for values its sections repeat differently, before its first review
(plan PA.7).

Measured: design reaches the escalation on 9 of 11 small runs, and 9 of 11 first drafts go back, mostly for
contradictions between sections written in separate calls - "entry file name inconsistent across the
specification", "advice marked declined but its limit still specified"; a live medium run needed 6 reviews (17
gating findings) before approval. `DESIGN_REVISION_CROSS_CHECKED` checks a revision; the first draft had no pass.

The values sections repeat are compared mechanically (`disagreements`):
- each route's status codes, against what `api_and_event_contracts` and `interface_contract` give it;
- each source file named with its folder, against the file plan, and a file the plan names with another extension;
- the file a start command runs, across the sections that say how the product starts;
- each limit - a number of characters, items, bytes, requests - given for one subject;
- each advice item's decision: decided twice differently, or declined and then cited by another section;
- each line against the harness's rule on required values: one that accepts a required value of only whitespace
  (`harness_rule_disagreements`, also the only check a revision gets). The pattern is only the first filter: one
  call reads the statements for that rule too (`specification_meaning.accepting_blank_values`), draft and revision.
  A line both rewrites leave breaking it is followed by the rule, mechanically (LF.2096). Where the brief itself gives
  a result for a blank input (`blank_results_the_brief_gives`), the brief is the standard and none of this applies
  (LF.2295).

Statements that contradict each other in different words, which no comparison of values finds, are named by one
call first (`specification_meaning`, a draft long enough that its reviewer would not read it whole).

Only when some disagree, one call is shown just those lines and rewrites the ones that must change
(`settled`); every other line is kept as it was, and a call that fails leaves the draft as it was but for the lines
breaking the harness's rule, which are followed by it (LF.2096). Always on: it
is a quality fix, and costs no call on a draft with nothing to settle.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any, Callable

logger = logging.getLogger(__name__)

#: What the run log says whenever the pass acts.
SAID = "Specification consistency pass"
#: Disagreements shown to the one call; lines of one, and characters of a line.
MOST_DISAGREEMENTS = 20
MOST_LINES = 6
LINE_LIMIT = 700
#: Lines breaking the harness's rule are each rewritten, not chosen between: more of them are shown, and whole. A
#: first draft once held eight such lines; six were shown, and a component line cut at 700 characters could not
#: be matched when it came back rewritten.
MOST_HARNESS_RULE_LINES = 16
HARNESS_RULE_LINE_LIMIT = 4_000
#: The fewest characters of a line's start a reply may quote for "old" and still name the line, when only one starts so.
SHORTEST_QUOTED_START = 60

#: The sections that give a route its status codes.
_ROUTE_AUTHORITY = ("api_and_event_contracts", "interface_contract")
#: Sections whose lines are records, not statements: never compared or rewritten here.
_RECORDS = frozenset({"decisions"})


@dataclass
class Disagreement:
    """Lines of the specification that say different things about one subject."""

    kind: str
    subject: str
    why: str
    lines: list[tuple[str, str]] = field(default_factory=list)


def _sections(specification: Any) -> dict[str, list[str]]:
    """Each section as its lines: a list's entries, a text's lines. Records are left out."""
    if isinstance(specification, dict):
        dumped = specification
    else:
        try:
            dumped = specification.model_dump(mode="json")
        except Exception:  # noqa: BLE001 - a plain object: its attributes as they are
            dumped = dict(getattr(specification, "__dict__", {}) or {})
    found: dict[str, list[str]] = {}
    for name, value in dumped.items():
        if name in _RECORDS:
            continue
        if isinstance(value, str):
            lines = [line.strip() for line in value.splitlines() if line.strip()]
        elif isinstance(value, list) and all(isinstance(item, str) for item in value):
            lines = [" ".join(item.split()) for item in value if item.strip()]
        else:
            continue
        if lines:
            found[name] = lines
    return found


# --- routes and their status codes -----------------------------------------------------------------------------------

_ROUTE = re.compile(r"\b(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\s+`?(/[^\s`'\",;)\]]*)")
#: A three-digit status code; "400/422" is two, a path's "/v1/200" none.
_CODE = re.compile(r"(?<![\w.:$#-])(?<![A-Za-z_]/)([1-5]\d\d)(?![\w:%-])(?!\.\d)(?!/[A-Za-z_])")
_SAYS_A_STATUS = re.compile(r"(?:answer|return|respon|send|status|http|->|→|=>|code|with|replies|reply)[^\n]{0,14}$",
                            re.I)
#: What may stand between two codes given together: "400/422", "204 No Content or 404 Not Found".
_CHAINED = re.compile(r"^[\s,/()]*(?:[A-Z][A-Za-z]*\s*){0,3}[\s,/()]*(?:or|and)?[\s,/()]*$")
#: Where a route's clause ends: its sentence.
_CLAUSE_END = re.compile(r"(?<=[A-Za-z0-9)\]])\.\s|\n")
_NOT_A_STATUS = re.compile(r"^\s*(?:characters?|chars?|items?|ms|milliseconds?|seconds?|bytes?|px|words?|lines?|"
                           r"records?|entries|requests?|results?|rows?|times?)\b", re.I)


def _route_key(method: str, path: str) -> str:
    path = path.split("?", 1)[0].rstrip(".:").rstrip("/") or "/"
    path = re.sub(r"\{[^}/]*\}|:[A-Za-z_]\w*|<[^>/]*>", "{}", path)
    return f"{method.upper()} {path}"


def _codes(segment: str) -> set[str]:
    codes: set[str] = set()
    last_end = -1
    for match in _CODE.finditer(segment):
        if not 100 <= int(match.group(1)) <= 599 or _NOT_A_STATUS.match(segment[match.end():]):
            continue
        before = segment[max(0, match.start() - 24):match.start()]
        chained = last_end >= 0 and _CHAINED.match(segment[last_end:match.start()]) is not None
        if _SAYS_A_STATUS.search(before) or chained:
            codes.add(match.group(1))
            last_end = match.end()
    return codes


def _routes_in(statement: str, whole: bool = False) -> dict[str, set[str]]:
    """Each route a statement names, with the status codes it gives it: those after its name in its sentence, or up to
    the next route's name when `whole` (a contract's entry is about its route throughout)."""
    found = list(_ROUTE.finditer(statement))
    routes: dict[str, set[str]] = {}
    for index, match in enumerate(found):
        end = found[index + 1].start() if index + 1 < len(found) else len(statement)
        segment = statement[match.end():end]
        stop = None if whole else _CLAUSE_END.search(segment)
        segment = segment[:stop.start()] if stop else segment
        routes.setdefault(_route_key(match.group(1), match.group(2)), set()).update(_codes(segment))
    return routes


def _route_disagreements(sections: dict[str, list[str]]) -> list[Disagreement]:
    """A route given a code the contracts do not give it.

    `api_and_event_contracts` lists every answer of a route; `interface_contract` lists only the answers the criteria
    probe, so against it alone only a different success code disagrees (201 against 200), not an error it leaves out.
    """
    given: dict[str, set[str]] = {}
    complete: set[str] = set()
    where: dict[str, list[tuple[str, str]]] = {}
    for name in _ROUTE_AUTHORITY:
        for line in sections.get(name, []):
            for route, codes in _routes_in(line, whole=True).items():
                given.setdefault(route, set()).update(codes)
                if codes:
                    where.setdefault(route, []).append((name, line))
                    if name == "api_and_event_contracts":
                        complete.add(route)
    found: dict[str, Disagreement] = {}
    for name, lines in sections.items():
        if name in _ROUTE_AUTHORITY:
            continue
        for line in lines:
            for route, codes in _routes_in(line).items():
                known = given.get(route, set())
                other = codes - known
                if route not in complete:
                    succeeds = {code for code in known if code.startswith("2")}
                    other = {code for code in other if code.startswith("2") and succeeds}
                if not known or not other:
                    continue
                entry = found.setdefault(route, Disagreement(
                    "status code", route,
                    f"{route} answers {', '.join(sorted(known))} in the contracts", list(where[route][:2])))
                entry.why += f"; `{name}` gives it {', '.join(sorted(other))}"
                entry.lines.append((name, line))
    return list(found.values())


# --- files -----------------------------------------------------------------------------------------------------------

def _suffixes() -> frozenset[str]:
    from app.analysis.file_kinds import BEHAVIOUR_SUFFIXES, SCRIPTED_MARKUP_SUFFIXES

    return frozenset(BEHAVIOUR_SUFFIXES | SCRIPTED_MARKUP_SUFFIXES)


def _file_pattern(with_folder: bool) -> re.Pattern[str]:
    suffixes = "|".join(sorted((re.escape(s.lstrip(".")) for s in _suffixes()), key=len, reverse=True))
    folder = r"(?:\./)?(?:[\w.@-]+/)+" if with_folder else ""
    return re.compile(rf"(?<![\w/.:@*-])({folder}[\w-][\w.-]*\.(?:{suffixes}))(?![\w/*-])")


def _plain(path: str) -> str:
    while path.startswith(("./", "../")):
        path = path.split("/", 1)[1]
    return path


def _same_file(one: str, other: str) -> bool:
    one, other = _plain(one), _plain(other)
    return one == other or one.endswith("/" + other) or other.endswith("/" + one)


def _is_a_test(path: str) -> bool:
    from app.analysis.file_kinds import classify_file

    return classify_file(path) == "test"


def _stem(name: str) -> str:
    """A file's name without its last extension: `routes` of `routes.mjs`, `vitest.config` of `vitest.config.ts`."""
    return name.rsplit(".", 1)[0]


def _file_disagreements(sections: dict[str, list[str]], kept: Callable[[str], bool]) -> list[Disagreement]:
    """A source file named with its folder that the file plan does not list, or by a name the plan gives another
    extension. A file the harness keeps, and a test, are no file plan's."""
    from app.graph.drafting import planned_files

    planned = [path for path in planned_files(SimpleNamespace(file_plan=sections.get("file_plan", []))) if path]
    if not planned:
        return []
    names = {path.rsplit("/", 1)[-1] for path in planned}
    stems = {}
    for path in planned:
        base = path.rsplit("/", 1)[-1]
        stems.setdefault(_stem(base), []).append(path)
    with_folder, bare = _file_pattern(True), _file_pattern(False)
    found: dict[str, Disagreement] = {}
    for name, lines in sections.items():
        if name == "file_plan":
            continue
        for line in lines:
            for match in with_folder.finditer(line):
                path = match.group(1)
                if line[max(0, match.start() - 3):match.start()].endswith("//") or _is_a_test(path) or kept(path):
                    continue
                if not any(_same_file(path, other) for other in planned):
                    entry = found.setdefault(path, Disagreement(
                        "file", path, f"`{path}` is named here and is not in the file plan"))
                    entry.lines.append((name, line))
            for match in bare.finditer(line):
                base = match.group(1)
                stem = _stem(base)
                if base in names or stem not in stems or _is_a_test(base) or kept(base):
                    continue
                entry = found.setdefault(base, Disagreement(
                    "file", base, f"`{base}` is named here; the file plan names {', '.join(stems[stem])}"))
                entry.lines.append((name, line))
    return list(found.values())


#: A statement about how the product starts.
_STARTS = re.compile(r"\b(?:start\w*|entry|exec\w*|launch\w*|serve[sd]?|boot\w*)\b", re.I)


def _programs() -> frozenset[str]:
    try:
        from app.tools.sandbox import ROLE_EXECUTABLES

        return frozenset(name for names in ROLE_EXECUTABLES.values() for name in names)
    except Exception:  # noqa: BLE001 - no table, no start commands to compare
        return frozenset()


def _start_disagreements(sections: dict[str, list[str]]) -> list[Disagreement]:
    programs = _programs()
    if not programs:
        return []
    suffixes = "|".join(sorted((re.escape(s.lstrip(".")) for s in _suffixes()), key=len, reverse=True))
    command = re.compile(rf"(?<![\w/.-])([\w.-]+)\s+((?:\./)?(?:[\w.-]+/)*[\w-][\w.-]*\.(?:{suffixes}))(?![\w/-])")
    started: dict[str, list[tuple[str, str, str]]] = {}
    for name, lines in sections.items():
        for line in lines:
            if not _STARTS.search(line):
                continue
            for match in command.finditer(line):
                program, path = match.group(1), match.group(2)
                if program in programs and not _is_a_test(path):
                    started.setdefault(program, []).append((path, name, line))
    found = []
    for program, uses in started.items():
        distinct: list[str] = []
        for path, _, _ in uses:
            if not any(_same_file(path, other) for other in distinct):
                distinct.append(path)
        if len(distinct) > 1 and len({name for _, name, _ in uses}) > 1:
            lines = list(dict.fromkeys((name, line) for _, name, line in uses))
            found.append(Disagreement("start command", program,
                                      f"`{program}` is said to start {' and '.join(f'`{p}`' for p in distinct)}",
                                      lines))
    return found


# --- limits ----------------------------------------------------------------------------------------------------------

_UNIT = (r"(?P<unit>characters?|chars?|items?|bytes?|kb|mb|requests?|entries|entry|tags?|records?|results?|words?|"
         r"lines?|files?|notes?|rows?)")
_LIMIT = re.compile(
    rf"(?P<pre>[^.;:\n]{{0,60}}?)\b(?:at most|up to|no more than|maximum(?: of)?|max(?:imum)?\.?|limit(?:ed)? (?:of|to)"
    rf"|capped at|cap of|not exceed(?:ing)?|(?:between|from)\s+\d+\s+(?:and|to)|\d+\s*(?:-|–|to)(?=\s*\d))\s*"
    rf"(?P<n>\d[\d,]*)\s*{_UNIT}\b",
    re.I,
)
_FILLER = frozenset("""
a an the of is are be must should shall can may will each every any its their per with in on to for and or not no
than more less it this that which field value length long longest size total number count allowed accepts accept
characters character chars items item string strings text input inputs between from only also when if
""".split())


def _subject(before: str) -> str:
    words = [word.lower().strip("'\"`") for word in re.findall(r"[A-Za-z_][\w'`\"-]*", before)]
    for word in reversed(words):
        if len(word) >= 3 and word not in _FILLER:
            return word
    return ""


def _unit(text: str) -> str:
    unit = text.lower()
    unit = {"chars": "characters", "char": "characters", "entry": "entries"}.get(unit, unit)
    return unit[:-1] if unit.endswith("s") and unit not in {"entries", "bytes"} else unit


def _limit_disagreements(sections: dict[str, list[str]]) -> list[Disagreement]:
    seen: dict[tuple[str, str], dict[str, list[tuple[str, str]]]] = {}
    for name, lines in sections.items():
        for line in lines:
            for match in _LIMIT.finditer(line):
                subject = _subject(match.group("pre"))
                if not subject:
                    continue
                number = match.group("n").replace(",", "")
                key = (subject, _unit(match.group("unit")))
                seen.setdefault(key, {}).setdefault(number, []).append((name, line))
    found = []
    for (subject, unit), numbers in seen.items():
        sections_saying = {name for lines in numbers.values() for name, _ in lines}
        if len(numbers) > 1 and len(sections_saying) > 1:
            lines = list(dict.fromkeys(pair for pairs in numbers.values() for pair in pairs))
            found.append(Disagreement("limit", f"{subject} ({unit})",
                                      f"the most {unit}s for {subject}: " + " and ".join(sorted(numbers)), lines))
    return found


# --- advice decisions ------------------------------------------------------------------------------------------------

_DECISION = re.compile(r"^\s*\[?([A-Z]{2,3}-\d+)\]?\s*[:\-–—]\s*\(?(partially adopted|adopted|declined|rejected|deferred)",
                       re.I)
_SAYS_DECLINED = re.compile(r"\b(?:declin\w*|reject\w*|not adopted|deferred|out of scope)\b", re.I)


def _advice_disagreements(sections: dict[str, list[str]], advice: dict[str, list[str]] | None) -> list[Disagreement]:
    decided: dict[str, dict[str, str]] = {}
    for line in sections.get("specialist_advice_decisions", []):
        found = _DECISION.match(line)
        if found:
            verdict = found.group(2).lower().replace("rejected", "declined")
            decided.setdefault(found.group(1).upper(), {}).setdefault(verdict, line)
    disagreements = []
    for ident, verdicts in decided.items():
        if len(verdicts) > 1:
            disagreements.append(Disagreement(
                "advice decision", ident, f"{ident} is decided " + " and ".join(sorted(verdicts)),
                [("specialist_advice_decisions", line) for line in verdicts.values()]))
    texts = _advice_texts(advice)
    for ident, verdicts in decided.items():
        if set(verdicts) != {"declined"}:
            continue
        cited = re.compile(rf"(?<![\w-]){re.escape(ident)}(?!\d)")
        marks = _distinctive_names(texts.get(ident, ""))
        lines = []
        for name, section in sections.items():
            if name == "specialist_advice_decisions":
                continue
            for line in section:
                if _SAYS_DECLINED.search(line):
                    continue
                if cited.search(line) or any(re.search(rf"(?<![\w-]){re.escape(mark)}(?![\w-])", line)
                                             for mark in marks):
                    lines.append((name, line))
        if lines:
            disagreements.append(Disagreement(
                "advice decision", ident, f"{ident} is declined, and another section cites or specifies it",
                [("specialist_advice_decisions", verdicts["declined"]), *lines]))
    return disagreements


def _advice_texts(advice: dict[str, list[str]] | None) -> dict[str, str]:
    if not advice:
        return {}
    try:
        from app.agents.specialist_advice import ADVICE_ROLES, ID_PREFIX
    except Exception:  # noqa: BLE001
        return {}
    return {f"{ID_PREFIX[role]}-{number}": str(item)
            for role in ADVICE_ROLES for number, item in enumerate(advice.get(role) or [], start=1)}


def _distinctive_names(text: str) -> set[str]:
    """The setting and code names an advice item gives: an environment variable, a snake_case or camelCase name."""
    names = set(re.findall(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b", text))
    names |= set(re.findall(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b", text))
    names |= set(re.findall(r"\b[a-z]+[A-Z][A-Za-z0-9]*\b", text))
    return {name for name in names if len(name) >= 6}


# --- the harness's rule on required values ---------------------------------------------------------------------------
#
# A value the product requires is refused when it is empty or only whitespace once trimmed, exactly as when it is
# missing (the architect's `error_catalogue` description; the release probes it). Measured: on four runs of one family
# and a run of another, the first draft said the opposite - "POST /notes with a whitespace-only title answers 201 and
# the note is stored with the title verbatim (no trimming)" - the review accepted it, the acceptance author locked it
# and the unit tests copied it; the release probe then found the product wrong and every fix contradicted the suite.
# Matched with care, never by field or stack name: a line is raised only when one of its statements names a field
# of only whitespace, says it is accepted or kept, says no refusal of it, and the specification does not mark that
# field optional. When unsure, nothing is raised: a false match would rewrite a sound line.

#: The rule, in the words the architect is given; the settle call is shown it.
HARNESS_RULE = ("a value the product requires is refused when it is empty or only whitespace once trimmed, exactly "
                "as when it is missing, with the same status and message as the missing or empty case")


# --- the brief over the harness's rule (LF.2295) --------------------------------------------------------------------
#
# Measured on one run: the brief of a string library gave `word_count("")` as 0 in so many words; the specification
# was written and settled to refuse empty text in every function, a ruling had the brief's line give way, the review's
# blocking finding that this contradicts the brief was refused as the harness's rule, the suite locked the refusal and
# the product failed the hidden tests of the brief's own example. The rule only stands in for what a brief does not
# say: where the brief itself gives a result for a literal call on an empty or whitespace-only text, the brief is the
# standard and the rule stands down for that product - in every place it is applied or told to a model.

#: A text literal that is empty or only whitespace: "", '', "   ", "\n", ' \t '.
_A_BLANK_LITERAL = re.compile(r"""^(?:"(?:[ \t]|\\[ntr])*"|'(?:[ \t]|\\[ntr])*')$""")
#: A call's name and its opening parenthesis: `word_count(`, `strings.word_count(`.
_A_CALL = re.compile(r"(?<![\w.])([A-Za-z_][\w]*(?:\.[A-Za-z_]\w*)*)\(")
#: What follows a call to give its result: "is 0", "== 0", "-> 0", "returns 0", "gives []", "# => 0", "evaluates to".
_GIVES = re.compile(
    r"""^[`*_'"]*\s*(?:(?:\#|//)\s*)?(?:=>|->|→|==?=?|:(?!:)|\bis\b|\bequals?\b|\breturns?\b|\bgives?\b|\byields?\b|"""
    r"""\bproduces?\b|\bprints?\b|\boutputs?\b|\bevaluates\s+to\b)""", re.I)
#: What the result says when it is a refusal, not a result: "raises ValueError", "is an error", "is refused".
_A_REFUSAL = re.compile(
    r"\b(?:rais\w*|throw\w*|errors?|exceptions?|refus\w*|reject\w*|fail\w*|panic\w*|invalid|disallowed|forbidden|"
    r"not\s+(?:allowed|accepted|permitted|valid)|Err|Traceback)\b|\w(?:Error|Exception)\b", re.I)
#: Where the result a call gives ends: a sentence's end, a line's end, a comma or a clause of its own.
_RESULT_END = re.compile(r"[.;!?](?:\s|$)|\n|,|\b(?:and|but|while|whereas|so)\b|`\s|$")


def _the_call_s_arguments(text: str, start: int) -> tuple[list[str], int] | None:
    """The arguments of the call whose "(" is at `start - 1`, split at its top-level commas, and where its ")" ends;
    None when it does not close on its line."""
    depth, quote, args, current = 1, "", [], []
    at = start
    while at < len(text):
        char = text[at]
        if quote:
            current.append(char)
            if char == "\\" and at + 1 < len(text):
                current.append(text[at + 1])
                at += 1
            elif char == quote:
                quote = ""
        elif char in "\"'":
            quote = char
            current.append(char)
        elif char == "\n":
            return None
        elif char in "([{":
            depth += 1
            current.append(char)
        elif char in ")]}":
            depth -= 1
            if depth == 0:
                args.append("".join(current))
                return args, at + 1
            current.append(char)
        elif char == "," and depth == 1:
            args.append("".join(current))
            current = []
        else:
            current.append(char)
        at += 1
    return None


def blank_results_the_brief_gives(brief: str) -> list[str]:
    """Each literal call of `brief` on an empty or whitespace-only text for which the brief gives a result that is no
    refusal - `word_count("") is 0`, `split("   ") -> []`, `>>> f("")` followed by `0` - in the brief's words, in
    order; [] when there is none. Where there is one, the brief is the standard and the harness's rule on required
    values stands down for that product (LF.2295). A call the brief says raises, is refused or is an error is no
    result, and keeps the rule. Pure."""
    text = str(brief or "")
    found: list[str] = []
    for call in _A_CALL.finditer(text):
        read = _the_call_s_arguments(text, call.end())
        if read is None:
            continue
        args, end = read
        if not any(_A_BLANK_LITERAL.match(re.sub(r"^\w+\s*=\s*", "", arg.strip())) for arg in args):
            continue
        after = text[end:end + 300]
        gives = _GIVES.match(after)
        line_start = text.rfind("\n", 0, call.start()) + 1
        if gives:
            rest = after[gives.end():]
        elif text[line_start:call.start()].lstrip().startswith(">>>") and after.lstrip(" \t`").startswith("\n"):
            rest = after.lstrip(" \t`")[1:]  # a session's prompt: the result is the next line
        else:
            continue
        rest = rest.lstrip(" \t:`*_")
        # A quoted result is a value, whatever its words: read with its quotes' insides hidden, at the same length.
        masked = re.sub(r'"[^"\n]*"|\'[^\'\n]*\'', lambda quoted: "'" + "x" * (len(quoted.group()) - 2) + "'", rest)
        cut = _RESULT_END.search(masked).start()
        result = masked[:cut].strip(" \t`*_")
        if not result or _A_REFUSAL.search(result):
            continue
        said = f"{text[call.start():end]} {after[:gives.end()].strip(' `*_') if gives else '->'} {rest[:cut].strip(' `*_')}"
        found.append(re.sub(r"\s*\n\s*", " ", said).strip()[:200])
    return list(dict.fromkeys(found))


def the_brief(state: Any) -> str:
    """The brief's text in a run's state; "" when there is none. Never raises."""
    try:
        document = state.get("document") if hasattr(state, "get") else None
        return str(getattr(document, "text", None) or (document.get("text") if isinstance(document, dict) else "")
                   or "")
    except Exception:  # noqa: BLE001 - no brief read is no brief
        return ""


_OF_ONLY = (r"(?:only|solely|entirely|just|nothing but|all)\s+(?:of\s+)?"
            r"(?:whitespace|white space|spaces|blanks|space characters)")
#: The field named after the words: "a whitespace-only title", "a blank title", "space-only titles".
_BLANK_BEFORE_FIELD = re.compile(
    r"(?<![\w-])(?:(?:whitespace|white[- ]space|space|spaces|blank)[- ]only|(?<!non-)(?<!non )(?<!not )blank|"
    + _OF_ONLY + r")\s+((?:[\w'\"`]+(?:\s+|$|(?=[^\w\s'\"`]))){0,3})", re.I)
#: The field named before the words: "a title that is blank", "a title consisting only of whitespace".
_FIELD_IS_BLANK = re.compile(
    r"([A-Za-z_]\w*)['\"`]?\s+(?:(?:that|which)\s+(?:is|are)|is|are)\s+(?:left\s+)?(?:" + _OF_ONLY
    + r"|(?:whitespace|white[- ]space|space|blank)[- ]only\b|blank\b)", re.I)
_FIELD_OF_ONLY_BLANKS = re.compile(
    r"([A-Za-z_]\w*)['\"`]?\s+(?:consisting|made(?:\s+up)?|containing|composed|of|with|having)\s+(?:of\s+)?"
    + _OF_ONLY, re.I)
_FIELD_OF_SPACES = re.compile(r"['\"`]?([A-Za-z_]\w*)['\"`]?\s*(?:of|=|:|as)\s*['\"`] +['\"`]")
#: Words that come between the blank words and the field, and words that are no field of a record.
_BETWEEN = frozenset("or and nor a an the empty null missing blank whitespace only string strings value values text "
                     "for as in of".split())
_NOT_A_FIELD = frozenset("""
input inputs text texts string strings line lines content contents document documents query queries search searches
term terms filter filters argument arguments arg args parameter parameters param params stdin stdout output outputs
file files word words row rows cell cells column columns separator separators delimiter delimiters prefix suffix
padding value values character characters char chars token tokens field fields entry entries password passwords
secret secrets space spaces page pages screen area areas element elements key keys header headers part parts
is are was were be been being gets get answers answer returns return gives give yields yield that which who it they
""".split())
_ACCEPTS = re.compile(
    r"\baccept(?:s|ed|ing|able)?\b|\ballow(?:s|ed)?\b|\bpermit(?:s|ted)?\b|\bstor(?:e|es|ed|ing)\b|\bsav(?:e|es|ed)\b"
    r"|\bpersist(?:s|ed)?\b|\bkept\b|\bkeeps?\b|\bverbatim\b|\bas[- ]is\b|\bunchanged\b"
    r"|\bas (?:given|sent|provided|submitted|received|written)\b|\bnot (?:trimmed|stripped)\b"
    r"|\b(?:no|without) (?:trimming|stripping)\b|\buntrimmed\b|\b(?:is|are) valid\b|\bsucceed(?:s|ed)?\b", re.I)
#: Not refusals, though their words are (LF.2096, measured lines the check missed): "never" said of trimming ("never
#: call .trim()", "never trimmed") keeps the value as given; "validation" in a file's name
#: ("acceptance/validation.spec.js") refuses nothing.
_REFUSES = re.compile(
    r"refus\w*|reject\w*|\bden(?:y|ies|ied)\b|invalid|disallow\w*|forbid\w*"
    r"|\bnot\s+(?:be\s+|been\s+|get\s+)?(?:accept|allow|permit|stor|sav|creat|kept|keep|persist|valid)\w*"
    r"|\bnever\b(?!\s+(?:[A-Za-z]+\s+)?\.?trim)|\bnothing\b(?!\s+but)"
    r"|\bno\s+\w+\s+(?:is|are)\s+(?:stored|saved|created|written|persisted)"
    r"|\bcannot\b|\bcan't\b|\bmust\b|\berror\w*\b|\bfail\w*\b|(?<!/)\bvalidat\w*\b(?!\.[A-Za-z])|\bbad request\b"
    r"|\bunprocessable\b|\btreated as (?:missing|absent)\b|(?<![\w.])4\d\d(?![\w])", re.I)
_OPTIONAL = (r"(?:optional|may be (?:empty|blank|omitted|absent|left (?:empty|blank|out))"
             r"|can be (?:empty|blank|omitted)|not required|need not be given|allowed to be (?:empty|blank)"
             r"|defaults? to (?:an? )?(?:empty|blank))")
_SAYS_OPTIONAL = re.compile(_OPTIONAL, re.I)
#: A road not taken: "Alternatives considered: accept whitespace-only titles".
_NOT_DECIDED = re.compile(r"\balternatives?\b|\boptions?\s+considered\b", re.I)
#: The statements of a line: its sentences, and the parts a semicolon divides.
_STATEMENT_END = re.compile(r"(?<=[A-Za-z0-9)\]'\"`.])[.!?]+\s+|;\s*|\n")
#: A list of negations is a statement each: "no title length limit, no refusal of whitespace-only titles, no
#: refusal of empty body" - so an item about an optional field is judged alone.
_LISTED_NEGATION = re.compile(r",\s*(?=(?:and\s+|or\s+)?(?:no|nor|not|without)\b)", re.I)
#: A refusal said not to happen: "no refusal of", "no whitespace rejection", "does not refuse", "is not rejected",
#: "without refusing", "declines to refuse", "no whitespace validation", "nothing else is refused". Not a refusal,
#: and it accepts the value. The words between may not be a verb's participle ("not stored and rejected" is two
#: statements in one).
_NEGATED_REFUSAL = re.compile(
    r"\b(?:no|not|never|without|nor)\s+(?:(?!(?:and|or|but|is|are)\b)[A-Za-z-]+(?<!ed)\s+){0,2}?"
    r"(?:refus|reject|validat)\w*|\bdeclin\w*\s+to\s+(?:refuse|reject|validate)\b"
    r"|\bnothing\s+(?:else\s+)?(?:is|are)\s+(?:refus|reject)\w*", re.I)
#: A negated refusal that names no field: "no whitespace rejection"; its field is the line's subject.
_NEGATED_BLANK_REFUSAL = re.compile(
    r"\b(?:no|without)\s+(?:whitespace|white[- ]space|blank|space)(?:[- ]only)?\s+(?:refus|reject|validat|check)\w*",
    re.I)
#: A field said to be kept untrimmed: "the title is not trimmed", "no trimming of the title".
_UNTRIMMED = re.compile(
    r"([A-Za-z_]\w*)['\"`]?\s+(?:is|are)\s+(?:(?:stored|kept|saved|taken)\s+)?(?:not|never)\s+(?:be\s+)?trimmed\b"
    r"|([A-Za-z_]\w*)['\"`]?\s+(?:is|are)\s+(?:stored|kept|saved)\s+(?:untrimmed|without trimming)\b"
    r"|\b(?:no|without)\s+trimming\s+of\s+(?:the\s+)?([A-Za-z_]\w*)", re.I)
_NO_TRIMMING = re.compile(r"\b(?:no|without)\s+trimming\b(?!\s+of\b)", re.I)
#: A field refused when empty once trimmed: "a title that is empty once trimmed is refused".
_EMPTY_ONCE_TRIMMED = re.compile(
    r"([A-Za-z_]\w*)['\"`]?\s+(?:(?:that|which)\s+(?:is|are)\s+|(?:is|are)\s+)?(?:empty|blank)\s+(?:once|after|when)\s+"
    r"trimm\w*", re.I)
#: The field a line's rule is about, where a statement names none: "title rule is exactly the brief's: ...".
_RULE_SUBJECT = re.compile(r"\b([A-Za-z_]\w*)\s+rules?\b", re.I)


def _statements(line: str) -> list[str]:
    return [part for piece in _STATEMENT_END.split(str(line or "")) for part in _LISTED_NEGATION.split(piece)]


def _untrimmed_fields(statement: str) -> list[str]:
    found = [_a_field(next(group for group in match.groups() if group)) for match in _UNTRIMMED.finditer(statement)]
    return [name for name in dict.fromkeys(found) if name]


def _the_line_s_field(line: str) -> str:
    """The field a line is about, for a statement in it that names none; "" when unsure."""
    for match in _RULE_SUBJECT.finditer(line):
        if _a_field(match.group(1)):
            return _a_field(match.group(1))
    named = [*_blank_fields(line), *_untrimmed_fields(line)]
    return named[0] if named else ""


def _refuses(statement: str) -> bool:
    """Whether a statement refuses: a refusal it says does not happen does not count; a negated acceptance does."""
    rest = _NEGATED_REFUSAL.sub(" ", statement)
    return bool(_REFUSES.search(rest)) or any(code.startswith("4") for code in _codes(rest))


def fields_refused_when_blank(lines: Any) -> frozenset[str]:
    """The fields some line refuses when only whitespace: "a whitespace-only title is refused with 400"."""
    found: set[str] = set()
    for line in lines:
        for statement in _statements(str(line)):
            if _refuses(statement):
                found.update(_blank_fields(statement))
    return frozenset(found)


def _a_field(word: str) -> str:
    """`word` as a field's name (singular, lower case), or "" when it names no field of a record."""
    word = word.strip("'\"`").lower()
    if not re.fullmatch(r"[a-z_][a-z0-9_]{2,}", word) or word in _NOT_A_FIELD or word in _BETWEEN:
        return ""
    singular = word[:-1] if word.endswith("s") and not word.endswith("ss") and len(word) > 3 else word
    return "" if singular in _NOT_A_FIELD else singular


def _blank_fields(statement: str) -> list[str]:
    """The fields a statement gives a value of only whitespace."""
    found = []
    for match in _BLANK_BEFORE_FIELD.finditer(statement):
        for word in match.group(1).split():
            plain = word.strip("'\"`").lower()
            if plain in _BETWEEN:
                continue
            found.append(_a_field(word))
            break
    for pattern in (_FIELD_IS_BLANK, _FIELD_OF_ONLY_BLANKS, _FIELD_OF_SPACES, _EMPTY_ONCE_TRIMMED):
        found.extend(_a_field(match.group(1)) for match in pattern.finditer(statement))
    return [name for name in dict.fromkeys(found) if name]


def optional_fields(lines: Any) -> frozenset[str]:
    """The fields some line marks optional or allowed empty: "body: string (optional)", "an optional note"."""
    found: set[str] = set()
    for line in lines:
        for statement in _STATEMENT_END.split(str(line)):
            for match in re.finditer(r"([A-Za-z_]\w*)['\"`]?[^,;.{}]{0,40}?\b" + _OPTIONAL, statement, re.I):
                found.add(_a_field(match.group(1)))
            for match in re.finditer(r"\boptional\s+(?:\w+\s+){0,2}?([A-Za-z_]\w*)", statement, re.I):
                found.add(_a_field(match.group(1)))
    return frozenset(name for name in found if name)


# --- a value the brief requires stays required when it is changed (LF.2296) -----------------------------------------
#
# Measured on one run: the brief said a record "cannot be added without a title" and that its title can be edited. The
# intake asked whether an edit may leave the title empty and answered "as the brief states it, nothing added"; the
# architect built to that recorded answer - "Save stores the value exactly as typed, including an empty value, because
# the brief states the rule for adding only" - every later stage cited it, and the product stored an empty title. The
# brief names the value as required; the harness's rule says such a value is refused when empty, whatever changes it.

#: Where a brief says a value is required: "cannot be added without a title", "a title is required", "each entry
#: requires a name", "the name must not be empty", "a required title".
_THE_BRIEF_REQUIRES = (
    re.compile(r"\b(?:cannot|can't|can\s+not|must\s+not|may\s+not|is\s+not|are\s+not|never)\s+(?:be\s+)?[A-Za-z]+\s+"
               r"without\s+(?:a|an|the|its|their|any)\s+(?:non-empty\s+)?([A-Za-z_]\w*)", re.I),
    re.compile(r"\b([A-Za-z_]\w*)['\"`]?\s+(?:is|are)\s+(?:always\s+)?(?:required|mandatory)\b", re.I),
    re.compile(r"\b(?:requires?|must\s+have|needs?)\s+(?:a|an)\s+(?:non-empty\s+)?([A-Za-z_]\w*)", re.I),
    re.compile(r"\b([A-Za-z_]\w*)['\"`]?\s+(?:must\s+not|cannot|can't|may\s+not)\s+be\s+(?:empty|blank)\b", re.I),
    re.compile(r"\brequired\s+([A-Za-z_]\w*)", re.I),
    # "A title that is missing or empty is refused", "an empty or missing title is rejected".
    re.compile(r"\b([A-Za-z_]\w*)['\"`]?\s+(?:that|which)\s+is\s+(?:missing|absent|empty|blank)\s+or\s+"
               r"(?:missing|absent|empty|blank)\b[^.]{0,30}?\b(?:refused|rejected|is\s+an\s+error)\b", re.I),
    re.compile(r"\b(?:missing|empty|blank)\s+or\s+(?:missing|empty|blank)\s+([A-Za-z_]\w*)['\"`]?\s+(?:is|are)\s+"
               r"(?:refused|rejected)\b", re.I),
)
#: Where a brief lets such a value be emptied: "an empty title is allowed", "the title may be cleared".
_THE_BRIEF_LETS_IT_EMPTY = re.compile(
    r"\b(?:empty|blank)\s+([A-Za-z_]\w*)['\"`]?\s+(?:is|are)\s+(?:allowed|accepted|permitted|valid|fine)\b"
    r"|\b([A-Za-z_]\w*)['\"`]?\s+(?:may|can)\s+be\s+(?:cleared|emptied|removed|left\s+out)\b", re.I)
_A_SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n")


def values_the_brief_requires(brief: str) -> dict[str, str]:
    """{field: the brief's sentence saying it is required} for each value `brief` itself requires, unless the brief
    also lets that value be empty (marks it optional, says an empty one is allowed, or gives a result for a blank input:
    `blank_results_the_brief_gives`, LF.2295). Such a value is refused when empty or only whitespace whatever changes
    it, as the harness's rule says (LF.2296). Pure."""
    text = str(brief or "")
    if not text.strip() or blank_results_the_brief_gives(text):
        return {}
    sentences = [" ".join(part.split()) for part in _A_SENTENCE_END.split(text) if part.strip()]
    let_empty = set(optional_fields(sentences))
    for sentence in sentences:
        for match in _THE_BRIEF_LETS_IT_EMPTY.finditer(sentence):
            let_empty.add(_a_field(next(group for group in match.groups() if group)))
    found: dict[str, str] = {}
    for sentence in sentences:
        for pattern in _THE_BRIEF_REQUIRES:
            for match in pattern.finditer(sentence):
                name = _a_field(match.group(1))
                if name and name not in let_empty:
                    found.setdefault(name, sentence.strip(" -*#")[:200])
    return found


def accepts_a_blank_required_value(
    line: str, optional: frozenset[str] = frozenset(), refused: frozenset[str] = frozenset(),
) -> str:
    """The field `line` says is accepted or kept when it is only whitespace, against the harness's rule; "" when it
    says no such thing, says the value is refused, or is about a field marked optional (here or in `optional`).

    Accepted: a statement naming the value with an acceptance ("is stored verbatim", "answers 201") or a refusal it
    says does not happen ("no refusal of whitespace-only titles", "no whitespace rejection"); or one keeping a
    field untrimmed ("the title is not trimmed") when no line refuses that field blank (here or in `refused`).
    """
    line = str(line or "")
    blamed = ""
    optional = optional | optional_fields([line])
    refused = refused | fields_refused_when_blank([line])
    subject = ""
    for statement in _statements(line):
        negated = bool(_NEGATED_REFUSAL.search(statement))
        fields = _blank_fields(statement)
        if not fields and _NEGATED_BLANK_REFUSAL.search(statement):
            subject = subject or _the_line_s_field(line)
            fields = [subject] if subject else []
        untrimmed = _untrimmed_fields(statement)
        if not untrimmed and _NO_TRIMMING.search(statement) and not fields:
            subject = subject or _the_line_s_field(line)
            untrimmed = [subject] if subject else []
        if not fields and not untrimmed:
            continue
        if fields and _refuses(statement):
            return ""  # a line that refuses the blank value anywhere is taken to mean it
        if blamed or _SAYS_OPTIONAL.search(statement) or _NOT_DECIDED.search(statement):
            continue
        required = [name for name in fields if name not in optional]
        rest = _NEGATED_REFUSAL.sub(" ", statement)
        if required and (negated or _ACCEPTS.search(rest) or any(code.startswith("2") for code in _codes(rest))):
            blamed = required[0]
            continue
        kept = [name for name in untrimmed if name not in optional and name not in refused]
        if kept and not _refuses(statement):
            blamed = kept[0]
    return blamed


# --- A finding or a ruling that asks for the rule's opposite (LF.2136) ------------------------------------------------
#
# Measured on one run: the specification refused a value of only whitespace, as the rule says; the design review
# raised a major finding that this was "a refusal the brief never states ... a value of one space is neither missing
# nor empty, so on the brief's own words it is accepted", the escalation's ruling call settled it for the brief's
# "missing or empty" over the specification's refusal (two automatic decisions), and every later stage - the acceptance
# author's locked tests, the unit tests, the reviews - built to that ruling. The release probe then found the product
# accepting a blank required value against a suite that agreed with itself, and the run was not deliverable. The checks
# above guard the specification's lines only; these read a review finding and a ruling.

#: Words of a value of only whitespace, with or without a field: "a value of one space", "whitespace-only input".
_A_BLANK_VALUE = re.compile(
    r"(?:whitespace|white[- ]space|space|spaces|blank)[- ]only|" + _OF_ONLY
    + r"|(?<!non-)(?<!non )(?<!not )\bblank\b|\b(?:empty|blank)\s+(?:once|after|when)\s+trimm\w*|['\"`] +['\"`]"
    r"|\b(?:one|a single|single)\s+space(?:\s+character)?\b(?!\s+(?:between|after|before|apart))", re.I)
#: What a finding quotes: the specification's or the brief's words, not what it asks for.
_QUOTED = re.compile(r'"[^"\n]*"|“[^”\n]*”|‘[^’\n]*’|`[^`\n]*`|(?<!\w)\'[^\'\n]*\'(?!\w)')
#: A refusal asked to be taken out: "take the whitespace-only rule out", "remove the trim-and-reject validator",
#: "any statement that refuses whitespace-only input must go".
_A_REFUSAL_TAKEN_OUT = re.compile(
    r"\b(?:remov\w*|drop\w*|delet\w*|eliminat\w*|withdraw\w*|take|taking|strip)\s+(?:(?:the|its|this|that|any|every|"
    r"each)\s+)?(?:[\w'-]+\s+){0,3}?(?:rules?|refusals?|rejections?|checks?|validators?|validations?|[\w-]*reject\w*)\b"
    r"|\b(?:refus|reject)\w*\b[^.;]{0,80}?\b(?:must|should|has to)\s+(?:go|be\s+(?:removed|dropped|deleted|taken out))\b",
    re.I)
#: The specification itself said to accept the value: a complaint about it, not a request for it.
_THE_SPECIFICATION_ACCEPTS = re.compile(
    r"\b(?:specification|spec|draft)\b[^.;]{0,40}?\b(?:accept|allow|permit|stor|keep|kept|sav|persist)\w*", re.I)


def speaks_of_a_blank_value(text: str) -> bool:
    """Whether `text` names a value of only whitespace, with or without a field. Pure."""
    return bool(_A_BLANK_VALUE.search(str(text or "")))


def refuses_a_blank_value(text: str) -> bool:
    """Whether a statement of `text` refuses a value of only whitespace: "a value of only whitespace is refused with
    422", "a name empty once trimmed is rejected". Pure."""
    return any(speaks_of_a_blank_value(statement) and _refuses(statement) for statement in _statements(text))


def asks_to_accept_a_blank_value(description: str, remediation: str = "") -> bool:
    """Whether a review finding asks the specification to accept a value of only whitespace, against the harness's
    rule: it asks a refusal of one taken out, or says one is accepted - in its remediation, or reasoning from the
    brief's words - and its remediation nowhere asks for one to be refused. One quoting the specification's acceptance
    to object to it, or about a value marked optional, asks nothing of the kind. Pure."""
    asks = False
    for part, text in (("description", description), ("remediation", remediation)):
        for statement in _statements(_QUOTED.sub(" ", str(text or ""))):
            if not speaks_of_a_blank_value(statement) or _SAYS_OPTIONAL.search(statement):
                continue
            if _A_REFUSAL_TAKEN_OUT.search(statement):
                asks = True
                continue
            rest = _NEGATED_REFUSAL.sub(" ", statement)
            accepts = bool(_NEGATED_REFUSAL.search(statement) or _ACCEPTS.search(rest)
                           or any(code.startswith("2") for code in _codes(rest)))
            if (accepts and not _refuses(statement) and not _THE_SPECIFICATION_ACCEPTS.search(statement)
                    and (part == "remediation" or re.search(r"\bbrief\b", statement, re.I))):
                asks = True
            elif part == "remediation" and _refuses(statement):
                return False  # it asks for the refusal: the rule's own direction
    return asks


#: What a finding calls a refusal of such a value: "the whitespace-only rule" names no field.
_NAMES_OF_A_REFUSAL = frozenset("rule check validator validation refusal rejection".split())


def blank_fields_named(text: str) -> list[str]:
    """The fields `text` gives a value of only whitespace, in order. Pure."""
    return [name for name in dict.fromkeys(
        name for statement in _statements(text) for name in _blank_fields(statement))
        if name and name not in _NAMES_OF_A_REFUSAL]


#: What the decision says of a review finding asking for a value of only whitespace to be accepted.
HELD_TO_THE_RULE = "refused - the harness's rule on required values holds"


def _the_finding_s_text(finding: Any) -> tuple[str, str]:
    return (str(getattr(finding, "description", "") or finding),
            str(getattr(finding, "required_remediation", "") or ""))


def review_held_to_the_harness_rule(state: Any, update: dict[str, Any], review: Any) -> Any:
    """`review` (the architecture review) with each gating finding that asks the specification to accept a value of
    only whitespace (`asks_to_accept_a_blank_value`) made a note that asks for no revision, each recorded as a
    decision stating the harness's rule (LF.2136). A finding about fields the specification marks optional is kept.
    Unchanged otherwise, and wholly unchanged where the brief gives a result for a blank input (LF.2295). Never
    raises."""
    try:
        if blank_results_the_brief_gives(the_brief(state)):
            return review
        findings = list(getattr(review, "findings", None) or [])
        optional = optional_fields(line for lines in _sections(state.get("technical_specification")).values()
                                   for line in lines)
        asking = []
        for finding in findings:
            description, remediation = _the_finding_s_text(finding)
            named = blank_fields_named(f"{description}\n{remediation}")
            if (getattr(finding, "severity", "") not in ("minor", "informational")
                    and asks_to_accept_a_blank_value(description, remediation)
                    and not (named and all(name in optional for name in named))):
                asking.append((finding, named))
        if not asking:
            return review
        from app.agents.held_to_the_brief import as_notes
        from app.decisions import record_decision

        for finding, named in asking:
            subject = " or ".join(name for name in named if name not in optional) or "required value"
            record_decision(
                state, update, point="technical_specification",
                question=f"The architecture reviewer asks the specification to accept a {subject} of only whitespace: "
                         "is it accepted?",
                options=[HELD_TO_THE_RULE, "accepted as the finding asks"],
                decision=HELD_TO_THE_RULE,
                rationale=(f"The harness's rule: {HARNESS_RULE}. A value of only whitespace is empty once trimmed, "
                           "so a brief that refuses a missing or empty value refuses it too, and the specification's "
                           f"refusal of it stands. {rule_stated_for(subject if named else '')} The finding: "
                           + " ".join(" ".join(_the_finding_s_text(finding)).split()))[:1500],
                decided_by="auto",
            )
        logger.info("%s: %d review finding(s) asking to accept a value of only whitespace held to the harness's rule",
                    SAID, len(asking))
        return as_notes(review, [finding for finding, _ in asking], HELD_TO_THE_RULE)
    except Exception:  # noqa: BLE001 - the review stands as written
        logger.warning("The architecture review could not be held to the harness's rule", exc_info=True)
        return review


#: Fields of a decision record that state what was decided; its title, context and alternatives (the roads not
#: taken: "Accept whitespace-only titles") are not.
_DECIDED = ("decision", "rationale", "trade_offs", "consequences")


def _record_lines(specification: Any) -> list[tuple[str, str]]:
    """The decided lines of each decision record, as ("decisions", line)."""
    try:
        records = (specification.model_dump(mode="json") if hasattr(specification, "model_dump")
                   else dict(specification or {})).get("decisions") or []
    except Exception:  # noqa: BLE001 - no records to read
        return []
    found = []
    for record in records:
        if not isinstance(record, dict):
            continue
        for name in _DECIDED:
            value = record.get(name)
            items = value if isinstance(value, list) else str(value or "").splitlines()
            found.extend(("decisions", _normal(item)) for item in items if isinstance(item, str) and item.strip())
    return found


def _harness_rule_disagreements(sections: dict[str, list[str]], records: list[tuple[str, str]]) -> list[Disagreement]:
    statements = [*((name, line) for name, lines in sections.items() for line in lines), *records]
    optional = optional_fields(line for _, line in statements)
    refused = fields_refused_when_blank(line for _, line in statements)
    found: dict[str, Disagreement] = {}
    for name, line in statements:
        field_name = accepts_a_blank_required_value(line, optional, refused)
        if not field_name:
            continue
        entry = found.setdefault(field_name, Disagreement(
            "harness rule", field_name,
            f"the harness's rule is that {HARNESS_RULE}; the line below accepts a {field_name} of only whitespace "
            f"(or says it is not refused, or keeps it untrimmed with no refusal of it), and the specification does "
            f"not mark the {field_name} optional - rewrite it so that value is refused, exactly as a missing or empty "
            f"{field_name} is, and nothing is stored"))
        entry.lines.append((name, line))
    return list(found.values())


def harness_rule_disagreements(specification: Any) -> list[Disagreement]:
    """Only the lines that break the harness's rule on required values. Never raises."""
    try:
        return _harness_rule_disagreements(_sections(specification), _record_lines(specification))
    except Exception:  # noqa: BLE001 - nothing found is the draft as it was
        logger.warning("%s: the harness's rule could not be checked", SAID, exc_info=True)
        return []


# --- the pass --------------------------------------------------------------------------------------------------------

def disagreements(
    specification: Any, advice: dict[str, list[str]] | None = None, kept: Callable[[str], bool] | None = None,
    the_rule_holds: bool = True,
) -> list[Disagreement]:
    """The values the specification's sections repeat differently, found mechanically. Never raises.

    `kept` says whether a path is a file the harness keeps (`app.stacks.contract.owned_by_the_harness`).
    `the_rule_holds`: False where the brief gives a result for a blank input, so no line is held to the harness's rule
    on required values (LF.2295).
    """
    try:
        sections = _sections(specification)
        found = [
            # The harness's rule first: it is never one of those cut at `MOST_DISAGREEMENTS`.
            *(_harness_rule_disagreements(sections, _record_lines(specification)) if the_rule_holds else []),
            *_route_disagreements(sections), *_file_disagreements(sections, kept or (lambda path: False)),
            *_start_disagreements(sections),
            *_limit_disagreements(sections), *_advice_disagreements(sections, advice),
        ]
    except Exception:  # noqa: BLE001 - nothing found is the draft as it was
        logger.warning("%s: the sections could not be compared", SAID, exc_info=True)
        return []
    for entry in found:
        most = MOST_HARNESS_RULE_LINES if entry.kind == "harness rule" else MOST_LINES
        entry.lines = list(dict.fromkeys(entry.lines))[:most]
    return found[:MOST_DISAGREEMENTS]


def _limit(entry: Disagreement) -> int:
    return HARNESS_RULE_LINE_LIMIT if entry.kind == "harness rule" else LINE_LIMIT


#: Said when the lines still breaking the harness's rule after the first rewrite are asked for once more.
LEFT_UNCHANGED = ("These lines were left unchanged by the first rewrite, and each still accepts a value of only "
                  "whitespace that the product requires: rewrite every one of them, leaving none out.")


def settle_request(found: list[Disagreement], context: str = "", again: bool = False) -> str:
    """What the one call is asked: only the lines that disagree, and how to answer. `again`: the lines still breaking
    the harness's rule after the first rewrite."""
    listed = []
    for number, entry in enumerate(found, start=1):
        listed.append(f"{number}. {entry.kind}, {entry.subject}: {entry.why}.")
        listed.extend(f"   - `{section}`: {line[:_limit(entry)]}" for section, line in entry.lines)
    return "\n\n".join(part for part in (
        LEFT_UNCHANGED if again else "",
        "These lines of a software product's technical specification were written in separate parts and say "
        "different things about the same value or behaviour. For each numbered disagreement, decide which the "
        "specification means - the brief and the API contracts first - and rewrite only the lines that must change "
        "to agree with it. A line that is already right is left out of your reply. An advice item that was "
        "declined is not specified anywhere else; one that is needed is recorded as adopted instead.",
        ("A disagreement of kind \"harness rule\" is decided by that rule, not by the brief or by the other lines: "
         "rewrite each line it names so the value of only whitespace is refused with the same status and message as "
         "a missing or empty value, and nothing is stored or changed. A line recording an advice item's decision "
         "keeps its id, its decision and its other words; only what it says about that value changes, to say a "
         "value of only whitespace is refused as a missing one."
         if any(entry.kind == "harness rule" for entry in found) else ""),
        (context or "").strip()[:20_000],
        "--- The lines that disagree ---\n" + "\n".join(listed),
        'Reply with one JSON object and nothing else: {"lines": [{"section": "<section name>", "old": "<the line '
        'exactly as given above, without its section name>", "new": "<the line rewritten>"}]}. Inside a string, '
        'write each double quote as \\".',
    ) if part)


#: One rewrite of a reply whose JSON does not parse - a line quoting JSON with its double quotes left bare, as one
#: model answered: each item is read between its keys, in the order the request gives them.
_SALVAGED_ITEM = re.compile(
    r'"section"\s*:\s*"(?P<section>[^"]*)"\s*,\s*"old"\s*:\s*"(?P<old>.*?)"\s*,\s*"new"\s*:\s*"(?P<new>.*?)"\s*\}'
    r'\s*(?=,\s*\{|\]|$)', re.S)


def _unescaped(text: str) -> str:
    try:
        return json.loads(f'"{text}"', strict=False)
    except ValueError:
        return re.sub(r"\\(u[0-9a-fA-F]{4}|.)", lambda found: (
            chr(int(found.group(1)[1:], 16)) if len(found.group(1)) == 5
            else {"n": "\n", "t": "\t"}.get(found.group(1), found.group(1))), text)


def _rewrites(reply: Any) -> list[dict[str, str]]:
    from app.graph.specification_parts import _the_object_in, reply_text

    found = _the_object_in(reply) or {}
    items = [item for item in found.get("lines") or [] if isinstance(item, dict)]
    if items:
        return items
    try:
        text = reply_text(reply)
    except Exception:  # noqa: BLE001 - nothing to read
        return []
    return [{key: _unescaped(match.group(key)) for key in ("section", "old", "new")}
            for match in _SALVAGED_ITEM.finditer(text or "")]


def _normal(text: str) -> str:
    return " ".join(str(text or "").split())


def settled(
    specification: Any, model: Any, context: str = "", advice: dict[str, list[str]] | None = None,
    kept: Callable[[str], bool] | None = None, only_the_harness_rule: bool = False, brief: str = "",
) -> Any:
    """`specification` with the lines that disagree rewritten by one call, every other line as it was.

    `model` may be a function that builds it, called only when something disagrees. Unchanged when nothing
    disagrees, there is no model, or the call fails or answers nothing usable. With `only_the_harness_rule` (a
    revision, whose sections the review has already compared) only the lines breaking the harness's rule on required
    values are settled. Lines breaking that rule are those the pattern finds and those one reading call names
    (`specification_meaning.accepting_blank_values`, made only when some statement speaks of whitespace). A rewrite
    that still breaks that rule is not taken. Lines still breaking it after the call are asked for once more, alone;
    a line the reading call named or the pattern still finds after that - or after a call that failed - keeps its
    words and is followed by the rule for its field (`rule_stated_for`), so none reaches the build as it was (LF.2096).
    Where `brief` gives a result for a blank input (`blank_results_the_brief_gives`), the brief is the standard: no line
    is held to that rule, read for it or kept from a rewrite by it, and a revision is left as it was (LF.2295).
    Never raises.
    """
    the_rule_holds = not blank_results_the_brief_gives(brief)
    if only_the_harness_rule and not the_rule_holds:
        return specification
    if only_the_harness_rule:
        found = _capped(harness_rule_disagreements(specification))
    else:
        found = disagreements(specification, advice, kept, the_rule_holds=the_rule_holds)
    if not hasattr(specification, "model_dump"):
        return specification
    from app.graph.specification_meaning import (
        FEWEST_CHARACTERS, accepting_blank_values, contradictions, speaks_of_blank_values, statements,
    )

    long_enough = not only_the_harness_rule and (
        sum(len(line) for _, line in statements(specification)) >= FEWEST_CHARACTERS)
    # The harness's rule read by the model, the pattern above being only its first filter (LF.2092 follow-up 3): only
    # when the pattern found a line or some statement speaks of whitespace, blanks, spaces or trimming.
    audited = the_rule_holds and (
        any(entry.kind == "harness rule" for entry in found) or speaks_of_blank_values(specification))
    if not found and not long_enough and not audited:
        return specification
    if callable(model) and not hasattr(model, "invoke"):
        model = model()  # built only when there is something to settle or to read
    if model is None:
        return specification
    # Statements that disagree in different words, which no value comparison finds (PA.7, the rest).
    if long_enough:
        found = [*found, *contradictions(specification, model, context, known=found)]
    read_for_the_rule = accepting_blank_values(specification, model, known=found) if audited else []
    found = [*read_for_the_rule, *found]
    if not found:
        return specification
    logger.info("%s: %d disagreement(s) between sections: %s", SAID, len(found),
                "; ".join(f"{entry.kind} {entry.subject}" for entry in found))
    rewrites = _asked(model, settle_request(found, context))
    every_line = [*(line for lines in _sections(specification).values() for line in lines),
                  *(line for _, line in _record_lines(specification))]
    optional, refused = optional_fields(every_line), fields_refused_when_blank(every_line)
    settled_so_far, changed = specification, 0
    if not the_rule_holds:
        if rewrites is None:
            return specification
        settled_so_far, changed = _applied(specification, rewrites, found, optional, refused, the_rule_holds=False)
        if changed:
            logger.info("%s: %d line(s) rewritten to agree", SAID, changed)
        return settled_so_far if changed else specification
    if rewrites is not None:
        settled_so_far, changed = _applied(specification, rewrites, found, optional, refused)
        # A line still breaking the harness's rule is asked for once more, alone (measured: a reply rewrote some of
        # the lines it was shown and left the rest, and the locked criteria were written from those). Never a third
        # time.
        left = [*_still_there(read_for_the_rule, settled_so_far),
                *_capped(harness_rule_disagreements(settled_so_far))]
        if left:
            logger.info("%s: %d line(s) still accept a required value of only whitespace, asked once more", SAID,
                        sum(len(entry.lines) for entry in left))
            again = _asked(model, settle_request(left, context, again=True))
            if again:
                settled_so_far, more = _applied(settled_so_far, again, left, optional, refused)
                changed += more
    # The last resort (LF.2096): a line the rewrites left breaking the harness's rule - one the reading call named or
    # the pattern still finds, in any section, those the revision did not touch included - never reaches the build
    # as it was. Measured: a decision record whose whole point was accepting the value, a step of the build order and
    # a test row kept saying so through three settles, the build followed them, and the hidden edge was lost.
    left = [*_still_there(read_for_the_rule, settled_so_far), *harness_rule_disagreements(settled_so_far)]
    if left:
        settled_so_far, stated = _with_the_rule_stated(settled_so_far, left)
        changed += stated
        if stated:
            logger.info("%s: %d line(s) the rewrites left accepting a required value of only whitespace were given "
                        "the harness's rule: %s", SAID, stated, "; ".join(entry.subject for entry in left))
    if rewrites is None and not changed:
        return specification  # the draft goes to its review as it was
    if not changed:
        logger.info("%s: the call rewrote no line that disagreed", SAID)
        return specification
    logger.info("%s: %d line(s) rewritten to agree", SAID, changed)
    return settled_so_far


def _still_there(found: list[Disagreement], specification: Any) -> list[Disagreement]:
    """The disagreements in `found` with only their lines `specification` still holds unchanged."""
    if not found:
        return []
    present = {(section, _normal(line)) for section, lines in _sections(specification).items() for line in lines}
    present |= {(section, _normal(line)) for section, line in _record_lines(specification)}
    left = []
    for entry in found:
        lines = [(section, line) for section, line in entry.lines if (section, _normal(line)) in present]
        if lines:
            left.append(Disagreement(entry.kind, entry.subject, entry.why, lines))
    return left


def rule_stated_for(field_name: str) -> str:
    """The statement the last resort puts after a line still breaking the harness's rule, for `field_name` ("" when
    the line names none). The check reads it as a refusal, so the line is not found again."""
    subject = field_name or "required value"
    return (f"Harness rule, overriding whatever this line says otherwise: a whitespace-only {subject} (empty once "
            f"trimmed) is refused exactly as a missing {subject} is, with the same status and message, and nothing "
            "is stored or changed.")


def _the_field_of(line: str, counted: dict[str, int], text: str) -> str:
    """The field a line accepts a value of only whitespace for: of the fields it names so, the one the specification's
    lines name so most often (`counted`), then the one its `text` mentions most ("over" of "whitespace-only or
    over-long titles" is no field); else the most often named one the line mentions; "" when none."""
    def weight(name: str) -> tuple[int, int]:
        return counted.get(name, 0), len(re.findall(rf"\b{re.escape(name)}s?\b", text, re.I))

    named = [_a_field(match.group(1)) for match in _RULE_SUBJECT.finditer(line)]
    named = [name for name in dict.fromkeys([*named, *_blank_fields(line), *_untrimmed_fields(line)]) if name]
    if named:
        return max(named, key=weight)
    mentioned = [name for name in counted if re.search(rf"\b{re.escape(name)}s?\b", line, re.I)]
    return max(mentioned, key=weight) if mentioned else ""


def _with_the_rule_stated(specification: Any, left: list[Disagreement]) -> tuple[Any, int]:
    """`specification` with each line of `left` followed by the harness's rule for its field, and how many lines
    were. The rest of the line is kept: a step of the build order or a test row says more than the one value, and a
    decision record's other choices stand. Never raises."""
    try:
        every_line = [*(line for lines in _sections(specification).values() for line in lines),
                      *(line for _, line in _record_lines(specification))]
        counted: dict[str, int] = {}
        for line in every_line:
            for statement in _statements(line):
                for name in [*_blank_fields(statement), *_untrimmed_fields(statement)]:
                    counted[name] = counted.get(name, 0) + 1
        text = "\n".join(every_line)
        data = specification.model_dump()
        changed = 0
        for section, line in dict.fromkeys(line for entry in left for line in entry.lines):
            whole = _normal(line)
            stated = rule_stated_for(_the_field_of(whole, counted, text))
            if stated in whole:
                continue
            data[section], count = _with_the_line_rewritten(data.get(section), whole, f"{whole} {stated}")
            changed += count
        if not changed:
            return specification, 0
        return type(specification).model_validate(data), changed
    except Exception as error:  # noqa: BLE001 - the specification as it was
        logger.info("%s: the harness's rule could not be stated on the lines left: %s", SAID, str(error)[:200])
        return specification, 0


def _capped(found: list[Disagreement]) -> list[Disagreement]:
    for entry in found:
        entry.lines = list(dict.fromkeys(entry.lines))[:MOST_HARNESS_RULE_LINES]
    return found


def _asked(model: Any, request: str) -> list[dict[str, str]] | None:
    """The rewrites one settle call answers; None when the call fails."""
    try:
        from langchain_core.messages import HumanMessage, SystemMessage

        from app.agents.thinking import without_reasoning
        from app.observability.direct_calls import config_for_this_run

        reply = without_reasoning(model).invoke([
            SystemMessage(content="You make the sections of a software technical specification agree."),
            HumanMessage(content=request),
        ], **config_for_this_run("principal_architect"))
        return _rewrites(reply)
    except Exception as error:  # noqa: BLE001 - the draft as it was
        logger.info("%s: the disagreements could not be settled: %s", SAID, str(error)[:200])
        return None


def _applied(
    specification: Any, rewrites: list[dict[str, str]], found: list[Disagreement], optional: frozenset[str],
    refused: frozenset[str], the_rule_holds: bool = True,
) -> tuple[Any, int]:
    """`specification` with each rewrite of a line `found` shows put in, and how many lines changed.

    The line is the one shown: a reply that repeats the "`section`: " it was shown with, or names another section
    for a line shown once, still names it; a line shown cut short keeps the part not shown after its rewrite. A
    rewrite that still accepts a required value of only whitespace is not taken: the line stays as it was."""
    shown: dict[tuple[str, str], str] = {}
    for entry in found:
        for section, line in entry.lines:
            shown[(section, _normal(line[:_limit(entry)]))] = _normal(line)
    data = specification.model_dump()
    changed = 0
    for item in rewrites:
        section, old, new = str(item.get("section") or ""), _normal(item.get("old")), _normal(item.get("new"))
        for prefix in (f"`{section}`:", f"{section}:"):
            old = old[len(prefix):].strip() if old.startswith(prefix) else old
            new = new[len(prefix):].strip() if new.startswith(prefix) else new
        old = old.rstrip(".… ") if old.endswith(("...", "…")) else old
        cut_short_by_the_reply = False
        if (section, old) not in shown:
            named = [key for key in shown if key[1] == old]
            if not named and len(old) >= SHORTEST_QUOTED_START:
                # The reply quoted only the start of the line, and rewrote all of it.
                named = [key for key in shown if key[1].startswith(old)]
                cut_short_by_the_reply = True
            if len(named) != 1:
                continue
            section, old = named[0]
        whole = shown[(section, old)]
        if not new or new == old:
            continue
        if whole != old and whole.startswith(old) and not cut_short_by_the_reply:
            new = _normal(new + whole[len(old):])  # shown cut short here: the part not shown is kept
        if the_rule_holds and accepts_a_blank_required_value(new, optional, refused):
            logger.info("%s: a rewrite still accepts a required value of only whitespace, not taken: %s", SAID,
                        new[:200])
            continue
        data[section], count = _with_the_line_rewritten(data.get(section), whole, new)
        changed += count
    if not changed:
        return specification, 0
    try:
        return type(specification).model_validate(data), changed
    except Exception as error:  # noqa: BLE001 - the draft as it was
        logger.info("%s: the settled lines could not be joined: %s", SAID, str(error)[:200])
        return specification, 0


def _with_the_line_rewritten(value: Any, old: str, new: str) -> tuple[Any, int]:
    """`value` - a section's text or list, or a decision record - with each line that reads `old` (spacing aside)
    reading `new`, and how many were."""
    if isinstance(value, str):
        if old not in _normal(value):
            return value, 0
        if _normal(value) == old:
            return new, 1
        lines = value.splitlines()
        rewritten = [new if _normal(line) == old else line for line in lines]
        return "\n".join(rewritten), sum(1 for one, other in zip(lines, rewritten) if one != other) or 0
    if isinstance(value, list):
        total = 0
        for index, item in enumerate(value):
            value[index], count = _with_the_line_rewritten(item, old, new)
            total += count
        return value, total
    if isinstance(value, dict):
        total = 0
        for key in list(value):
            value[key], count = _with_the_line_rewritten(value[key], old, new)
            total += count
        return value, total
    return value, 0


__all__ = ["HARNESS_RULE", "HELD_TO_THE_RULE", "Disagreement", "SAID", "accepts_a_blank_required_value",
           "asks_to_accept_a_blank_value", "blank_results_the_brief_gives", "disagreements",
           "harness_rule_disagreements", "optional_fields", "the_brief",
           "refuses_a_blank_value", "review_held_to_the_harness_rule", "rule_stated_for", "settle_request", "settled",
           "values_the_brief_requires"]
