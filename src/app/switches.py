"""On/off switches for features measured before they are trusted (plans MF.4, MF.5).

Each switch is declared in the module that reads it, by one top-level `declare_switch` statement: its name, where it
is (built in, a premium bundle or a group), why it is deployed on, and the text it leaves when it acts. Every registry
is built from those statements, read from the source without importing a module: `BUILT_IN`, `BUNDLES`, `GROUPS` and
`EXPERIMENTS_ON` here, `observability.provenance.SWITCHES` (each run's provenance record and the admin page) and
`observability.switch_firing.SIGNALS` (whether it acted). The compose file holds each operated switch's deployed value.

A feature behind a switch is off in its code: its module's `ON_BY_DEFAULT` says so, and the environment variable of
the switch's name - `on`/`off` - overrides it, as the compose file does for the deployed value.

An administrator can set a switch on the admin page (`/admin`). That setting is
stored with the other runtime settings and beats the environment, in every
process, within the settings cache's few seconds. A switch nobody set follows
the environment as before. Processes read the stored settings only when
`SWITCH_OVERRIDES_FROM_SETTINGS` is on (the compose file turns it on), so a
test or a script outside the services never queries a database for a switch.
"""

from __future__ import annotations

import ast
import contextlib
import io
import logging
import os
import re
import sys
import threading
import tokenize
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

_ON = ("1", "on", "true", "yes")
_OFF = ("0", "off", "false", "no")


def stored(name: str) -> bool | None:
    """The admin page's setting for switch `name`, or None when it has none or settings are not read here."""
    if str(os.environ.get("SWITCH_OVERRIDES_FROM_SETTINGS") or "").strip().lower() not in _ON:
        return None
    try:
        from app.server.runtime_settings import switch_overrides

        return switch_overrides().get(name)
    except Exception:  # noqa: BLE001 - the environment decides when the settings cannot be read
        return None


#: How long a run's own switch settings are trusted before they are read again.
RUN_OVERRIDES_TTL_SECONDS = 30.0
_RUN_OVERRIDES: dict[str, tuple[float, dict[str, bool]]] = {}


def for_the_run(name: str) -> bool | None:
    """The current run's own setting for switch `name`, or None (harness review HR2.E.1).

    Set when the run is started (`loop.sh bench --off NAME`), so two runs on one harness version can be the two arms
    of a measurement with no deploy between them. Read from the run's record by the run this call belongs to - the
    graph's config or the worker task, never the environment - so one run's setting cannot reach another's thread.
    Only where stored settings are read (`SWITCH_OVERRIDES_FROM_SETTINGS`), like the admin page's.
    """
    if str(os.environ.get("SWITCH_OVERRIDES_FROM_SETTINGS") or "").strip().lower() not in _ON:
        return None
    try:
        import time

        from app.models.model_pin import current_run_id

        run = current_run_id()
        if not run:
            return None
        now = time.monotonic()
        hit = _RUN_OVERRIDES.get(run)
        if hit is None or now - hit[0] >= RUN_OVERRIDES_TTL_SECONDS:
            from app.server.run_store import RunStore

            try:
                found = RunStore.shared().switch_overrides(run)
            except Exception:  # noqa: BLE001 - the last known settings, else none
                found = hit[1] if hit is not None else {}
            # A run with none is read again soon: its settings are stored just after it is created, and its first
            # stage must not keep an empty read for the whole TTL.
            hit = (now if found else now - RUN_OVERRIDES_TTL_SECONDS + 2.0, found)
            _RUN_OVERRIDES[run] = hit
        return hit[1].get(name)
    except Exception:  # noqa: BLE001 - the other settings decide when the run's cannot be read
        return None


def from_the_environment(name: str) -> bool | None:
    """The switch's environment variable as on (True) or off (False), or None when unset or not on/off."""
    value = str(os.environ.get(name) or "").strip().lower()
    if value in _ON:
        return True
    if value in _OFF:
        return False
    return None


#: Where a switch is (`declare_switch`'s `place`): a fix for a fault the runs demonstrated, or a saving that changes no
#: outcome, is part of the base product and always on (owner, 2026-10-29: "if it was a bug then it is fixed, no switch
#: for bugs"; 2026-11-05: changes that affect quality are always on, with no switch). Not deployed, listed or recorded
#: as switches; a test may still set the old name's variable to check the code path it replaced.
BUILT = "built in"

#: The premium bundles, one switch each over the base product (owner, 2026-10-29: a free base version, these behind a
#: paid one), in the admin page's order, each with what it holds. A feature follows its bundle; its own old variable is
#: only a test's hook.
BUNDLE_NAMES: dict[str, str] = {
    "PREMIUM_MODEL_TUNING": "the model's reasoning and replies tuned to the model serving the run: per-model guidance, "
                            "reply caps, and thinking switched off where it only burns time",
    "PREMIUM_PROJECT_INTELLIGENCE": "what every stage knows of the project: shared facts, memory, the code graph, "
                                    "lessons from earlier runs",
    "PREMIUM_DEEP_VERIFICATION": "verification beyond the acceptance suite: mutation-guided tests, page scoring, "
                                 "release audits and documents, and the specification's assumptions asked before "
                                 "building",
    "PREMIUM_CHANGE_REQUESTS": "follow-up runs that change a finished product on request",
}

#: The groups of the switches an operator may set beside the bundles, in the admin page's order, each with what it is
#: for (owner, 2026-11-05: only improvements that do not affect quality have a switch, and switches are grouped). A
#: grouped switch that holds moves to `BUILT`; one that hurts is reworked or removed.
GROUP_NAMES: dict[str, str] = {
    "Context and cost": "how much of a long conversation a model is sent: cost and cache, not what the run proves",
    "Efficiency": "fewer calls and shorter stages: time, not what the run proves",
    "Setup scope": "what a stack's setup stage may write (docs/measuring.md M6)",
    "Review gates": "which review findings may send a sprint back (docs/measuring.md M7)",
    "Contract probes": "what the release asks of a green round that no locked test asks",
    "Model profile": "the settings the model's diagnosis measured (DX.6, DX.7); each is also the owner's to set on the "
                     "settings page, which applies either way",
    "Unit test signal": "which of the product's own unit tests may hold a run, and which side a failing one is first "
                        "fixed on",
    "Drafting order": "the order the product's files are first written in: what each is shown of the files it "
                      "depends on",
    "Recurring causes": "how a cause the fixes keep missing is worked",
    "Internet lookups": "what the stages are shown from outside the project; each run's \"Internet lookups\" choice "
                        "sets some of them for that run (`app.internet_lookups`)",
    "Suite disputes": "which locked tests a dispute may still send back past the reclassification cap",
    "Product preview": "a person tries the product from the run page while it is built",
    "Existing projects": "where a changed existing product goes at the end",
    "Co-development": "a person takes the turn on a paused run and hands back with a commit of their own",
    "Interface design": "a page's states named in the specification as lines a test can find",
    "Builder craft": "the craft the builders and advisers are told by the kinds of file they write",
    "Specialist advice": "the specialists' advice sized to the brief",
    "Code graph answers": "the code graph's answers where the model already looks",
    "Fix and reading speed": "where the time of a fix round and a reading stage goes",
    "Run scope": "whether a brief past the measured envelope is stopped before any work (launch plan L3), or built as "
                 "small parts each on the last; the notice and the whole-run budget apply either way",
    "Acceptance criteria": "how the brief's lines become numbered criteria, when a criterion about the whole interface "
                           "is due, and what data the acceptance tests feed",
    "Specification and test size": "how long the specification of a small brief is, and which unit tests are asked "
                                   "for beside the locked suite (Fable review 2026-12-09, S10 and S11)",
    "Release clean-up": "what the release removes that nothing runs, beyond the pack's untouched templates (Fable "
                        "review 2026-12-09, S12)",
}

#: Why most grouped switches deployed on are on (a declaration's `on`).
BUILT_SWITCHES_GO_ON = ("owner 11-17: built switches go on, measured against the scored runs before them; off at once "
                        "if a run it fires in loses a hidden test or takes 1.5x its family's 5-run active minutes "
                        "(docs/measuring.md M15)")
WEB_TOOLS_ON_FOR_EVERY_RUN = ("owner 2026-11-23: web tools on for every run and measured from here, the medium and "
                              "high briefs not counted (docs/measuring.md)")


@dataclass(frozen=True)
class Declaration:
    """One switch as its module declares it (deep review 2026-11-29 item 11)."""

    name: str
    #: `BUILT`, a bundle's name (`BUNDLE_NAMES`) or a group's (`GROUP_NAMES`).
    place: str
    #: What `provenance.switch` loads to read it: the module, or `module:attribute` for one of several in a module.
    spec: str
    #: Why a grouped switch is deployed on; "" when it is deployed off. The compose file holds the deployed value.
    on: str = ""
    #: Text only this switch puts in a model request, a tool's answer, a harness record or the decision log: its firing
    #: signal (`observability.switch_firing`); "" when it leaves none.
    signal: str = ""
    #: The kind of transcript record the harness writes of this switch acting with no model reading it, its signal in
    #: the record's `message`; "" for none.
    record: str = ""
    #: The day (YYYY-MM-DD) an operated switch is next judged by: kept built in, kept off, or removed with its tests
    #: (Fable review 2026-12-10, B9: 106 of 127 switches had no verdict and nothing said when one was due); "" for a
    #: built-in fix.
    review_by: str = ""


def declare_switch(name: str, place: str, *, reader: str = "", on: str = "", signal: str = "", record: str = "",
                   review_by: str = "") -> str:
    """Declare switch `name` in the module that reads it, as one top-level statement, and return its name.

    The registries are built from these statements without importing any module (`declarations`): `BUILT_IN`, `BUNDLES`,
    `GROUPS` and `EXPERIMENTS_ON` here, `observability.provenance.SWITCHES` (which every run's provenance record and
    the admin page read) and `observability.switch_firing.SIGNALS`. So a new switch is one statement in its own
    module, and the line the compose file deploys it with. Before, each switch was a line in three registry files, the
    files parallel builders collided in.

    `review_by` is the day an operated switch is next judged by (`past_its_review`); a built-in fix has none.

    `reader` is the attribute of the module with `enabled()` and `ON_BY_DEFAULT`, "" for the module itself. Each
    argument is a string literal, a name this module assigns a string literal at its top level, or one of the
    constants above (`BUILT_SWITCHES_GO_ON`), so that it can be read from the source.
    """
    if name not in DECLARED:
        logging.getLogger(__name__).warning("Switch %s is declared where the registries do not read it", name)
    return name


_PACKAGE = Path(__file__).resolve().parent
_MARKER = "declare_switch("
#: A declaration: a top-level statement, alone or assigned to a name.
_STATEMENT = re.compile(r"^(?:[A-Za-z_]\w*\s*=\s*)?(declare_switch)\(", re.M)
_FIELDS = ("reader", "on", "signal", "record", "review_by")
_A_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
_NAME = re.compile(r"[A-Z][A-Z0-9_]*")


def _logical_line(text: str, start: int) -> str:
    """The source from `start` to the end of its logical line (brackets and strings may span lines)."""
    lines = text[start:].splitlines(keepends=True)
    for token in tokenize.generate_tokens(io.StringIO(text[start:]).readline):
        if token.type in (tokenize.NEWLINE, tokenize.ENDMARKER):
            row, column = token.start
            return "".join(lines[: row - 1]) + (lines[row - 1][:column] if row - 1 < len(lines) else "")
    return text[start:]


def _assigned(text: str, name: str) -> ast.expr | None:
    """The expression `name` is first assigned at the top level of the module `text`, or None."""
    found = re.search(rf"^{re.escape(name)}\s*(?::[^=\n]*)?=(?!=)\s*", text, re.M)
    if found is None:
        return None
    return ast.parse(_logical_line(text, found.end()).strip(), mode="eval").body


def _string(node: ast.expr, text: str) -> str:
    """A declaration argument's string: a literal, a top-level name of its module, or a constant of this module."""
    if isinstance(node, ast.Name):
        assigned = _assigned(text, node.id)
        if assigned is not None:
            node = assigned
        elif isinstance(globals().get(node.id), str):
            return globals()[node.id]
        else:
            raise ValueError(f"{node.id} is not a string its module or app.switches assigns")
    value = ast.literal_eval(node)
    if not isinstance(value, str):
        raise ValueError(f"{ast.dump(node)[:60]} is not a string")
    return value


def _module_of(path: Path, package: Path) -> str:
    parts = path.relative_to(package.parent).with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def declarations(package: Path = _PACKAGE) -> dict[str, Declaration]:
    """Every `declare_switch` statement under `package`, by name, read from the source; raises on any doubt.

    Raising is the safe failure: a declaration read wrongly would move a switch - a built-in fix off, a bundled
    feature out of its bundle - with no trace, where a raise stops every test and the image's start.
    """
    found: dict[str, Declaration] = {}
    problems: list[str] = []
    for path in sorted(package.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        if _MARKER not in text:
            continue
        module = _module_of(path, package)
        for match in _STATEMENT.finditer(text):
            where = f"{path.relative_to(package.parent)}:{text.count(chr(10), 0, match.start()) + 1}"
            try:
                call = ast.parse(_logical_line(text, match.start(1)).strip(), mode="eval").body
                if not isinstance(call, ast.Call) or len(call.args) != 2:
                    raise ValueError("takes the name and the place, then keywords")
                name, place = (_string(arg, text) for arg in call.args)
                fields = {}
                for keyword in call.keywords:
                    if keyword.arg not in _FIELDS:
                        raise ValueError(f"no field {keyword.arg}")
                    fields[keyword.arg] = _string(keyword.value, text)
            except (SyntaxError, ValueError, tokenize.TokenError) as error:
                problems.append(f"{where}: {error}")
                continue
            reader = fields.pop("reader", "")
            if not _NAME.fullmatch(name):
                problems.append(f"{where}: {name!r} is not a switch's name")
            elif name in found:
                problems.append(f"{where}: {name} is declared twice (also in {found[name].spec})")
            elif place != BUILT and place not in BUNDLE_NAMES and place not in GROUP_NAMES:
                problems.append(f"{where}: {name}'s place {place!r} is not {BUILT!r}, a bundle or a group")
            elif fields.get("on") and place not in GROUP_NAMES:
                problems.append(f"{where}: {name} is deployed on by a reason, but only a grouped switch has one")
            elif fields.get("review_by") and not _A_DAY.fullmatch(fields["review_by"]):
                problems.append(f"{where}: {name}'s review_by {fields['review_by']!r} is not a day (YYYY-MM-DD)")
            else:
                found[name] = Declaration(name, place, f"{module}:{reader}" if reader else module, **fields)
    if problems:
        raise ValueError("Switch declarations that cannot be read:\n" + "\n".join(problems))
    return dict(sorted(found.items()))


#: Every switch, by name, as its own module declares it.
DECLARED: dict[str, Declaration] = declarations()
#: The built-in fixes: always on.
BUILT_IN = frozenset(name for name, declared in DECLARED.items() if declared.place == BUILT)
#: Each premium bundle's features.
BUNDLES: dict[str, tuple[str, ...]] = {
    bundle: tuple(name for name, declared in DECLARED.items() if declared.place == bundle) for bundle in BUNDLE_NAMES}
#: Each group's switches, the groups in the admin page's order.
GROUPS: dict[str, tuple[str, ...]] = {
    group: members for group in GROUP_NAMES
    if (members := tuple(name for name, declared in DECLARED.items() if declared.place == group))}
#: Every grouped switch, in the admin page's order.
EXPERIMENTS = tuple(name for members in GROUPS.values() for name in members)
#: Measured switches taken off for what they cost. Empty: `TESTS_ONLY_WRITES` was taken off on a second costly case
#: (one first fix attempt, about 4.5 minutes) and put back the same day on what it saves: of the runs scored that day,
#: 9 with it on shipped no failing unit test, and 3 of the 8 with it off shipped 2, 10 and 10 (quality before cost,
#: owner 2026-11-05). Its cost stays bounded: it covers only the first attempt at a failing unit test.
TAKEN_OFF_FOR_COST: frozenset[str] = frozenset()
#: The grouped switches deployed on, each with why.
EXPERIMENTS_ON: dict[str, str] = {name: DECLARED[name].on for name in EXPERIMENTS if DECLARED[name].on}
_GROUP_OF = {name: group for group, members in GROUPS.items() for name in members}


def group_of(name: str) -> str:
    """What a switch is for: "Bundles" for a premium bundle, else its group's name; "" for none."""
    return "Bundles" if name in BUNDLES else _GROUP_OF.get(name, "")


_BUNDLE_OF = {member: bundle for bundle, members in BUNDLES.items() for member in members}


def bundle_of(name: str) -> str:
    """The premium bundle a feature belongs to, or ""."""
    return _BUNDLE_OF.get(name, "")


def operated() -> tuple[str, ...]:
    """The switches an operator sets - the bundles and the experiments - in the order the admin page lists them."""
    return (*BUNDLES, *EXPERIMENTS)


_SAID_OFF: set[str] = set()


def _built_in(name: str) -> bool:
    """A built-in fix is on; only its variable set off on the host (a test's hook, or an operator's deliberate lever)
    turns it off, and that is logged once.

    Found in the launch review: a stored admin setting or a run's setting from before the fix was built in turned a
    bug fix off with no trace in the run's record. Those are no longer read for a built-in fix.
    """
    environment = from_the_environment(name)
    if environment is False and name not in _SAID_OFF:
        _SAID_OFF.add(name)
        logging.getLogger(__name__).warning("Built-in fix %s is off: its variable is set off on this host", name)
    return True if environment is None else environment


def past_its_review(today: str) -> list[tuple[str, str]]:
    """(switch, its review day) for each operated switch whose review day is `today` (YYYY-MM-DD) or earlier, the
    earliest first: due to be judged - kept built in, kept off, or removed with its tests."""
    return sorted(((name, d.review_by) for name, d in DECLARED.items() if d.place != BUILT and d.review_by
                   and d.review_by <= today), key=lambda pair: (pair[1], pair[0]))


#: The transcript record an operated switch leaves, once a run, the first time a run's code asks it and it is on: it
#: reached the place where it acts (Fable review 2026-12-10, B9: 99 of 138 switches on in 15 runs left no firing
#: record, so "never reached" and "reached" could not be told apart). Not proof that it changed anything: a switch's
#: own `signal` says that.
REACHED_RECORD = "switch_reached"
#: What the record's message says after the switch's name.
REACHED_SAID = "was asked and is on"
_REACHED: set[tuple[str, str]] = set()
_REACHING = threading.local()


@contextlib.contextmanager
def listing() -> Iterator[None]:
    """`with switches.listing():` asks switches whether they are on without that counting as reached: a record of
    which switches are on (each run segment's provenance) is not the run's code asking one where it acts. Measured:
    404 of 413 runs that kept the record had every switch they had on "reached" at their first segment."""
    was = getattr(_REACHING, "busy", False)
    _REACHING.busy = True
    try:
        yield
    finally:
        _REACHING.busy = was


def _reached(name: str) -> None:
    """Record, once a run and process, that operated switch `name` was asked inside a run and is on. Never raises."""
    if getattr(_REACHING, "busy", False):
        return
    _REACHING.busy = True
    try:
        # Only inside a process that runs runs: a module importing here could import this one back mid-import.
        pin = sys.modules.get("app.models.model_pin")
        run = pin.current_run_id() if pin is not None else ""
        if not run or (run, name) in _REACHED:
            return
        _REACHED.add((run, name))
        from app.observability.transcript import record

        record(run, "", REACHED_RECORD, message=f"{name} {REACHED_SAID}", switch=name)
    except Exception:  # noqa: BLE001 - a record never changes what a switch says
        pass
    finally:
        _REACHING.busy = False


#: The transcript record an operated switch leaves, once a run, where its code acts (combined plan 2026-12-22, item
#: 7): 89 switches on in 100 or more runs had no firing record, so "never acted" and "acted and changed nothing" could
#: not be told apart. A switch with no text of its own in a request (`Declaration.signal`) says it acted this way.
FIRED_RECORD = "switch_fired"
#: What the record's message says after the switch's name.
FIRED_SAID = "acted"
_FIRED: set[tuple[str, str]] = set()


def switch_fired(name: str, what: str = "") -> None:
    """Record, once a run and process, that switch `name` acted in this run (`FIRED_RECORD`), with `what` it did in a
    few words. Called at the place the switch's own code changes what the run does, not where it is read. Cheap after
    the first call of a run; never raises."""
    try:
        pin = sys.modules.get("app.models.model_pin")
        run = pin.current_run_id() if pin is not None else ""
        if not run or (run, name) in _FIRED:
            return
        _FIRED.add((run, name))
        from app.observability.transcript import record

        record(run, "", FIRED_RECORD, message=f"{name} {FIRED_SAID}" + (f": {what}" if what else ""), switch=name)
    except Exception:  # noqa: BLE001 - a record never changes what a switch does
        pass


def is_on(name: str, default: bool) -> bool:
    """Whether switch `name` is on; an operated switch asked inside a run and on says so once (`REACHED_RECORD`).

    The run's own setting first (HR2.E.1), then its own admin setting or variable (a test's hook, or a setting stored
    before the bundles); then a built-in fix is on, and a bundled feature follows its bundle's setting or variable;
    else `default`.
    """
    on = _decided(name, default)
    if on and name not in BUILT_IN:
        _reached(name)
    return on


def _decided(name: str, default: bool) -> bool:
    if name in BUILT_IN:
        return _built_in(name)
    run = for_the_run(name)
    if run is not None:
        return run
    setting = stored(name)
    if setting is not None:
        return setting
    environment = from_the_environment(name)
    if environment is not None:
        return environment
    if name in BUILT_IN:
        return True
    bundle = bundle_of(name)
    if bundle:
        chosen = for_the_run(bundle)
        if chosen is None:
            chosen = stored(bundle)
        if chosen is None:
            chosen = from_the_environment(bundle)
        if chosen is not None:
            return chosen
    return default


__all__ = ["BUILT", "BUILT_IN", "BUILT_SWITCHES_GO_ON", "BUNDLES", "BUNDLE_NAMES", "DECLARED", "Declaration",
           "EXPERIMENTS", "EXPERIMENTS_ON", "FIRED_RECORD", "FIRED_SAID", "GROUPS", "GROUP_NAMES", "REACHED_RECORD",
           "REACHED_SAID",
           "WEB_TOOLS_ON_FOR_EVERY_RUN", "bundle_of", "declarations", "declare_switch", "for_the_run",
           "from_the_environment", "group_of", "is_on", "listing", "operated", "past_its_review", "stored",
           "switch_fired"]
