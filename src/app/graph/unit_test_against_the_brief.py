"""A unit test that fails beside a green locked suite is judged against the brief before it is set aside or rewritten.

The two disagree, and the locked suite was taken as right each time. Measured on a finished program: the locked suite's
own expected value dropped a character the brief keeps, the product was built to match, and the product's unit test,
which held the brief's rule, was marked skipped at release. The loss was silent: no gap named it.

With `UNIT_TESTS_JUDGED_AGAINST_THE_BRIEF` on, a model is shown the brief, the test and what it failed with, and says
whether the brief asks for what the test asserts. It is believed only with a sentence the brief holds word for word. A
test the brief supports is then

- never set aside, in the run or at release (`unit_test_quarantine`), so its failure stays named as a failure;
- never rewritten to agree with the product (`unit_tests_repaired`);
- the product's to fix from the first attempt, its fixer told the brief's sentence (`defect_fix_modes`). A fix that
  then breaks the locked test sends that test to the judge of the locked tests, as before
  (`locked_test_judged_first.after_a_revert`).

Any other answer - against it, silent, no quote, no reply - leaves the test to the rules as they were. Each test is asked
about once for its code as it stands.

A switch, off: it is a model's judgement, and a wrong one holds a run on a wrong unit test.
"""
from __future__ import annotations

import contextlib
import contextvars
import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Any, Callable, Iterable, Iterator, Mapping

from app.switches import declare_switch, is_on, switch_fired

logger = logging.getLogger(__name__)

NAME = "UNIT_TESTS_JUDGED_AGAINST_THE_BRIEF"
#: `UNIT_TESTS_JUDGED_AGAINST_THE_BRIEF` set to on or off overrides this.
ON_BY_DEFAULT = False
#: {"<test>": {"code": the hash of the code judged, "quote": the brief's sentence, or "" when it is not supported}}.
STORE = ".harness/unit-test-rulings.json"
#: Tests asked about in one call, and calls made at one measurement.
MOST_TESTS = 4
MOST_CALLS = 2
MOST_BRIEF_CHARS = 24_000
MOST_MESSAGE_CHARS = 600
MOST_REPLY_TOKENS = 4_000
STAGE = "unit_test_against_the_brief"
#: How the fixer's section begins.
HEADING = "--- The brief asks for what this failing unit test checks ---"
#: The ledger's words for a first attempt sent to the product by a ruling.
MODE = "product code allowed: the brief supports the failing unit test"

SYSTEM = ("You judge a product's unit tests against the product's brief, the customer's own words. The brief is the "
          "authority: neither the product nor any other test is.")

#: An `Ask`: (system, text) -> the reply's text, "" when there is none.
Ask = Callable[[str, str], str]
_JUDGE: contextvars.ContextVar[tuple[str, Ask] | None] = contextvars.ContextVar("unit_test_judge", default=None)
_ANSWER = re.compile(r"^\W*TEST\s+(?P<number>\d+)\W+(?P<says>SUPPORTED|AGAINST|SILENT)\b(?P<rest>.*)$", re.M)
_QUOTE = re.compile(r"[\"\u201c](?P<quote>.+)[\"\u201d]")


def enabled() -> bool:
    return is_on(NAME, ON_BY_DEFAULT)


def request(brief: str, tests: list[tuple[str, str, str]]) -> str:
    """What the judge is asked about `tests`, each (name, its code, what it failed with)."""
    shown = "\n\n".join(
        f"TEST {number}: {name}\n{code}\nIt fails with: {' '.join(said.split())[:MOST_MESSAGE_CHARS] or '(nothing printed)'}"
        for number, (name, code, said) in enumerate(tests, start=1))
    return (
        f"The brief:\n\n{brief.strip()[:MOST_BRIEF_CHARS]}\n\n"
        "Each unit test below fails on the product as it is built, while the product's acceptance tests pass. Either the "
        "product and its acceptance tests miss something the brief asks for, or the unit test is wrong.\n\n"
        f"{shown}\n\n"
        "For each test, work out from the brief's own words what the product must do with that test's own input, and "
        "compare it with what the test expects. Answer one line for each:\n"
        'TEST <number>: SUPPORTED "<the brief\'s sentence, word for word>" - the brief asks for what the test expects, '
        "so the product is wrong\n"
        "TEST <number>: AGAINST - the brief asks for something else, or the test sets the product up wrongly\n"
        "TEST <number>: SILENT - the brief does not decide it: a message's wording, a name, a default of the code's own\n"
        "Answer SUPPORTED only when that sentence alone decides what the test expects."
    )


def rulings(reply: str, count: int, brief: str) -> dict[int, str]:
    """{test number: the brief's sentence that supports it, or ""} for each test the reply answers. Pure."""
    from app.acceptance.suite_against_the_brief import in_the_brief

    found: dict[int, str] = {}
    for answer in _ANSWER.finditer(str(reply or "")):
        number = int(answer["number"])
        if not 1 <= number <= count:
            continue
        quoted = _QUOTE.search(answer["rest"]) if answer["says"] == "SUPPORTED" else None
        quote = " ".join(quoted["quote"].split()) if quoted else ""
        found[number] = quote if quote and in_the_brief(quote, brief) else ""
    return found


def _read(root: str | Path) -> dict[str, dict[str, str]]:
    try:
        found = json.loads((Path(root) / STORE).read_text(encoding="utf-8"))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def _code(root: str | Path, key: str) -> str:
    from app.graph.locked_test_judged_first import _the_unit_test_s_code

    return _the_unit_test_s_code(root, key)


def _hash(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()[:16]


@contextlib.contextmanager
def judged_by(brief: str, ask: Ask | None) -> Iterator[None]:
    """Within it, `supported` asks `ask` about a failing test no ruling covers yet."""
    token = _JUDGE.set((str(brief), ask) if ask is not None and str(brief or "").strip() else None)
    try:
        yield
    finally:
        _JUDGE.reset(token)


def supported(root: str | Path, failing: Iterable[str], messages: Mapping[str, str] | None = None) -> dict[str, str]:
    """{test: the brief's sentence} for each of `failing` the brief supports; {} when off. Never raises."""
    if not enabled():
        return {}
    try:
        codes = {key: code for key in dict.fromkeys(failing) if (code := _code(root, key))}
        known = _read(root)

        def ruled(key: str) -> bool:
            return (known.get(key) or {}).get("code") == _hash(codes[key])

        judge = _JUDGE.get()
        waiting = [key for key in codes if not ruled(key)][:MOST_TESTS * MOST_CALLS] if judge is not None else []
        for start in range(0, len(waiting), MOST_TESTS):
            brief, ask = judge  # type: ignore[misc]
            asked = waiting[start:start + MOST_TESTS]
            reply = ask(SYSTEM, request(brief, [(k, codes[k], (messages or {}).get(k, "")) for k in asked]))
            for number, quote in rulings(reply, len(asked), brief).items():
                key = asked[number - 1]
                known[key] = {"code": _hash(codes[key]), "quote": quote}
                if quote:
                    logger.warning('The brief supports the failing unit test %s: "%s"', key, quote)
                    switch_fired(NAME, "the brief supports a failing unit test")
            path = Path(root) / STORE
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(known, indent=1), encoding="utf-8")
        return {key: known[key]["quote"] for key in codes if ruled(key) and known[key].get("quote")}
    except Exception as error:  # noqa: BLE001 - no ruling: the rules as they were
        from app.models.call_gate import raise_if_the_run_stopped
        from app.observability.degraded import degraded

        raise_if_the_run_stopped(error)
        degraded("unit_test_against_the_brief", error)
        return {}


def named_in(root: str | Path, defect: Any) -> dict[str, str]:
    """{test: the brief's sentence} for each supported unit test the defect's own words name."""
    if not enabled():
        return {}
    from app.graph.locked_test_judged_first import _bare, names_the_test

    text = "\n".join(str(getattr(defect, field, "") or "") for field in ("description", "actual_behavior"))
    return supported(root, [key for key in _read(root) if key in text or names_the_test(text, _bare(key))])


def section(held: Mapping[str, str]) -> str:
    """The fixer's section for the supported tests `held`; "" when there is none."""
    if not held:
        return ""
    lines = "\n".join(f'- `{key}`: the brief says "{quote}"' for key, quote in held.items())
    return (
        f"\n{HEADING}\n{lines}\n"
        "The acceptance tests pass without it, so they do not show this fault. Change the product to do what the brief "
        "says and leave the unit test as it is: do not weaken, skip or rewrite it. If an acceptance test then fails "
        "because it expects the opposite, name that test and the brief's sentence in `blockers`.\n"
    )


def ask_with(model_for: Callable[[], Any]) -> Ask:
    """An `Ask` of the model `model_for()` builds, built at its first question; "" when there is none."""
    built: list[Any] = []

    def ask(system: str, text: str) -> str:
        if not built:
            built.append(model_for())
        if built[0] is None:
            return ""
        from langchain_core.messages import HumanMessage, SystemMessage

        from app.models.reply_text import reply_text
        from app.observability.direct_calls import config_for_this_run

        return reply_text(built[0].invoke([SystemMessage(content=system), HumanMessage(content=text)],
                                          max_tokens=MOST_REPLY_TOKENS, **config_for_this_run(STAGE)))

    return ask


def judge_this_round(state: Any, model_for: Callable[[], Any]) -> None:
    """Judge the unit tests failing in the report on disk, before anything is done with them. Never raises."""
    if not enabled():
        return
    try:
        from app import ci
        from app.graph.specification_consistency import the_brief
        from app.graph.unit_tests_repaired import _the_report

        root = Path(state["repository"].root_path)
        report = _the_report(root)
        if report is None:
            return
        outcomes, messages = report
        failing = sorted(k for k, outcome in outcomes.items()
                         if outcome == "failed" and k not in ci.UNIT_RUNS_WITHOUT_A_REPORT)
        with judged_by(the_brief(state), ask_with(model_for)):
            supported(root, failing, messages)
    except Exception as error:  # noqa: BLE001 - the rules as they were
        from app.models.call_gate import raise_if_the_run_stopped
        from app.observability.degraded import degraded

        raise_if_the_run_stopped(error)
        degraded("unit_test_against_the_brief.round", error)


__all__ = ["HEADING", "MODE", "NAME", "ON_BY_DEFAULT", "STORE", "ask_with", "enabled", "judge_this_round", "judged_by", "named_in",
           "request", "rulings", "section", "supported"]


declare_switch("UNIT_TESTS_JUDGED_AGAINST_THE_BRIEF", "Unit test signal", signal=HEADING, review_by="2027-02-15")
