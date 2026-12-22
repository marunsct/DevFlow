"""Examples written by a reader shown only the brief, run against the product at release (behind
`BRIEF_ONLY_EXAMPLES_AT_RELEASE`; combined plan 2026-12-22, item 5, arm B).

Measured (plateau review 2026-12-22, 4.2): about 15 of 22 real hidden losses were a rule of the brief changed or dropped
in the specification and then held by the locked suite - a slug that kept two words joined, hours rounded to one
decimal place, a list wrapped in a key of the specification's own, a word rule that split at an apostrophe. One model
wrote the specification, the suite and the code from the same reading, so the wrong reading passed every check the
harness had; nine single-case rules added to the specification's prompt did not stop it. The only reader that never
saw the specification was the hidden test.

So one model call is shown the brief and nothing else - no specification, suite, code or summary of the run - and
writes at most `MOST_EXAMPLES` black-box examples, each quoting the brief's sentence it holds, and "for any" properties
written as two or three concrete cases. Each example is one use of the product in a runner-neutral form: a command and
what it prints and exits with, HTTP requests and the statuses and JSON the answers hold, a library call and its value
or error, a page's controls by role and accessible name and what the page shows after. The harness keeps only what the
texts bear out: the quote is the brief's (`suite_against_the_brief.the_brief_s_words`) and the form is whole. A second
reading, given the brief and each example's input without its result, works each result out again; only the results
both readings give are held against the product (`confirmed`). `brief_checks` tries only what the brief writes out
literally, with no model; this reader writes the cases the brief's rules decide but do not spell out.

At release each example is run the way the interface contract's lines are: a command through the sandbox with the
pack's own program (`interface_contract._the_product_s_program`), a call through the library's own language
(`contract_calls.made`), requests and pages through the pack's probe runner (`interface_contract.PROBE_RUNNERS`, with
a spec of this module's own). Each agreement and disagreement is recorded; a disagreement is ruled for the brief: it is
a gap that blocks, naming the brief's sentence, the example, what the product did, and the locked suite's lines that
make the same case - the test to reopen. What cannot be run is said, never failed.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Sequence

from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

#: Off in code like every switch; the compose file says whether it is on.
ON_BY_DEFAULT = False
#: How each gap of a disagreement opens; the audit's switch-firing check reads it.
SAID = "An example the brief states fails at release"
#: The transcript record of a release's examples.
RECORD = "brief_examples_at_release"
#: The stage the model call is recorded under.
STAGE = "acceptance"
#: The most examples one brief gives.
MOST_EXAMPLES = 15
#: The most requests or steps one example makes.
MOST_STEPS = 8
#: The most of the brief the reader is sent; briefs are short, this is a ceiling.
MOST_BRIEF_CHARS = 12_000
#: The most tokens the reply may take, its reasoning included. Measured on the replay: at 12,000 two briefs of five
#: reasoned to the end of it, one cut off as it began its JSON.
REPLY_TOKENS = 20_000
#: The examples kept by the brief they were written from, so a release asked again does not ask the model again.
KEPT = ".harness/brief-examples.json"
#: Where a command example's input files go inside the project, and removed after.
FILES_DIR = ".brief-examples"
#: The pytest runner's spec file, inside the suite's own folder (its conftest gives `base_url`).
PYTEST_FILE = "test_zz_harness_brief_examples.py"
#: How a test of the runner's spec is titled, so its outcome is read back to its example.
_TITLE = re.compile(r"\bbrief example (\d+):")
#: What a test of the spec says first when it could not make what its example needs, so it is unchecked.
NOT_MADE = "BRIEF EXAMPLE UNCHECKED:"

KINDS = ("command", "http", "call", "page")
_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")

SYSTEM = ("You read a product brief, the customer's own words, and write examples of what the finished product must "
          "do. You see only the brief: no specification, no tests, no code. The brief is the authority.")


def enabled() -> bool:
    return is_on("BRIEF_ONLY_EXAMPLES_AT_RELEASE", ON_BY_DEFAULT)


def request(brief: str) -> str:
    """What the reader is asked: the brief and nothing else of the run."""
    return (
        f"The brief:\n\n{str(brief or '').strip()[:MOST_BRIEF_CHARS]}\n\n"
        f"Write up to {MOST_EXAMPLES} examples that check the finished product against rules this brief states "
        "outright. Each example is one concrete use of the product with its exact input and the exact result the "
        "brief's words give for it. Prefer the rules a careless reading gets wrong: the exact form of an output, "
        "rounding, what counts as a word or a separator, empty or blank input, letter case, spacing, order, what is "
        "refused and how, what is kept over a restart or a reload. Choose inputs that tell a right reading from a "
        "careless one: amounts whose result does not come out round, text mixing several kinds of characters and "
        "separators, the edges of a range. Where the brief states a rule for any input "
        "(every run of characters, any spacing, whichever order), write it as a property and give two or three "
        "concrete examples of it, each its own example with the same property text.\n\n"
        "Write an example only when the brief's own words decide its result. Never guess a field name, a message's "
        "wording, a status or an exit code the brief does not give: leave that part out of the example. Each "
        "example quotes the sentence of the brief it holds, word for word.\n\n"
        "Each example uses the product the way the brief says a person or a program uses it, in one of these forms:\n"
        '- "command": {"run": the command line as a person types it in the project folder, "files": {name: content} '
        'for the input files it reads (written in the project folder first), "exit": the exit code, "prints": '
        '[texts its output must hold, each a whole line or part of one], "json": the JSON its output must hold}. '
        'Give input as a file; write "stdin": the text only for a rule about standard input.\n'
        '- "http": a list of requests sent in order, each {"method", "path", "body": the JSON body or null, '
        '"status": the status the brief gives or null, "json": the JSON the answer must hold, or null}. In a path, '
        "{id} is the id of the record the last request made. Each example makes its own records; never hold a whole "
        "list to an exact count.\n"
        '- "call": {"call": one call of the library in its own language, as the brief writes it, "returns": the '
        'value it returns, written in that language, or "raises": the name of the error it raises}.\n'
        '- "page": {"open": the path of the page, "steps": the steps in order, each {"role": the control\'s ARIA '
        'role, "name": its accessible name, and one of "fill": the text typed into it, "press": true, "check": true '
        'or false} or {"reload": true}; a step on a control inside one item of a list adds "in": a text that item '
        'shows; "shows": [texts the page must show after the steps], "hides": [texts it must no longer show]}.\n\n'
        '"json" holds only the fields and items the brief names: the answer may carry more fields and more items, and '
        "a list's items are held in the order written.\n\n"
        'Reply with one JSON object and nothing else: {"examples": [{"sentence": "the brief\'s words", "property": '
        '"for any ..." or null, and exactly one of "command", "http", "call", "page"}]}.'
    )


@dataclass(frozen=True)
class Example:
    """One example of the brief's: the sentence it holds, the property it is a case of, its form and the form's
    fields as the reply wrote them (checked whole)."""

    sentence: str
    kind: str
    form: Any
    property: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {"sentence": self.sentence, "property": self.property or None, self.kind: self.form}

    def shown(self) -> str:
        """The example in one short line, as a gap names it."""
        form = self.form
        if self.kind == "command":
            out = f"`{form['run']}`"
            if form.get("files"):
                out += " with " + ", ".join(f"{name} = {json.dumps(text)[:80]}" for name, text in form["files"].items())
            wants = [f"exit {form['exit']}"] if form.get("exit") is not None else []
            wants += [f"prints {json.dumps(text)}" for text in form.get("prints") or []]
            if form.get("json") is not None:
                wants.append(f"prints JSON holding {json.dumps(form['json'])[:160]}")
            return out + " -> " + ", ".join(wants)
        if self.kind == "http":
            parts = []
            for step in form:
                part = f"{step['method']} {step['path']}"
                if step.get("body") is not None:
                    part += " " + json.dumps(step["body"])[:120]
                wants = ([str(step["status"])] if step.get("status") is not None else []) + (
                    [json.dumps(step["json"])[:160]] if step.get("json") is not None else [])
                parts.append(part + (" -> " + " ".join(wants) if wants else ""))
            return "; ".join(parts)
        if self.kind == "call":
            return f"`{form['call']}` -> " + (f"raises {form['raises']}" if form.get("raises") else str(form["returns"]))
        steps = []
        for step in form.get("steps") or []:
            if step.get("reload"):
                steps.append("reload")
                continue
            act = (f"fill {json.dumps(step['fill'])}" if step.get("fill") is not None
                   else f"{'tick' if step['check'] else 'untick'}" if step.get("check") is not None else "press")
            steps.append(f"{act} {step['role']} \"{step['name']}\"" + (f" in the item showing \"{step['in']}\""
                                                                        if step.get("in") else ""))
        wants = [f"shows {json.dumps(text)}" for text in form.get("shows") or []]
        wants += [f"no longer shows {json.dumps(text)}" for text in form.get("hides") or []]
        return f"page {form['open']}: " + ", ".join(steps) + " -> " + ", ".join(wants)


# --- reading the reply ------------------------------------------------------------------------------------------------

_THINKING = re.compile(r"<think>.*?</think>", re.S | re.I)


def _the_object_in(text: str) -> dict[str, Any] | None:
    """The first JSON object in a reply holding an "examples" list, reasoning and code fences aside; when the whole
    reply does not parse, each example object in it that does, as such a list; None when there is none.

    Measured on the replay: a reply of fifteen page examples wrote one step as `{"checkbox", "name": ...}`, the whole
    object failed to parse, and none of the fourteen whole examples was kept."""
    text = _THINKING.sub("", str(text or ""))
    decoder = json.JSONDecoder()
    starts = [m.start() for m in re.finditer(r"\{", text)]
    for at in starts:
        try:
            found, _ = decoder.raw_decode(text, at)
        except ValueError:
            continue
        if isinstance(found, dict) and isinstance(found.get("examples"), list):
            return found
    salvaged, past = [], 0
    for at in starts:
        if at < past:
            continue
        try:
            found, end = decoder.raw_decode(text, at)
        except ValueError:
            continue
        if isinstance(found, dict) and "sentence" in found:
            salvaged.append(found)
            past = end
    return {"examples": salvaged} if salvaged else None


def _text(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _an_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and re.fullmatch(r"\s*\d{1,3}\s*", value):
        return int(value)
    return None


def _texts(value: Any) -> list[str] | None:
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return [item for item in value if item.strip()]
    return None


def _command(form: Any) -> dict[str, Any] | None:
    if not isinstance(form, dict) or not _text(form.get("run")).strip():
        return None
    files = form.get("files") or {}
    if not isinstance(files, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in files.items()):
        return None
    if any(not re.fullmatch(r"[\w][\w.-]*", name) for name in files):
        return None  # a file name with a folder or a placeholder: nothing safe to write
    prints, code = _texts(form.get("prints")), _an_int(form.get("exit"))
    if prints is None or (form.get("exit") is not None and code is None):
        return None
    stdin = form.get("stdin")
    if stdin is not None and not isinstance(stdin, str):
        return None
    if code is None and not prints and form.get("json") is None:
        return None
    return {"run": " ".join(form["run"].split()).strip("`"), "files": files, "stdin": stdin, "exit": code,
            "prints": prints, "json": form.get("json")}


def _http(form: Any) -> list[dict[str, Any]] | None:
    if isinstance(form, dict):
        form = [form]
    if not isinstance(form, list) or not 1 <= len(form) <= MOST_STEPS:
        return None
    steps = []
    for step in form:
        if not isinstance(step, dict):
            return None
        method, path = _text(step.get("method")).strip().upper(), _text(step.get("path")).strip()
        status = _an_int(step.get("status"))
        if method not in _METHODS or not path.startswith("/") or " " in path:
            return None
        if step.get("status") is not None and status is None:
            return None
        steps.append({"method": method, "path": path, "body": step.get("body"), "status": status,
                      "json": step.get("json")})
    if all(step["status"] is None and step["json"] is None for step in steps):
        return None
    return steps


def _call(form: Any) -> dict[str, Any] | None:
    if not isinstance(form, dict) or not _text(form.get("call")).strip():
        return None
    returns, raises = form.get("returns"), _text(form.get("raises")).strip()
    if raises:
        return {"call": form["call"].strip().strip("`"), "returns": "", "raises": raises}
    if returns is None:
        return None
    # A value written in the language as text, or a JSON value the reply gave bare: written back as a literal.
    literal = returns if isinstance(returns, str) else json.dumps(returns)
    if not literal.strip():
        return None
    return {"call": form["call"].strip().strip("`"), "returns": literal.strip(), "raises": ""}


def _page(form: Any) -> dict[str, Any] | None:
    if not isinstance(form, dict):
        return None
    opened = _text(form.get("open") or "/").strip() or "/"
    steps_in = form.get("steps") or []
    shows, hides = _texts(form.get("shows")), _texts(form.get("hides"))
    if not opened.startswith("/") or not isinstance(steps_in, list) or len(steps_in) > MOST_STEPS:
        return None
    if shows is None or hides is None or not (shows or hides):
        return None
    steps = []
    for step in steps_in:
        if not isinstance(step, dict):
            return None
        if step.get("reload"):
            steps.append({"reload": True})
            continue
        role, name = _text(step.get("role")).strip().lower(), _text(step.get("name")).strip()
        if not re.fullmatch(r"[a-z][a-z0-9-]*", role) or not name:
            return None
        made: dict[str, Any] = {"role": role, "name": name, "in": _text(step.get("in")).strip()}
        if step.get("fill") is not None:
            made["fill"] = str(step["fill"])
        elif isinstance(step.get("check"), bool):
            made["check"] = step["check"]
        elif step.get("press") is True:
            made["press"] = True
        else:
            return None
        steps.append(made)
    return {"open": opened, "steps": steps, "shows": shows, "hides": hides}


_FORMS: dict[str, Callable[[Any], Any]] = {"command": _command, "http": _http, "call": _call, "page": _page}


def read(reply: str, brief: str) -> list[Example]:
    """The examples a reply gives that the texts bear out: the quoted sentence is the brief's, exactly one form is
    given and it is whole. At most `MOST_EXAMPLES`. Never raises."""
    from app.acceptance.suite_against_the_brief import the_brief_s_words

    try:
        found = _the_object_in(reply) or {}
        kept: list[Example] = []
        for item in found.get("examples") or []:
            if not isinstance(item, dict):
                continue
            sentence = the_brief_s_words(_text(item.get("sentence")), brief)
            given = [kind for kind in KINDS if item.get(kind) not in (None, "", [], {})]
            if not sentence or len(given) != 1:
                continue
            form = _FORMS[given[0]](item[given[0]])
            if form is None:
                continue
            kept.append(Example(sentence, given[0], form, _text(item.get("property")).strip()))
            if len(kept) >= MOST_EXAMPLES:
                break
        return kept
    except Exception:  # noqa: BLE001 - a reply nothing can be read from gives no example
        logger.debug("Could not read the brief's examples", exc_info=True)
        return []


def from_dicts(items: Sequence[Any], brief: str) -> list[Example]:
    """Examples as `Example.as_dict` wrote them, read again under the same checks."""
    return read(json.dumps({"examples": list(items)}), brief)


# --- a second, blind reading confirms each result ---------------------------------------------------------------------
#
# Measured on the first replay: one example of fifteen held a library's `truncate("Hello, World!", 10)` to
# "Hello, W..." - eleven characters, against the brief's own "exactly limit characters in all" - and the product, right,
# was failed on it. An example the brief's reader gets wrong fails every right product of the family, so each result
# is worked out a second time, by a reading shown the brief and the example's input with no result, and only the
# results both readings give are held against the product.

#: The result fields of each form, taken off before the second reading.
_RESULTS = {"command": ("exit", "prints", "json"), "call": ("returns", "raises"), "page": ("shows", "hides")}


def _blind(example: Example) -> Any:
    """The example's input with no result: what the second reading is shown."""
    if example.kind == "http":
        return [{key: step[key] for key in ("method", "path", "body")} for step in example.form]
    return {key: value for key, value in example.form.items() if key not in _RESULTS[example.kind]
            and value not in (None, "", [], {})}


def verify_request(brief: str, examples: Sequence[Example]) -> str:
    """What the second reading is asked: the brief and each example's input, numbered, with no result."""
    uses = "\n".join(f"{n}. {example.kind}: {json.dumps(_blind(example))}" for n, example in enumerate(examples, 1))
    return (
        f"The brief:\n\n{str(brief or '').strip()[:MOST_BRIEF_CHARS]}\n\n"
        f"Uses of the finished product, numbered, each with its input and no result:\n\n{uses}\n\n"
        "For each use, work out from the brief's words alone the exact result the product gives, step by step where "
        "it counts or computes. Give it in the use's own form: a command's \"exit\" code, \"prints\" (the lines it "
        "prints) and \"json\" (the JSON it prints, when it prints JSON); a call's \"returns\" (the value, written in "
        "the library's language) or \"raises\" (the error's name); for requests, a list with each request's "
        "\"status\" and \"json\" (the JSON it answers) in order; a page's \"shows\" and \"hides\" (the texts it shows "
        "and no longer shows after the steps). Write null for any part the brief's words do not decide.\n\n"
        'Reply with one JSON object and nothing else: {"results": {"1": {...}, "2": {...}}}.'
    )


def _same_value(literal: str, other: Any) -> bool:
    """Whether the second reading's result is the value `literal` writes: a JSON value (`"hello-world"` read as the
    text hello-world, `3`) or a literal of the language as text; else the two as text, quotes and spacing aside.
    Measured on the replay: the second reading answered strings as JSON values and every confirmation of a string
    result failed against the first reading's quoted literal."""
    import ast

    def value(text: str) -> Any:
        try:
            return ast.literal_eval(text)
        except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
            return _NOT_A_LITERAL

    mine = value(literal)
    if mine is not _NOT_A_LITERAL:
        if not isinstance(other, str):
            return _equal(mine, other)
        if _equal(mine, other) or (value(other) is not _NOT_A_LITERAL and _equal(mine, value(other))):
            return True
    if not isinstance(other, str):
        other = json.dumps(other)

    def plain(text: str) -> str:
        return re.sub(r"\s+", "", str(text)).replace("'", '"')

    return plain(literal) == plain(other)


_NOT_A_LITERAL = object()


def _equal(one: Any, other: Any) -> bool:
    """Equal as values: true is not 1, a whole number equals its decimal, lists and objects item by item."""
    if isinstance(one, bool) or isinstance(other, bool):
        return one is other
    if isinstance(one, (int, float)) and isinstance(other, (int, float)):
        return abs(float(one) - float(other)) < 1e-9
    if isinstance(one, (list, tuple)) and isinstance(other, (list, tuple)):
        return len(one) == len(other) and all(_equal(a, b) for a, b in zip(one, other))
    if isinstance(one, dict) and isinstance(other, dict):
        return one.keys() == other.keys() and all(_equal(one[key], other[key]) for key in one)
    return one == other


def _confirmed_texts(texts: Sequence[str], again: Any) -> list[str]:
    seen = _plain("\n".join(again)) if isinstance(again, list) and all(isinstance(t, str) for t in again) else ""
    return [text for text in texts if seen and _plain(text) in seen]


def _confirmed_form(example: Example, again: Any) -> Any:
    """The example's form with only the results the second reading gives too; None when none is left."""
    form = example.form
    if example.kind == "http":
        if not isinstance(again, list) or len(again) != len(form):
            return None
        steps = []
        for step, other in zip(form, again):
            other = other if isinstance(other, dict) else {}
            steps.append({**step,
                          "status": step["status"] if step["status"] is not None
                          and _an_int(other.get("status")) == step["status"] else None,
                          "json": step["json"] if step["json"] is not None and holds(step["json"], other.get("json"))
                          else None})
        return _http(steps)
    if not isinstance(again, dict):
        return None
    if example.kind == "call":
        if form["raises"]:
            named = _text(again.get("raises")).strip().rsplit(".", 1)[-1].lower()
            return form if named and named == form["raises"].rsplit(".", 1)[-1].lower() else None
        other = again.get("returns")
        return form if other not in (None, "") and _same_value(form["returns"], other) else None
    if example.kind == "command":
        kept = {**form, "exit": form["exit"] if form["exit"] is not None and _an_int(again.get("exit")) == form["exit"]
                else None,
                "prints": _confirmed_texts(form["prints"], again.get("prints")),
                "json": form["json"] if form["json"] is not None and holds(form["json"], again.get("json")) else None}
        return _command(kept)
    return _page({**form, "shows": _confirmed_texts(form["shows"], again.get("shows")),
                  "hides": _confirmed_texts(form["hides"], again.get("hides"))})


def confirmed(examples: Sequence[Example], reply: str) -> list[Example]:
    """The examples whose results the second reading's reply gives too, each with only those results. Never raises."""
    try:
        text = _THINKING.sub("", str(reply or ""))
        decoder, found = json.JSONDecoder(), None
        for at in [m.start() for m in re.finditer(r"\{", text)]:
            try:
                candidate, _ = decoder.raw_decode(text, at)
            except ValueError:
                continue
            if isinstance(candidate, dict) and isinstance(candidate.get("results"), (dict, list)):
                found = candidate["results"]
                break
        if isinstance(found, list):
            found = {str(n): item for n, item in enumerate(found, 1)}
        if not isinstance(found, dict):
            return []
        found = {str(key).strip().rstrip("."): value for key, value in found.items()}
        kept = []
        for number, example in enumerate(examples, 1):
            form = _confirmed_form(example, found.get(str(number)))
            if form is not None:
                kept.append(Example(example.sentence, example.kind, form, example.property))
        return kept
    except Exception:  # noqa: BLE001 - nothing confirmed is held against the product
        logger.debug("Could not read the second reading of the brief's examples", exc_info=True)
        return []


Author = Callable[[str], "list[Example]"]


def author_with(model_for: Callable[[], Any]) -> Author:
    """A reader that asks the model `model_for()` builds, at its first brief, shown the brief alone. Never raises."""
    built: list[Any] = []

    def author(brief: str) -> list[Example]:
        try:
            if not built:
                built.append(model_for())
            model = built[0]
            if model is None:
                return []
            from langchain_core.messages import HumanMessage, SystemMessage

            from app.agents.thinking import without_reasoning
            from app.models.reply_text import reply_text
            from app.observability.direct_calls import config_for_this_run

            def answers(text: str, reader: Callable[[str], list[Example]]) -> list[Example]:
                # Asked with reasoning first; a reply that reasoned through its whole budget and answered nothing
                # (measured on the replay: two briefs of four) is asked once more, answering at once.
                messages = [SystemMessage(content=SYSTEM), HumanMessage(content=text)]
                for asked in (model, without_reasoning(model)):
                    found = reader(reply_text(asked.invoke(messages, max_tokens=REPLY_TOKENS,
                                                           **config_for_this_run(STAGE))))
                    if found:
                        return found
                return []

            written = answers(request(brief), lambda reply: read(reply, brief))
            if not written:
                return []
            return answers(verify_request(brief, written), lambda reply: confirmed(written, reply))
        except Exception:  # noqa: BLE001 - no examples: the release goes on as before
            logger.warning("Could not write the brief's examples", exc_info=True)
            return []

    return author


# --- holding an answer to what an example says -----------------------------------------------------------------------

def holds(want: Any, got: Any) -> bool:
    """Whether `got` holds `want`: an object holds each named field (more fields allowed), a list holds the wanted
    items in their order (more items allowed), a number equals as a number, anything else equals exactly."""
    if want is None:
        return got is None
    if isinstance(want, bool) or isinstance(got, bool):
        return want is got
    if isinstance(want, dict):
        return isinstance(got, dict) and all(key in got and holds(value, got[key]) for key, value in want.items())
    if isinstance(want, list):
        if not isinstance(got, list):
            return False
        at = 0
        for item in want:
            while at < len(got) and not holds(item, got[at]):
                at += 1
            if at >= len(got):
                return False
            at += 1
        return True
    if isinstance(want, (int, float)):
        return isinstance(got, (int, float)) and abs(float(want) - float(got)) < 1e-9
    return want == got


def _plain(text: str) -> str:
    return " ".join(str(text or "").split())


def what_a_command_did(form: dict[str, Any], code: int, printed: str, on_error: str,
                       codes_the_brief_sets: frozenset[int] = frozenset()) -> str:
    """"" when a command's exit and output hold what its example says; else what differs."""
    wanted = form.get("exit")
    if wanted is not None:
        # A failure's exact code binds only where the brief sets it (`interface_contract.held_to_any_failure`).
        exact = wanted == 0 or wanted in codes_the_brief_sets
        broken = code != wanted if exact else code == 0
        if broken:
            return f"it exited {code}" + ("" if exact else ", a success where the brief gives a failure")
    seen = printed if (wanted in (None, 0)) else f"{printed}\n{on_error}"
    for text in form.get("prints") or []:
        if _plain(text) not in _plain(seen):
            return f"it printed {json.dumps(_plain(seen)[:300])}, without {json.dumps(text)}"
    if form.get("json") is not None:
        try:
            found = json.loads(printed)
        except ValueError:
            return f"it printed {json.dumps(_plain(printed)[:300])}, which is no JSON"
        if not holds(form["json"], found):
            return f"it printed {json.dumps(_plain(printed)[:300])}, which does not hold {json.dumps(form['json'])[:200]}"
    return ""


# --- running the examples ---------------------------------------------------------------------------------------------

@dataclass
class Outcome:
    """What one example found: "agrees", "disagrees" or "unchecked", what the product did, and the locked suite's lines
    that make the same case (for a disagreement)."""

    example: Example
    verdict: str
    said: str = ""
    locked: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {"example": self.example.as_dict(), "kind": self.example.kind, "verdict": self.verdict,
                "said": self.said, "locked": list(self.locked)}


def _commands(examples: list[tuple[int, Example]], root: Path, project: str, runner: Any,
              brief: str) -> dict[int, tuple[str, str]]:
    """Each command example run as itself in the project, with its files written first and removed after."""
    from app.acceptance import interface_contract as contract_lines

    out: dict[int, tuple[str, str]] = {}
    if not examples:
        return out
    run_as, names = contract_lines._the_product_s_program(root)  # noqa: SLF001 - the contract's own way to run it
    codes = contract_lines.exit_codes_the_brief_sets(brief)
    before = contract_lines._what_git_sees_changed(root)  # noqa: SLF001
    folder = root / project / FILES_DIR
    try:
        for number, example in examples:
            form = example.form
            if form.get("stdin") is not None:
                out[number] = ("unchecked", "it reads standard input, which the release gives a command none of")
                continue
            try:
                argv = shlex.split(form["run"])
            except ValueError:
                out[number] = ("unchecked", "the command does not parse")
                continue
            if not argv:
                out[number] = ("unchecked", "no command")
                continue
            if form.get("files"):
                folder.mkdir(parents=True, exist_ok=True)
                for name, text in form["files"].items():
                    (folder / name).write_text(text, encoding="utf-8")
                # The example names its files as a person in the project folder does; they are written in a folder of
                # the examples' own, so the product's own files are never written over.
                argv = [f"{FILES_DIR}/{part}" if part in form["files"] else part for part in argv]
            if run_as and argv[0] in names:
                argv = [*run_as, *argv[1:]]
            outcome = runner(argv, "test", project) or {}
            if outcome.get("error") and "returncode" not in outcome:
                out[number] = ("unchecked", str(outcome["error"])[:160])
                continue
            try:
                code = int(str(outcome.get("returncode")))
            except ValueError:
                out[number] = ("unchecked", "no exit code came back")
                continue
            differs = what_a_command_did(form, code, str(outcome.get("stdout") or outcome.get("output") or ""),
                                         str(outcome.get("stderr") or ""), codes)
            out[number] = ("disagrees", differs) if differs else ("agrees", "")
            for name in form.get("files") or {}:
                (folder / name).unlink(missing_ok=True)
    finally:
        import shutil

        shutil.rmtree(folder, ignore_errors=True)
        contract_lines._put_back_what_the_commands_wrote(root, before)  # noqa: SLF001
    return out


def _calls(examples: list[tuple[int, Example]], root: Path, project: str, found: Any,
           runner: Any) -> dict[int, tuple[str, str]]:
    """Each call example made through the library's own language (`contract_calls.made`)."""
    from app.acceptance import contract_calls
    from app.acceptance.interface_contract import Check

    if not examples:
        return {}
    checks = [Check("", "call", f"brief example {number}", call=example.form["call"],
                    returns=example.form["returns"], raises=example.form["raises"]) for number, example in examples]
    pack, record = found if found else (None, {})
    failed, unchecked = contract_calls.made(checks, root, project, pack, record, runner)
    out = {number: ("agrees", "") for number, _ in examples}
    by_line = {check.line: number for check, (number, _) in zip(checks, examples)}
    for check, said in failed:
        out[by_line[check.line]] = ("disagrees", said)
    for text in unchecked:
        line = next((line for line in by_line if text.startswith(line + " (") or text == line), None)
        if line is not None:
            out[by_line[line]] = ("unchecked", text[len(line):].strip(" ()"))
    return out


_SPEC_JS = r"""// Written by the harness for the brief's own examples, then removed.
import { test, expect } from '@playwright/test';

const CASES = %s;
const TOKEN_KEYS = ['token', 'access_token', 'accessToken', 'jwt', 'id_token'];

function holds(want, got) {
  if (want === null) return got === null;
  if (typeof want === 'boolean' || typeof got === 'boolean') return want === got;
  if (Array.isArray(want)) {
    if (!Array.isArray(got)) return false;
    let at = 0;
    for (const item of want) {
      while (at < got.length && !holds(item, got[at])) at++;
      if (at >= got.length) return false;
      at++;
    }
    return true;
  }
  if (typeof want === 'object') {
    if (got === null || typeof got !== 'object' || Array.isArray(got)) return false;
    return Object.keys(want).every((key) => Object.prototype.hasOwnProperty.call(got, key) && holds(want[key], got[key]));
  }
  if (typeof want === 'number') return typeof got === 'number' && Math.abs(want - got) < 1e-9;
  return want === got;
}

function inner(body) {
  return body && typeof body === 'object' && !Array.isArray(body) ? body : {};
}

for (const c of CASES) {
  if (c.kind === 'http') {
    test(c.title, async ({ request }) => {
      let id, token;
      for (const [n, r] of c.requests.entries()) {
        if (r.path.includes('{id}') && id === undefined) test.skip(true, %s + ' no record was made before ' + r.path);
        const path = r.path.split('{id}').join(encodeURIComponent(String(id)));
        const options = { method: r.method, headers: token ? { authorization: 'Bearer ' + token } : {}, failOnStatusCode: false };
        if (r.body !== null && r.body !== undefined) options.data = r.body;
        const answer = await request.fetch(path, options);
        const text = await answer.text();
        let body;
        try { body = JSON.parse(text); } catch (error) { body = undefined; }
        const said = 'request ' + (n + 1) + ' ' + r.method + ' ' + path + ' answered ' + answer.status() + ': ' + text.slice(0, 300).replace(/\s+/g, ' ');
        if (r.status !== null && r.status !== undefined) expect(answer.status(), said).toBe(r.status);
        if (r.json !== null && r.json !== undefined) expect(holds(r.json, body), said + ' - which does not hold ' + JSON.stringify(r.json).slice(0, 300)).toBe(true);
        const found = inner(body).id !== undefined ? inner(body).id : inner(inner(body).data).id;
        if (found !== undefined && answer.status() < 300 && (r.method === 'POST' || r.method === 'PUT')) id = found;
        for (const key of TOKEN_KEYS) if (typeof inner(body)[key] === 'string') token = inner(body)[key];
      }
    });
  } else if (c.kind === 'page') {
    test(c.title, async ({ page }) => {
      await page.goto(c.open);
      // An item is found by its text once and then kept by its place: a step may take that text off it (an edit
      // field shown in place of the title), and the next step acts on the same item.
      let pinned = {};
      const items = page.getByRole('listitem');
      async function itemShowing(text) {
        if (pinned[text] === undefined) {
          await expect(items.filter({ hasText: text }).first()).toBeVisible();
          const count = await items.count();
          for (let n = 0; n < count && pinned[text] === undefined; n++) {
            if ((await items.nth(n).innerText()).includes(text)) pinned[text] = n;
          }
        }
        return items.nth(pinned[text]);
      }
      for (const s of c.steps) {
        if (s.reload) { await page.reload(); pinned = {}; continue; }
        const scope = s.in ? await itemShowing(s.in) : page;
        const control = scope.getByRole(s.role, { name: s.name, exact: true });
        if (s.fill !== undefined) await control.fill(s.fill);
        else if (s.check === true) await control.check();
        else if (s.check === false) await control.uncheck();
        else await control.click();
      }
      for (const text of c.shows) await expect(page.locator('body')).toContainText(text);
      for (const text of c.hides) await expect(page.locator('body')).not.toContainText(text);
    });
  }
}
"""

_SPEC_PY = r'''"""Written by the harness for the brief's own examples, then removed."""
import json
import urllib.error
import urllib.parse
import urllib.request

import pytest

CASES = json.loads(%r)
NOT_MADE = %r
TOKEN_KEYS = ("token", "access_token", "accessToken", "jwt", "id_token")


def holds(want, got):
    if want is None:
        return got is None
    if isinstance(want, bool) or isinstance(got, bool):
        return want is got
    if isinstance(want, dict):
        return isinstance(got, dict) and all(k in got and holds(v, got[k]) for k, v in want.items())
    if isinstance(want, list):
        if not isinstance(got, list):
            return False
        at = 0
        for item in want:
            while at < len(got) and not holds(item, got[at]):
                at += 1
            if at >= len(got):
                return False
            at += 1
        return True
    if isinstance(want, (int, float)):
        return isinstance(got, (int, float)) and abs(float(want) - float(got)) < 1e-9
    return want == got


def _call(base_url, method, path, body, token):
    data, headers = None, {}
    if body is not None:
        data = json.dumps(body).encode()
        headers["content-type"] = "application/json"
    if token:
        headers["authorization"] = "Bearer " + token
    request = urllib.request.Request(base_url.rstrip("/") + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:
            return answer.status, answer.read()
    except urllib.error.HTTPError as answer:
        return answer.code, answer.read()


def _inner(body):
    return body if isinstance(body, dict) else {}


@pytest.mark.parametrize("case", CASES, ids=[case["title"] for case in CASES])
def test_brief_example(case, base_url):
    if case["kind"] != "http":
        pytest.skip(NOT_MADE + " a page: this runner sends HTTP requests only")
    made, token = None, None
    for n, r in enumerate(case["requests"], start=1):
        if "{id}" in r["path"] and made is None:
            pytest.skip(NOT_MADE + " no record was made before " + r["path"])
        path = r["path"].replace("{id}", urllib.parse.quote(str(made), safe=""))
        status, raw = _call(base_url, r["method"], path, r["body"], token)
        text = (raw or b"").decode("utf-8", "replace")
        try:
            body = json.loads(text)
        except ValueError:
            body = ValueError
        said = "request %%d %%s %%s answered %%d: %%s" %% (n, r["method"], path, status, " ".join(text[:300].split()))
        if r["status"] is not None:
            assert status == r["status"], said
        if r["json"] is not None:
            assert holds(r["json"], body), said + " - which does not hold " + json.dumps(r["json"])[:300]
        found = _inner(body).get("id", _inner(_inner(body).get("data")).get("id"))
        if found is not None and status < 300 and r["method"] in ("POST", "PUT"):
            made = found
        for key in TOKEN_KEYS:
            if isinstance(_inner(body).get(key), str):
                token = _inner(body)[key]
'''


def _title(number: int, example: Example) -> str:
    return f"brief example {number}: {example.shown()}"[:240]


def _cases(examples: list[tuple[int, Example]]) -> list[dict[str, Any]]:
    cases = []
    for number, example in examples:
        title = _title(number, example)
        if example.kind == "http":
            cases.append({"kind": "http", "title": title, "requests": example.form})
        else:
            cases.append({"kind": "page", "title": title, **example.form})
    return cases


def spec_for(runner_name: str, examples: list[tuple[int, Example]]) -> str:
    """The runner's spec holding the request and page examples, one test each, titled by their number."""
    cases = _cases(examples)
    if runner_name == "pytest":
        return _SPEC_PY % (json.dumps(cases), NOT_MADE)
    return _SPEC_JS % (json.dumps(cases), json.dumps(NOT_MADE))


#: The names a Playwright suite's own configuration takes, in the order looked for.
_PLAYWRIGHT_CONFIGURATIONS = ("playwright.config.js", "playwright.config.mjs", "playwright.config.cjs",
                              "playwright.config.ts", "playwright.config.mts")


def _a_playwright_configuration(project: Path) -> str:
    """The project's own Playwright configuration file, "" when it has none."""
    return next((name for name in _PLAYWRIGHT_CONFIGURATIONS if (project / name).is_file()), "")


def _served(examples: list[tuple[int, Example]], root: Path, project: str, found: Any,
            runner: Any) -> dict[int, tuple[str, str]]:
    """The request and page examples run through the pack's probe runner (`interface_contract.PROBE_RUNNERS`)."""
    from app.acceptance import interface_contract as contract_lines
    from app.acceptance import suite

    if not examples:
        return {}
    name = found[0].probe_runner if found else ""
    base = contract_lines.PROBE_RUNNERS.get(name)
    if base is None and (config := _a_playwright_configuration(root / project)):
        # A setup no pack covers, proven with a Playwright suite of its own (a `.ts` configuration): its examples go
        # through that configuration as a pack's would. Measured on the first replay: a page product's fifteen
        # examples were all unchecked for want of a runner.
        name, base = "playwright", {**contract_lines.PROBE_RUNNERS["playwright"], "base_config": config}
    if base is None:
        return {number: ("unchecked", "no runner on this stack sends a request or opens a page")
                for number, _ in examples}
    source = spec_for(name, examples)
    probe = {**base, "checks": lambda _web, _bodies=None: source}
    if probe.get("file"):
        where = suite.location(root)
        probe["file"] = f"{where[1] if where else 'acceptance'}/{PYTEST_FILE}"
        probe["command"] = tuple(probe["file"] if part == contract_lines.PYTEST_PROBE_FILE else part
                                 for part in probe["command"])
    report = contract_lines._the_probe_s_report(root / project, project, probe, [], runner)  # noqa: SLF001
    out = {number: ("unchecked", "the runner wrote no report") for number, _ in examples}
    for test in getattr(report, "tests", None) or []:
        found_number = _TITLE.search(str(getattr(test, "name", "")))
        if not found_number or int(found_number.group(1)) not in out:
            continue
        outcome, message = str(getattr(test, "outcome", "")), " ".join(str(getattr(test, "message", "")).split())
        if outcome == "passed":
            out[int(found_number.group(1))] = ("agrees", "")
        elif outcome == "skipped":
            out[int(found_number.group(1))] = ("unchecked", message.replace(NOT_MADE, "").strip()[:200]
                                               or "skipped")
        else:
            out[int(found_number.group(1))] = ("disagrees", message[:400])
    return out


def run(repo_root: str | Path, examples: Sequence[Example], *, runner: Any = None,
        brief: str = "") -> list[Outcome]:
    """Each example run against the product in `repo_root`; an example that cannot be run is unchecked. Never raises."""
    from app.acceptance import suite
    from app.stacks import contract

    root = Path(repo_root)
    numbered = list(enumerate(examples, start=1))
    results: dict[int, tuple[str, str]] = {}
    try:
        found = contract.the_pack(root)
        record = found[1] if found else (contract.read(root) or {})
        from app.acceptance.interface_contract import _the_folder_the_run_pinned

        project = str(record.get("project") or "") or _the_folder_the_run_pinned(root)
        run_with = runner or suite._sandbox_runner(root)  # noqa: SLF001 - the suite's own runner
        results.update(_commands([(n, e) for n, e in numbered if e.kind == "command"], root, project, run_with, brief))
        results.update(_calls([(n, e) for n, e in numbered if e.kind == "call"], root, project, found, run_with))
        results.update(_served([(n, e) for n, e in numbered if e.kind in ("http", "page")], root, project, found,
                               run_with))
    except Exception as error:  # noqa: BLE001 - what was not run is unchecked, never failed
        logger.debug("Could not run the brief's examples", exc_info=True)
        results = {n: results.get(n, ("unchecked", f"could not be run: {str(error)[:120]}")) for n, _ in numbered}
    outcomes = [Outcome(example, *results.get(number, ("unchecked", "not run"))) for number, example in numbered]
    for outcome in outcomes:
        if outcome.verdict == "disagrees":
            outcome.locked = the_locked_lines_making(root, outcome.example)
    return outcomes


# --- the locked suite's lines that make the same case ----------------------------------------------------------------

_A_QUOTED = re.compile(r"\"((?:[^\"\\\n]|\\.){3,})\"|'((?:[^'\\\n]|\\.){3,})'")
_SUITE_FILES = ("*.py", "*.js", "*.mjs", "*.cjs", "*.ts", "*.mts", "*.go", "*.rs", "*.java", "*.cs", "*.php", "*.rb")
#: The most suite lines one disagreement names.
MOST_LOCKED_LINES = 3


def _literals(example: Example) -> list[str]:
    """The texts an example gives its product, as a test making the same case would write them."""
    form = example.form
    found: list[str] = []
    if example.kind == "call":
        found = [a or b for a, b in _A_QUOTED.findall(form["call"])]
        found += re.findall(r"(?<![\w.])-?\d+(?:\.\d+)?(?![\w.])", form["call"].split("(", 1)[-1]) if not found else []
    elif example.kind == "command":
        words = shlex.split(form["run"]) if form["run"] else []
        found = [word for word in words[1:] if not word.startswith("-") and word not in (form.get("files") or {})]
        found += [line.strip() for text in (form.get("files") or {}).values() for line in text.splitlines()
                  if len(line.strip()) >= 4][:3]
    elif example.kind == "http":
        for step in form:
            body = step.get("body")
            if isinstance(body, dict):
                found += [value for value in body.values() if isinstance(value, str)]
    else:
        found = [step["fill"] for step in form.get("steps") or [] if step.get("fill")]
    return [text for text in dict.fromkeys(found) if len(text.strip()) >= 3]


def the_locked_lines_making(repo_root: str | Path, example: Example) -> list[str]:
    """`file:line` of the locked suite's lines that give the product what `example` gives it - the test that holds
    the opposite of the brief, or makes the case and does not hold it. At most `MOST_LOCKED_LINES`. Never raises."""
    from app.acceptance import suite

    try:
        folder = suite.directory(repo_root)
        literals = _literals(example)
        if folder is None or not folder.is_dir() or not literals:
            return []
        out: list[str] = []
        project = folder.parent
        for pattern in _SUITE_FILES:
            for path in sorted(folder.rglob(pattern)):
                if "node_modules" in path.parts:
                    continue
                for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                    if any(literal in line for literal in literals):
                        out.append(f"{path.relative_to(project).as_posix()}:{number}")
                        if len(out) >= MOST_LOCKED_LINES:
                            return out
        return out
    except Exception:  # noqa: BLE001 - a line not named is said as none found
        logger.debug("Could not read the locked suite for an example", exc_info=True)
        return []


# --- at release -------------------------------------------------------------------------------------------------------

def gaps(outcomes: Sequence[Outcome]) -> list[str]:
    """A gap that blocks for each disagreement, ruled for the brief: its sentence, the example, what the product did,
    and the locked suite's lines that make the same case (the test to reopen)."""
    out = []
    for outcome in outcomes:
        if outcome.verdict != "disagrees":
            continue
        example = outcome.example
        locked = (f" The locked suite makes the same case at {', '.join(outcome.locked)}: that test holds the opposite "
                  "of the brief or does not hold it, so it is reopened to the brief's result."
                  if outcome.locked else " No locked test makes this case.")
        out.append(f"{SAID} (written from the brief alone, never from the specification): the brief says "
                   f"\"{example.sentence}\"" + (f" ({example.property})" if example.property else "")
                   + f"; {example.shown()} - {outcome.said or 'it does not'}.{locked}")
    return out


def _brief_key(brief: str) -> str:
    return hashlib.sha256(str(brief).encode("utf-8")).hexdigest()[:16]


def kept_or_written(repo_root: str | Path, brief: str, author: Author) -> list[Example]:
    """The examples written from `brief`: kept from an earlier asking of the same brief, else written by `author` and
    kept. Never raises."""
    path = Path(repo_root) / KEPT
    key = _brief_key(brief)
    try:
        kept = json.loads(path.read_text(encoding="utf-8"))
        if kept.get("brief") == key:
            return from_dicts(kept.get("examples") or [], brief)
    except (OSError, ValueError, AttributeError):
        pass
    examples = author(brief)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"brief": key, "examples": [e.as_dict() for e in examples]}, indent=1),
                        encoding="utf-8")
    except OSError:
        logger.debug("Could not keep the brief's examples", exc_info=True)
    return examples


def _recorded(**fields: Any) -> None:
    try:
        from app.observability.transcript import _run_id_from_config, record

        record(_run_id_from_config(), STAGE, RECORD, **fields)
    except Exception:  # noqa: BLE001 - a record must never fail the release it records
        pass


def at_release(repo_root: str | Path, model_for: Callable[[], Any], *, brief: str | None = None,
               author: Author | None = None, runner: Any = None) -> list[str]:
    """With the switch on: the brief's examples (`kept_or_written`) run against the product, each agreement and
    disagreement recorded, and a gap for each disagreement (`gaps`); [] with it off or no brief kept. Never raises."""
    if not enabled():
        return []
    try:
        from app.acceptance.interface_contract import the_brief_kept

        text = brief if brief is not None else the_brief_kept(repo_root)
        if not str(text or "").strip():
            return []
        examples = kept_or_written(repo_root, str(text), author or author_with(model_for))
        if not examples:
            _recorded(examples=0, agrees=0, disagrees=0, unchecked=0)
            return []
        outcomes = run(repo_root, examples, runner=runner, brief=str(text))
        counts = {verdict: sum(o.verdict == verdict for o in outcomes) for verdict in ("agrees", "disagrees",
                                                                                         "unchecked")}
        _recorded(examples=len(outcomes), **counts, outcomes=[o.as_dict() for o in outcomes])
        logger.info("The brief's examples at release: %d agree, %d disagree, %d unchecked", counts["agrees"],
                    counts["disagrees"], counts["unchecked"])
        return gaps(outcomes)
    except Exception:  # noqa: BLE001 - the release says nothing it cannot measure
        logger.warning("Could not run the brief's examples at release", exc_info=True)
        return []


__all__ = ["Author", "Example", "KEPT", "MOST_EXAMPLES", "ON_BY_DEFAULT", "Outcome", "RECORD", "SAID", "SYSTEM",
           "at_release", "author_with", "enabled", "from_dicts", "gaps", "holds", "kept_or_written", "read",
           "request", "run", "spec_for", "the_locked_lines_making", "what_a_command_did"]


declare_switch("BRIEF_ONLY_EXAMPLES_AT_RELEASE", "Acceptance criteria", signal=SAID, review_by="2027-01-22")
