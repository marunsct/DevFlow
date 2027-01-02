"""A brief past the measured envelope built as several small products, each on the last (behind
`MEDIUM_BRIEF_AS_CHAINED_PARTS`, off until measured; deep review of the failed medium run, 2026-12-09, item 7).

Measured: the small route passes nearly every scored run, and a red brief (`run_fit`) none, after one to two days
each. So, with the switch on, a red brief is cut at intake into part briefs (`most_parts`: as many as its size
needs), each inside the green envelope, and each is built as an ordinary small run with its own suite and release. A later part starts from the
previous part's delivered product (a run seeded from a run, `server.change_request_runs`), so the previous product's
green tests are held as its regression baseline when its own suite is locked (`acceptance.regression_contract`).

The cut is a model call, so it is checked mechanically and refused on any doubt (`refusal`): two parts or more, none
empty, each but the last naming the interface it freezes for the next, each part's brief green by the fit check but
for the structure the whole brief has too (`holds`, `run_fit.STRUCTURAL`: every part shares it, each built on the
product before it), and together the parts carry every statement of the brief (`run_fit.statements_in`). Refused, the
brief runs as before, whole, with its notice and budget.

The plan of the parts travels with the runs in `PLAN_FILE`: which run built which part and how it ended (`settle`), and
what the next part's start request is (`next_part`), which the runner sends, once, when a part is delivered
(`server.chained_part_runs`); each part's run is named after its part (`name_of`). The handover page lists every part and whether it was delivered
(`said`), so a chain that stops part way says which parts the person has and which they do not.

Each part is built on a green base (combined plan 2026-12-22, item 8; the medium runs had sprints accepted with sign-up
itself deferred and nothing later built on green). A run building a part accepts no sprint with a criterion deferred that
the interface it hands on names: its escalation plans the stuck sprint again, once, and then stops, rather than defer and
go on (`builds_a_part`, `graph.escalation`).

A part that is not the last goes on by measurement, not by its release's verdict (LF.2591, `graph.part_ending`): the
product starts, and the tests of the interface it hands on and of the earlier parts pass. What its release found and what
it left open go into the next part's brief (`graph.part_briefs`), and the verdict is given on the last part, about the
whole product (`graph.whole_product`). With `CHAIN_GOES_ON_FROM_A_NEARLY_DONE_PART` on, a part all but a few of whose
tests pass after that re-plan goes on with an interface criterion open too (M2.26). A part that fails is built once more
from the product before it, with why (LF.2593, `MOST_RETRIES`); failed twice, the chain ends there and says so.

Each part's budget is its own measured fit's: green as cut, scaled by its plan's sprints when the plan grows past that,
on the confirmation the person gave the whole brief, which every part carries (`server.chained_part_runs`).
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from app.graph import part_briefs, part_ending, part_lists, undelivered
from app.observability.degraded import degraded
from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

#: `MEDIUM_BRIEF_AS_CHAINED_PARTS` is off in code like every switch; the compose file says whether it is deployed on.
ON_BY_DEFAULT = False
#: The fewest parts a cut may make - one part is no cut - and the most for a brief of any size; a brief that needs more
#: to keep each part inside the green band may have more (`most_parts`).
LEAST_PARTS = 2
MOST_PARTS = 3
#: How many times a part that failed is built again.
MOST_RETRIES = 1
#: Where the plan of the parts is kept in a part's workspace.
PLAN_FILE = ".harness/chained-parts.json"
#: The transcript record of a cut made or refused, and the words of a cut made (the switch's firing signal).
RECORD_KIND = "chained_parts"
CUT_SAID = "the brief past the measured envelope was cut into parts, each built as a small product on the last"

#: Why a part released with criteria deferred is held: what its plan entry says after the deferred criteria.
HELD_SAID = ("deferred, and the next part is built on the interface this part hands on, which they name, so this part "
             "is not delivered while any of them is deferred")
#: Why a stuck sprint of a part is planned again rather than deferred: the lead's re-plan request carries it.
NO_DEFERRAL_SAID = ("this product is one part of a brief built in parts, and the next part is built on the interface it "
                    "hands on, so no criterion that interface names is deferred: each part hands on a green interface")
#: What a part's stated cuts are called in its plan entry and on the handover page.
CUTS_SAID = "stated cuts"

#: How a part ended.
DELIVERED = "delivered"
#: A part the next one is built on, whose release found something or that leaves a criterion open: both are carried on.
CARRIED_ON = "built, with what is open carried into the next part"
PARTIAL = "partial delivery"
NOT_DELIVERED = "not delivered"
NOT_STARTED = "not started"
NOT_FINISHED = "not finished"

#: What the model is asked: the brief follows it.
CUT_PROMPT = """\
This brief is larger than what has been measured to build well in one run. Cut it into {how_many} smaller briefs,
in the order they are built. Each later part is built on the finished product of the part before it, so the first part
is the foundation the others need (for example: the service and its stored records; then the page a person uses over
that service; then reports and packaging).

Rules for the cut:
- Copy every sentence and every list line of the brief, word for word, into exactly one part. Leave nothing out and add
  no new behaviour.
- Each part must be small on its own: at most about 20 numbered acceptance criteria and at most two sprints of work.
- Each part except the last names, in "freezes", the interface it hands to the next part, exactly as the brief states
  it: the routes with their methods, the request and reply shapes, the command or module names. The next part keeps
  that interface unchanged.
- A part that creates records also has the route that lists them, even when the brief's line for that list names
  filters or a search too: a part that cannot list what it stores cannot show that it stored it.
- Give each part a short title.

Reply with one JSON object and nothing else:
{"parts": [{"title": "...", "text": "the part's brief, in the brief's own words", "freezes": "..."}]}

The brief:
"""
#: What follows the brief when a first cut did not hold (M2.7).
CUT_AGAIN = """
An earlier cut of this brief was not taken: {why}.
Cut it again, by the same rules, so that this is put right and everything that held still holds.
"""


@dataclass(frozen=True)
class Part:
    """One part of a cut brief: its title, its brief in the brief's words, and the interface it freezes for the next."""

    title: str
    text: str
    freezes: str = ""


@dataclass(frozen=True)
class Cut:
    """The parts of a cut brief, in build order, or none and why the cut was refused. `refused` is why each attempt that
    was not taken was not, in order."""

    parts: tuple[Part, ...] = ()
    why_not: str = ""
    refused: tuple[str, ...] = ()


def most_parts(fit: dict[str, Any] | None) -> int:
    """The most parts a brief of this fit may be cut into: as many as its criteria (or, in prose, its statements) fill
    at the green band's size, and one more, since no cut fills every part; never fewer than `MOST_PARTS`. Fixed at
    three, a brief of 64 criteria could not be cut at all: three parts of 21 hold 63 (LF.2595). Pure."""
    from app.graph import run_fit

    measures = (fit or {}).get("measures") or {}
    size = measures.get("criteria") if isinstance(measures.get("criteria"), int) else measures.get("statements")
    holds_most = run_fit.ENVELOPE[0].most_criteria or 1
    return max(MOST_PARTS, -(-int(size or 0) // holds_most) + 1)


def goes_on(outcome: Any) -> bool:
    """Whether a part that ended so is one the next part is built on."""
    return outcome in (DELIVERED, CARRIED_ON)


def enabled() -> bool:
    return is_on("MEDIUM_BRIEF_AS_CHAINED_PARTS", ON_BY_DEFAULT)


#: A route path in an interface or a criterion: a slash, then a path (its parameters compared as one), never a slash
#: inside a word ("and/or", "401/403", "GET/PATCH").
_A_PATH = re.compile(r"(?<![\w/.])/[A-Za-z0-9_{}:.\-]*[A-Za-z0-9_}]")
_A_PARAMETER = re.compile(r"\{[^}/]*\}|:[A-Za-z_]\w*")
#: A name an interface lists: in backticks or double quotes, or a word joined by an underscore.
_A_QUOTED = re.compile(r"`([^`]+)`|\"([A-Za-z_][\w.\-]*)\"")
_AN_UNDERSCORED = re.compile(r"\b[A-Za-z]\w*_\w+\b")


def _paths_in(text: str) -> set[str]:
    return {_A_PARAMETER.sub("{}", found.rstrip(".:")).lower() for found in _A_PATH.findall(text or "")
            if len(found.rstrip(".:")) > 1}


def _names_in(text: str) -> set[str]:
    names = {" ".join((quoted or plain).split()).lower() for quoted, plain in _A_QUOTED.findall(text or "")}
    names |= {found.lower() for found in _AN_UNDERSCORED.findall(text or "")}
    return {name for name in names if len(name) >= 3 and "/" not in name}


def bound_to_the_interface(freezes: str, criteria: Any) -> list[str]:
    """The ids of `criteria` (each with `id` and `text`) the interface `freezes` depends on, in their order: a criterion
    is bound when its text names a route path or a name (a field, command or module, in backticks or quotes, or joined
    by an underscore) the interface lists. Matched on words, not meaning, so it errs toward bound: a criterion naming
    a listed field is bound even when it only mentions it. None without an interface (the last part). Pure."""
    paths, names = _paths_in(freezes), _names_in(freezes)
    if not paths and not names:
        return []
    bound: list[str] = []
    for criterion in criteria or []:
        text = str(getattr(criterion, "text", "") or "")
        said = " ".join(text.split()).lower()
        if (_paths_in(text) & paths
                or any(re.search(rf"(?<![\w/]){re.escape(name)}(?![\w/])", said) for name in names)):
            bound.append(str(getattr(criterion, "id", "")))
    return bound


def _freezes_of(chained: Any) -> str:
    try:
        index = int(chained.get("this_part"))
        return str((chained.get("parts") or [])[index].get("freezes") or "")
    except Exception:  # noqa: BLE001 - no interface read is none
        return ""


def must_not_defer(state: Any, ids: list[str]) -> list[str]:
    """Which of `ids` a run building a part may not defer, with the switch on: those the interface it hands to the
    next part depends on (`bound_to_the_interface`); any other is deferred under the ordinary rules and is a stated
    cut of the part. [] for any other run. Never raises."""
    try:
        if not builds_a_part(state):
            return []
        from app.acceptance import suite

        root = getattr(state.get("repository"), "root_path", "") or ""
        wanted = set(ids)
        bound = bound_to_the_interface(_freezes_of(state.get("chained_parts")),
                                       [c for c in suite.criteria(root) if c.id in wanted])
        return [item for item in ids if item in set(bound)]
    except Exception as error:  # noqa: BLE001 - held as before: deferring nothing is the safe side
        degraded("chained_parts.must_not_defer", error)
        return list(ids)


def builds_a_part(state: Any) -> bool:
    """Whether this run builds a part of a brief built in parts, with the switch on: then none of its sprints is
    accepted with a criterion the interface it hands on names deferred (`must_not_defer`). Never raises."""
    try:
        chained = state.get("chained_parts") if hasattr(state, "get") else None
        return bool(isinstance(chained, dict) and chained.get("parts") and isinstance(chained.get("this_part"), int)
                    and enabled())
    except Exception as error:  # noqa: BLE001 - the run goes on as a whole run does
        degraded("chained_parts.builds_a_part", error)
        return False


def may_go_on(state: Any) -> bool:
    """Whether a stuck part is nearly done and its chain goes on from it, when it was planned again once already and a
    later part is there to take what is open. Never raises."""
    try:
        if not undelivered.enabled() or not builds_a_part(state):
            return False
        chained = state.get("chained_parts")
        index = int(state.get("current_sprint_index") or 0)
        return (int(chained["this_part"]) + 1 < len(chained["parts"])
                and index in [int(n) for n in state.get("foundation_replanned_sprints") or []]
                and undelivered.nearly_done(_last_result(state["repository"].root_path)))
    except Exception as error:  # noqa: BLE001 - stopped as before
        degraded("chained_parts.may_go_on", error)
        return False


def request_for(brief: str, why: str = "") -> str:
    """What the model is sent to cut `brief`; with `why` an earlier cut was not taken, asked to put that right."""
    from app.graph import run_fit

    most = most_parts(run_fit.at_the_start(brief or ""))
    how_many = "two or three" if most == MOST_PARTS else f"two to {most}"
    return (CUT_PROMPT.replace("{how_many}", how_many) + (brief or "").strip() + "\n"
            + (CUT_AGAIN.format(why=why) if why else ""))


def brief_of(parts: tuple[Part, ...] | list[Part], index: int) -> str:
    """The brief part `index` runs on: its own text and, after the first, the previous part's product it starts from
    and the interface that product freezes."""
    part = parts[index]
    lines = [f"# {part.title}", "", part.text.strip(), ""]
    if index > 0:
        before = parts[index - 1]
        lines += ["## Built on the previous part", "",
                  f"This product starts from the delivered product of the previous part ({before.title}). Everything "
                  "that product already does keeps working, and its own tests keep passing. A test of it that states "
                  "a whole this part adds to (a list, a count, a version) is brought up to date in the same change "
                  "that adds to it, with its other checks as they are; no other test of it changes. Its "
                  f"interface stays exactly as it is: {' '.join(before.freezes.split())}", ""]
        # Handed only the last part's interface, a third part was never told the first one's stands too (LF.2595).
        earlier = [f"- {each.title}: {' '.join(each.freezes.split())}" for each in parts[:index - 1] if each.freezes.strip()]
        if earlier:
            lines += ["So does what the parts before that one hand on:", "", *earlier, ""]
    return "\n".join(lines)


_A_LIST_MARKER = re.compile(r"^\s*(?:[-*+]|\d+[.)]|\|)\s*")


def _plain(text: str) -> str:
    """Text compared for coverage: lower case, one space between words, no list marker or end punctuation."""
    said = " ".join(_A_LIST_MARKER.sub("", text or "").split()).lower()
    return said.rstrip(" .;:|")


_A_HEADING_LINE = re.compile(r"^\s*#{1,6}\s")


def in_the_brief_s_sections(brief: str, text: str) -> str:
    """A part's text with each line it took from the brief under the heading that line has in the brief, where the part
    left that heading out: a cut that carries the brief's interface lines without their "Interface" heading leaves a
    part that reads as having no interface, so the fit check finds every route the run's guess and refuses the cut,
    and the part's run is handed lines no section names (LF.2454). Lines the brief does not have, and lines already
    under their heading, are as they were. Pure."""
    heading_of: dict[str, str] = {}
    current = ""
    for line in (brief or "").splitlines():
        if _A_HEADING_LINE.match(line):
            current = line.strip()
            continue
        said = _plain(line)
        if said and current:
            heading_of.setdefault(said, current)
    out: list[str] = []
    current = ""
    for line in (text or "").splitlines():
        if _A_HEADING_LINE.match(line):
            current = line.strip()
            out.append(line)
            continue
        wanted = heading_of.get(_plain(line))
        if wanted and _plain(wanted) != _plain(current):
            if out and out[-1].strip():
                out.append("")
            out += [wanted, ""]
            current = wanted
        out.append(line)
    return "\n".join(out)


def uncovered(brief: str, parts: tuple[Part, ...] | list[Part]) -> list[str]:
    """The brief's statements no part carries, in the brief's order. Pure."""
    from app.graph.run_fit import statements_in

    carried = " ".join(" ".join(part.text.split()).lower() for part in parts)
    return [said for said in statements_in(brief) if _plain(said) and _plain(said) not in carried]


def own_text(part: Part) -> str:
    """What a part adds, as the fit check measures it: its title and its own text, not the interface it is handed."""
    return f"# {part.title}\n\n{part.text}"


def holds(fit: dict[str, Any], structure: dict[str, Any]) -> str:
    """How a part's fit fails the cut, or "" when it holds: green by the fit check, or green but for the structure the
    whole brief has too (`structure`, `run_fit.structure_of` the brief's fit) with its size measured. Every part of a
    brief shares that structure - a later part is built on the product before it, its database server, its page with
    its service and accounts - so the first part, which keeps the page and the accounts, could never be green (LF.2446).
    Pure."""
    from app.graph import run_fit

    fit = fit or {}
    if fit.get("verdict") == run_fit.GREEN:
        return ""
    left = run_fit.but_for_the_structure(fit, structure)
    measured = bool(left.get("size")) and left.get("size") != run_fit.SIZE_NOT_MEASURED
    if left.get("excused") and left.get("verdict") == run_fit.GREEN and measured:
        return ""
    why = "; ".join(left.get("reasons") or []) or str(left.get("size") or "not measured")
    shared = "; ".join(left.get("excused") or [])
    return (f"{fit.get('verdict') or 'not measured'} by the fit check ({why})"
            + (f", besides what the whole brief has ({shared})" if shared else ""))


def refusal(brief: str, parts: tuple[Part, ...] | list[Part], *, fit_of: Callable[[str], dict[str, Any]] | None = None
            ) -> str:
    """Why this cut is not taken, or "" when it holds: from two parts to `most_parts` of the brief's size, none empty, each but the last naming the
    interface it freezes, each part green by the fit check on what it adds (its own text) but for the structure the
    whole brief has too (`holds`), and every statement of the brief in a part. `fit_of` is the fit check, the run's own
    (`run_fit.at_the_start`) unless given."""
    from app.graph import run_fit

    fit_of = fit_of or run_fit.at_the_start
    if len(parts) < LEAST_PARTS:
        return f"{len(parts)} part(s): the brief was not cut"
    if len(parts) > MOST_PARTS and len(parts) > (most := most_parts(fit_of(brief))):
        return f"{len(parts)} parts, past the {most} a cut of this brief may make"
    for number, part in enumerate(parts, start=1):
        if not part.title.strip() or not part.text.strip():
            return f"part {number} is empty"
        if number < len(parts) and not part.freezes.strip():
            return f"part {number} names no interface for the part after it"
    # Each part is measured on what it adds: the interface it is handed is built and held already.
    structure: dict[str, Any] | None = None
    for number, part in enumerate(parts, start=1):
        fit = fit_of(own_text(part)) or {}
        if fit.get("verdict") != run_fit.GREEN:
            if structure is None:
                structure = run_fit.structure_of(fit_of(brief) or {})
            why = holds(fit, structure)
            if why:
                return f"part {number} is {why}"
    missing = uncovered(brief, parts)
    if missing:
        return f"{len(missing)} statement(s) of the brief are in no part, the first: {missing[0][:120]}"
    return ""


def parts_in(reply: str) -> list[Part] | None:
    """The parts a reply names, or None when it holds no JSON object with a list of parts. Pure."""
    text = reply or ""
    decoder = json.JSONDecoder()
    for start in [m.start() for m in re.finditer(r"\{", text)]:
        try:
            found, _ = decoder.raw_decode(text, start)
        except ValueError:
            continue
        if isinstance(found, dict) and isinstance(found.get("parts"), list):
            parts = []
            for entry in found["parts"]:
                if not isinstance(entry, dict):
                    return None
                parts.append(Part(title=str(entry.get("title") or "").strip(), text=str(entry.get("text") or ""),
                                  freezes=str(entry.get("freezes") or "").strip()))
            return parts
    return None


#: How many times the cut is asked: a second time with why the first was not taken.
ATTEMPTS = 2


def cut(brief: str, ask: Callable[[str], str], *, fit_of: Callable[[str], dict[str, Any]] | None = None) -> Cut:
    """The brief cut into parts by the model `ask` (a prompt in, its reply out), or no cut and why. Never raises: a
    failed call, a reply that cannot be read or a cut that does not hold is no cut.

    Asked again once, with why the first cut was not taken: measured, one cut in three was refused for one part a few
    criteria too large, and the brief was built whole (M2.7). A cut whose one fault is records listed in a later part
    than their create (`part_lists`, M2.11) holds otherwise: it is taken when the second is no better."""
    refused: list[str] = []
    holds_but_for_a_list: Cut | None = None
    for _attempt in range(ATTEMPTS):
        done = _cut_once(brief, ask, refused[-1] if refused else "", fit_of)
        late = part_lists.refusal([part.text for part in done.parts])
        if done.parts and not late:
            return replace(done, refused=tuple(refused))
        if done.parts and holds_but_for_a_list is None:
            holds_but_for_a_list = done
        refused.append(done.why_not or late)
    if holds_but_for_a_list is not None:
        return replace(holds_but_for_a_list, refused=tuple(refused))
    return Cut(why_not=refused[-1], refused=tuple(refused))


def _cut_once(brief: str, ask: Callable[[str], str], why: str,
              fit_of: Callable[[str], dict[str, Any]] | None) -> Cut:
    try:
        reply = ask(request_for(brief, why))
    except Exception as error:  # noqa: BLE001 - no cut rather than no run
        degraded("chained_parts.ask", error)
        return Cut(why_not=f"the cut was not answered: {str(error)[:200]}")
    parts = parts_in(str(reply or ""))
    if parts is None:
        return Cut(why_not="the reply named no parts")
    parts = [replace(part, text=in_the_brief_s_sections(brief, part.text)) for part in parts]
    try:
        why = refusal(brief, parts, fit_of=fit_of)
    except Exception as error:  # noqa: BLE001 - a cut that cannot be checked is not taken
        degraded("chained_parts.refusal", error)
        why = f"the cut could not be checked: {str(error)[:200]}"
    return Cut(why_not=why) if why else Cut(parts=tuple(parts))


def asking(model: Any) -> Callable[[str], str]:
    """A prompt-in, reply-out call to `model`, recorded as this run's."""

    def ask(prompt: str) -> str:
        from langchain_core.messages import HumanMessage

        from app.models.reply_text import reply_text
        from app.observability.direct_calls import config_for_this_run

        return reply_text(model.invoke([HumanMessage(content=prompt)], **config_for_this_run("product_manager")))

    return ask


# The plan of the parts, kept in each part's workspace.

def plan_of(parts: tuple[Part, ...] | list[Part], *, run_id: str = "", structure: dict[str, Any] | None = None
            ) -> dict[str, Any]:
    """The plan of a cut: each part with its title, its run's brief, what it adds (`own_text`, as the cut measured it),
    what it freezes, and its run (the first part's is the run that cut it); and the structure the whole brief has
    (`run_fit.structure_of`), which every part shares."""
    return {
        "at": datetime.now(timezone.utc).isoformat(),
        "structure": dict(structure or {}),
        # The run started from the whole brief, whatever runs its first part is built by (`scripts/bench`).
        "first_run": run_id,
        # A plan kept before parts were built again names none, so no chain that ended earlier starts anew.
        "retries": MOST_RETRIES,
        "parts": [{"title": part.title, "freezes": part.freezes, "brief": brief_of(parts, index),
                   "adds": own_text(part), "run_id": run_id if index == 0 else "", "outcome": "", "why": ""}
                  for index, part in enumerate(parts)],
    }


def past_the_envelope(plan: dict[str, Any] | None, index: int) -> str:
    """Why part `index` (from 0) of a plan is past the measured envelope on its own, or "": red by the fit check on
    what it adds, as the cut measured it, the structure the whole brief has left out (LF.2447). Measured on its run's
    brief instead, the interface it is handed counts as its own (a later part naming every route of the part before it
    was red for its routes after a cut that held), and the brief's shared structure made it red. A plan kept before
    either was recorded is measured on the part's brief, as before. Never raises."""
    from app.graph import run_fit

    try:
        parts = list((plan or {}).get("parts") or [])
        part = parts[index] if 0 <= index < len(parts) and isinstance(parts[index], dict) else {}
        fit = run_fit.at_the_start(str(part.get("adds") or part.get("brief") or ""))
        left = run_fit.but_for_the_structure(fit, dict((plan or {}).get("structure") or {}))
        if left.get("verdict") != run_fit.RED:
            return ""
        return "; ".join(left.get("reasons") or []) or "red"
    except Exception as error:  # noqa: BLE001 - the part starts: the cut measured it already
        degraded("chained_parts.past_the_envelope", error)
        return ""


def write(root: str | Path, plan: dict[str, Any]) -> None:
    """Keep the plan in the workspace. Never raises."""
    try:
        path = Path(root) / PLAN_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    except OSError as error:
        degraded("chained_parts.write", error)


def read(root: str | Path) -> dict[str, Any] | None:
    """The plan kept in the workspace, or None when there is none or it cannot be read."""
    try:
        found = json.loads((Path(root) / PLAN_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return found if isinstance(found, dict) and isinstance(found.get("parts"), list) and found["parts"] else None


def part_of(plan: dict[str, Any] | None, run_id: str) -> int | None:
    """The index of the part run `run_id` builds, or None."""
    for index, part in enumerate((plan or {}).get("parts") or []):
        if run_id and isinstance(part, dict) and part.get("run_id") == run_id:
            return index
    return None


def at_intake(state: Any, model: Any, *, run_id: str, root: str | Path,
              ask: Callable[[str], str] | None = None) -> dict[str, Any]:
    """What intake changes for a chained brief, as a state update; {} when nothing changes.

    With the switch off, nothing. A run that is a part of a plan already (its workspace holds the plan and names it)
    runs on its part's brief. Otherwise a red brief is cut once: cut, the run builds the first part (its document, its
    fit and the plan); refused, it runs whole as before, and why is kept so the cut is not asked again. Never raises.
    """
    try:
        if not enabled() or state.get("chained_parts"):
            return {}
        document = state.get("document")
        plan = read(root)
        index = part_of(plan, run_id)
        if plan is not None and index is not None:
            return _on_the_part(state, document, plan, index)
        from app.graph import run_fit

        fit = run_fit.of_the_run(state)
        if fit.get("verdict") != run_fit.RED or document is None:
            return {}
        done = cut(getattr(document, "text", "") or "", ask or asking(model))
        if not done.parts:
            _record(run_id, f"the brief was not cut, so it runs whole: {done.why_not}", parts=0,
                    refused=list(done.refused))
            return {"chained_parts": {"parts": [], "why_not": done.why_not, "refused": list(done.refused)}}
        plan = plan_of(done.parts, run_id=run_id, structure=run_fit.structure_of(fit))
        write(root, plan)
        _name_the_run(run_id, plan, 0)
        _record(run_id, f"{CUT_SAID}: {len(done.parts)} parts ("
                + "; ".join(part.title for part in done.parts) + ")", parts=len(done.parts),
                refused=list(done.refused))
        update = _on_the_part(state, document, plan, 0)
        confirmed = fit.get("confirmed")
        if confirmed and isinstance(update.get("fit"), dict):
            update["fit"] = {**update["fit"], "confirmed": confirmed}
        return update
    except Exception as error:  # noqa: BLE001 - the brief runs whole rather than not at all
        degraded("chained_parts.at_intake", error)
        return {}


def _on_the_part(state: Any, document: Any, plan: dict[str, Any], index: int) -> dict[str, Any]:
    from app.graph import run_fit

    brief = str(plan["parts"][index].get("brief") or "")
    update: dict[str, Any] = {"chained_parts": {**plan, "this_part": index}}
    if document is not None and brief and getattr(document, "text", "") != brief:
        update["document"] = replace(document, text=brief)
        update["fit"] = run_fit.at_the_start(brief)
    return update


def _measured_deferral(why: str) -> bool:
    """Whether a deferral was made because the criterion failed or went unproven by the harness's own measuring (it
    could not be made to pass, its test was judged unpassable, its tests were never written), not because QA judged
    no automated test can check it (a judgement of scope, such as a container file or migrations being required)."""
    from app.acceptance import by_sprint, suite

    return str(why or "").startswith((*suite.DEFERRED_BY_THE_HARNESS, suite.TESTS_NOT_WRITTEN, by_sprint.NEVER_WRITTEN))


def _the_ending(root: str | Path, plan: dict[str, Any], index: int) -> dict[str, Any]:
    """What the workspace's last measurement says of released part `index`: `stops` (why the next part cannot be built
    on it), `held` (the criteria among them the handed-on interface names), `open` (what is unproven after it, what the
    parts before it left open included) and `cuts` (its own unproven criteria, "AC-n: why")."""
    from app.acceptance import suite
    from app.graph.ruled_wrong import is_ruled_wrong

    part = plan["parts"][index]
    result, deferred, criteria = suite.last_result(root) or {}, suite.deferred(root), suite.criteria(root)
    wrong = suite.tests_ruled_wrong(root)

    def ruled(name: str) -> bool:
        return bool(wrong) and is_ruled_wrong(root, name, wrong)

    bound = bound_to_the_interface(str(part.get("freezes") or ""), criteria)
    untestable = [cid for cid, why in deferred.items() if not _measured_deferral(why)]
    before = list(plan["parts"][index - 1].get("open") or []) if index else []
    known = [name for entry in before for name in [*(entry.get("tests") or []), *(entry.get("ruled_wrong") or [])]]
    own = part_ending.open_criteria(result, criteria, deferred, _measured_deferral, ruled, index + 1)
    if result:
        held = part_ending.interface_not_green(result, bound, untestable, ruled)
        unmeasured = part_ending.unmeasured(result)
        broken = part_ending.earlier_tests_broken(result, known, ruled)
    else:  # no measurement to read: the deferrals the interface names, as before, and the release's word for the rest
        held = {cid: f"{cid} {HELD_SAID}" for cid in bound if cid in deferred and cid not in untestable}
        unmeasured, broken = "", []
    other = [*([unmeasured] if unmeasured else []),
             *(["tests of the earlier parts fail: " + "; ".join(broken[:4])
                + (f" and {len(broken) - 4} more" if len(broken) > 4 else "")] if broken else [])]
    if (held and not other and undelivered.enabled() and index + 1 < len(plan["parts"])
            and undelivered.nearly_done(result)):
        held = {}  # All but a few of its tests pass: what is open goes into the next part's brief (M2.26).
    return {"stops": [*other, *held.values()], "held": sorted(held), "measured": bool(result),
            "open": part_ending.still_open(before, result, own),
            "cuts": [f"{entry['id']}: {entry['why'] or undelivered.CARRIED_SAID}" for entry in own
                     if entry["id"] not in held]}


def _may_be_built_again(root: str | Path, plan: dict[str, Any], index: int, *, released: bool, why: str) -> bool:
    """Whether a part that is not gone on from is built once more. Not a last part that was released: its verdict is
    given. Not a run that waits for its person's word, nor a first part built on code only its person can hand over."""
    from app.acceptance.regression_contract import SEEDED_FILE
    from app.graph import run_fit

    part = plan["parts"][index]
    if (len(part.get("tried") or []) >= int(plan.get("retries") or 0) or part.get("retried_as")
            or (released and index == len(plan["parts"]) - 1) or str(why).startswith(run_fit.CONFIRMATION_STOP_SAID)):
        return False
    return index > 0 or not (Path(root) / SEEDED_FILE).is_file()


def settle(root: str | Path, run_id: str, *, delivered: bool, partial: dict[str, Any] | None = None,
           why: str = "", released: bool | None = None, gaps: list[str] | None = None) -> dict[str, Any] | None:
    """Record how run `run_id`'s part ended in the plan in its workspace; the plan, or None when the run is no part of
    one. `released`: the run completed; `delivered`: with no gap that blocks; `gaps`: what its release found.

    A released part that is not the last is judged by its last measurement alone (LF.2591, `graph.part_ending`): gone
    on from, its findings and what it leaves open are kept for the next part; held, a partial delivery that says why.
    The last part, and a part that was not released, end as their run did. Never raises."""
    try:
        plan = read(root)
        index = part_of(plan, run_id)
        if plan is None or index is None:
            return None
        released = delivered if released is None else released
        last = index == len(plan["parts"]) - 1
        ending = _the_ending(root, plan, index) if released else {}
        found = part_ending.findings(gaps or [])
        if released and not last:
            # Without a measurement to read, the release's own verdict decides, as before.
            stops = ending["stops"] or ([why or part_ending.NO_MEASURE] if not ending["measured"] and not delivered else [])
        else:
            stops = [] if delivered else [why]
        if released and stops:
            partial = {**(partial or {}), "deferred": ending["held"]} if ending["held"] else partial
            why = "; ".join(stops)
        carried = [entry for entry in ending.get("open") or [] if not entry.get("untestable")]
        outcome = (CARRIED_ON if not last and (found or carried) else DELIVERED) if not stops \
            else PARTIAL if partial else NOT_DELIVERED
        plan["parts"][index] = {**plan["parts"][index], "outcome": outcome, "cuts": ending.get("cuts") or [],
                                "why": "" if not stops else " ".join(str(why or "").split())[:300],
                                "open": ending.get("open") or [], "findings": found,
                                "again": bool(stops) and _may_be_built_again(root, plan, index, released=released, why=why)}
        write(root, plan)
        return plan
    except Exception as error:  # noqa: BLE001 - the run's end stands without its part's record
        degraded("chained_parts.settle", error)
        return None


def cannot_go_on(plan: dict[str, Any] | None, run_id: str) -> str:
    """The gap of a released part, not the last, that the next part cannot be built on; "" for any other run. Pure."""
    from app.graph.whole_product import the_chain_ends_here

    index = part_of(plan, run_id)
    parts = (plan or {}).get("parts") or []
    if index is None or index == len(parts) - 1 or goes_on(parts[index].get("outcome")):
        return ""
    return the_chain_ends_here(index + 1, len(parts), str(parts[index].get("why") or "was not delivered"))


def _last_result(root: str | Path) -> dict[str, Any]:
    from app.acceptance import suite

    return suite.last_result(root) or {}


#: The most characters of a run's name (the run store keeps 80).
NAME_CHARS = 80


def name_of(plan: dict[str, Any] | None, index: int) -> str:
    """The run name of part `index` (from 0): its title and "(part n of m)", the title shortened so the part number
    is always kept. Pure."""
    parts = list((plan or {}).get("parts") or [])
    part = parts[index] if 0 <= index < len(parts) and isinstance(parts[index], dict) else {}
    which = f" (part {index + 1} of {len(parts)}{', again' if part.get('tried') else ''})"
    title = " ".join(str(part.get("title") or "Part").split())
    return title[:max(NAME_CHARS - len(which), 1)] + which


def _name_the_run(run_id: str, plan: dict[str, Any], index: int) -> None:
    """Name the run that builds part `index` after its part, so its record says which part it is; a name its person
    gave is kept. Never raises."""
    try:
        from app.server.run_store import RunStore

        store = RunStore.shared()
        if run_id and not store.run_names([run_id]).get(run_id):
            store.set_run_name(run_id, name_of(plan, index))
    except Exception as error:  # noqa: BLE001 - the part is built without its name
        degraded("chained_parts.name", error)


def _told(plan: dict[str, Any], index: int, *, again: str = "") -> dict[str, Any]:
    """Part `index`'s plan entry as its run is started: its brief as cut, with what it is told of the parts before it."""
    part = plan["parts"][index]
    as_cut = str(part.get("as_cut") or part.get("brief") or "")
    before = plan["parts"][index - 1] if index else {}
    return {**part, "as_cut": as_cut, "brief": part_briefs.composed(
        as_cut, left_open=before.get("open") or [], found=before.get("findings") or [], again=again)}


def next_part(plan: dict[str, Any] | None) -> dict[str, Any] | None:
    """The start request of the run that carries the chain on, or None: the first part with no run, once every part
    before it is one to build on, or a part that failed, built once more (LF.2593). Its brief, its name, the start body
    that seeds it from the previous part's run (so that product's green tests are held as its baseline; {} for the
    first part, which starts from nothing), and the plan to carry into its workspace (`started`). Pure."""
    parts = list((plan or {}).get("parts") or [])
    for index, part in enumerate(parts):
        again = ""
        if part.get("retried_as"):
            return None
        if part.get("run_id"):
            if goes_on(part.get("outcome")):
                continue
            if not part.get("again"):
                return None
            again = part_briefs.again_said(str(part.get("why") or ""), first=index == 0)
            tried = [*(part.get("tried") or []), {key: part.get(key) for key in ("run_id", "outcome", "why")}]
            kept = {key: value for key, value in part.items() if key not in ("again", "open", "findings", "cuts")}
            parts[index] = {**kept, "run_id": "", "outcome": "", "why": "", "tried": tried}
        elif index == 0:
            return None
        carried = {**(plan or {}), "parts": parts}
        parts[index] = _told(carried, index, again=again)
        return {
            "part": index + 1,
            "of": len(parts),
            "brief": str(parts[index].get("brief") or ""),
            "name": name_of(carried, index),
            "start": {"source": {"type": "run", "run_id": str(parts[index - 1]["run_id"])}} if index else {},
            "again": bool(again),
            "plan": carried,
        }
    return None


def retried(root: str | Path, run_id: str, by: str) -> None:
    """Keep, in the workspace of a part that failed, which run builds it again: resumed and ended later, the failed run
    starts nothing more, so a chain never goes on twice. Never raises."""
    plan = read(root)
    index = part_of(plan, run_id)
    if plan is None or index is None:
        return
    plan["parts"][index] = {**plan["parts"][index], "retried_as": by}
    write(root, plan)


def started(workspace: str | Path, plan: dict[str, Any], part: int, run_id: str) -> None:
    """Carry the plan into the workspace of the run that builds part `part` (counted from 1), naming that run.
    Called after the workspace is seeded: seeding leaves the previous run's `.harness` behind."""
    parts = [dict(entry) for entry in plan.get("parts") or []]
    parts[part - 1] = {**parts[part - 1], "run_id": run_id, "outcome": "", "why": ""}
    write(workspace, {**plan, "parts": parts})


def outcomes(plan: dict[str, Any] | None) -> list[dict[str, str]]:
    """Each part with how it ended: delivered, a partial delivery, not delivered, not finished (its run has not
    ended), or not started (and why). Pure."""
    found: list[dict[str, str]] = []
    stopped_at = 0
    for number, part in enumerate((plan or {}).get("parts") or [], start=1):
        title = str(part.get("title") or f"Part {number}")
        if not part.get("run_id"):
            why = (f"part {stopped_at} was not delivered, and each part is built on the one before it" if stopped_at
                   else "")
            found.append({"part": str(number), "title": title, "outcome": NOT_STARTED, "run_id": "", "why": why})
            continue
        outcome = str(part.get("outcome") or NOT_FINISHED)
        if not goes_on(outcome) and not stopped_at:
            stopped_at = number
        found.append({"part": str(number), "title": title, "outcome": outcome, "run_id": str(part["run_id"]),
                      "why": str(part.get("why") or ""), "again": str(part.get("retried_as") or ""),
                      "tried": "; ".join(f"run {t.get('run_id')}, {t.get('outcome')}: {t.get('why')}"
                                         for t in part.get("tried") or []),
                      "cuts": "; ".join(str(c) for c in part.get("cuts") or [])})
    return found


def said(plan: dict[str, Any] | None) -> list[str]:
    """The handover page's lines on a brief built in parts: how many parts were delivered, and each part with how it
    ended; no lines without a plan."""
    listed = outcomes(plan)
    if not listed:
        return []
    delivered = sum(1 for entry in listed if goes_on(entry["outcome"]))
    stands = next((entry for entry in reversed(listed) if goes_on(entry["outcome"])), None)
    stopped = next((entry for entry in listed if entry["run_id"] and entry["outcome"] in (PARTIAL, NOT_DELIVERED)), None)
    head = (f"The brief was larger than the measured envelope, so it was cut into {len(listed)} parts, each built as "
            f"a small product on the one before it. {delivered} of {len(listed)} parts delivered.")
    if delivered < len(listed):
        head += " The brief as a whole is not delivered: the parts not delivered are not in this product."
        if stopped and stands:
            head += f" The last product that stands is part {stands['part']}'s, of run {stands['run_id']}."
    lines = ["## The brief in parts", "", head, ""]
    for entry in listed:
        run = f" (run {entry['run_id']})" if entry["run_id"] else ""
        why = f": {entry['why']}" if entry["why"] else ""
        cuts = f"; {CUTS_SAID}: {entry['cuts']}" if entry.get("cuts") else ""
        tried = f"; the attempt before it, {entry['tried']}" if entry.get("tried") else ""
        again = f"; built again by run {entry['again']}" if entry.get("again") else ""
        lines.append(f"- Part {entry['part']}, {entry['title']}{run}: {entry['outcome']}{why}{cuts}{tried}{again}")
    return [*lines, ""]


def _record(run_id: str, message: str, **fields: Any) -> None:
    try:
        from app.observability.transcript import record

        record(run_id, "product_manager", RECORD_KIND, message=message, **fields)
    except Exception as error:  # noqa: BLE001 - the decision stands without its record
        degraded("record.chained_parts", error)


__all__ = ["CARRIED_ON", "CUTS_SAID", "CUT_PROMPT", "CUT_SAID", "Cut", "DELIVERED", "HELD_SAID", "LEAST_PARTS", "MOST_PARTS", "MOST_RETRIES", "NOT_DELIVERED",
           "NOT_FINISHED", "NOT_STARTED", "NO_DEFERRAL_SAID", "ON_BY_DEFAULT", "PARTIAL", "PLAN_FILE", "Part",
           "RECORD_KIND", "asking", "at_intake", "bound_to_the_interface", "brief_of", "builds_a_part", "cannot_go_on", "cut", "enabled", "goes_on", "holds", "may_go_on", "most_parts", "must_not_defer", "name_of",
           "next_part", "outcomes", "own_text", "part_of", "parts_in", "past_the_envelope", "plan_of", "read", "refusal",
           "request_for", "retried", "said", "settle", "started", "uncovered", "write"]


declare_switch("MEDIUM_BRIEF_AS_CHAINED_PARTS", "Run scope", signal=CUT_SAID, record=RECORD_KIND,
               review_by="2027-01-15")
