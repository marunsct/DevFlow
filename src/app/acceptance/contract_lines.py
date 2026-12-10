"""Interface-contract lines written by the harness from structured fields, and held readable when the specification
is written (Fable deep review 2026-12-10, B8).

Measured over fifteen runs: every run shipped "N line(s) of the interface contract were not checked at release"; the
design review raised lines that followed none of the forms as a major finding in three runs, and the runs went on
with them unchanged. A line the model writes as free text can follow no form; a line the harness writes from the
model's fields follows one by construction.

So the specification's `interface_contract` takes each entry as an object of fields - a route's method, path, what
the request is for and the statuses it answers; a page control's path, ARIA role and name; a command, its exit code and
what it prints - and the harness writes the line from it (`render`). A line still written as text is kept as written.
When the specification is written, each line no reader can check is asked for once more, as fields; one still
unreadable is moved out of the contract into `api_and_event_contracts`, said so, rather than named unchecked at
release (`with_the_contract_readable`). A library's lines stay text in its call form (`contract_calls`).
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

logger = logging.getLogger(__name__)

#: Where a line no reader can check goes when the specification is written, and how it is said there.
MOVED_TO = "api_and_event_contracts"
MOVED_SAID = "Not an interface-contract line (no form the harness can check), kept here as written"
#: The transcript record of a contract held readable.
RECORD = "contract_lines_held_readable"

_A_CRITERION = re.compile(r"^(?:AC|CR)-\d+$")
_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")


class ContractEntry(BaseModel):
    """One contract line as fields; the harness writes the line from them. Fill the fields of one form only."""

    model_config = ConfigDict(extra="allow")

    criterion: str = Field(description="The criterion the line serves, as `AC-3`.")
    method: str = Field(default="", description="A route: its method (GET, POST, PUT, PATCH or DELETE).")
    path: str = Field(default="", description="A route: its path as the routes above give it, `/api/orders/{id}`.")
    condition: str = Field(default="", description="A route: what the request is, when it is not a bare one: "
                                                   "`for an id no order has`, `with an empty title`.")
    statuses: list[int] = Field(default_factory=list, description="A route: every status it may answer with.")
    page: str = Field(default="", description="A page control: the path of the page a visitor opens directly.")
    role: str = Field(default="", description="A page control: its ARIA role (`textbox`, `link`, `heading`).")
    name: str = Field(default="", description="A page control: its accessible name.")
    command: str = Field(default="", description="A command: the command and its arguments as a person types them.")
    exit: int | None = Field(default=None, description="A command: the exit code it ends with.")
    stdout: str = Field(default="", description="A command: text it prints, when the line checks what it prints.")


def _criterion(value: Any) -> str:
    text = str(value if value is not None else "").strip().upper()
    if re.fullmatch(r"\d+", text):
        text = f"AC-{text}"
    return text if _A_CRITERION.match(text) else ""


def _statuses(entry: dict[str, Any]) -> list[str]:
    found = entry.get("statuses")
    if found in (None, "", []):
        found = entry.get("status")
    return list(dict.fromkeys(re.findall(r"\b[1-5]\d\d\b", json.dumps(found) if not isinstance(found, str) else found)))


def _plain(value: Any) -> str:
    return " ".join(str(value if value is not None else "").split())


def _written(entry: dict[str, Any]) -> str:
    """The line an entry's fields give, or "" when they give none."""
    criterion = _criterion(entry.get("criterion"))
    if not criterion:
        return ""
    method, path = _plain(entry.get("method")).upper(), _plain(entry.get("path") or entry.get("route"))
    if method:
        statuses, condition = _statuses(entry), _plain(entry.get("condition")).replace("->", "")
        if method not in _METHODS or not path.startswith("/") or not statuses:
            return ""
        return f"{criterion} {method} {path}{' ' + condition if condition else ''} -> {' or '.join(statuses)}"
    role, name = _plain(entry.get("role")).lower(), _plain(entry.get("name"))
    if role:
        page = _plain(entry.get("page") or path or "/")
        if not page.startswith("/") or not name or '"' in name or not re.fullmatch(r"[a-z][a-z0-9-]*", role):
            return ""
        return f'{criterion} page {page} {role} "{name}"'
    command = _plain(entry.get("command")).strip("`").strip()
    code = entry.get("exit", entry.get("exit_code"))
    if command:
        if isinstance(code, bool) or not re.fullmatch(r"\d+", _plain(code)):
            return ""
        stdout = str(entry.get("stdout") or "")
        if not stdout:
            return f"{criterion} command {command} -> exit {int(_plain(code))}"
        quote = "'" if "'" not in stdout else '"' if '"' not in stdout else ""
        if not quote or "\n" in stdout:
            return ""
        return f"{criterion} command {command} -> stdout {quote}{stdout}{quote} exit {int(_plain(code))}"
    return ""


def render(entry: Any) -> str:
    """A contract line from one entry: a line written as text is kept as written; an object's line is written from its
    fields, and an object whose fields give no line is kept as its fields' text, so the readers name it unreadable."""
    if isinstance(entry, str):
        return entry
    if isinstance(entry, BaseModel):
        entry = entry.model_dump()
    if not isinstance(entry, dict):
        return _plain(entry)
    if isinstance(entry.get("line"), str) and entry["line"].strip():
        return entry["line"]
    return _written(entry) or "; ".join(f"{key}: {_plain(value)}" for key, value in entry.items()
                                        if value not in (None, "", []))


def rendered(value: Any) -> Any:
    """The specification's `interface_contract` as lines, each object written by `render`; any other value as it is."""
    if isinstance(value, (list, tuple)):
        return [line for line in (render(entry) for entry in value) if line.strip()]
    return value


def unreadable(lines: list[str], *, library: bool) -> list[int]:
    """The places of the lines no reader can check: those that follow no form, and a call of the product's own code on
    a product that is no library (nothing at its release makes a call)."""
    from app.acceptance.interface_contract import parse

    out: list[int] = []
    for at, line in enumerate(lines):
        checks, unread = parse([line])
        if unread or not checks or (not library and any(check.kind == "call" for check in checks)):
            out.append(at)
    return out


def request(lines: list[str], places: list[int], *, library: bool) -> str:
    """What the model is asked for the lines no reader can check."""
    numbered = "\n".join(f"{n}. {lines[at]}" for n, at in enumerate(places, 1))
    form = (
        "Write each again as one line of the library's call form, as text: the criterion, then `call`, the call in "
        "the library's language and what it gives, as `AC-2 call ledger.total([1, 2]) -> 3`."
        if library else
        "Write each again as one object of fields, from which the harness writes the line: a route "
        '`{"criterion": "AC-3", "method": "GET", "path": "/api/orders/{id}", "condition": "for an id no order has", '
        '"statuses": [404]}`, a control on a page a visitor opens directly `{"criterion": "AC-1", "page": "/login", '
        '"role": "textbox", "name": "Email"}` (its ARIA role and accessible name), or a command `{"criterion": '
        '"AC-5", "command": "ledger add 12.50", "exit": 0, "stdout": "total: 12.50"}` (`stdout` only when the line '
        "checks what it prints). One control or one route a line. A call of the product's own code is no line of "
        "this product's contract: write the route, the page control or the command a person uses for that behaviour."
    )
    return "\n\n".join((
        "These lines of a software product's interface contract follow none of the forms the harness can check, so "
        "nothing would check them at its release.",
        "--- The lines ---\n" + numbered,
        form,
        "Reply with one JSON object and nothing else: its keys are the lines' numbers, each value the line written "
        "again, or null for a line that names no route, page control or command.",
    ))


def _answers(model: Any, text: str) -> dict[str, Any]:
    from langchain_core.messages import HumanMessage, SystemMessage

    from app.agents.thinking import without_reasoning
    from app.graph.specification_parts import _the_object_in
    from app.observability.direct_calls import config_for_this_run

    try:
        reply = without_reasoning(model).invoke([
            SystemMessage(content="You write the interface contract of a software technical specification as JSON."),
            HumanMessage(content=text),
        ], **config_for_this_run("principal_architect"))
    except Exception as error:  # noqa: BLE001 - the lines are moved out as they are
        logger.info("The contract's unreadable lines could not be asked again: %s", str(error)[:200])
        return {}
    found = _the_object_in(reply) or {}
    return {str(key).strip().rstrip("."): value for key, value in found.items()}


def _recorded(**fields: Any) -> None:
    try:
        from app.observability.transcript import _run_id_from_config, record

        record(_run_id_from_config(), "principal_architect", RECORD, **fields)
    except Exception:  # noqa: BLE001 - a record must never fail the stage it records
        pass


def with_the_contract_readable(specification: Any, model: Any, *, library: bool) -> Any:
    """`specification` with every contract line one the readers can check: each one no reader can is asked for once
    more (one call), and one still unreadable is moved out of the contract into `api_and_event_contracts`, said so.

    `model` may be a function that builds it, called only when a line needs asking. Unchanged when every line can be
    checked. Never raises."""
    try:
        lines = [str(line) for line in (getattr(specification, "interface_contract", None) or [])]
        places = unreadable(lines, library=library)
        if not places:
            return specification
        if callable(model) and not hasattr(model, "invoke"):
            model = model()
        answers = _answers(model, request(lines, places, library=library)) if model is not None else {}
        kept, moved, rewritten = list(lines), [], 0
        for n, at in enumerate(places, 1):
            answer = answers.get(str(n))
            again = render(answer) if answer not in (None, "", {}) else ""
            if again and not unreadable([again], library=library):
                kept[at], rewritten = again, rewritten + 1
            else:
                kept[at] = None
                moved.append(lines[at])
        update = {"interface_contract": [line for line in kept if line is not None]}
        if moved:
            update[MOVED_TO] = [*(getattr(specification, MOVED_TO, None) or []),
                                *(f"{MOVED_SAID}: {line}" for line in moved)]
        _recorded(unreadable=len(places), rewritten=rewritten, moved=len(moved))
        logger.info("Contract lines no reader could check: %d, written again %d, moved out %d", len(places),
                    rewritten, len(moved))
        return specification.model_copy(update=update)
    except Exception:  # noqa: BLE001 - the specification as it was; the review still names the lines
        logger.debug("The contract could not be held readable", exc_info=True)
        return specification


__all__ = ["ContractEntry", "MOVED_SAID", "MOVED_TO", "RECORD", "render", "rendered", "request", "unreadable",
           "with_the_contract_readable"]
