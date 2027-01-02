"""The architect's interface contract, locked with the suite and checked at release (plan items C and J.3).

Owner decision 2026-10-18. The release trusted one artifact, the locked suite,
and a suite's repairs can weaken it. These checks are compiled from a
contract the architect writes in the specification - one strict line per
route, page control or command, each naming its criterion - so they need no
model and cannot be loosened by repairing the suite:

    AC-3 GET /api/notes -> 200
    AC-1 page /login textbox "Email"
    AC-5 command notes add milk -> exit 0

Compiled from the contract, never from the brief's prose: a check made up from
a criterion's words would probe a route nobody specified. The contract is
recorded when the suite is locked. At release, a check that fails is a
completion gap for the first runs, not a block - a page control behind a
sign-in, say, is not shown at a bare visit, and the record says so.

Routes and page controls run through the pack's probe runner (Playwright,
which starts the product the same way for every web pack). Commands run as
themselves, through the sandbox, on every pack. A line nothing can check - a
route on a pack with no probe runner, a route with a parameter in it - is said
to be unchecked at release, never left out in silence (Initiative AU).
"""

from __future__ import annotations

from types import SimpleNamespace

import json
import logging
import re
import shutil
from dataclasses import asdict, dataclass, replace
from functools import partial
from pathlib import Path
from typing import Any

from app.acceptance import contract_calls, what_went_wrong
from app.switches import BUILT, declare_switch

logger = logging.getLogger(__name__)

#: The criterion a line serves; a line naming several serves the first. One
#: specification wrote "AC-1 AC-2 AC-3 POST /auth/register -> 201".
_CRITERION = r"((?:AC|CR)-\d+)(?:[\s,]+(?:AC|CR)-\d+)*"
#: One or more statuses: `-> 200`, `-> 200 or 404`, `-> 200 or 400/422 or 404`.
_HTTP = re.compile(_CRITERION + r"\s+(GET|POST|PUT|PATCH|DELETE)\s+(/\S*)\s*->\s*(\d{3}(?:\s*(?:or|/|,|\|)\s*\d{3})*)\s*$")
#: A page control: the role and its name last, with any words naming where on
#: the page it sits between the path and the role - one specification wrote 26
#: of its page lines as `page /dashboard form textbox "Title"`, and every one
#: was set aside as following no form.
#: An HTTP line naming several methods or saying what it is for between its path and its arrow:
#: `AC-3, AC-4 GET/PUT/DELETE /notes/{id} for non-existent -> 404`. Measured on one run: six of eight lines were
#: written so, none was read, and none was checked at release.
_HTTP_SEVERAL = re.compile(
    _CRITERION + r"\s+((?:GET|POST|PUT|PATCH|DELETE)(?:\s*/\s*(?:GET|POST|PUT|PATCH|DELETE))*)\s+(/\S*)"
    r"((?:\s+(?!->)\S+)*?)\s*->\s*(\d{3}(?:\s*(?:or|/|,|\|)\s*\d{3})*)\s*$"
)
#: An HTTP line with no criterion before it: `GET /health -> 200`.
_HTTP_WITHOUT_ITS_CRITERION = re.compile(
    r"((?:GET|POST|PUT|PATCH|DELETE)(?:\s*/\s*(?:GET|POST|PUT|PATCH|DELETE))*)\s+(/\S*)"
    r"((?:\s+(?!->)\S+)*?)\s*->\s*(\d{3}(?:\s*(?:or|/|,|\|)\s*\d{3})*)\s*$"
)
#: Ids before a route that are no criterion's: `AC-health GET /health -> 200`.
_IDS_THAT_ARE_NOT_NUMBERS = re.compile(
    r"^(?:(?:AC|CR)-[A-Za-z][\w-]*[\s,]+)+(?=(?:GET|POST|PUT|PATCH|DELETE)\b)"
)
_PAGE = re.compile(_CRITERION + r"\s+page\s+(/\S*)\s+(?:[\w-]+\s+)*?([a-z]+)\s+\"([^\"]+)\"\s*$")
_COMMAND = re.compile(_CRITERION + r"\s+command\s+(.+?)\s*->\s*exit\s+(\d+)\s*$")
#: A command line with what it prints before its exit code: `-> stdout 'hello-world' exit 0`, or in words,
#: `-> prints JSON counts and exits 0`. The printed text is checked; words are kept as the line's note.
_COMMAND_WITH_OUTPUT = re.compile(
    _CRITERION + r"\s+command\s+(.+?)\s*->\s*(?:stdout\s+(['\"])(.*?)\3|(\w[^'\"]*?))\s+(?:and\s+)?exits?\s+(\d+)\s*$")
#: The same with the exit code first: `-> exit 0 stdout 'words: 2'` (LF.2029). Measured on one run: all seven command
#: lines were written so, none was read, and the release checked none of them.
_COMMAND_EXIT_THEN_OUTPUT = re.compile(
    _CRITERION + r"\s+command\s+(.+?)\s*->\s*exits?\s+(\d+)\s*,?\s+(?:and\s+)?stdout\s+(['\"])(.*?)\4\s*$")

#: A page line in none of the forms, read by its quoted name and the role word before it (`_lenient_page`).
_A_PAGE_LINE = re.compile(_CRITERION + r"\s+page\s+(?:(/\S*)\s+)?(.*?)\"([^\"]+)\"(.*)$")
#: An element named by its label: `page / input[aria-label="Title"] required`.
_A_LABELLED_ELEMENT = re.compile(_CRITERION + r"\s+page\s+(?:(/\S*)\s+)?(?:\S+\s+)*?([a-z][a-z0-9]*)\[aria-label=\"([^\"]+)\"\](.*)$")
#: What may follow the name: attributes (`type="text"`, `required`), never another name or a selector.
_ATTRIBUTES_ONLY = re.compile(r"^(?:\s+[\w-]+(?:=\"[^\"]*\")?)*\s*$")
#: ARIA roles a page line may name, and the elements written for them.
_ARIA_ROLES = frozenset({
    "alert", "article", "banner", "button", "cell", "checkbox", "columnheader", "combobox", "dialog", "form", "grid",
    "heading", "img", "link", "list", "listbox", "listitem", "main", "navigation", "option", "progressbar", "radio",
    "region", "row", "rowheader", "search", "searchbox", "spinbutton", "status", "switch", "tab", "table", "tablist",
    "tabpanel", "textbox"})
_ELEMENT_ROLES = {"input": "textbox", "textarea": "textbox", "select": "combobox", "a": "link", "img": "img",
                  "ul": "list", "ol": "list", "li": "listitem", "nav": "navigation", "h1": "heading", "h2": "heading",
                  "h3": "heading", "h4": "heading", "h5": "heading", "h6": "heading", "tr": "row", "td": "cell",
                  "th": "columnheader", "dropdown": "combobox", "field": "textbox"}
#: Roles of a message shown after an action (a save, a failed delete): a bare visit cannot provoke one.
_ROLES_SHOWN_AFTER_AN_ACTION = frozenset({"alert", "status"})


#: Why a page line naming its control by a word that is no ARIA role is never probed.
NAMES_NO_ROLE = "names no role a probe can find"


#: Roles that hold a part of a page, and the names a line gives the whole page when it means all of it.
_CONTAINER_ROLES = frozenset({"region", "main", "group", "document"})
_THE_PAGE_ITSELF = frozenset({"document", "page", "body", "viewport"})


def why_a_bare_visit_cannot_check(check: "Check") -> str:
    """Why a page line is never probed at a bare visit, or "" when it is.

    Measured on a fullstack run that passed every hidden and quality test: `page / message "Failed to delete bookmark"`
    was probed as a role named `message`, which no page has, and the release was "not deliverable" on it. A word that
    is no ARIA role gives the probe nothing to find, and an alert or a status is shown only after an action.
    """
    if check.kind != "page":
        return ""
    role = _ELEMENT_ROLES.get(check.role, check.role)
    if role not in _ARIA_ROLES:
        return NAMES_NO_ROLE
    if role in _ROLES_SHOWN_AFTER_AN_ACTION:
        return "a message shown after an action; a bare visit cannot provoke it"
    # Measured: `region "document"` for "no sideways scrolling" read as a missing region on a product that kept it.
    if role in _CONTAINER_ROLES and check.name.strip().casefold() in _THE_PAGE_ITSELF:
        return "names the page itself, not a part of it"
    return ""


def _lenient_page(line: str) -> Check | None:
    """A page line written near the form, read when nothing else is unsure; None otherwise.

    Measured over 274 scored runs: 87 carried page lines no check was compiled from, written with a file after the
    path (`page / index.html textbox "Title"`), attributes after the name (`... input "Title" type="text"`) or the
    element for its role. The quoted name and the word just before it are taken; the role must be one the page
    check knows, so a selector (`a[href=...] text "x"`) or an unknown word is still left unread.
    """
    written = line
    # A name in single quotes, where the line has no double ones: `button 'Add'`.
    if '"' not in line:
        line = re.sub(r"'([^']+)'", r'"\1"', line)
    if (labelled := _A_LABELLED_ELEMENT.match(line)) and _ATTRIBUTES_ONLY.match(labelled[5]):
        word, name, path = labelled[3].lower(), labelled[4], labelled[2]
    elif (match := _A_PAGE_LINE.match(line)) and _ATTRIBUTES_ONLY.match(match[5]) and '"' not in match[3]:
        words = match[3].split()
        if not words or not re.fullmatch(r"[a-z][a-z0-9]*", words[-1].lower()):
            return None
        word, name, path = words[-1].lower(), match[4], match[2]
    else:
        return None
    role = word if word in _ARIA_ROLES else _ELEMENT_ROLES.get(word)
    if role is None:
        return None
    # No path written: the product's page, the one a file name such as `index.html` serves.
    return Check(labelled[1] if labelled else match[1], "page", written, path=path or "/", role=role, name=name)

#: A parenthesised note after the arrow with a status before it: "-> 201 (with Note object) or 400".
_A_NOTE_AMONG_THE_STATUSES = re.compile(r"(->\s*\d{3}(?:\s*(?:or|/|,|\|)\s*\d{3})*)\s*\([^()]*\)")
#: A parenthesised note at the end of a line: "-> 200 (updates the field)".
_A_TRAILING_NOTE = re.compile(r"\s+\([^()]*\)\s*$")
#: A word naming the line's kind before its method: `AC-1 route POST /notes -> 201`. Measured on one run: told its lines
#: followed no form, the architect wrote all sixteen so, after the review's own `page ...` and `command ...` examples,
#: and none was read.
_A_KIND_BEFORE_THE_METHOD = re.compile(
    r"^(" + _CRITERION + r")\s+(?:route|http|endpoint|api|request|call)\s+(?=(?:GET|POST|PUT|PATCH|DELETE)\b)", re.I)
#: What a line is for, or what it gives, said after its statuses: `-> 404 for an id no note has`, `-> 201 application/json`,
#: `-> 200 ordered by id ASC` (measured on one run: five of its lines were written so and none was read at release).
#: Moved before the arrow, where the several-methods form keeps it as the line's note.
_A_REASON_AFTER_THE_STATUSES = re.compile(
    r"(\s*->\s*\d{3}(?:\s*(?:or|/|,|\|)\s*\d{3})*)\s+(?![|/,(]|(?:or|and)\b)(\D.*)$", re.I)

#: Where the compiled checks are written, inside the project, for one release run.
CHECK_DIR = "harness-contract"
CONFIG_FILE = "playwright.contract.config.mjs"
REPORT_FILE = "test-results/contract.xml"

#: Checks run at most, so a long contract stays a seconds-long release step.
MOST_CHECKS = 40

#: A route with a parameter in it, `/api/notes/{id}` or `/notes/:id`: probed as
#: written it asks for a record called "{id}", so it is unchecked rather than failed.
_A_TEMPLATE = re.compile(r"\{[^}]*\}|/:[A-Za-z_]")


#: A route parameter in angle brackets, bare or with a converter before its name: `<id>`, `<int:expense_id>`,
#: `<path:name>`.
_A_BRACKETED_PARAMETER = re.compile(r"<(?:[A-Za-z_]\w*(?:\([^<>()]*\))?:)?([A-Za-z_]\w*)>")


def _in_braces(path: str) -> str:
    """`path` with each parameter written in angle brackets read as the `{name}` every probe fills, and without the
    punctuation of the sentence it ends.

    Measured on one run: `AC-05 DELETE /expenses/<int:expense_id> -> 204` was sent at release as written, to a path
    no record has, and the 404 a working product gave failed the line, on a product that passed every hidden test:
    no probe read `<int:expense_id>` as a parameter, so no record was made first.
    """
    path = without_its_sentence_s_end(path)
    return _A_BRACKETED_PARAMETER.sub(r"{\1}", path) if "<" in path else path


def without_its_sentence_s_end(path: str) -> str:
    """A route with the punctuation of the sentence it ends taken off: `/health.` is `/health`.

    Measured on one run: the specification wrote `AC-14 GET /health. Answers 200 ... -> 200`, the route was kept as
    `/health.`, and the stranger replay called the 404 a working product gave it a broken README start line. A route
    ends in no such mark; one inside it (`/v1.2/items`, `/files/report.txt`) stays.
    """
    trimmed = path.rstrip(".,;:!?")
    return trimmed if trimmed else path


#: What a route's parameter is probed with: a record no product has, which a product that keeps its contract answers
#: with the 4xx the line allows. Measured on several runs: every `/notes/:id` line went unchecked at release.
A_RECORD_THAT_DOES_NOT_EXIST = "999999999"


def _allowed(check: "Check") -> tuple[int, ...]:
    return tuple(check.statuses or ()) or ((check.status,) if check.status else ())


def _a_refusal_is_allowed(check: "Check") -> bool:
    return any(400 <= code < 500 for code in _allowed(check))


#: Why a line whose every status is a server failure is never asked: named among the lines unchecked at release.
A_SERVER_FAILURE_ONLY = "a server failure, which no request draws from a working product"


def a_server_failure_only(check: "Check") -> bool:
    """Whether every status an HTTP line allows is a 5xx: `GET /items -> 500`, the answer to a store that fails.

    Measured on one run: the contract carried the specification's database-failure answer as a line per route, the
    release asked each with an ordinary request and failed it for the 200 or 204 a working product gave, and the
    product passing every hidden test was "not deliverable". No request a probe or a black-box test sends can make a
    working product's store fail; a 5xx it does give is caught by the route's other lines and the server-error probe.
    """
    allowed = _allowed(check)
    return check.kind == "http" and bool(allowed) and all(code >= 500 for code in allowed)


#: A record named by a number in a route: `/bookmarks/1`, `/notes/999/tags`. Not `/v2` nor `/2fa`: digits only.
_A_LITERAL_ID = re.compile(r"(?<=/)\d+(?=/|$)")


def _a_literal_id_as_a_parameter(check: "Check") -> "Check":
    """`check` with the one record its route names by number read as the route's parameter, `/bookmarks/{id}`.

    Measured over the scored runs: `AC-1 DELETE /api/bookmarks/1 -> 204` was probed at release as written, on a product
    holding no record 1, and reported twelve times as a contract the product does not keep. The specification gave an
    example of the route; a record made first, or one that does not exist, is what such a line is about.
    """
    from dataclasses import replace as _with

    if check.kind != "http" or _A_TEMPLATE.search(check.path) or len(_A_LITERAL_ID.findall(check.path)) != 1:
        return check
    return _with(check, path=_A_LITERAL_ID.sub("{id}", check.path))


#: A route parameter's value that is no number: any answer under 500 passes, whatever the product's id looks like.
AN_ID_THAT_IS_NOT_A_NUMBER = "not-a-number"


def with_an_id_that_is_not_a_number(checks: list["Check"]) -> list["Check"]:
    """Each HTTP line with a route parameter, asked once more with a value that is not a number (for the 5xx probe).

    Measured on the language sweep: `GET /notes/abc` answered 500 on a product that passed every hidden test; the
    probe had sent only a record that does not exist, a number. A slug route answers 404 to it and passes as well.
    """
    from dataclasses import replace as _with

    variants: list[Check] = []
    for check in map(_a_literal_id_as_a_parameter, checks):
        if check.kind == "http" and _A_TEMPLATE.search(check.path):
            variants.append(_with(check, path=re.sub(r"\{[^}]*\}|:[A-Za-z_]\w*", AN_ID_THAT_IS_NOT_A_NUMBER, check.path)))
    return variants


def checkable(checks: list["Check"]) -> list["Check"]:
    """The HTTP and page checks a bare probe can settle, a route's parameters filled with a record that does not exist.

    A route with a parameter, or a write that succeeds only with a body, is checkable when the line allows the 4xx a
    product answers such a probe with; otherwise it stays unchecked, as before.
    """
    from dataclasses import replace as _with

    kept: list[Check] = []
    for check in map(_a_literal_id_as_a_parameter, checks):
        if check.kind not in ("http", "page") or why_a_bare_visit_cannot_check(check) or a_server_failure_only(check):
            continue
        if check.kind == "page":
            check = _with(check, role=_ELEMENT_ROLES.get(check.role, check.role))
        templated = bool(_A_TEMPLATE.search(check.path))
        if (templated or _a_write_that_needs_a_body(check)) and not (check.kind == "http" and _a_refusal_is_allowed(check)):
            continue
        path = re.sub(r"\{[^}]*\}|:[A-Za-z_]\w*", A_RECORD_THAT_DOES_NOT_EXIST, check.path) if templated else check.path
        kept.append(_with(check, path=path))
    return kept


#: A route's parameter, for reading its name.
_A_PARAMETER_NAMED = re.compile(r"\{([^}]*)\}|:([A-Za-z_]\w*)")


def with_a_record_made_first(checks: list["Check"], bodies: list[Any]) -> list["Check"]:
    """The route lines with one parameter that allow only a success, each set to make its record through the contract's write line.

    Measured on recent runs: `AC-3 GET /notes/{id} -> 200` is never probed at release, because no record called
    `999999999` exists and the line allows no 404. The record comes from the contract's own `POST` on the path before
    the parameter, with the specification's example bodies tried in turn; a line with no such write stays unchecked.
    """
    from dataclasses import replace as _with

    checks = [_a_literal_id_as_a_parameter(c) for c in checks]
    writes = {c.path.rstrip("/") for c in checks if c.kind == "http" and c.method == "POST" and _a_write_that_needs_a_body(c)
              and not _A_TEMPLATE.search(c.path)}
    made: list[Check] = []
    for check in checks:
        if (check.kind != "http" or check.note or _a_refusal_is_allowed(check) or a_server_failure_only(check)
                or len(_A_PARAMETER_NAMED.findall(check.path)) != 1):
            continue
        before = _A_PARAMETER_NAMED.split(check.path, maxsplit=1)[0].rstrip("/")
        if before in writes:
            made.append(_with(check, made_through=before, bodies=json.dumps(bodies)))
    return made


#: Why a write asked with the example bodies was skipped: every one was refused, so none is a body it takes.
NO_EXAMPLE_BODY_TAKEN = "the write refused each example body the probes hold"


def with_its_example_body(checks: list["Check"], bodies: list[Any]) -> list["Check"]:
    """Each write line on a route with no parameter that says it succeeds, set to be asked with the example bodies.

    Measured: 41 of the last 60 scored runs listed `AC-n POST /notes -> 201` (and the like) as "a write that succeeds
    only with a body; the probe sends none" at release, while the lock held the specification's example bodies the
    other probes send. Each body is tried in turn until one is not refused; a write that refuses every one is
    unchecked with that reason (`NO_EXAMPLE_BODY_TAKEN`), never failed for it.
    """
    from dataclasses import replace as _with

    if not bodies:
        return []
    return [_with(check, bodies=json.dumps(bodies)) for check in checks
            if _a_write_that_needs_a_body(check) and not _a_refusal_is_allowed(check)
            and not _A_TEMPLATE.search(_a_literal_id_as_a_parameter(check).path)]


def _a_write_with_its_body_test(title: str, check: "Check") -> str:
    """The test of a write line asked with each example body in turn; skipped when every one is refused."""
    allowed = _js(list(_allowed(check)))
    return (
        f"test({title}, async ({{ request }}) => {{\n"
        f"  const bodies = {check.bodies or '[]'};\n"
        "  let answer;\n"
        "  for (const data of bodies) {\n"
        f"    answer = await request.fetch({_js(check.path)}, {{ method: {_js(check.method)}, data, "
        "headers: await signedIn(request), failOnStatusCode: false });\n"
        "    if (answer.status() < 400 || answer.status() >= 500) break;\n"
        "  }\n"
        f"  test.skip(answer === undefined || (answer.status() >= 400 && answer.status() < 500), "
        f"{_js(NO_EXAMPLE_BODY_TAKEN)});\n"
        + _WHAT_IT_SAID_JS
        + f"  expect({allowed}, said).toContain(answer.status());\n"
        "});\n"
    )


def _a_made_record_test(title: str, check: "Check") -> str:
    """The test of `check` on a record made through its write line; skipped, and so unchecked, when none could be made."""
    found = _A_PARAMETER_NAMED.search(check.path)
    name = (found.group(1) or found.group(2)) if found else "id"
    before, after = check.path[:found.start()], check.path[found.end():]
    sent = ", data: bodies[0] ?? {}" if check.method in ("PUT", "PATCH") else ""
    return (
        f"test({title}, async ({{ request }}) => {{\n"
        f"  const bodies = {check.bodies or '[]'};\n"
        "  let made;\n"
        "  for (const data of [...bodies, {}]) {\n"
        f"    made = await request.fetch({_js(check.made_through)}, {{ method: 'POST', data, failOnStatusCode: false }});\n"
        "    if (made.ok()) break;\n"
        "  }\n"
        f"  test.skip(!made.ok(), {_js(MADE_NO_RECORD)});\n"
        "  const record = await made.json().catch(() => ({}));\n"
        f"  const id = record[{_js(name)}] ?? record.id ?? record.data?.id;\n"
        f"  test.skip(id === undefined, {_js(MADE_NO_RECORD)});\n"
        f"  const answer = await request.fetch({_js(before)} + encodeURIComponent(id) + {_js(after)}, "
        f"{{ method: {_js(check.method)}{sent}, failOnStatusCode: false }});\n"
        + _WHAT_IT_SAID_JS
        + f"  expect({_js(list(_allowed(check)))}, said).toContain(answer.status());\n"
        "});\n"
    )


#: Why an emptied-field test was skipped: the write refused its example body whole, so that body is not one it takes.
#: Measured on one run: an emptied `title` was sent to `/signup`, which takes no title, and passed for it.
NOT_THIS_WRITE_S_BODY = "the write refused the example body as it is, so it does not take that body"
#: Why a test of a line on a made record was skipped.
MADE_NO_RECORD = "the contract's write line made no record to probe with"


#: A line that gives a body to say what happens to keys the write does not name.
_ABOUT_EXTRA_KEYS = re.compile(r"\b(?:extra|unknown|unexpected|unrecogni[sz]ed|additional|surplus|undeclared)\s+"
                               r"(?:\w+\s+){0,2}(?:keys?|fields?|propert(?:y|ies)|attributes?|parameters?)\b", re.I)


def _is_about_extra_keys(text: str, start: int, end: int) -> bool:
    """Whether the line holding the example at `text[start:end]` is about keys the write does not name."""
    line = text[text.rfind("\n", 0, start) + 1:(text.find("\n", end) if text.find("\n", end) >= 0 else len(text))]
    return bool(_ABOUT_EXTRA_KEYS.search(line))


def example_bodies(specification: Any, criteria: Any = ()) -> list[dict[str, Any]]:
    """The literal JSON examples the specification's request and data shapes give, those about a request first, then
    the request bodies the product's criteria (`criteria`, their texts) write after a write; [] if none.

    Measured on one run: the brief's criteria wrote `POST /signup and POST /signin with {"username": ...,
    "password": ...}` and `POST /items with {"title": ...}`, the specification did not repeat them, and every body
    probe signed in as no one and was answered 401 at the writes behind the sign-in.
    """
    from app.acceptance.object_literals import read_at

    # A body written right after the write that sends it - `PUT /notes/{id} with {"title": ...}` - is a request body
    # whatever section holds it. Measured on one run: the contracts held only error bodies (`{"detail": ...}`), the
    # request bodies stood in the test cases, and the emptied-field probe found no title to empty; the product
    # accepted an update that emptied it and a hidden test failed.
    sent: list[dict[str, Any]] = []
    extras: list[dict[str, Any]] = []
    texts = [str(entry) for field in ("api_and_event_contracts", "data_contracts", "test_cases", "function_contracts",
                                      "acceptance_criteria")
             for entry in getattr(specification, field, None) or ()]
    for text in [*texts, *(str(text) for text in criteria or ())]:
        for match in _A_WRITE_WITH_ITS_BODY.finditer(text):
            try:
                value, _ = read_at(text[match.end():])
            except ValueError:
                value = _the_fields_written(text[match.end():])
            if isinstance(value, dict) and value and value not in sent:
                (extras if _is_about_extra_keys(text, match.start(), match.end()) else sent).append(value)
    about_a_request: list[dict[str, Any]] = list(sent)
    others: list[dict[str, Any]] = []
    answers: list[dict[str, Any]] = []
    for field in ("data_contracts", "api_and_event_contracts"):
        for entry in getattr(specification, field, None) or ():
            text, at = str(entry), 0
            while (at := text.find("{", at)) >= 0:
                # A shell's `${PORT:-8000}` is a setting's default, not a body: read as script notation it was
                # `{"PORT": -8000}`, an example the probes would send (LF.2211).
                if at and text[at - 1] == "$":
                    at += 1
                    continue
                # JSON, or an example in a script's notation (`{ title: 'My Bookmark' }`, `object_literals`), or a
                # shape naming each field's type (`{title: string, url: string}`), filled from the fields' examples.
                try:
                    value, length = read_at(text[at:])
                except ValueError:
                    typed = _a_typed_shape(text[at:])
                    if typed is None:
                        at += 1
                        continue
                    value, length = _filled(typed[0], texts), typed[1]
                # Without the quoted texts of the examples before it on the line: one run's error reply
                # `{"error": "internal server error"}` followed `{"error": "request body must be valid JSON"}`, whose
                # message made it a request body, and the edge probe sent `error` to a write (LF.2211).
                lead = _A_QUOTED_TEXT.sub('""', text[text.rfind("\n", 0, at) + 1:at])
                if isinstance(value, dict) and value and _is_about_extra_keys(text, at, at + length):
                    extras.append(value)
                    at += length
                    continue
                at += length
                if isinstance(value, dict) and value:
                    # An object that is an element of a list example (`Example: [{"id": 1, ...}]`) is a record as a
                    # read answers with it, whatever else the entry says of "body": its server-given fields are never
                    # a request's.
                    said = "response" if lead.rstrip().endswith("[") else _what_the_example_is(lead)
                    kept = (answers if said == "response" else about_a_request if said == "request"
                            or re.search(r"request|body|input|create", text, re.I) else others)
                    if value not in kept:
                        kept.append(value)
    # A body a write was written with stays first; of the shapes found after, one carrying an `id` is a record as the
    # store keeps it, read back, so the request examples go before it and the cap does not drop them. An example the
    # line itself calls a response or an error's answer comes last: measured on one run, the entry "Returns 400 with
    # {"error": "Invalid JSON"} when request body is not valid JSON" made four error bodies the probes' only examples,
    # and every field the write takes went unasked.
    written = len(sent)
    # A body a line gives to show that unknown keys are ignored carries a key that is no field of the write: probing it
    # as a field (a text sent as its number) asks for a refusal the specification says is never made. Only the keys the
    # other bodies name are kept.
    known = {k for body in [*about_a_request, *others] for k in body}
    for body in extras:
        if (reduced := {k: v for k, v in body.items() if k in known}) and reduced not in [*about_a_request, *others]:
            others.append(reduced)
    # A reply naming none of the fields a request example names is a shape only the product sends - an error's
    # `{"error": ...}` - and its fields are no write's to vary: one run's error reply filled the last example place and
    # the edge probe sent `error` to a write, which ignored it and answered 200, read as a defect (LF.2211). With no
    # request example at all, a reply's shape is still all there is to send, as before.
    if known:
        answers = [body for body in answers if set(body) & known]
    found = about_a_request[written:]
    found = [b for b in found if "id" not in b] + [b for b in found if "id" in b]
    return _within_the_cap([*_covering([*about_a_request[:written], *found]), *others, *answers])


#: A text in double quotes on one line: an earlier example's value, whose words say nothing of the example after it.
_A_QUOTED_TEXT = re.compile(r'"[^"\n]*"')
#: A word before an example saying what it is; the one nearest the example decides. "input" is no such word: an
#: error's shape describes "the input field that failed" right before its example.
_A_REQUEST_WORD = re.compile(r"\b(?:request|payload)\b", re.I)
_A_RESPONSE_WORD = re.compile(r"\b(?:response|responds?|returns?|answers?|replies|reply|errors?)\b|\b[1-5]\d\d\b", re.I)


def _what_the_example_is(lead: str) -> str:
    """"request" or "response" by the word nearest before an example on its line; "" when the line says neither."""
    request = max((m.end() for m in _A_REQUEST_WORD.finditer(lead)), default=-1)
    response = max((m.end() for m in _A_RESPONSE_WORD.finditer(lead)), default=-1)
    if request == response:
        return ""
    return "request" if request > response else "response"


def _covering(bodies: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """`bodies` in their order, at most `MOST_EXAMPLE_BODIES` that carry no secret: first each that brings a field no
    earlier one has, then the rest in order; every one carrying a secret is kept.

    Measured on one run: four bodies the test cases wrote filled the cap, none with the optional date the brief's
    records carry; the specification's whole example held it and was dropped, so no probe sent a date at all.
    """
    plain = [body for body in bodies if not _carries_a_secret(body)]
    chosen: list[dict[str, Any]] = []
    seen: set[str] = set()
    for body in plain:
        if len(chosen) < MOST_EXAMPLE_BODIES and set(body) - seen:
            chosen.append(body)
            seen |= set(body)
    for body in plain:
        if len(chosen) >= MOST_EXAMPLE_BODIES:
            break
        if not any(body is kept for kept in chosen):
            chosen.append(body)
    return [body for body in bodies if _carries_a_secret(body) or any(body is kept for kept in chosen)]


#: A type a shape names a field with, and the kind of value it stands for.
_TYPE_WORDS = {"string": "string", "str": "string", "text": "string", "integer": "integer", "int": "integer",
               "number": "number", "float": "number", "double": "number", "decimal": "number", "boolean": "boolean",
               "bool": "boolean"}
_A_TYPED_FIELD = re.compile(
    r"\s*[\"']?(?P<name>[A-Za-z_]\w*)[\"']?\s*(?P<optional>\?)?\s*:\s*"
    r"(?P<type>[A-Za-z]+)(?:\s*\|\s*(?:null|undefined|None|nil))?\s*(?P<end>,|\})")


def _a_typed_shape(text: str) -> tuple[dict[str, str], int] | None:
    """({field: kind}, characters taken) for a shape that names each field's type - `{title: string, url: string,
    tag?: string}` - opening at `text[0]`; None when it is no such shape or names a type that is not a plain one."""
    if not text.startswith("{"):
        return None
    fields: dict[str, str] = {}
    at = 1
    while True:
        found = _A_TYPED_FIELD.match(text, at)
        if not found:
            closed = re.match(r"\s*\}", text[at:])
            return (fields, at + closed.end()) if closed and fields else None
        kind = _TYPE_WORDS.get(found.group("type").lower())
        if kind is None:
            return None
        fields[found.group("name")] = kind
        at = found.end()
        if found.group("end") == "}":
            return fields, at


def _filled(fields: dict[str, str], texts: list[str]) -> dict[str, Any]:
    """A body with each field of a typed shape given the example the specification writes for that field (`url -
    string, required, ..., example: "https://example.com"`) when its kind agrees, else a plain value of its kind.

    Measured on one run: a write whose specification wrote its body only as `{title: string, url: string}` was given
    no body, and a plain text in `url` is one the write refuses."""
    body: dict[str, Any] = {}
    for name, kind in fields.items():
        # A plain value of its kind, for a field no example in the specification gives.
        given: Any = {"string": PLACEHOLDER, "integer": 1, "number": 1, "boolean": False}[kind]
        # The field's own clause - `url - string, ...` or `url (string, ...)` after a colon, a full stop, a comma or the
        # start - up to its example, never past another example.
        said = re.compile(rf"(?:^|[:.,;(]\s*|\s-\s)`?{re.escape(name)}`?\s*(?:[-–—:(])(?:(?!\bexample\b)[^\n]){{0,240}}?"
                          r"\bexample\s*:?\s*(\"[^\"\n]*\"|-?\d+(?:\.\d+)?|true|false)(?=[\s.,;)]|$)", re.I)
        for text in texts:
            if (match := said.search(text)) is None:
                continue
            value = json.loads(match.group(1))
            fits = (isinstance(value, str) if kind == "string" else isinstance(value, bool) if kind == "boolean"
                    else isinstance(value, (int, float)) and not isinstance(value, bool))
            if fits:
                given = value
                break
        body[name] = given
    return body


#: Tried in turn for one record: each refused try is one more request at a check that takes seconds.
MOST_EXAMPLE_BODIES = 4


def _carries_a_secret(body: Any) -> bool:
    return isinstance(body, dict) and any(key in body for key in _SECRETS)


def _within_the_cap(bodies: list[Any]) -> list[Any]:
    """`bodies` in their order, at most `MOST_EXAMPLE_BODIES` of them that carry no secret and the first that carries
    one wherever it stands: the probes sign in with it, so the cap never drops it, and it takes no record body's place."""
    secret = next((body for body in bodies if _carries_a_secret(body)), None)
    plain = [body for body in bodies if not _carries_a_secret(body)][:MOST_EXAMPLE_BODIES]
    return [body for body in bodies if body is secret or any(body is kept for kept in plain)]


def bodies_for_the_probes(repo_root: str | Path) -> list[Any]:
    """The example bodies the body probes send and sign in with: those kept at the lock, and those the product's
    criteria write now (a lock recorded before the criteria were read, or from a specification that did not repeat
    them, still signs the probes in). Never raises."""
    from app.acceptance import suite

    try:
        kept = list(suite._state(repo_root).get("interface_contract_bodies") or [])  # noqa: SLF001
    except Exception:  # noqa: BLE001 - a probe with no bodies still runs
        kept = []
    try:
        written = example_bodies(None, [c.text for c in suite.criteria(repo_root)])
    except Exception:  # noqa: BLE001
        logger.debug("Could not read the criteria's example bodies", exc_info=True)
        written = []
    return _within_the_cap([*kept, *(body for body in written if body not in kept)])

#: One field of a body as prose writes it: `"title": ...`, `"title": "<string>"`, `"title": <string>`, `"done": true`.
_A_WRITTEN_FIELD = re.compile(
    r'"(?P<name>[A-Za-z_][\w-]*)"\s*:\s*(?P<value>"[^"\n]*"|<[^<>\n]*>|\.\.\.|…|true|false|null|-?\d+(?:\.\d+)?)'
)


def _the_fields_written(text: str) -> dict[str, Any]:
    """A body prose writes but JSON cannot read - `{"title": ...}`, `{"title": "<string>" after sign-in` - as its fields,
    each placeholder a plain string; {} when it names none.

    Measured on one run: the criteria wrote `{"username": ..., "password": ...}` and the specification
    `{"title": "<string>" after signin`; neither parsed, and the emptied-field probe asked no write.
    """
    opened = text[:1] == "{"
    # It ends where it closes, or where the next object opens (the answer's, in `... returns 201 with {"id": ...}`).
    ends = [at for at in (text.find("}"), text.find("{", 1)) if at != -1]
    inside = text[1:min(ends) if ends else 300] if opened else ""
    fields: dict[str, Any] = {}
    for match in _A_WRITTEN_FIELD.finditer(inside):
        raw = match.group("value")
        if raw in ("...", "…") or raw.startswith("<") or (raw.startswith('"') and raw[1:2] == "<"):
            fields[match.group("name")] = PLACEHOLDER
        else:
            try:
                fields[match.group("name")] = json.loads(raw)
            except ValueError:
                fields[match.group("name")] = PLACEHOLDER
    return fields


#: The value a field written only as a placeholder (`...`, `<string>`) is given.
PLACEHOLDER = "example"
#: The secret a probe signs up with when the specification gave only a placeholder: long and mixed, so a sign-up that
#: checks a secret's strength does not refuse the probe's account before any signed-in line is reached.
A_PROBE_SECRET = "Probe-Secret-2026!"


#: A write and its path, then the body it sends: `POST /notes with {`, `PUT /notes/{id} {`, `POST /signup — request
#: body: {`. Measured on one run: the specification wrote the dash-and-label form for its sign-up and sign-in, nothing
#: was read, and the release probes signed in as no one.
_A_WRITE_WITH_ITS_BODY = re.compile(
    r"\b(?:POST|PUT|PATCH)\s+/[^\s,;]*\s*(?:[—–:-]+\s*)?(?:with\s+)?(?:an?\s+)?(?:(?:json|request)\s+)?"
    r"(?:body\s*:?\s*)?(?=\{)",
    re.I,
)


def _a_write_that_needs_a_body(check: "Check") -> bool:
    """A `POST`/`PUT`/`PATCH` line that says it succeeds: the probe sends a bare request, which a product that checks
    its input rightly refuses. Measured on one run: `AC-1 POST /notes -> 201` was failed at release for the 422 the
    product gave a request with no title, on a product that passed every hidden test."""
    return check.kind == "http" and check.method in ("POST", "PUT", "PATCH") and 200 <= check.status < 300


@dataclass(frozen=True)
class Check:
    """One line of the contract, parsed."""

    criterion: str
    kind: str  # "http", "page" or "command"
    line: str
    method: str = ""
    path: str = ""
    status: int = 0
    #: Every status the line allows; `status` is the first of them.
    statuses: tuple[int, ...] = ()
    role: str = ""
    name: str = ""
    command: str = ""
    exit_code: int = 0
    #: What a command line says it prints; "" when it says nothing it prints.
    stdout: str = ""
    #: What the line says it is for, between its path and its arrow ("for non-existent", "with invalid title").
    note: str = ""
    #: The write line's path a record is made through before this check; "" for a check on no record.
    made_through: str = ""
    #: The bodies that write is tried with, as JSON.
    bodies: str = ""
    #: The field the emptied-field probe sends empty, or the kept-when-empty probe sends "" to be kept; "" for every
    #: other check.
    emptied: str = ""
    #: With `emptied`: the value sent is only spaces, not "" (HR2.PR.8: 12 of 49 products took a title of "   ").
    blank: bool = False
    #: With `emptied`, for the kept-when-empty probe: the specification types the field as one that may be null, so an
    #: empty value answered back as null is kept.
    nullable: bool = False
    #: A library's call line (`kind` "call", `app.acceptance.contract_calls`): the imports written before the call,
    #: the call, the result it gives as written, and the error it raises; neither a result nor an error asks only that
    #: it works.
    imports: str = ""
    call: str = ""
    returns: str = ""
    raises: str = ""


def _unquoted(command: str) -> str:
    """A command as its program and arguments, without the code quoting a line wrote it in (`` `python -m x` ``).

    Measured on one command-line run (Fable review 2026-12-10, B8): 16 lines holding their command in backticks were
    left unchecked at release - "'`python' is not permitted for role 'testing_specialist'": the opening backtick was
    read as part of the program's name.
    """
    return command.strip().strip("`").strip()


def parse(lines: list[str] | tuple[str, ...]) -> tuple[list[Check], list[str]]:
    """The checks the lines declare, and the lines that follow no form."""
    checks: list[Check] = []
    unreadable: list[str] = []
    for raw in lines or []:
        line = " ".join(str(raw).split()).strip(" -*`")
        # A line the specification quoted whole, `"AC-1 POST /notes -> 201"`: measured on one run, every line of the
        # contract was written so and none was read. Only a quote at both ends goes, so a page line's `"Email"` stays.
        while len(line) > 1 and line[0] == line[-1] and line[0] in "\"'" and line.count(line[0]) % 2 == 0 and not _PAGE.match(line):
            line = line[1:-1].strip(" -*`")
        if not line:
            continue
        # A note after the form says what the line is for, and is no part of
        # the check: one specification wrote "AC-11 PUT /tasks/{id} -> 200
        # (updates reminder_at field)", and the line was dropped at the lock.
        line = _A_TRAILING_NOTE.sub("", line)
        line = _A_KIND_BEFORE_THE_METHOD.sub(lambda m: m.group(1) + " ", line)
        line = _A_REASON_AFTER_THE_STATUSES.sub(lambda m: " " + m.group(2) + m.group(1), line)
        # And one among the statuses: "AC-1 POST /notes -> 201 (with Note object) or 400/422". Measured on one run:
        # four of six lines were written so and none was checked at release.
        while (between := _A_NOTE_AMONG_THE_STATUSES.sub(r"\1", line)) != line:
            line = between
        # Measured on recent runs: `AC-health GET /health -> 200` followed no form, for an id that is no number. It
        # names no criterion of this product, so it is read like a line with none.
        if named_ids_switch.enabled():
            line = _IDS_THAT_ARE_NOT_NUMBERS.sub("", line)
        # A page or command line with no criterion before it: its id was taken off for naming an unrelated criterion
        # (`app.acceptance.contract_ids`). Read with a stand-in id and checked all the same; it charges no criterion.
        without_its_criterion = bool(re.match(r"(?:page|command|call)\s", line))
        if without_its_criterion:
            before = len(checks)
            read, _ = parse([f"AC-0 {line}"])
            if read:
                checks.extend(replace(check, criterion="", line=line) for check in read)
            if len(checks) > before:
                continue
            unreadable.append(line)
            continue
        if match := _HTTP.match(line):
            statuses = tuple(int(code) for code in re.findall(r"\d{3}", match[4]))
            checks.append(Check(match[1], "http", line, method=match[2], path=_in_braces(match[3]), status=statuses[0],
                                statuses=statuses))
        elif match := _HTTP_WITHOUT_ITS_CRITERION.match(line):
            # Measured on the held-out family: `GET /health -> 200`, with no criterion before it, was set aside as
            # following no form and never probed. Checked all the same; it charges no criterion.
            statuses = tuple(int(code) for code in re.findall(r"\d{3}", match[4]))
            for method in dict.fromkeys(m.strip() for m in match[1].split("/")):
                checks.append(Check("", "http", line, method=method, path=_in_braces(match[2]), status=statuses[0],
                                    statuses=statuses, note=match[3].strip()))
        elif match := _HTTP_SEVERAL.match(line):
            statuses = tuple(int(code) for code in re.findall(r"\d{3}", match[5]))
            for method in dict.fromkeys(m.strip() for m in match[2].split("/")):
                checks.append(Check(match[1], "http", line, method=method, path=_in_braces(match[3]), status=statuses[0],
                                    statuses=statuses, note=match[4].strip()))
        elif match := _PAGE.match(line):
            # The element for its role (`field`, `textarea`); a word that is no role is kept as written, and the
            # release names the line unchecked (`why_a_bare_visit_cannot_check`).
            role = _ELEMENT_ROLES.get(match[3], match[3])
            checks.append(Check(match[1], "page", line, path=match[2], role=role, name=match[4]))
        elif match := _COMMAND.match(line):
            checks.append(Check(match[1], "command", line, command=_unquoted(match[2]), exit_code=int(match[3])))
        elif match := _COMMAND_WITH_OUTPUT.match(line):
            checks.append(Check(match[1], "command", line, command=_unquoted(match[2]), exit_code=int(match[6]),
                                stdout=match[4] or "", note=(match[5] or "").strip()))
        elif match := _COMMAND_EXIT_THEN_OUTPUT.match(line):
            checks.append(Check(match[1], "command", line, command=_unquoted(match[2]), exit_code=int(match[3]),
                                stdout=match[5]))
        elif several := _several_controls(line):
            checks.extend(several)
        elif (lenient := _lenient_page(line)) is not None:
            checks.append(lenient)
        elif (called := contract_calls.read(line)) is not None:
            checks.append(Check(called["criterion"], "call", line, imports=called["imports"], call=called["call"],
                                returns=called["returns"], raises=called["raises"]))
        else:
            unreadable.append(line)
    return checks, unreadable


#: A page line naming several controls: `AC-1 page / textbox "Title" textbox "Description" button "Add"`.
_SEVERAL_CONTROLS = re.compile(
    _CRITERION + r"\s+page\s+(/\S*)\s+(?:[\w-]+\s+)*?((?:[a-z][\w-]*\s+\"[^\"]+\"\s*,?\s*(?:and\s+)?){2,})$")
_ONE_CONTROL = re.compile(r"([a-z][\w-]*)\s+\"([^\"]+)\"")


def _several_controls(line: str) -> list[Check]:
    """One page check per control a line names, each with a line of its own in the page form; [] for any other line.

    Measured on one browser run: four lines named two or three controls each (`page / button "All" button "Active"
    button "Completed"`), followed none of the forms and went unchecked at release, though the design review had asked
    for a rewrite. Each control is the line it would have been written as alone; a word that is no role is kept as
    written, and the release and the design review name it as no probe can find it.
    """
    match = _SEVERAL_CONTROLS.match(line)
    if not match:
        return []
    return [Check(match[1], "page", f"{match[1]} page {match[2]} {word} \"{name}\"", path=match[2],
                  role=_ELEMENT_ROLES.get(word, word), name=name)
            for word, name in _ONE_CONTROL.findall(match[3])]


#: A criterion stating a route and its answer: `POST /items with {"title": ...} answers 201 with the item`.
_A_ROUTE_AND_ITS_ANSWER = re.compile(
    r"\b(GET|POST|PUT|PATCH|DELETE)\s+(/[^\s,;]*)[^\n]{0,200}?\b(?:answers?|returns?|responds?)\s+(?:with\s+)?(\d{3})\b"
)


def lines_from_the_criteria(criteria: Any) -> list[str]:
    """Contract lines (`AC-12 POST /items -> 201`) read from criteria that state a route and the status it answers.

    Measured on one run: the specification's interface contract was left "Not specified", the criteria said each
    route and its answer ("AC-12 POST /items with {"title": ...} answers 201"), and every release probe considered
    nothing - the writes behind sign-in, the concurrent create, the emptied title went unprobed. Never raises.
    """
    lines: list[str] = []
    try:
        for criterion in criteria or ():
            ident = str(getattr(criterion, "id", "") or "").strip()
            text = str(getattr(criterion, "text", "") or "")
            if not ident:
                continue
            for method, path, status in _A_ROUTE_AND_ITS_ANSWER.findall(text):
                line = f"{ident} {method} {path.rstrip('.')} -> {status}"
                if line not in lines:
                    lines.append(line)
    except Exception:  # noqa: BLE001 - no lines read, as before
        logger.debug("Could not read contract lines from the criteria", exc_info=True)
    return lines


#: Where the lock keeps the call lines it held to the locked suite, said as the lines were and why.
HELD_TO_THE_SUITE = "interface_contract_held_to_the_suite"
#: Where the lock keeps the command lines whose failure code the brief never sets: any non-zero exit keeps them.
HELD_TO_ANY_FAILURE = "interface_contract_held_to_any_failure"


def record_at_lock(repo_root: str | Path, lines: list[str] | tuple[str, ...], *, specification: Any = None,
                   brief: str | None = None) -> list[Check]:
    """Keep the contract beside the locked suite, with the example bodies its write lines can make a record from; what was kept.

    A specification that gives no contract lines has them read from the criteria (`lines_from_the_criteria`).
    `brief` is kept for the release, which reads from it which exit codes a command line holds exactly.
    """
    from app.acceptance import suite

    if brief:
        the_brief_kept(repo_root, brief)
    if not lines:
        lines = lines_from_the_criteria(suite.criteria(repo_root))
    checks, unreadable = parse(lines)
    # A call line the locked suite asserts another result of is held to the suite here, at the first point both exist
    # (OR.23, `contract_calls.held_to_the_suite`).
    checks, held = contract_calls.held_to_the_suite(checks, suite.directory(repo_root))
    if held:
        logger.warning("Contract call line(s) held to the locked suite: %s", "; ".join(held))
    state = suite._state(repo_root)  # noqa: SLF001 - one state file for the suite and its contract
    state["interface_contract"] = [asdict(check) for check in checks]
    state[HELD_TO_THE_SUITE] = held
    codes = exit_codes_the_brief_sets(state.get(KEPT_EMPTY_BRIEF))
    state[HELD_TO_ANY_FAILURE] = [c.line for c in checks if held_to_any_failure(c, codes)]
    if state[HELD_TO_ANY_FAILURE]:
        logger.info("Contract command line(s) held to any non-zero exit, the brief setting no such code: %s",
                    "; ".join(state[HELD_TO_ANY_FAILURE]))
    state["interface_contract_bodies"] = example_bodies(specification, [c.text for c in suite.criteria(repo_root)])
    # Kept too, so the release names them rather than losing them at the lock.
    state["interface_contract_unreadable"] = list(unreadable)
    suite._save_state(repo_root, state)  # noqa: SLF001
    return checks


def the_unreadable_lines(repo_root: str | Path) -> list[str]:
    """The contract's lines that followed none of its forms at the last lock, or []."""
    from app.acceptance import suite

    return [str(line) for line in suite._state(repo_root).get("interface_contract_unreadable") or []]  # noqa: SLF001


def the_locked_contract(repo_root: str | Path) -> list[Check]:
    """The contract recorded at the last lock, or []."""
    from app.acceptance import suite

    kept = suite._state(repo_root).get("interface_contract") or []  # noqa: SLF001
    if not kept:
        # A lock that kept no lines (the specification gave none) reads them from the criteria now, so a run locked
        # before `lines_from_the_criteria` existed is probed too.
        return parse(lines_from_the_criteria(suite.criteria(repo_root)))[0]
    return [Check(**item) for item in kept if isinstance(item, dict)]


def _js(text: str) -> str:
    return json.dumps(text)


#: What a failed check says the product answered: the start of its body, as the runner prints the expectation's message.
#: Measured on a Rust run: every route answered 500 with "Missing request extension: Extension of type `AppState` was not
#: found", the suite's failures showed only the status, and three sprint attempts never saw the cause.
IT_SAID = "It said: "
_IT_SAID = re.compile(re.escape(IT_SAID) + r"([^\n]{1,300})")
_WHAT_IT_SAID_JS = ("  const said = " + json.dumps(IT_SAID) + " + (await answer.text()).slice(0, 300).replace(/\\s+/g, ' ');\n")


def playwright_checks(checks: list[Check], bodies: list[Any] | None = None) -> str:
    """A Playwright spec with one test per HTTP or page check; signed in as `pytest_checks` says."""
    tests = []
    for number, check in enumerate(checks, start=1):
        title = _js(f"{f'[{check.criterion}] ' if check.criterion else ''}contract {number}: {check.line}")
        if check.made_through:
            tests.append(_a_made_record_test(title, check))
        elif check.kind == "http" and check.bodies:
            tests.append(_a_write_with_its_body_test(title, check))
        elif check.kind == "http":
            signed = "" if any(code in (401, 403) for code in _allowed(check)) else "headers: await signedIn(request), "
            tests.append(
                f"test({title}, async ({{ request }}) => {{\n"
                f"  const answer = await request.fetch({_js(check.path)}, {{ method: {_js(check.method)}, {signed}failOnStatusCode: false }});\n"
                + _WHAT_IT_SAID_JS
                + (f"  expect(answer.status(), said).toBe({_allowed(check)[0]});\n" if len(_allowed(check)) == 1
                   else f"  expect({_js(list(_allowed(check)))}, said).toContain(answer.status());\n")
                + "});\n"
            )
        elif check.kind == "page":
            tests.append(
                f"test({title}, async ({{ page }}) => {{\n"
                f"  await page.goto({_js(check.path)});\n"
                f"  await expect(page.getByRole({_js(check.role)}, {{ name: {_js(check.name)}, exact: true }})).toBeVisible();\n"
                "});\n"
            )
    plan = sign_in_plan(checks, bodies)
    source = "import { test, expect } from '@playwright/test';\n\n" + "\n".join(tests)
    if plan is None:
        return source.replace("headers: await signedIn(request), ", "")
    return _with_sign_in_js(source, plan)


#: What the bad-body probe sends with a JSON content type: JSON that stops halfway, so no parser can read it.
A_BODY_NOTHING_CAN_PARSE = '{"unparsable": '
#: Why a bad-body test was skipped when no record was needed: the sign-in refused it, whatever its body.
SIGN_IN_ANSWERED_FIRST = "sign-in answered first, so the product never read the body"
#: How a server-error defect's text says a call was asked with a bad body; `still_raised` reads it back.
SENT_WITH_A_BAD_BODY = "sent with a JSON body that cannot be parsed"


def bad_body_checks(checks: list[Check], bodies: list[Any]) -> tuple[list[Check], list[str]]:
    """(what the bad-body probe asks, the lines it cannot ask and why), one each per `POST`/`PUT`/`PATCH` call of the contract.

    A write on a route with one parameter must reach a real record, or a 404 answers before the body is read: the record
    is made through the contract's write line on the path before the parameter, as `with_a_record_made_first` does, and
    any status the line allows. No such write, or more than one parameter, and the line stays unchecked.
    """
    from dataclasses import replace as _with

    checks = [_a_literal_id_as_a_parameter(c) for c in checks]
    made_by = {c.path.rstrip("/") for c in checks if c.kind == "http" and c.method == "POST" and _a_write_that_needs_a_body(c)
               and not _A_TEMPLATE.search(c.path)}
    asked: list[Check] = []
    unchecked: list[str] = []
    seen: set[tuple[str, str]] = set()
    for check in checks:
        if check.kind != "http" or check.method not in ("POST", "PUT", "PATCH") or (check.method, check.path) in seen:
            continue
        seen.add((check.method, check.path))
        if not _A_TEMPLATE.search(check.path):
            asked.append(check)
            continue
        before = _A_PARAMETER_NAMED.split(check.path, maxsplit=1)[0].rstrip("/")
        if len(_A_PARAMETER_NAMED.findall(check.path)) == 1 and before in made_by:
            asked.append(_with(check, made_through=before, bodies=json.dumps(bodies)))
        else:
            unchecked.append(f"{check.line} (a route with a parameter, and no write line of the contract makes its record)")
    return asked, unchecked


def _a_bad_body_test(title: str, check: Check) -> str:
    """The test sending `check`'s call a body nothing can parse; any answer under 500 passes, the refusal being the product's to choose."""
    target = _js(check.path)
    made = ""
    if check.made_through:
        found = _A_PARAMETER_NAMED.search(check.path)
        name = (found.group(1) or found.group(2)) if found else "id"
        target = f"{_js(check.path[:found.start()])} + encodeURIComponent(id) + {_js(check.path[found.end():])}"
        made = (
            f"  const bodies = {check.bodies or '[]'};\n"
            "  let made;\n"
            "  for (const data of [...bodies, {}]) {\n"
            f"    made = await request.fetch({_js(check.made_through)}, {{ method: 'POST', data, failOnStatusCode: false }});\n"
            "    if (made.ok()) break;\n"
            "  }\n"
            f"  test.skip(!made.ok(), {_js(MADE_NO_RECORD)});\n"
            "  const record = await made.json().catch(() => ({}));\n"
            f"  const id = record[{_js(name)}] ?? record.id ?? record.data?.id;\n"
            f"  test.skip(id === undefined, {_js(MADE_NO_RECORD)});\n"
        )
    return (
        f"test({title}, async ({{ request }}) => {{\n{made}"
        f"  const answer = await request.fetch({target}, {{ method: {_js(check.method)}, "
        "headers: { 'content-type': 'application/json' }, "
        # Bytes, not a string: Playwright JSON-encodes a string sent as JSON, which made the probe send a valid JSON
        # string while its defect said the body could not be parsed (measured on two runs).
        f"data: Buffer.from({_js(A_BODY_NOTHING_CAN_PARSE)}), failOnStatusCode: false }});\n"
        f"  test.skip([401, 403].includes(answer.status()), {_js(SIGN_IN_ANSWERED_FIRST)});\n"
        + _WHAT_IT_SAID_JS
        + "  expect(answer.status(), said).toBeLessThan(500);\n"
        "});\n"
    )


def playwright_bad_body_checks(checks: list[Check], bodies: list[Any] | None = None) -> str:
    """A Playwright spec with one bad-body test per check; numbered as `playwright_checks` numbers its own."""
    tests = [
        _a_bad_body_test(_js(f"{f'[{c.criterion}] ' if c.criterion else ''}contract {number}: {c.line}"), c)
        for number, c in enumerate(checks, start=1)
    ]
    return _with_sign_in_js("import { test, expect } from '@playwright/test';\n\n" + "\n".join(tests),
                            sign_in_plan(checks, bodies))


#: A rule refusing a field when it is empty, as briefs and criteria say it: "A title that is missing or empty is
#: refused", "An empty or missing `name` is rejected", "The email must not be empty".
_REFUSED_WHEN_EMPTY = (
    re.compile(r"\b(?:a|an|the)\s+`?(\w+)`?\s+(?:field\s+)?(?:that|which)\s+is\s+(?:missing\s+or\s+)?(?:empty|blank)"
               r"\b[^.]*\b(?:refused|rejected)", re.I),
    re.compile(r"\b(?:an?\s+)?(?:empty|blank)\s+(?:or\s+missing\s+)?`?(\w+)`?\s+(?:is|are)\s+(?:refused|rejected)", re.I),
    re.compile(r"\b(?:the\s+)?`?(\w+)`?\s+(?:must|may)\s+not\s+be\s+(?:empty|blank)", re.I),
)

#: What a record that is refused is said to be: "is refused", "is not saved", "is never stored".
_IS_REFUSED = (r"(?:is|are)\s+(?:(?:not|never)\s+(?:saved|stored|added|created|accepted|kept)|refused|rejected)\b")
#: An article before a field's name, as a brief writes it: "without a title", "with no `name`"; a bare word is never a
#: verb's -ing form ("refused without storing anything"), while "without a heading" names one.
_AN = r"(?:(?:a|an|any|its)\s+`?|`?(?!\w+ing\b))"
#: The same, the article required: after "refused ... without" a bare word is how it is refused, not what it lacks.
_AN_ARTICLE = r"(?:a|an|any|its)\s+`?"
#: A record refused for lacking a field, in a brief's plain words - a record "without" the field has none whether it is
#: empty or only spaces: "A <record> without a title, or whose URL ..., is not saved", "a note with no title is
#: refused", "cannot be added without a title", "refuse it, and the same for an <record> without a category", "needs a
#: title, so don't add empty ones". Measured on one release candidate: the brief said the first; the emptied-field
#: probe read only rules worded "empty" or "blank", asked nothing, and a title of only spaces was taken with 201 and
#: named nowhere. The record's own refusal must be the first thing said of it: "a note without a tag is kept, and one
#: with a bad date is refused" refuses nothing, and neither does a request "without a valid token" that "answers 401".
_REFUSED_WITHOUT = (
    # The record is never the message itself: "a request with no body is refused" says nothing of a `body` field.
    re.compile(r"\b(?:a|an|the|any|each|every)\s+(?!(?:request|call|response|reply|answer|message|post|put|patch)s?\b)"
               r"\w+\s+(?:without|with\s+no|lacking)\s+" + _AN + r"(\w+)`?"
               r"(?:(?!\b(?:is|are|answers?|returns?|gets?|has|have|still|counts?)\b)[^.;!?])*?\b" + _IS_REFUSED, re.I),
    re.compile(r"\b(?:(?:cannot|can\s*not|can't|may\s+not|must\s+not)\s+be|(?:is|are)\s+(?:not|never))\s+"
               r"(?:saved|stored|added|created|accepted|submitted)\s+without\s+" + _AN + r"(\w+)", re.I),
    re.compile(r"\b(?:refuse|reject)\w*\b(?:(?!\b(?:but|while|whereas|except|unless)\b)[^.;!?])*?\bwithout\s+"
               + _AN_ARTICLE + r"(\w+)", re.I),
    re.compile(r"\b(?:needs|must\s+have)\s+(?:a|an)\s+`?(\w+)`?,?\s+(?:so|and)\s+(?:don't|do\s+not|never)\s+"
               r"(?:add|save|store|keep|accept)\s+(?:empty|blank)", re.I),
)


#: Several fields refused together: "a missing or empty username or password is refused", "an empty title, body or
#: tag is rejected". Measured on one run: only the single-field forms were read, and the sign-up fields went unprobed.
_SEVERAL_REFUSED_WHEN_EMPTY = re.compile(
    r"\b(?:empty|blank)\s+`?(\w+)`?((?:\s*,\s*`?\w+`?)*\s*,?\s+(?:or|and)\s+`?\w+`?)\s+(?:is|are)\s+(?:refused|rejected)",
    re.I)


def fields_refused_when_empty(texts: Any) -> list[str]:
    """The fields the specification's rules refuse when empty, in the order first named."""
    found: list[str] = []
    for text in texts or ():
        names = [match.group(1) for rule in (*_REFUSED_WHEN_EMPTY, *_REFUSED_WITHOUT) for match in rule.finditer(str(text))]
        for match in _SEVERAL_REFUSED_WHEN_EMPTY.finditer(str(text)):
            names += [match.group(1), *re.findall(r"`?(\w+)`?", re.sub(r"\b(?:or|and)\b", ",", match.group(2)))]
        for name in names:
            if name.lower() not in {"it", "that", "this", "one", "request", "value", "or", "and"} and name not in found:
                found.append(name)
    return found


def emptied_field_checks(checks: list[Check], bodies: list[Any], fields: list[str]) -> tuple[list[Check], list[str]]:
    """(what the emptied-field probe asks, the lines it cannot ask): each write of the contract, once per field the
    specification refuses empty that the example body carries.

    A rule stated once holds for every write: measured on one run, the suite asked it of create only and the product
    accepted an update that emptied the title. The writes are the bad-body probe's, a record made first where needed.
    """
    from dataclasses import replace as _with

    carried = [f for f in fields if any(isinstance(b, dict) and f in b for b in bodies)]
    if not carried:
        return [], []
    writes, unchecked = bad_body_checks(checks, bodies)
    asked = [_with(check, emptied=field, bodies=json.dumps(bodies), blank=blank)
             for check in writes for field in carried for blank in (False, True)]
    return asked, unchecked


#: What an emptied field is sent as: "" or, for its blank twin, only spaces.
_THE_EMPTIED_VALUE = {False: "", True: "   "}


def _an_emptied_field_test(title: str, check: Check, bodies: list[Any]) -> str:
    """The test sending `check`'s call the example body with `check.emptied` set to "": it must be refused."""
    return _sent_after_its_example(check, bodies, _THE_EMPTIED_VALUE[check.blank]).replace(
        "  expect(answer.status(), said).toBeLessThan(500);\n",
        "  expect(answer.status(), said).toBeGreaterThanOrEqual(400);\n  expect(answer.status(), said).toBeLessThan(500);\n",
    )


def _sent_after_its_example(check: Check, bodies: list[Any], value: str) -> str:
    """A test sending `check`'s call its example body as it is (a refusal of it skips the test), then with
    `check.emptied` set to `value`; it ends wanting an answer under 500, which each probe replaces with its own rule."""
    example = next(b for b in bodies if isinstance(b, dict) and check.emptied in b)
    sent = {**example, check.emptied: value}
    plain = _with_the_bad_body(check)
    marker = f"data: Buffer.from({_js(A_BODY_NOTHING_CAN_PARSE)}), "
    assert marker in plain
    asked = plain.replace(marker, f"data: {json.dumps(sent)}, ")
    line = next(l for l in asked.splitlines(keepends=True) if l.startswith("  const answer = await request.fetch("))
    first = (line.replace("const answer", "const plain", 1).replace(f"data: {json.dumps(sent)}, ", f"data: {json.dumps(example)}, ")
             + f"  test.skip([401, 403].includes(plain.status()), {_js(SIGN_IN_ANSWERED_FIRST)});\n"
             + f"  test.skip(plain.status() >= 400, {_js(NOT_THIS_WRITE_S_BODY)});\n")
    return asked.replace(line, first + line, 1)


def _with_the_bad_body(check: Check) -> str:
    return _a_bad_body_test("__TITLE__", check)


def playwright_emptied_field_checks(checks: list[Check], bodies: list[Any] | None = None) -> str:
    """A Playwright spec with one emptied-field test per check; numbered as `playwright_checks` numbers its own."""
    tests = []
    for number, c in enumerate(checks, start=1):
        given = bodies if bodies is not None else json.loads(c.bodies or "[]")
        title = _js(f"{f'[{c.criterion}] ' if c.criterion else ''}contract {number}: {c.line} with "
                    f"{'a blank' if c.blank else 'an empty'} {c.emptied}")
        tests.append(_an_emptied_field_test("__TITLE__", c, given).replace("__TITLE__", title, 1))
    return _with_sign_in_js("import { test, expect } from '@playwright/test';\n\n" + "\n".join(tests),
                            sign_in_plan(checks, bodies))


#: A field held to a floor where a rule names it - not empty, a least length - in the words of a brief, criterion or
#: specification ("title must not be empty", "1-200 characters", "minLength: 1", "Field(min_length=1)", ".min(1)").
#: "Required" alone is not one: it says the field is present, not that it is non-empty.
_A_FLOOR = re.compile(
    r"non[\s-]?(?:empty|blank)|\bnot\s+(?:be\s+)?(?:empty|blank)|\bcannot\s+be\s+(?:empty|blank)"
    r"|\b(?:empty|blank)\b[^.;\n]*\b(?:refused|rejected|invalid|not\s+allowed)"
    r"|\bmin(?:imum)?[\s_-]*length|\bat\s+least\s+(?:one|\d+)\s+(?:\w+\s+)?(?:char|letter)"
    r"|\b[1-9]\d*\s*(?:-|–|to|\.\.)\s*\d+\s*(?:char|letter)|\bbetween\s+[1-9]\d*\s+and\s+\d+\s*(?:char|letter)"
    r"|\bmin\s*[:=(]\s*[1-9]|\blength\s*(?:>=?|≥)\s*[1-9]|\.min\(\s*[1-9]|\.nonempty\(", re.I)
#: One clause of a text: a rule is read within it, never across a sentence.
_A_CLAUSE_END = re.compile(r"(?<=[.;!?])\s+|\n")
#: A line break inside a sentence of hard-wrapped prose: the line before has words, and the next goes on in lower case
#: or with a number ("may be at most 280\ncharacters", "may be\nat most 280 characters"), not a list item, a numbered
#: item, a heading, a table row or a `key:` line. Measured on one delivered page: the brief's "a message may be at most
#: 280 characters" wrapped after "280", the rule was read as two clauses, the release probe held the brief to no limit on
#: `message`, and a product keeping the brief's own limit was held as not deliverable.
_A_WRAPPED_LINE = re.compile(r"(?<=\S)[ \t]*\n[ \t]*(?=[a-z(]|\d+\b(?![.)]))(?![\w-]+[ \t]*[:=])")


def _unwrapped(text: str) -> str:
    """`text` with each line break inside a hard-wrapped sentence read as a space (`_A_WRAPPED_LINE`)."""
    return _A_WRAPPED_LINE.sub(" ", text)
#: What may stand between two fields one rule names together: "title or body", "`title`, `body` and `tags`".
_JOINED = re.compile(r"^[\s`\"',]*(?:(?:or|and|/|&)\s+)?(?:(?:a|an|the)\s+)?[\s`\"']*$", re.I)


#: A quoted sentence in a rule's text - words with a space between - is a message the product answers, never a rule of
#: its own; a quoted key (`"body": {"minLength": 1}`) is kept.
_QUOTED_STRING = re.compile(r'"(?:[^"\\\n]|\\.){0,400}"')


def _without_quoted_sentences(text: str) -> str:
    return _QUOTED_STRING.sub(lambda m: '""' if re.search(r"\s", m.group(0)) else m.group(0), text)


#: A field's name read as the message it is part of: "request body", "Response body", "reply body".
_THE_MESSAGE_S = re.compile(r"\b(?:request|response|reply|answer|error|http)\s*$", re.I)


def fields_held_to_a_floor(texts: Any, names: Any) -> list[str]:
    """Those of `names` a rule in `texts` holds to a floor: refused empty, a least length, "must not be empty".

    Read field by field: the words after a field's name, up to the next field named in the same clause, are its rule
    - so "title must not be empty; body may be empty" holds only `title` - and fields named together ("a title or
    body that is empty is refused") share the rule that follows them.
    """
    wanted = [str(n) for n in names or () if str(n)]
    if not wanted:
        return []
    found = set(fields_refused_when_empty([_without_quoted_sentences(str(t)) for t in texts or ()])) & set(wanted)
    found |= set(_fields_a_rule_names(texts, wanted, _A_FLOOR))
    return [n for n in wanted if n in found]


def _fields_a_rule_names(texts: Any, wanted: list[str], rule: re.Pattern[str]) -> list[str]:
    """Those of `wanted` whose own words in `texts` - up to the next field named in the same clause - match `rule`."""
    if not wanted:
        return []
    found: set[str] = set()
    named = re.compile(r"(?<![\w-])(" + "|".join(re.escape(n) for n in sorted(wanted, key=len, reverse=True)) + r")(?![\w-])")
    for text in texts or ():
        # A quoted message is what a product says, not a rule: `{"error": "Title must not be empty"}` holds nothing.
        for clause in _A_CLAUSE_END.split(_without_quoted_sentences(_unwrapped(str(text)))):
            # "request body" / "response body" names the message, not a field called `body`: measured on one run,
            # "Create request body - title: string, required, non-empty" held a free `body` to a floor.
            at = [m for m in named.finditer(clause) if not _THE_MESSAGE_S.search(clause[:m.start()])]
            for i, match in enumerate(at):
                j = i + 1
                while j < len(at) and _JOINED.match(clause[at[j - 1].end():at[j].start()]):
                    j += 1
                end = len(clause) if j >= len(at) else at[j].start()
                own = clause[at[j - 1].end():end]
                for said in rule.finditer(own):
                    # A rule inside a condition on another subject is that subject's: measured on one run, "Filters
                    # where record.label === labelFilter if labelFilter is provided and non-empty" held a free `label`
                    # to a floor, the kept-when-empty probe left it unasked, and the product refused an empty one unnamed.
                    if _a_condition_on_another_subject(own[:said.start()], [m.group(1) for m in at[i:j]]):
                        continue
                    # A rule standing just before the next field's name is that field's ("with non-empty title"):
                    # measured on one run, "a JSON body with non-empty title and string body" held a free `body`.
                    if j < len(at) and _BEFORE_A_NAME.fullmatch(clause[at[j - 1].end() + said.end():end]):
                        found.add(at[j].group(1))
                    else:
                        found.add(match.group(1))
            first = at[0] if at else None
            if first is not None and (said := _last_match(rule, clause[:first.start()])) is not None \
                    and _BEFORE_A_NAME.fullmatch(clause[said.end():first.start()]):
                found.add(first.group(1))
    return [n for n in wanted if n in found]


#: A condition with a subject of its own: "if tagFilter is provided", "when the query is", "unless `q` equals".
_A_CONDITION = re.compile(
    r"\b(?:if|when|whenever|unless|while|where)\s+(?:(?:the|a|an|its|their|this|that)\s+)?[`\"']?([A-Za-z_][\w.]*)[`\"']?"
    r"\s+(?:is|are|was|were|has|have|equals?|exists?|matches)\b", re.I)
#: A condition's subject that is the field itself: "title, when it is given, must be non-empty".
_THE_FIELD_ITSELF = frozenset({"it", "they", "value", "field", "one", "this", "that"})


def _a_condition_on_another_subject(words: str, fields: list[str]) -> bool:
    """True when the last condition in `words` - those between a field's name and a rule - has a subject other than
    `fields`: the rule then holds that subject ("if tagFilter is provided and non-empty"), not the field."""
    said = _last_match(_A_CONDITION, words)
    if said is None:
        return False
    subject = said.group(1).rsplit(".", 1)[-1].lower()
    return subject not in _THE_FIELD_ITSELF and subject not in {f.lower() for f in fields}


#: What may stand between a rule and the field it describes when it comes first: "non-empty `title`", "a non-empty title".
_BEFORE_A_NAME = re.compile(r"[\s`\"'*_]*(?:(?:a|an|the)\s+)?[\s`\"'*_]*", re.I)


def _last_match(rule: re.Pattern[str], text: str) -> re.Match[str] | None:
    last = None
    for last in rule.finditer(text):
        pass
    return last


_A_LENGTH_UNIT = r"\s*(?:[\w-]+\s+)?(?:char|letter|byte|word|code\s*point)"
#: A field held to a ceiling where a rule names it - a most length - in the words of a brief or its criteria ("title
#: at most 200 characters", "max 500", "up to 10,000 characters", "1-200 characters", "maxLength: 200",
#: "Field(max_length=200)", ".max(200)", "a body that is too long is refused").
_A_CEILING = re.compile(
    r"\bat\s+most\s+\d[\d,]*" + _A_LENGTH_UNIT + r"|\bup\s+to\s+\d[\d,]*" + _A_LENGTH_UNIT
    + r"|\bno\s+(?:more|longer)\s+than\s+\d[\d,]*" + _A_LENGTH_UNIT
    + r"|\b(?:fewer|less|longer|more)\s+than\s+\d[\d,]*" + _A_LENGTH_UNIT
    + r"|\bexceed\w*\s+(?:the\s+)?\d[\d,]*" + _A_LENGTH_UNIT
    + r"|\d[\d,]*\s*(?:char\w*|letters?|bytes?)\s*(?:or\s+(?:fewer|less)|max(?:imum)?\b|at\s+most|long\s+at\s+most)"
    r"|\bmax(?:imum)?[\s_-]*length|\bmax(?:imum)?\b\.?\s*(?:of\s+|is\s+)?[:=(]?\s*\d"
    r"|\blimit(?:ed)?\s+(?:of\s+|to\s+)?\d[\d,]*" + _A_LENGTH_UNIT
    + r"|\b\d+\s*(?:-|–|to|\.\.)\s*\d[\d,]*" + _A_LENGTH_UNIT
    + r"|\bbetween\s+\d+\s+and\s+\d[\d,]*" + _A_LENGTH_UNIT
    + r"|\blength\s*(?:<=?|≤)\s*\d|\.max\(\s*\d|\btoo\s+long\b", re.I)


def fields_held_to_a_ceiling(texts: Any, names: Any) -> list[str]:
    """Those of `names` a rule in `texts` holds to a most length: "at most 200 characters", "max 500", "maxLength".

    Read field by field as `fields_held_to_a_floor` reads a floor: "title at most 200 characters; body free" holds only
    `title`, and fields named together share the rule that follows them.
    """
    return _fields_a_rule_names(texts, [str(n) for n in names or () if str(n)], _A_CEILING)


#: A ceiling said not to be there: "no maximum length", "without a length limit", "not limited to", "is never capped".
_NO_CEILING = re.compile(
    r"\b(?:no|not|without|never|nor)\b(?:\s+(?:a|an|any|the|set|enforced|imposed|applied|explicit|fixed|hard|other|"
    r"specific|particular|is|be|been|being))*\s+(?:max(?:imum)?(?:[\s_-]*length)?|length[\s_-]*(?:limit|cap|maximum)s?|"
    r"limit(?:s|ed)?|cap(?:s|ped)?|ceiling|upper\s+bound)\b"
    # "maximum length unlimited", "max length: none", "max length unconstrained", "maximum length constrained only by"
    r"|\bmax(?:imum)?[\s_-]*length\s*(?:[:=]\s*|is\s+|of\s+)?(?:unlimited|unbounded|unconstrained|unrestricted|none|"
    r"n/a|not\s+set|not\s+enforced|not\s+specified|unspecified|not\s+stated|constrained\s+only)\b"
    # a refusal said not to exist: "there is no \"title too long\" entry" (LF.2612); "must not be too long" is a ceiling
    r"|\bno\s+(?:an?\s+)?[\"'`“‘]*(?:[A-Za-z_][\w-]*[\"'`”’]*\s+){0,4}too\s+long\b"
    # a maximum of nothing is no length: "treating an empty array as max 0"
    r"|\bmax(?:imum)?\s+(?:of\s+)?0\b(?![.,]\d)",
    re.I)
#: A clause that is about no limit of the product: an advice item declined ("Decline SR-2 title/body max length
#: limits"), or a long text cut short only where it is shown ("truncated with an ellipsis in display when exceeding 200
#: characters, full text stored").
_NOT_THE_PRODUCT_S_LIMIT = re.compile(r"\bdeclin\w*\b|\brejected\b|\btruncat\w*\b[^.;]*\b(?:display\w*|shown|render\w*)\b"
                                      r"|\b(?:display\w*|shown|render\w*)\b[^.;]*\btruncat\w*\b", re.I)
#: A size a brief gives in kilobytes or megabytes holds the field too ("a body of up to 10 KB"): read on the brief's side
#: only, so a whole request's size limit in the specification ("JSON bodies up to 1 MB") is never taken for a field's.
_A_SIZE_STATED = re.compile(_A_CEILING.pattern + r"|\b\d[\d,.]*\s*(?:[km]i?b|kilobytes?|megabytes?)\b", re.I)
#: A clause that asks rather than rules: an open question, "Whether title and body have maximum length limits".
_A_QUESTION = re.compile(r"^\W*(?:whether|should|is|are|does|do|can|what|which|how)\b|\?\s*$", re.I)
#: Fields only an answer carries: a refusal's message is no text a person writes into a record.
_ANSWER_ONLY = frozenset({"error", "errors", "message", "detail", "details"})


def limits_only_the_specification_sets(specification_texts: Any, bodies: Any, brief_texts: Any) -> list[tuple[str, str]]:
    """(field, the words that hold it) for each free-text field of `bodies` the specification holds to a most length and
    the brief - `brief_texts` - does not; [] when none or when no brief is known.

    The design-time twin of the round-trip probe's refusal (`round_trip_probe`), read with the same reader
    (`fields_held_to_a_ceiling`), so a limit the brief states is never one this names. Measured on a C# service: a
    specialist's advice "Limit the title field to a maximum of 1000 characters to prevent abusive payloads" was adopted
    into the data shapes, contracts, error catalogue, criteria and unit tests; the probe found the product refusing a
    long title only at a green round, a fixer's removal was reverted for breaking the create, a unit test written from
    the limit had it put back, and the run was not deliverable. A ceiling the words deny ("no maximum length") holds
    nothing.
    """
    from app.acceptance import round_trip_probe

    briefs = [str(t) for t in brief_texts or () if str(t or "").strip()]
    if not briefs:
        return []
    names = sorted({f for b in bodies or () if isinstance(b, dict) for f in round_trip_probe.free_text_fields(b)
                    if f.lower() not in _ANSWER_ONLY})
    if not names:
        return []
    clauses = [clause for t in specification_texts or () for clause in _A_CLAUSE_END.split(_NO_CEILING.sub(" ", str(t)))
               if clause.strip() and not _A_QUESTION.search(clause) and not _NOT_THE_PRODUCT_S_LIMIT.search(clause)]
    stated = set(_fields_a_rule_names(briefs, names, _A_SIZE_STATED))
    found: list[tuple[str, str]] = []
    for name in fields_held_to_a_ceiling(["\n\n".join(clauses)], [n for n in names if n not in stated]):
        clause = next((" ".join(c.split()) for c in clauses if fields_held_to_a_ceiling([c], [name])), "")
        at = max(0, clause.find(name) - 20) if name in clause else 0
        found.append((name, clause[at:at + 180]))
    return found


#: A field's name, then a text type that may be null: `author: string | null`, "`author` — string or null",
#: `"author": string | null`, `author: str | None`, `author: string, nullable`.
_TYPED_NULLABLE = (r"(?<![A-Za-z0-9_]){name}[\"'`*]*\s*(?::|=|—|–|\s-\s|\()\s*[\"'`*]*(?:an?\s+)?(?:optional\s+)?"
                   r"(?:string|str|text)[\"'`*]*\s*(?:\?\s*)?(?:(?:\||or)\s*[\"'`*]*(?:null|none|nil)\b|,\s*nullable\b)")


def fields_typed_nullable(text: str, names: list[str]) -> list[str]:
    """The fields of `names` that `text` types as a string that may be null."""
    return [name for name in names
            if re.search(_TYPED_NULLABLE.format(name=re.escape(name)), str(text or ""), re.IGNORECASE)]


def kept_empty_checks(checks: list[Check], bodies: list[Any], brief_texts: Any,
                      specification_text: str = "") -> tuple[list[Check], list[str]]:
    """(what the kept-when-empty probe asks, why it asks nothing): each create and replace write of the contract, once
    per text field of the example body the brief does not refuse empty, when that body carries one the brief does.

    The twin of `emptied_field_checks`. Measured on five runs of five stacks: the brief refused only an empty title and
    gave the note's body as a string, the specification said "body: string (required)", every product refused an empty
    body with 400, and a hidden test that writes a note with an empty body failed on it. The brief - its own text and
    the criteria taken from it - names the refused set: a field it refuses empty is the emptied-field probe's, one any
    rule (the brief's, the criteria's or the specification's) holds to a floor is never asked, and so is one that is
    not text a person writes - an id, a credential, an address, a date, a fixed value (`round_trip_probe`'s table).
    """
    from dataclasses import replace as _with

    from app.acceptance import round_trip_probe

    texts = [str(t) for t in brief_texts or () if str(t or "").strip()]
    names = sorted({str(k) for b in bodies if isinstance(b, dict) for k in b})
    refused = fields_held_to_a_floor(texts, names)
    if not refused:
        return [], ["no example body carries a field the brief refuses empty"]
    held = set(refused) | set(fields_held_to_a_floor([*texts, specification_text], names))
    fields: list[str] = []
    for name in names:
        example = next((b for b in bodies if isinstance(b, dict) and name in b), None)
        if (example is not None and name not in held and name in round_trip_probe.free_text_fields(example)
                and any(f in example for f in refused)):
            fields.append(name)
    if not fields:
        return [], ["the example bodies carry no text field the brief leaves free to be empty"]
    writes, _ = bad_body_checks(checks, bodies)
    nullable = set(fields_typed_nullable(specification_text, fields))
    asked = [_with(check, emptied=field, bodies=json.dumps(bodies), nullable=field in nullable)
             for check in writes if check.method in ("POST", "PUT") for field in fields]
    return asked, ([] if asked else ["the contract has no create or replace write"])


#: How a kept-when-empty test says the write took the empty value and answered it back otherwise.
READ_BACK = "READ BACK"
_READ_BACK = re.compile(READ_BACK + r" (\d{3})")


def _a_kept_empty_test(title: str, check: Check, bodies: list[Any]) -> str:
    """The test sending `check`'s call the example body with `check.emptied` set to "": it must be taken and answered
    back as "" - or as null where the field may be null."""
    field = _js(check.emptied)
    answered = f"kept[{field}] ?? ''" if check.nullable else f"kept[{field}]"
    return _sent_after_its_example(check, bodies, "").replace(
        "  expect(answer.status(), said).toBeLessThan(500);\n",
        "  expect(answer.status(), said).toBeGreaterThanOrEqual(200);\n"
        "  expect(answer.status(), said).toBeLessThan(300);\n"
        "  const back = await answer.json().catch(() => null);\n"
        "  const kept = back && typeof back.data === 'object' && back.data && !Array.isArray(back.data) ? back.data : back;\n"
        f"  if (kept && typeof kept === 'object' && {field} in kept) expect({answered}, "
        f"{_js(READ_BACK + ' ')} + answer.status() + ': ' + JSON.stringify(kept[{field}]).slice(0, 200)).toBe('');\n",
    )


def playwright_kept_empty_checks(checks: list[Check], bodies: list[Any] | None = None) -> str:
    """A Playwright spec with one kept-when-empty test per check; numbered as `playwright_checks` numbers its own."""
    tests = []
    for number, c in enumerate(checks, start=1):
        given = bodies if bodies is not None else json.loads(c.bodies or "[]")
        title = _js(f"{f'[{c.criterion}] ' if c.criterion else ''}contract {number}: {c.line} keeps an empty {c.emptied}")
        tests.append(_a_kept_empty_test("__TITLE__", c, given).replace("__TITLE__", title, 1))
    return _with_sign_in_js("import { test, expect } from '@playwright/test';\n\n" + "\n".join(tests),
                            sign_in_plan(checks, bodies))


def the_suite_s_config_js(specifier: str) -> str:
    """JavaScript that sets `base` to the suite's own Playwright configuration at `specifier`, in whichever module
    form Playwright loaded it.

    Playwright compiles a `.js` configuration to CommonJS when the package does not declare `"type": "module"`, and an
    ES-module import of it then gives `{ default: <the configuration> }`, not the configuration. Measured on one run
    (LF.2071): a fixer dropped the package's `"type"` line, the probes' configuration spread that wrapper, lost the
    suite's server and its base address, and every probe request failed with "Invalid URL" before it was sent - the
    release then called the product's own routes unanswered.
    """
    return (
        f"import * as theSuite from '{specifier}';\n\n"
        "// The suite's own configuration, whether it was loaded as an ES module or compiled to CommonJS.\n"
        "let base = theSuite.default ?? theSuite;\n"
        "while (base && typeof base === 'object' && base.default && typeof base.default === 'object'\n"
        "       && !('use' in base) && !('webServer' in base) && !('testDir' in base)) base = base.default;\n"
    )


def playwright_config(suite_config: str) -> str:
    """A configuration that is the suite's own, pointed at the compiled checks and their own report."""
    return (
        the_suite_s_config_js(f"./{suite_config}") + "\n"
        "// Written by the harness for one release check, then removed.\n"
        "export default {\n"
        "  ...base,\n"
        f"  testDir: './{CHECK_DIR}',\n"
        "  testMatch: '*.spec.js',\n"
        # The suite's own projects each run one of its files (a store per suite file): none runs the checks.
        "  projects: undefined,\n"
        "  globalSetup: undefined,\n"
        f"  reporter: [['junit', {{ outputFile: '{REPORT_FILE}' }}]],\n"
        "};\n"
    )


#: A write that signs in, and one that makes an account, by their paths.
_SIGNS_IN = re.compile(r"sign[-_]?in|log[-_]?in|sessions?\b|tokens?\b", re.I)
_SIGNS_UP = re.compile(r"sign[-_]?up|register", re.I)
#: A body carrying a secret is a body for signing in.
_SECRETS = ("password", "passcode", "secret")
#: Where a token is found in a sign-in's answer.
_TOKEN_KEYS = ("token", "access_token", "accessToken", "jwt", "id_token")


def sign_in_plan(checks: list[Check], bodies: list[Any] | None = None) -> dict[str, Any] | None:
    """How a body probe signs in first: the contract's own sign-up and sign-in writes and an example body with a secret.

    None when the contract has no sign-in write or no such body. Measured on one run: on an API behind sign-in, the
    emptied-field probe of `POST /items` was answered 401 before the body was read and `PATCH /items/{id}` made no
    record - the writes the probe exists for were never asked. Only the body probes sign in: a bare line of the
    contract ("-> 401") is about the call without one.
    """
    from app.observability import rule_coverage

    writes = [c for c in checks if c.kind == "http" and c.method == "POST"]
    signin = next((c.path for c in writes if _SIGNS_IN.search(c.path)), "")
    if not signin:
        refused = [c.line for c in checks if c.kind == "http" and any(code in (401, 403) for code in _allowed(c))]
        if refused:
            # Behind a sign-in the rule does not recognise: every body probe is answered 401/403 before its body is read.
            rule_coverage.could_not_apply(
                rule_coverage.CONTRACT_SIGN_IN,
                f"the contract refuses unsigned calls (\"{refused[0][:100]}\") and no POST path reads as signing in "
                f"(sign-in, login, session, token): {', '.join(sorted({c.path for c in writes}))[:120] or 'no POST'}",
            )
        return None
    signup = next((c.path for c in writes if _SIGNS_UP.search(c.path)), "")
    given: list[Any] = list(bodies or [])
    for check in checks:
        try:
            given += json.loads(check.bodies or "[]")
        except ValueError:
            pass
    body = next((b for b in given if isinstance(b, dict) and any(k in b for k in _SECRETS)), None)
    if body is not None:
        body = {k: A_PROBE_SECRET if k in _SECRETS and v == PLACEHOLDER else v for k, v in body.items()}
    if body is None:
        rule_coverage.could_not_apply(
            rule_coverage.CONTRACT_SIGN_IN,
            f"the contract signs in at POST {signin} and no example body carries a {', '.join(_SECRETS)}",
        )
        return None
    other = next((c.line for c in checks if _ANOTHER_KIND_OF_SIGN_IN.search(c.line)), "")
    if other:
        # The probe sends only `Authorization: Bearer <token>` read from the sign-in's JSON answer.
        rule_coverage.could_not_apply(
            rule_coverage.CONTRACT_SIGN_IN,
            f"the contract names a sign-in that is not a bearer token (\"{other[:120]}\"); the probe sends only "
            "`Authorization: Bearer`",
        )
    return {"signup": signup, "signin": signin, "body": body}


#: A contract line naming a way of signing in other than a bearer token: a cookie, an API key, basic credentials.
_ANOTHER_KIND_OF_SIGN_IN = re.compile(r"cookie|set-cookie|api[-_ ]?key|x-[a-z]+-(?:key|token)|\bbasic\s+auth", re.I)


_SIGN_IN_JS = """
const SIGN_IN = %s;
let token;
async function signedIn(request) {
  if (!SIGN_IN) return {};
  if (token === undefined) {
    token = null;
    const suffix = Math.random().toString(36).slice(2, 10);
    const body = { ...SIGN_IN.body };
    for (const key of ['username', 'email', 'name', 'login', 'user']) {
      if (typeof body[key] === 'string') body[key] = body[key].includes('@') ? `probe${suffix}@example.com` : `probe${suffix}`;
    }
    if (SIGN_IN.signup) await request.fetch(SIGN_IN.signup, { method: 'POST', data: body, failOnStatusCode: false });
    const answer = await request.fetch(SIGN_IN.signin, { method: 'POST', data: body, failOnStatusCode: false });
    const found = await answer.json().catch(() => ({}));
    for (const key of %s) {
      const value = found?.[key] ?? found?.data?.[key];
      if (typeof value === 'string') { token = value; break; }
    }
  }
  return token ? { authorization: `Bearer ${token}` } : {};
}
"""


def _with_sign_in_js(source: str, plan: dict[str, Any] | None) -> str:
    """A Playwright body probe whose calls carry a signed-in token when the contract has a sign-in; unchanged otherwise."""
    if plan is None:
        return source
    head = "import { test, expect } from '@playwright/test';\n"
    return source.replace(head, head + _SIGN_IN_JS % (json.dumps(plan), json.dumps(list(_TOKEN_KEYS))), 1).replace(
        "headers: { 'content-type': 'application/json' }",
        "headers: { 'content-type': 'application/json', ...(await signedIn(request)) }",
    ).replace(
        "{ method: 'POST', data, failOnStatusCode: false }",
        "{ method: 'POST', data, headers: await signedIn(request), failOnStatusCode: false }",
    )


#: Where the pytest probe's compiled checks are written: inside the suite's folder, so its kept `conftest.py` starts the
#: service and gives `base_url`, exactly as for the suite. Removed after the run.
PYTEST_PROBE_FILE = "acceptance/test_zz_harness_contract_probe.py"
#: Why a page line is skipped by the pytest probe: it has no browser.
NO_BROWSER = "a page line: this probe sends HTTP requests only"

_PYTEST_PROBE = '''"""Written by the harness for one interface-contract check, then removed."""
import json
import urllib.error
import urllib.parse
import urllib.request
import uuid

import pytest

CASES = json.loads(%r)
SIGN_IN = json.loads(%r)
TOKEN_KEYS = json.loads(%r)
_TOKEN = {}


def _signed_in(base_url):
    if not SIGN_IN:
        return {}
    if "value" not in _TOKEN:
        _TOKEN["value"] = None
        suffix = uuid.uuid4().hex[:8]
        body = dict(SIGN_IN["body"])
        for key in ("username", "email", "name", "login", "user"):
            if isinstance(body.get(key), str):
                body[key] = f"probe{suffix}@example.com" if "@" in body[key] else f"probe{suffix}"
        if SIGN_IN["signup"]:
            _call(base_url, "POST", SIGN_IN["signup"], body)
        _, raw = _call(base_url, "POST", SIGN_IN["signin"], body)
        try:
            found = json.loads(raw or b"{}")
        except ValueError:
            found = {}
        for key in TOKEN_KEYS:
            value = found.get(key) if isinstance(found, dict) else None
            if value is None and isinstance(found, dict) and isinstance(found.get("data"), dict):
                value = found["data"].get(key)
            if isinstance(value, str):
                _TOKEN["value"] = value
                break
    return {"Authorization": "Bearer " + _TOKEN["value"]} if _TOKEN["value"] else {}


def _call(base_url, method, path, body, extra=None):
    data, headers = None, dict(extra or {})
    if body is not None:
        data = (body if isinstance(body, str) else json.dumps(body)).encode()
        headers["content-type"] = "application/json"
    request = urllib.request.Request(base_url.rstrip("/") + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:
            return answer.status, answer.read()
    except urllib.error.HTTPError as answer:
        return answer.code, answer.read()


def _a_record(base_url, case, extra):
    for data in [*case["bodies"], {}]:
        status, raw = _call(base_url, "POST", case["made_through"], data, extra)
        if 200 <= status < 300:
            try:
                record = json.loads(raw or b"{}")
            except ValueError:
                return None
            if not isinstance(record, dict):
                return None
            found = record.get(case["parameter"], record.get("id"))
            if found is None and isinstance(record.get("data"), dict):
                found = record["data"].get("id")
            return found
    return None


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_contract(case, base_url):
    if case["rule"] == "page":
        pytest.skip(%r)
    path = case["path"]
    unsigned = case["rule"] == "allowed" and any(code in (401, 403) for code in case["allowed"])
    extra = {} if unsigned else _signed_in(base_url)
    if case["made_through"]:
        found = _a_record(base_url, case, extra)
        if found is None:
            pytest.skip(%r)
        path = case["before"] + urllib.parse.quote(str(found), safe="") + case["after"]
    if case["rule"] == "with_a_body":
        status, raw = 0, b""
        for data in case["bodies"]:
            status, raw = _call(base_url, case["method"], path, data, extra)
            if status < 400 or status >= 500:
                break
        if not status or 400 <= status < 500:
            pytest.skip(%r)
        said = " It said: " + " ".join((raw or b"").decode("utf-8", "replace")[:300].split())
        assert status in case["allowed"], f"Received: {status}." + said
        return
    if case["rule"] in ("refused", "kept"):
        plain, _ = _call(base_url, case["method"], path, case["example"], extra)
        if plain in (401, 403):
            pytest.skip(%r)
        if plain >= 400:
            pytest.skip(%r)
    status, raw = _call(base_url, case["method"], path, case["send"], extra)
    said = " It said: " + " ".join((raw or b"").decode("utf-8", "replace")[:300].split())
    if case["rule"] == "allowed":
        assert status in case["allowed"], f"Received: {status}." + said
        return
    if status in (401, 403):
        pytest.skip(%r)
    if case["rule"] == "kept":
        assert 200 <= status < 300, f"Received: {status}." + said
        try:
            back = json.loads(raw or b"null")
        except ValueError:
            back = None
        if isinstance(back, dict) and isinstance(back.get("data"), dict):
            back = back["data"]
        if isinstance(back, dict) and case["field"] in back:
            kept = ("", None) if case.get("nullable") else ("",)
            assert back[case["field"]] in kept, f"READ BACK {status}: " + json.dumps(back[case["field"]])[:200]
        return
    assert status < 500, f"Received: {status}." + said
    if case["rule"] == "refused":
        assert status >= 400, f"Received: {status}"
'''


def _pytest_case(number: int, check: Check, title_tail: str = "", rule: str = "allowed", send: Any = None) -> dict:
    found = _A_PARAMETER_NAMED.search(check.path) if check.made_through else None
    bodies = json.loads(check.bodies or "[]") if check.bodies else []
    if rule == "allowed" and check.made_through and check.method in ("PUT", "PATCH"):
        send = (bodies or [{}])[0]
    if rule == "allowed" and check.kind == "http" and bodies and not check.made_through:
        rule = "with_a_body"  # `with_its_example_body`
    return {
        "id": f"{f'[{check.criterion}] ' if check.criterion else ''}contract {number}: {check.line}{title_tail}",
        "rule": "page" if check.kind == "page" else rule,
        "method": check.method, "path": check.path, "allowed": list(_allowed(check)), "send": send,
        "made_through": check.made_through if found else "", "bodies": bodies,
        "parameter": (found.group(1) or found.group(2)) if found else "id",
        "before": check.path[:found.start()] if found else "", "after": check.path[found.end():] if found else "",
    }


def _pytest_module(cases: list[dict], plan: dict[str, Any] | None = None) -> str:
    return _PYTEST_PROBE % (json.dumps(cases), json.dumps(plan), json.dumps(list(_TOKEN_KEYS)), NO_BROWSER, MADE_NO_RECORD,
                            NO_EXAMPLE_BODY_TAKEN, SIGN_IN_ANSWERED_FIRST, NOT_THIS_WRITE_S_BODY, SIGN_IN_ANSWERED_FIRST)


def pytest_checks(checks: list[Check], bodies: list[Any] | None = None) -> str:
    """A pytest module with one case per HTTP or page check, numbered as `playwright_checks` numbers its own.

    A line is asked signed in when the contract has a sign-in, unless the statuses it allows are a sign-in refusal:
    measured on one run, `GET /items -> 200` behind sign-in was asked unsigned, answered 401, and was reported at
    release as a contract the product does not keep.
    """
    return _pytest_module([_pytest_case(n, c) for n, c in enumerate(checks, start=1)], sign_in_plan(checks, bodies))


def pytest_bad_body_checks(checks: list[Check], bodies: list[Any] | None = None) -> str:
    """A pytest module sending each check's call a body nothing can parse; any answer under 500 passes."""
    return _pytest_module([_pytest_case(n, c, rule="under_500", send=A_BODY_NOTHING_CAN_PARSE)
                           for n, c in enumerate(checks, start=1)], sign_in_plan(checks, bodies))


def pytest_emptied_field_checks(checks: list[Check], bodies: list[Any] | None = None) -> str:
    """A pytest module sending each check's call its example body with `emptied` set to ""; it must be refused."""
    cases = []
    for number, check in enumerate(checks, start=1):
        given = bodies if bodies is not None else json.loads(check.bodies or "[]")
        example = next(b for b in given if isinstance(b, dict) and check.emptied in b)
        case = _pytest_case(number, check, f" with {'a blank' if check.blank else 'an empty'} {check.emptied}",
                            rule="refused", send={**example, check.emptied: _THE_EMPTIED_VALUE[check.blank]})
        cases.append({**case, "example": example})
    return _pytest_module(cases, sign_in_plan(checks, bodies))


def pytest_kept_empty_checks(checks: list[Check], bodies: list[Any] | None = None) -> str:
    """A pytest module sending each check's call its example body with `emptied` set to ""; it must be taken and
    answered back as ""."""
    cases = []
    for number, check in enumerate(checks, start=1):
        given = bodies if bodies is not None else json.loads(check.bodies or "[]")
        example = next(b for b in given if isinstance(b, dict) and check.emptied in b)
        case = _pytest_case(number, check, f" keeps an empty {check.emptied}", rule="kept",
                            send={**example, check.emptied: ""})
        cases.append({**case, "example": example, "field": check.emptied, "nullable": check.nullable})
    return _pytest_module(cases, sign_in_plan(checks, bodies))


#: The probe runners a pack can declare (`StackPack.probe_runner`): what compiles
#: the contract's lines into checks, and the command that runs them. Everything
#: specific to one tool is here and in its two functions above.
PROBE_RUNNERS: dict[str, dict[str, Any]] = {
    "playwright": {
        "checks": playwright_checks,
        "bad_body_checks": playwright_bad_body_checks,
        "emptied_field_checks": playwright_emptied_field_checks,
        "kept_empty_checks": playwright_kept_empty_checks,
        "config": playwright_config,
        "command": ("npx", "playwright", "test", "--config", CONFIG_FILE),
        "base_config": "playwright.config.js",
    },
    # A suite run by pytest with the kept conftest's `base_url` (the Python service packs): the checks go in the
    # suite's own folder and its setup starts the service.
    "pytest": {
        "checks": pytest_checks,
        "bad_body_checks": pytest_bad_body_checks,
        "emptied_field_checks": pytest_emptied_field_checks,
        "kept_empty_checks": pytest_kept_empty_checks,
        "file": PYTEST_PROBE_FILE,
        "command": (".venv/bin/python", "-m", "pytest", PYTEST_PROBE_FILE, "-q", "-p", "no:cacheprovider",
                    f"--junitxml={REPORT_FILE}"),
    },
}


def _what_git_sees_changed(root: Path) -> dict[str, str]:
    """Path -> its `git status` code, for every file that differs from the last commit; {} when unknown."""
    from app.tools.version_control import _git

    done = _git(root, "status", "--porcelain", "--untracked-files=all")
    if done is None or done.returncode != 0:
        return {}
    return {line[3:].strip(): line[:2] for line in done.stdout.splitlines() if len(line) > 3}


def _put_back_what_the_commands_wrote(root: Path, before: dict[str, str]) -> None:
    """Remove the files the contract's commands created and restore the ones they changed. Never raises.

    A command line runs the product itself - `notes add milk` adds a note - and
    the release must not ship what its own check wrote.
    """
    from app.tools.version_control import _git

    try:
        for path, code in _what_git_sees_changed(root).items():
            if path in before:
                continue
            if code == "??":
                (root / path).unlink(missing_ok=True)
            else:
                _git(root, "checkout", "--", path)
    except Exception:  # noqa: BLE001 - a file left behind is better than a release that fails
        logger.debug("Could not put back what the contract's commands wrote", exc_info=True)


def _the_folder_the_run_pinned(root: Path) -> str:
    """The project folder of a run that has no stack record (a setup that could not be proven), "" when none."""
    from app.tools.repository import pinned_project_directory

    name = pinned_project_directory(root) or ""
    return name if name and (root / name).is_dir() else ""


def _the_commands_kept(checks: list[Check], root: Path, project: str, runner: Any,
                       brief: str | None = None) -> tuple[list[str], list[str]]:
    """(failures, unchecked) for the contract's command lines, each run as itself in the project; `brief` decides
    which failure codes are exact (`held_to_any_failure`)."""
    failed: list[str] = []
    unchecked: list[str] = []
    before = _what_git_sees_changed(root) if checks else {}
    sample = root / project / SAMPLE_FILE
    try:
        if any(_with_sample_values(c.command)[2] for c in checks):
            try:
                sample.write_text(SAMPLE_TEXT, encoding="utf-8")
            except OSError:  # a line reading it then exits otherwise, and is unchecked
                logger.debug("Could not write the contract's sample file", exc_info=True)
        _run_each_command(checks, project, runner, failed, unchecked, _the_product_s_program(root), brief=brief,
                          root=root)
    finally:
        sample.unlink(missing_ok=True)
        if checks:
            _put_back_what_the_commands_wrote(root, before)
    return failed, unchecked


def _the_product_s_program(root: Path) -> tuple[tuple[str, ...], frozenset[str]]:
    """(the argv that runs the product's program, the names a contract line calls it by): the pack's, else the command
    the product's own manifest declares (`own_commands.declared`); empty when neither says."""
    from app.stacks import contract, own_commands

    try:
        found = contract.the_pack(root)
    except Exception:  # noqa: BLE001 - a line naming the program is then run as written
        found = None
    program = tuple(getattr(found[0], "program", ()) or ()) if found else ()
    if found and not program:
        program = _the_program_of_its_kind(root, *found)
    if not program:
        return own_commands.declared(root / str(found[1].get("project") or "")) if found else ((), frozenset())
    pack, record = found
    project, package = str(record.get("project") or ""), str(record.get("package") or "")
    program = tuple(pack.filled(part, project, str(record.get("title") or ""), package or None) for part in program)
    return program, frozenset(name for name in (project, package) if name)


def _the_program_of_its_kind(root: Path, pack: Any, record: dict[str, Any]) -> tuple[str, ...]:
    """How the pack for this kind of product and language runs its program, for a setup that names none, where the
    product has the file that pack runs; (). Measured: a command-line tool built on a proven setup shipped with ten
    contract lines "not checked", each naming the tool by its own name."""
    from app.stacks.packs import ALL_PACKS

    project, package = str(record.get("project") or ""), str(record.get("package") or "")
    of_its_kind = (getattr(pack, "kind", ""), getattr(pack, "language", ""))
    for other in ALL_PACKS:
        if other.program and other.program_file and (other.kind, other.language) == of_its_kind:
            file = other.filled(other.program_file, project, "", package or None)
            return tuple(other.program) if (root / project / file).is_file() else ()
    return ()


#: The file a command line's `<file>` is run with: a few words on two lines, written in the project and removed after.
SAMPLE_FILE = ".contract-sample.txt"
SAMPLE_TEXT = "the quick brown fox\njumps over the lazy dog\n"
#: A path no file is at, for a placeholder naming a missing file.
MISSING_FILE = "no-such-file-contract-check.txt"
#: The number a bare `N` (or `<n>`, `<count>`) is run with.
SAMPLE_NUMBER = "2"
#: A placeholder naming a file that is not there: `<missing_file>`, `<nonexistent-path>`, `<no_such_file>`.
_A_MISSING_PLACEHOLDER = re.compile(r"^<[^<>]*(?:missing|non[-_\s]?existent|absent|no[-_\s]such|does[-_\s]not[-_\s]exist"
                                    r"|not[-_\s](?:found|there))[^<>]*>$", re.I)
#: A placeholder naming a file or path to read, with no kind of file of its own: `<file>`, `<input_file>`, `<path>`.
_A_FILE_PLACEHOLDER = re.compile(r"^<(?:(?:input|text|data|source)[-_\s]?)?(?:file|path|filename|file[-_\s]?path"
                                 r"|file[-_\s]?name)(?:[-_\s]?\d)?>$", re.I)
#: The same placeholder as a command line's synopsis writes it, in capitals and no brackets: `FILE`, `PATH`, `INPUT_FILE`
#: (the metavar an argument parser prints). Capitals only: the word `file` in lower case is a name, not a placeholder.
_A_BARE_FILE_PLACEHOLDER = re.compile(r"^(?:INPUT|TEXT|DATA|SOURCE)?_?(?:FILE|PATH|FILENAME|FILEPATH|FILE_PATH|FILE_NAME)$")
#: A placeholder standing for a number: a bare `N`, `<n>`, `<N>`, `<number>`, `<count>`, `<k>`.
_A_NUMBER_PLACEHOLDER = re.compile(r"^(?:N|<(?:n|k|num|number|count)>)$", re.I)


def _with_sample_values(command: str) -> tuple[str | None, bool, bool]:
    """(the command with each placeholder given a value, whether every value is one the line decides alone, whether it
    reads the sample file); (None, False, False) when one placeholder has no value to give.

    A missing file and a number decide a line's exit alone; the sample file does not - a line about `<file>` may mean
    a kind of file the sample is not - so a line run with it that exits otherwise is unchecked, never failed. Measured
    on 31 releases of command-line products: every line naming `<file>` or a bare `N` was left unchecked.
    """
    import shlex

    try:
        words = shlex.split(command)
    except ValueError:
        return None, False, False
    decided, reads_the_sample, given = True, False, []
    for word in words:
        if _A_NUMBER_PLACEHOLDER.match(word):
            given.append(SAMPLE_NUMBER)
        elif _A_MISSING_PLACEHOLDER.match(word):
            given.append(MISSING_FILE)
        elif _A_FILE_PLACEHOLDER.match(word) or _A_BARE_FILE_PLACEHOLDER.match(word):
            given.append(SAMPLE_FILE)
            decided, reads_the_sample = False, True
        else:
            given.append(word)
    filled = shlex.join(given)
    if _A_PLACEHOLDER.search(filled) or _A_BARE_LETTER.search(filled):
        return None, False, False
    return filled, decided, reads_the_sample


#: Quoted text in a command line, and a placeholder such as `<file>`: neither is a shell operator.
_QUOTED_OR_A_PLACEHOLDER = re.compile(r"'[^']*'|\"[^\"]*\"|<[\w .-]{1,40}>")
#: A flag or word naming standard input in the command itself: `--stdin`, `(stdin)`, `(standard input)`,
#: `/dev/stdin`; never `--no-stdin`.
_A_WORD_FOR_STANDARD_INPUT = re.compile(
    r"/dev/(?:stdin|fd/0)\b|(?<![\w-])(?:--?)?(?:stdin|standard[-_ ]input)(?![\w-])", re.I)
#: An option whose value names where the output goes, so a `-` after it is standard output, not input.
_AN_OUTPUT_OPTION = re.compile(r"^--?(?:o|out(?:put)?(?:[-_]?file)?)$")


def _reads_standard_input(command: str) -> bool:
    """Whether a contract command line depends on standard input, however it is written.

    A lone `-` for a file (not the value of an output option), `/dev/stdin`, a flag or word naming it (`--stdin`,
    `(stdin)`), a pipe into the command or a redirect from a file or text (`|`, `<`, `<<<`, outside quotes and
    placeholders). Only the command is read: words after `->` about standard input decide nothing.
    """
    import shlex

    bare = _QUOTED_OR_A_PLACEHOLDER.sub(" ", command)
    if "|" in bare or "<" in bare or _A_WORD_FOR_STANDARD_INPUT.search(bare):
        return True
    try:
        words = shlex.split(command)
    except ValueError:
        words = command.split()
    return any(word == "-" and not _AN_OUTPUT_OPTION.match(before)
               for before, word in zip(words[:-1], words[1:]))


#: A capital letter standing alone in a command line, a value left open (`--top N`, `--top=N`).
_A_BARE_LETTER = re.compile(r"(?<![\w-])[A-Z](?![\w-])")


#: A value the contract leaves open in what a command prints: `<n>`, `<word>`, `...`.
_A_PLACEHOLDER = re.compile(r"<[^<>\n]{1,40}>|\.\.\.")


#: Printed text a line describes rather than gives: a placeholder, an escaped quote, a value written as a letter
#: (`"words": n`), or words about it (`same as AC-6`). Unmatched, such a line is unchecked, not broken.
_A_DESCRIBED_OUTPUT = re.compile(r"<[^<>\n]{1,40}>|\.\.\.|\\\"|:\s*[a-z]\b|\bsame as\b|\bdepending on\b", re.I)


def _it_printed(output: str, expected: str) -> bool:
    """Whether the output is the expected text, or holds it as one whole line; a placeholder stands for any value.

    Measured on one release: `stdout "words: <n>\\nlines: <n>\\ncharacters: <n>"` was failed against a product
    printing `words: 9` - a placeholder read as the letters it is written with. `\\n` written in the line is a line
    break, and each placeholder matches any text on its line.
    """
    want = expected.strip().replace("\\n", "\n")
    # Text the line quotes whole in code quotes is the text: `` `words: 0\nlines: 0` ``.
    if len(want) > 1 and want[0] == want[-1] == "`" and "`" not in want[1:-1]:
        want = want[1:-1].strip()
    if not _A_PLACEHOLDER.search(want):
        return (output.strip() == want or want in (line.strip() for line in output.splitlines())
                or _whole_lines_hold(output, want))
    lines = []
    for line in (line.strip() for line in want.splitlines()):
        if line:
            parts = re.split(f"({_A_PLACEHOLDER.pattern})", line)
            lines.append(r"[ \t]*" + "".join(".+?" if _A_PLACEHOLDER.fullmatch(part) else re.escape(part)
                                               for part in parts if part) + r"[ \t]*")
    return re.search("\n".join(lines), output.strip(), re.M) is not None


def _whole_lines_hold(output: str, want: str) -> bool:
    """Whether consecutive whole lines of the output are the expected text, whitespace runs read as one space.

    A contract line is read with its whitespace runs made one space (`parse`), so an output of several lines that the
    specification wrote out (`acme 2.5 h` / `birchwood 1.5 h` / `total 4 h`) reaches the check as one line,
    `acme 2.5 h birchwood 1.5 h total 4 h`, which no single line of what the product printed can equal.
    """
    target = " ".join(want.split())
    lines = [" ".join(line.split()) for line in output.splitlines()]
    if not target:
        return False
    for start in range(len(lines)):
        joined = ""
        for line in lines[start:]:
            if line:
                joined = f"{joined} {line}".strip()
            if joined == target:
                return True
            if len(joined) > len(target):
                break
    return False


#: Words a line uses to say what a command prints rather than to give it: the parts of a help text, a report's shape,
#: how its text is laid out or checked.
_WORDS_ABOUT_OUTPUT = re.compile(
    r"\b(?:usage|descriptions?|epilog\w*|entr(?:y|ies)|examples?|contain\w*|includ\w*|reports?|summary|readable|blocks?"
    r"|lines?|shows?|showing|prints|printed|output|parse\w*|valid|match\w*|same|shape|followed|appear\w*|equals?|exactly"
    r"|correct|specified|restricted|sorted|ranked|ordered|listing|message|object|keys|stderr|nothing|empty|normal)\b",
    re.I)
#: A word of prose: letters, the first perhaps a capital, not part of a flag, a name or a value.
_A_WORD_OF_PROSE = re.compile(r"(?<![\w\\-])[A-Za-z][a-z]+(?![\w-])")
#: Text a description quotes as what the output holds: in backticks, or in quotes that are not an apostrophe.
_A_QUOTED_FRAGMENT = re.compile(r"`([^`\n]+)`|(?<![\w'\"\\])'([^'\n]+)'(?![\w'])|(?<![\w\"\\])\"([^\"\n]+)\"(?!\w)")
#: An option a description names (`--top`), which a help text that has it prints.
_A_FLAG_NAMED = re.compile(r"(?<![\w-])--[A-Za-z][\w-]*")
#: A line saying a command prints nothing: `(empty)`, `nothing`, `no output`.
_NOTHING_PRINTED = re.compile(r"^\(?\s*(?:empty|nothing|none|no output)\s*\)?\.?$", re.I)
#: Words saying the output may be empty, or goes to standard error: printing nothing on standard output breaks nothing.
_MAY_PRINT_NOTHING_HERE = re.compile(r"\b(?:nothing|no output|empty|none|silent\w*|stderr|standard error)\b", re.I)


def _described_in_words(expected: str) -> bool:
    """Whether a line's printed text is prose about the output rather than the output: a word about output (`usage
    line`, `containing`, `report`) outside its quoted fragments and placeholders, and four words or more there or a
    fragment in code quotes beside it (`Contains \\`Rows: 3\\``).

    Measured on three releases of two command-line families: `--help -> stdout 'Usage line, description, help entries
    for file, --top, --json, and an epilog with three worked examples.'` and `-h -> stdout "Usage line and description
    containing 'Summarize a CSV file: ...'"` were failed against a product printing that very usage text.
    """
    bare = _A_PLACEHOLDER.sub(" ", _A_QUOTED_FRAGMENT.sub(" ", expected))
    return _WORDS_ABOUT_OUTPUT.search(bare) is not None and (len(_A_WORD_OF_PROSE.findall(bare)) >= 4 or "`" in expected)


#: The small words that join prose: an output a line gives as itself seldom holds two of them outside its quoted text.
_WORDS_THAT_JOIN_PROSE = frozenset(
    "a an the of with whose which that and or but from into to for each every same is are was were be been being its "
    "their as by at only then when where if than any all this these those it they also so such through against".split())
#: A word, any letters, not part of a flag, a name or a value.
_A_WORD = re.compile(r"(?<![\w\\-])[A-Za-z]+(?![\w-])")


def is_a_pure_literal(expected: str) -> bool:
    """Whether a line's expected text is the output itself, so that any other output is decided to differ.

    Not when it holds a placeholder or describes the output (`_A_DESCRIBED_OUTPUT`, `_described_in_words`), when code
    quotes set off only a part of it, or when, outside its quoted strings, it holds two or more of the small words that
    join prose (`the`, `with`, `and`, `from`, `is` ...), or one beside a word about output (`line`, `block`,
    `contains`). `total 0 h`, `{"words": 6}`, `invalid time: 24:00` and `No duplicate files found in photos.` are
    literals; `installs the local package editable plus pytest from the dev extra` and `The unit suite passes and writes
    its report` are prose, and an output that differs from prose decides nothing.

    Measured on two releases (a library and a service, both passing every hidden test): `pip install -e ".[dev]" ->
    stdout 'installs the local textkit package editable plus pytest ...'` and `npm run test:acceptance -> stdout
    "Playwright request-fixture results against the service the harness starts ..."` were failed as broken contracts,
    the prose compared character for character with what the command printed.
    """
    text = str(expected or "")
    if not text.strip() or _A_DESCRIBED_OUTPUT.search(text) or _described_in_words(text):
        return False
    # Code quotes around a part of the text, not the whole of it, set a quoted output among words about it.
    whole = text.strip()
    if "`" in whole and not (whole[0] == whole[-1] == "`" and "`" not in whole[1:-1]):
        return False
    bare = _QUOTED_STRING.sub(" ", text)
    joining = sum(word.lower() in _WORDS_THAT_JOIN_PROSE for word in _A_WORD.findall(bare))
    # One joining word beside a word about output is prose too: `Contains a listening line`, `the USAGE_TEXT block`.
    return joining == 0 or joining == 1 and _WORDS_ABOUT_OUTPUT.search(bare) is None


def _what_a_description_quotes(expected: str) -> list[str]:
    """The literal text a described output names: its quoted fragments and the options it names outside them."""
    fragments = [next(part for part in match.groups() if part is not None)
                 for match in _A_QUOTED_FRAGMENT.finditer(expected)]
    fragments += _A_FLAG_NAMED.findall(_A_QUOTED_FRAGMENT.sub(" ", expected))
    return [fragment for fragment in (f.strip().rstrip(".,;:").strip() for f in fragments) if fragment]


def _holds(output: str, fragment: str) -> bool:
    """Whether the output holds a fragment, both read with whitespace runs as one space; a placeholder is any text."""
    text = " ".join(output.split())
    want = " ".join(fragment.replace("\\n", " ").replace("\\t", " ").replace('\\"', '"').split())
    parts = re.split(f"({_A_PLACEHOLDER.pattern})", want)
    pattern = "".join(".+?" if _A_PLACEHOLDER.fullmatch(part) else re.escape(part) for part in parts if part)
    return bool(pattern) and re.search(pattern, text) is not None


def what_a_described_output_shows(printed: str, on_standard_error: str, expected: str) -> tuple[str, str]:
    """("kept" | "broken" | "unchecked", why) for a command whose printed text the line describes, not gives.

    Kept when it printed every fragment the description quotes and every option it names (and it names one). Broken
    only when it printed nothing at all, on either stream, where the description promises output. Anything else is
    unchecked: prose cannot be matched, and a missing fragment of a description is no proof the output is wrong.
    """
    out, err = str(printed or "").strip(), str(on_standard_error or "").strip()
    if not out:
        if not err and not _MAY_PRINT_NOTHING_HERE.search(expected):
            return "broken", "it printed nothing, where the line says it prints output"
        return "unchecked", ("its printed text is described, not given; it printed nothing on standard output"
                             + (" and wrote to standard error" if err else ""))
    if not _described_in_words(expected):
        return "unchecked", "its printed text is described, not given"
    named = _what_a_description_quotes(expected)
    missing = [fragment for fragment in named if not _holds(out, fragment)]
    if named and not missing:
        return "kept", ""
    if missing:
        return "unchecked", (f"its printed text is described, not given; `{missing[0][:60]}`, which the description "
                             f"quotes, is not in what it printed")
    return "unchecked", "its printed text is described, not given"


#: The synopsis a command prints for `--help`: `usage: tool [-h] [--json] [--top N] FILE`, an argument parser's wrapped
#: lines after it included.
_A_USAGE_SYNOPSIS = re.compile(r"^usage:[ \t]*(.*(?:\n[ \t]+\S.*)*)", re.I | re.M)
#: An option a synopsis names: `-h`, `--top`.
_AN_OPTION = re.compile(r"(?<![\w-])--?[A-Za-z][\w-]*")


def _the_same_options_in_a_usage_synopsis(printed: str, expected: str) -> bool:
    """Whether the command printed a usage synopsis naming the options the line's synopsis names.

    A synopsis is the parser's own: the word it writes for a value (`FILE`, `file`, `N`, `COUNT`) and how it wraps its
    lines are the library's choice, which the brief never fixes. Measured on one release (every hidden and quality test
    passed): `--help -> stdout 'usage: python -m wordstats [-h] [--json] [--top N] FILE'` was failed against a product
    printing `usage: python -m wordstats [-h] [--json] [--top N] file` and its description, for the case of one word.
    """
    given = _A_USAGE_SYNOPSIS.match(str(expected or "").strip())
    shown = _A_USAGE_SYNOPSIS.search(str(printed or ""))
    if not given or not shown:
        return False
    wanted = set(_AN_OPTION.findall(given.group(1)))
    return bool(wanted) and wanted == set(_AN_OPTION.findall(shown.group(1)))


def what_the_printed_text_shows(printed: str, on_standard_error: str, expected: str, *,
                                a_success_line: bool = True) -> tuple[str, str]:
    """("kept" | "broken" | "unchecked", why) for what a command printed, against the text its contract line gives.

    Only a decided difference breaks a line (owner, 2026-12-15): the line gives a pure literal (`is_a_pure_literal`),
    or says it prints nothing (`(empty)`), and the command printed anything else on standard output, nothing included;
    or a success line promises output and the command printed nothing at all, on either stream. Every other difference
    is unchecked, with its reason - prose about the output, a placeholder, a shape - since prose and a shape cannot be
    compared with text. A described output still keeps its line by printing every fragment it quotes
    (`what_a_described_output_shows`). Measured over two batches: the contract probe blocked six products that passed
    every hidden test, each time on a shape no earlier pattern knew; a rule listing what may break a line does not grow
    with every new shape.
    """
    out, err = str(printed or "").strip(), str(on_standard_error or "").strip()
    if _it_printed(out, expected) or _the_same_options_in_a_usage_synopsis(out, expected):
        return "kept", ""
    if _NOTHING_PRINTED.match(expected.strip()):
        # `(empty)`, `nothing`: the literal is no text at all, so any text on standard output differs from it.
        return ("kept", "") if not out else ("broken", f"it printed {out[:120]!r}")
    if is_a_pure_literal(expected):
        return "broken", f"it printed {out[:120]!r}"
    shows, why = what_a_described_output_shows(out, err, expected)
    if shows == "broken" and not a_success_line:
        return "unchecked", why
    return shows, why


#: Small exit codes written as words: "exits with code one".
_CODE_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
               "nine": 9}
_A_CODE = r"(\d{1,3}|" + "|".join(_CODE_WORDS) + r")\b"
#: An exit code a text sets: "exit code 2", "exits with status 3", "an exit code of 1", "`exit 1`", "sys.exit(2)",
#: "return code 4", "exit codes 1 and 2". "a non-zero exit code" sets none.
_AN_EXIT_CODE_SET = re.compile(
    r"(?:\bexit(?:s|ed|ing)?(?:\s+(?:with|an?|the|its))*(?:\s+(?:code|status|value)s?)?"
    r"|\b(?:return|status|error)\s+codes?)"
    r"(?:\s+(?:of|is|as))?\s*[=:]?\s*[`'\"(]?\s*" + _A_CODE
    + r"((?:\s*(?:,|/|\bor\b|\band\b)\s*" + _A_CODE + r")*)", re.I)


#: In a sentence that sets an exit code, another code given for a case: "exit 0 on success and 2 on a usage error".
_ANOTHER_CODE_FOR_A_CASE = re.compile(r"(?<![\w.-])" + _A_CODE + r"(?=\s+(?:on|for|when|if|after)\b)", re.I)


def exit_codes_the_brief_sets(brief: str | None) -> frozenset[int]:
    """Every exit code the brief's own text sets; empty when it sets none or no brief is known."""
    codes: set[int] = set()
    for sentence in re.split(r"(?<=[.!?;])\s+|\n", str(brief or "")):
        found = list(_AN_EXIT_CODE_SET.finditer(sentence))
        words = [word for match in found
                 for word in re.findall(_A_CODE, match.group(0)[match.start(1) - match.start(0):], re.I)]
        if found:
            words += _ANOTHER_CODE_FOR_A_CASE.findall(sentence)
        codes.update(int(word) if word.isdigit() else _CODE_WORDS[word.lower()] for word in words)
    return frozenset(codes)


def held_to_any_failure(check: Check, codes_the_brief_sets: frozenset[int]) -> bool:
    """Whether a command line's failure code stands for any non-zero exit: the brief never sets that code.

    Measured on one release of a command-line tool: the brief asked for "a short error message and a non-zero exit
    code", the specification wrote `command <tool> -> exit 1` for a call with no arguments, the product exited 2 - an
    argument parser's usage error - and a product passing every hidden test was called not deliverable. Which failure
    code a refusal gets is seldom the brief's to say, as with a malformed request's 400, 404 or 422
    (`_refused_another_way`). A success line stays held to 0, and a locked test asserting an exact code binds the
    product through the locked suite itself.
    """
    return check.kind == "command" and check.exit_code != 0 and check.exit_code not in codes_the_brief_sets


#: The first line of a crash's report in a language's runtime: never a program's own refusal.
_A_CRASH = re.compile(
    r"^\s*Traceback \(most recent call last\):|\bpanicked at\b|^\s*Exception in thread \"|^\s*Unhandled [Ee]xception"
    r"|^goroutine \d+ \[|^panic: |^\s*(?:PHP )?Fatal error: Uncaught", re.M)


def _a_crash(output: str) -> bool:
    """Whether a command's output carries a crash's report: a runtime's crash line, or two lines of stack frames."""
    from app.analysis.tracebacks import is_a_frame

    text = str(output or "")
    return bool(_A_CRASH.search(text)) or sum(1 for line in text.splitlines() if is_a_frame(line)) >= 2


#: A word that names a file by its extension: `sample.txt`, `data.csv`, never a flag, a number or a bare word.
_A_FILE_NAME = re.compile(r"^[\w][\w.-]*\.[A-Za-z][A-Za-z0-9]{0,4}$")


#: Words a program uses to say a path it was given is not there: a path's own error (`No such file or directory`,
#: `ENOENT`, `cannot open`), or a word for a path with a word for its absence (`folder not found`, `file does not
#: exist`). `no such command` and `unknown command` say no such thing.
_ABSENT = r"(?:not found|does ?n[o']t exist|does not exist|missing|nonexistent)"
_A_PATH_WORD = r"(?:file|folder|directory|dir|path)s?"
_SAID_MISSING = re.compile(
    r"\bno such (?:file|directory|folder|path)\b|\bENOENT\b|\bFileNotFoundError\b|\bNotADirectoryError\b"
    r"|\b(?:cannot|can't|could not|couldn't|unable to) (?:open|read|access|stat)\b|\bnot a (?:directory|folder|file)\b"
    r"|\b" + _A_PATH_WORD + r"\b.*\b" + _ABSENT + r"\b|\b" + _ABSENT + r"\b.*\b" + _A_PATH_WORD + r"\b", re.I)


def _a_path_said_missing(argv: list[str], root: Path | None, project: str, outcome: dict[str, Any]) -> str:
    """The first argument naming a file or folder the product does not carry, which the product's output names on a
    line saying it is missing; "" when none does.

    LF.2097 knew only a file named by its extension (`sample.txt`). Measured on a dupes-cli release (10/10 hidden
    tests): nine lines `dupes photos -> stdout '...' exit 0` named the folder of duplicates the locked tests build in a
    temporary place, and the product rightly answered `dupes: folder not found: photos` with exit 2. A bare word may be
    a subcommand or a value rather than a path, so it counts only when the product itself says that word is missing.
    The program, its `-m` module, options and URLs are never taken for one.
    """
    if root is None or not argv:
        return ""
    folder = root / project if project else root
    said = f"{outcome.get('stdout') or outcome.get('output') or ''}\n{outcome.get('stderr') or ''}"
    module = argv[2] if len(argv) >= 3 and argv[1] == "-m" else ""
    for word in argv[1:]:
        if not word or word.startswith("-") or word == module or "://" in word or word.isdigit():
            continue
        try:
            if (folder / word).exists() or (root / word).exists():
                continue
        except OSError:
            continue
        named = re.compile(r"(?<![\w.-])" + re.escape(word.rstrip("/")) + r"(?![\w-])")
        if any(named.search(line) and _SAID_MISSING.search(line) for line in said.splitlines()):
            return word
    return ""


def _what_it_said(outcome: dict[str, Any]) -> str:
    """Everything a command printed, standard output then standard error."""
    return f"{outcome.get('stdout') or outcome.get('output') or ''}\n{outcome.get('stderr') or ''}"


def _names(said: str, word: str) -> bool:
    """Whether printed text names a command line's word as a whole word (`photos`, never `photos2` or `my-photos`)."""
    return bool(re.search(r"(?<![\w.-])" + re.escape(word.rstrip("/")) + r"(?![\w-])", said))


def _the_line_s_arguments(written: list[str], names: frozenset[str]) -> list[str]:
    """The words a contract line gives its program, each option's own `=value` as its value: never the program, its
    `-m` module, an option, an output option's value (the line makes that path), the product's own name, a number, a
    URL, a `key=value` word or quoted text with spaces."""
    module = written[2] if len(written) >= 3 and written[1] == "-m" else ""
    found: list[str] = []
    after_an_output_option = False
    for word in written[1:]:
        an_output = after_an_output_option
        after_an_output_option = bool(_AN_OUTPUT_OPTION.match(word))
        if word.startswith("-"):
            if "=" in word and not _AN_OUTPUT_OPTION.match(word.split("=", 1)[0]):
                found.append(word.split("=", 1)[1])
            continue
        if an_output or not word or word == module or word in names or "://" in word or "=" in word \
                or re.search(r"\s", word):
            continue
        try:
            float(word)
            continue
        except ValueError:
            found.append(word)
    return found


def _in_the_tree(word: str, root: Path, project: str) -> bool:
    """Whether a word is a path the release's tree has, in the project's folder or at the root; True when it cannot be
    told, so a word that cannot be looked up is never taken for a missing one."""
    folder = root / project if project else root
    try:
        return (folder / word).exists() or (root / word).exists()
    except (OSError, ValueError):
        return True


#: A word a usage synopsis writes for a value the reader fills in: a metavar in capitals (`BYTES`, `FOLDER`,
#: `MIN_SIZE`, two letters or more; a single capital is `_A_BARE_LETTER`'s) or an optional part in brackets (`[x]`).
_A_TEMPLATE_WORD = re.compile(r"^(?:[A-Z][A-Z0-9_-]*[A-Z0-9]|\[[^\[\]\s]+\])$")


def _a_template_word_refused(written: list[str], root: Path | None, project: str, outcome: dict[str, Any],
                            names: frozenset[str] = frozenset()) -> str:
    """The first word of a success line that is a usage synopsis's placeholder, not a value, which the product's
    output names in refusing the line; "" when none is.

    Measured on a dupes-cli release passing every hidden test: `command dupes photos --min-size BYTES -> exit 0` gave
    the metavar `BYTES` as the size, and the product rightly answered `invalid int value: 'BYTES'` with its usage and
    exit 2. A line written as a template says what the command looks like, not what one value does; `<x>` was already
    left unchecked unrun (`_with_sample_values`). A word that is a path the tree has (`LICENSE`) is a value. A crash is
    the caller's to rule out.
    """
    if root is None:
        return ""
    said = _what_it_said(outcome)
    for word in _the_line_s_arguments(written, names):
        if _A_TEMPLATE_WORD.match(word) and not _in_the_tree(word, root, project) and _names(said, word):
            return word
    return ""


#: At most this many arguments of one line are each given as an empty folder to see whether the answer turns on it.
_MOST_ARGUMENTS_SUPPLIED = 3


def _a_fixture_the_line_lacks(written: list[str], argv: list[str], root: Path | None, project: str,
                             outcome: dict[str, Any], runner: Any, names: frozenset[str] = frozenset()) -> str:
    """The first argument of a refused success line that names a path the release's tree lacks, which the product's
    output names and on which its answer turns; "" when none does.

    Measured on a dupes-cli release passing every hidden test: seven lines such as `command dupes photos -> exit 0`
    named `photos`, the folder of duplicates the locked tests build in a temporary place, and the product rightly
    answered `dupes: photos is not there` with exit 1 - words LF.2216's list (`_SAID_MISSING`) did not hold. Any list
    of words misses the next product's, so the wording is not read: the argument is not in the tree after the run (so
    the line did not make it), the output names it, and given as an empty folder in the project (removed after) the
    product answers otherwise - its exit code or its output changes. A word the answer does not turn on (`unknown
    command photos`, a failure that names a value) leaves the line failed. A crash naming the path is no exception:
    the line cannot be decided without the fixture either way.
    """
    if root is None or not argv:
        return ""
    said = _what_it_said(outcome)
    folder = root / project if project else root
    tried = 0
    for word in _the_line_s_arguments(written, names):
        parts = Path(word).parts
        if Path(word).is_absolute() or ".." in parts or not parts or _in_the_tree(word, root, project) \
                or not _names(said, word):
            continue
        if tried >= _MOST_ARGUMENTS_SUPPLIED:
            break
        tried += 1
        if _supplied_it_answers_otherwise(folder, parts, argv, project, runner, outcome):
            return word
    return ""


def _supplied_it_answers_otherwise(folder: Path, parts: tuple[str, ...], argv: list[str], project: str, runner: Any,
                                   outcome: dict[str, Any]) -> bool:
    """Whether the command, run again with the path `parts` made as an empty folder in `folder`, exits with another
    code or prints otherwise. The folder made is removed after, whatever the run wrote in it. False when it cannot be
    made or the run gives no exit code. Never raises."""
    # Only the first folder this makes is removed after: one the tree already has (`data` of `data/photos`) stays.
    top = next((folder.joinpath(*parts[:depth]) for depth in range(1, len(parts) + 1)
                if not folder.joinpath(*parts[:depth]).exists()), None)
    if top is None:
        return False
    try:
        folder.joinpath(*parts).mkdir(parents=True)
    except OSError:
        return False
    try:
        again = runner(argv, "test", project) or {}
        if "returncode" not in again:
            return False
        return str(again.get("returncode")) != str(outcome.get("returncode")) \
            or _what_it_said(again).strip() != _what_it_said(outcome).strip()
    except Exception:  # noqa: BLE001 - a second run that cannot be made decides nothing: the line stays failed
        logger.debug("Could not run a contract line again with its argument given", exc_info=True)
        return False
    finally:
        shutil.rmtree(top, ignore_errors=True)


def _a_file_only_the_tests_make(argv: list[str], root: Path | None, project: str) -> str:
    """The first argument of a command line that names a file the product does not carry; "" when none does.

    A contract line such as `<program> sample.txt -> exit 0` names a fixture the locked tests create under a temporary
    folder and never commit, so run at release the product rightly answers that the file is missing. Measured on one
    release: ten such lines were reported as a broken contract on a product that passed every hidden test and every
    edge (LF.2097).
    """
    if root is None:
        return ""
    folder = root / project if project else root
    for word in argv[1:]:
        if word.startswith("-") or "/" in word and word.startswith(("http:", "https:")) or not _A_FILE_NAME.match(word):
            continue
        try:
            if not (folder / word).exists() and not (root / word).exists():
                return word
        except OSError:
            continue
    return ""


#: Words saying an input is not text, in a line or a file's name: `binary`, `not_text`, `garbage`, a `.bin` file.
_SAYS_IT_IS_NOT_TEXT = re.compile(
    r"(?<![A-Za-z])(?:binary|bin|bytes|garbage|undecodable|non[-_ ]?text|not[-_ ]?text|(?:non|invalid)[-_ ]?utf[-_]?8)"
    r"(?![A-Za-z])", re.I)


def _holds_what_the_line_says(path: Path, line: str) -> bool:
    """Whether a file's bytes are checkably what the line assumes: the line or the file's name says the input is not
    text, and the file holds a NUL byte or bytes no strict UTF-8 reading takes. False when nothing can be checked."""
    if not _SAYS_IT_IS_NOT_TEXT.search(f"{line} {path.name}"):
        return False
    try:
        data = path.read_bytes()
    except OSError:
        return False
    if b"\0" in data:
        return True
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return True
    return False


def _inputs_nobody_vouches_for(checks: list[Check], root: Path | None, project: str) -> dict[str, frozenset[str]]:
    """Line -> the words of its command naming a file already in the product's tree before any line runs that the
    harness neither wrote nor locked, and whose content is not checkably what the line says (`_holds_what_the_line_says`);
    {} without a workspace. Never raises.

    Such a file is the product's builders' own: measured on one release, a contract line `<program>
    tests/fixtures/not_csv.bin -> exit 1` read a "binary" fixture the builder could write only as text - the characters
    `\\x00\\x01` on lines, which are valid CSV - and the product rightly read it and exited 0; the locked suite, writing
    real bytes of its own, passed. A file of the locked suite (as locked), one a contract line itself wrote while the
    probe ran, the program and its own code (any language's source suffix, a manifest, an executable) are not inputs
    nobody vouches for.
    """
    import hashlib
    import os
    import shlex

    from app.stacks import languages

    if root is None:
        return {}
    try:
        from app.acceptance import suite

        locked = dict(suite._state(root).get("lock") or {})  # noqa: SLF001 - the locked suite's own checksums
    except Exception:  # noqa: BLE001 - no lock read: no file is taken as the harness's
        locked = {}
    code_suffixes = frozenset(suffix for row in languages.LANGUAGES for suffix in row.suffixes)
    folder = root / project if project else root
    found: dict[str, frozenset[str]] = {}
    for check in checks:
        command, decided, _ = _with_sample_values(check.command)
        if command is None or not decided:
            continue
        try:
            words = shlex.split(command)[1:]
        except ValueError:
            continue
        named: set[str] = set()
        for word in words:
            value = word.split("=", 1)[1] if word.startswith("-") and "=" in word else word
            if not value or value.startswith(("-", "/")) or "://" in value or value in (SAMPLE_FILE, MISSING_FILE):
                continue
            try:
                path = folder / value
                if not path.is_file() or path.suffix.lower() in code_suffixes or languages.is_manifest(value) \
                        or os.access(path, os.X_OK):
                    continue
                relative = path.resolve().relative_to(root.resolve()).as_posix()
                if relative in locked and hashlib.sha256(path.read_bytes()).hexdigest() == locked[relative]:
                    continue
                if _holds_what_the_line_says(path, check.line):
                    continue
            except (OSError, ValueError):
                continue
            named.add(word)
        if named:
            found[check.line] = frozenset(named)
    return found


def _answered_that_the_file_is_missing(code: int, name: str, codes: Any, outcome: dict[str, Any]) -> bool:
    """Whether the product refused a file it was not given: it exited with a code the brief sets for a failure, or its
    output names the file. Any other answer to a missing file is the product's own fault and stays a failure."""
    said = f"{outcome.get('stdout') or outcome.get('output') or ''}\n{outcome.get('stderr') or ''}"
    try:
        return code in set(codes or ()) or name in said
    except TypeError:
        return name in said


def _runs_the_locked_suite(command: str, root: Path | None) -> bool:
    """Whether `command` is the locked suite's own command, word for word; False when it cannot be told."""
    if root is None:
        return False
    try:
        from app.acceptance import suite

        found = suite._command(root)  # noqa: SLF001 - the suite's own command
        return bool(found) and command.split() == [str(word) for word in found[0]]
    except Exception:  # noqa: BLE001 - a rule that cannot tell runs the line as it was
        return False


def _the_passing_suite_expects(outcome: dict[str, Any], check: Check, root: Path | None) -> str:
    """The file of the locked suite, passing in full, that expects what the command printed rather than the line's own
    text (`contract_line_evidence.the_suite_expects`); ""."""
    from app.acceptance import contract_line_evidence, suite

    last = (suite.last_result(root) or {}) if root is not None else {}
    if not last.get("ran") or int(last.get("failed") or 0) or not int(last.get("passed") or 0):
        return ""
    return contract_line_evidence.the_suite_expects(
        str(outcome.get("stdout") or outcome.get("output") or ""), check.stdout, suite.directory(root))


def _runs_the_pack_s_unit_command(argv: list[str], root: Path | None) -> bool:
    """Whether `argv` is the product's own unit test command as its pack runs it, word for word (the command the
    release's CI file runs as its unit step); False when it cannot be told."""
    if root is None or not argv:
        return False
    try:
        from app.stacks import contract

        found = contract.the_pack(root)
        if not found:
            return False
        pack, record = found
        commands = pack.commands(str(record.get("project") or ""), record.get("package"))
        return any(argv == [str(word) for word in unit] for unit in (record.get("unit_test"), commands.get("unit_test"))
                   if unit)
    except Exception:  # noqa: BLE001 - a rule that cannot tell judges the line as before
        return False


def _runs_a_test_runner(argv: list[str], names: frozenset[str]) -> bool:
    """Whether a command line runs a test runner - the product's own unit tests, say - and not the product: the
    sandbox's own reading of a test run (`sandbox._runs_tests`, any language), with words naming a file left out and
    the product's own program, by its name or as a module, never taken for one.

    Measured on two families: `python3 -m unittest discover ... -> stdout "unittest's normal report on stderr ..." exit
    0` exited 0 and printed nothing on standard output, where a test runner writes its report to standard error, and a
    product passing every hidden test was called not deliverable. A test run says what it found by its exit code.
    """
    from app.tools.sandbox import _runs_tests

    if not argv:
        return False
    own = {name.replace("-", "_").lower() for name in names}
    program = argv[2] if len(argv) >= 3 and argv[1] == "-m" else Path(argv[0]).name
    if program.replace("-", "_").lower() in own:
        return False
    try:
        return _runs_tests([word for word in argv if not _A_FILE_NAME.match(Path(word).name)])
    except Exception:  # noqa: BLE001 - a rule that cannot tell reads the line's output as before
        return False


#: A served request as a service's access log writes it, in a line's printed text: `GET /workshops 200`.
_A_SERVED_REQUEST_S_LINE = re.compile(r"(?<![A-Za-z])(?:GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\s+/")


def _the_product_serves(root: Path | None) -> bool:
    """Whether the recorded product is a service, by its pack's kind or the run's own: neither a command nor a library.
    False when nothing is recorded. Never raises."""
    from app.acceptance import start_output
    from app.stacks import contract

    try:
        found = contract.the_pack(root)
        return bool(found) and not start_output.has_nothing_to_start(found)
    except Exception:  # noqa: BLE001 - not known to serve: a line the time limit ended is judged as before
        return False


def starts_a_service(check: Check, serves: bool) -> bool:
    """Whether a command line that expects its command to succeed starts a service, which runs until it is stopped:
    the text it expects is a served request's log line (`GET /workshops 200`), or the product is a service.

    Measured on one service release passing every hidden test: `command .venv/bin/python app.py -> stdout 'GET
    /workshops 200' exit 0` started the product's server, the probe's time limit ended it (exit 124), and "it exited
    124" was reported as a broken contract (LF.2252). A server's exit code at the time limit says nothing; a refusal
    line, or a command-line product's or a library's command that never ends, is still held to its exit code.
    """
    return check.kind == "command" and check.exit_code == 0 and (
        serves or bool(_A_SERVED_REQUEST_S_LINE.search(check.stdout or "")))


def _run_each_command(checks: list[Check], project: str, runner: Any, failed: list[str], unchecked: list[str],
                      program: tuple[tuple[str, ...], frozenset[str]] = ((), frozenset()), *,
                      brief: str | None = None, root: Path | None = None) -> None:
    """Each command line run as itself, its failures and the lines left unchecked added to `failed` and `unchecked`.

    A failure line (a non-zero exit) holds its exact code only where `brief` sets that code; otherwise any non-zero
    exit keeps it (`held_to_any_failure`). A success never keeps a failure line, and neither does a crash: an exit
    whose output carries a runtime's crash report or stack frames is no refusal.
    """
    import shlex

    from app.acceptance import contract_line_evidence
    from app.tools.sandbox import held_to_its_time_limit

    run_as, names = program
    codes = exit_codes_the_brief_sets(brief)
    # Read before any line runs, so a file one line writes for the next is the probe's own, not the builders'.
    unvouched = _inputs_nobody_vouches_for(checks, root, project)
    serves = _the_product_serves(root)
    for check in checks:
        # The release gives a command no standard input, so a line that depends on it - a lone `-`, `--stdin`, a pipe
        # or a redirect into it - says nothing of the product when run: unchecked, never failed. Measured on one
        # release: `<program> - (stdin) -> stdout identical to file mode exit 0` was run with `-` and `(stdin)` as
        # arguments, exited 2, and a product passing every hidden test was called not deliverable (LF.2060; LF.2029
        # had covered only a lone `-` on a line giving its printed text). Its input text is not fed: the sandbox
        # takes no standard input.
        if _reads_standard_input(check.command):
            unchecked.append(f"{check.line} (it reads standard input, which the release gives a command none of)")
            continue
        # A line that runs the locked suite itself says nothing of the product the release has not already measured:
        # the suite is run at release and every test it fails is named there, and a test judged wrong and set aside as a
        # cut fails it by design. Measured on one release: the contract line `npm run test:acceptance -> exit 0` exited 1
        # on that one test, the product passed every hidden test, and it shipped as not deliverable (LF.2200).
        if check.exit_code == 0 and _runs_the_locked_suite(check.command, root):
            unchecked.append(f"{check.line} (it runs the locked suite itself; the release runs that suite and names each "
                             f"test it fails, and a test set aside as a cut fails it by design)")
            continue
        # A line that starts the service: every locked test has just run against the product so started.
        if check.exit_code == 0 and root is not None and contract_line_evidence.starts_by_its_start_file(check.command):
            from app.acceptance import start_output

            if start_output.what_proves_the_start(root):
                continue
        # A command that names a placeholder (`<file>`, a bare `N`) cannot be run as written: measured on one release,
        # `python -m wordstats --top N <file>` ran with those words, the product rightly exited 2, and the line was
        # reported as a broken contract. A file, a missing file and a number are given values; any other stays open.
        command, decided, sampled = _with_sample_values(check.command)
        if command is None:
            unchecked.append(f"{check.line} (the command names a placeholder, not a value)")
            continue
        try:
            argv = shlex.split(command)
        except ValueError:
            unchecked.append(f"{check.line} (the command does not parse)")
            continue
        # A test runner's report is its exit code: what it prints, and on which stream, is the runner's, not the
        # product's, so its line is held to its exit code alone.
        a_test_run = _runs_a_test_runner(argv, names)
        written = argv
        # The program named by the product's own name runs the way the pack runs it - still only as the testing
        # role may run it, since the sandbox decides on the argv given.
        if run_as and argv and argv[0] in names:
            argv = [*run_as, *argv[1:]]
        outcome = runner(argv, "test", project) or {}
        if outcome.get("error") and "returncode" not in outcome:
            unchecked.append(f"{check.line} ({str(outcome['error'])[:120]})")
            continue
        try:
            code = int(str(outcome.get("returncode")))
        except ValueError:
            unchecked.append(f"{check.line} (no exit code came back)")
            continue
        charged = f"[{check.criterion}] " if check.criterion else ""
        with_a_sample = f"run with a sample text file for its file, it exited {code}"
        refuses = check.exit_code != 0
        crashed = refuses and code != 0 and _a_crash(
            f"{outcome.get('stdout') or outcome.get('output') or ''}\n{outcome.get('stderr') or ''}")
        kept = code != 0 if held_to_any_failure(check, codes) else code == check.exit_code
        # A success line refused before the time limit: a refusal that may be about the line's own input rather than
        # the product (LF.2216, LF.2254). A crash naming a path the tree lacks says only that the fixture is missing,
        # so it is left unchecked too; any other crash - one refusing a placeholder included - stays a failure.
        refused = decided and not refuses and not held_to_its_time_limit(outcome)
        calm = refused and not _a_crash(_what_it_said(outcome))
        if crashed:
            if decided:
                failed.append(f"{charged}{check.line} - it exited {code} with a crash's traceback, which is no refusal")
            else:
                unchecked.append(f"{check.line} ({with_a_sample} with a crash's traceback)")
        elif not kept and not a_test_run and held_to_its_time_limit(outcome) and starts_a_service(check, serves):
            # A service runs until it is stopped, so the probe's own time limit ends it; its exit code says nothing.
            unchecked.append(f"{check.line} (it starts a service, which runs until it is stopped: still running, it "
                             f"was ended at the probe's time limit, so its exit code says nothing)")
        elif not kept and a_test_run and refuses and code == 0:
            # A test runner exits non-zero only when a test it ran fails. A line asking it to fail ("exit 1 when any test
            # fails") describes what the runner does of any product, not a behaviour the product has: run on a product
            # whose tests pass, the right answer is 0, and a failure there is a pass called a break (LF.2256).
            unchecked.append(f"{check.line} (it runs a test runner, which exits non-zero only when a test fails; the "
                             f"product's tests passed and it exited 0)")
        elif not kept and not refuses and (refusal := contract_line_evidence.the_sandbox_refused(outcome)):
            unchecked.append(f"{check.line} (the place it was run in refused it, not the product: {refusal})")
        elif not kept:
            if decided and (absent := _a_file_only_the_tests_make(argv, root, project)) \
                    and _answered_that_the_file_is_missing(code, absent, codes, outcome):
                unchecked.append(f"{check.line} (it names `{absent}`, a file only the locked tests make; run without it, "
                                 f"it exited {code})")
            elif refused and (absent := _a_path_said_missing(argv, root, project, outcome)):
                unchecked.append(f"{check.line} (it names `{absent}`, a file or folder the product does not carry "
                                 f"and only the locked tests make; run without it, the product said it is missing and "
                                 f"exited {code})")
            elif calm and (template := _a_template_word_refused(written, root, project, outcome, names)):
                unchecked.append(f"{check.line} (its `{template}` is a usage synopsis's placeholder, not a value; run "
                                 f"as written, the product refused it by name and exited {code})")
            elif refused and (absent := _a_fixture_the_line_lacks(written, argv, root, project, outcome, runner, names)):
                unchecked.append(f"{check.line} (it names `{absent}`, which the release's tree does not have and the "
                                 f"line does not make; run without it, the product exited {code} naming it, and given "
                                 f"an empty `{absent}` it answered otherwise, so the line needs what the locked tests "
                                 f"build)")
            elif decided and refuses and code == 0 and unvouched.get(check.line):
                # A refusal holds only if the input is what the line says it is; a file the product's builders wrote,
                # which the harness neither wrote nor locked, cannot show that, so the success proves nothing (LF.2148).
                named = ", ".join(f"`{word}`" for word in sorted(unvouched[check.line]))
                unchecked.append(f"{check.line} (it reads {named}, a file the product's builders wrote and the harness "
                                 f"neither wrote nor locked, so nothing shows it holds the input the line refuses; "
                                 f"the product read it and exited 0)")
            elif decided and not refuses and _runs_the_pack_s_unit_command(argv, root):
                # The product's own unit tests, by the very command the release's CI file runs as its unit step: that
                # step judges each failing test (set aside beside a locked suite that passed in full, else a gap that
                # blocks; `stranger_replay`), after this probe. Charged here too, one wrong unit test was a second
                # blocking gap on a product passing every hidden test.
                unchecked.append(f"{check.line} (it runs the product's own unit tests by the pack's unit command, "
                                 f"which the release runs from the CI file and judges test by test; here it exited "
                                 f"{code})")
            elif decided:
                failed.append(f"{charged}{check.line} - it exited {code}"
                              + (", a success where the line requires a failure" if refuses and code == 0 else ""))
            else:
                unchecked.append(f"{check.line} ({with_a_sample})")
        elif check.stdout and not a_test_run:
            shows, why = what_the_printed_text_shows(
                str(outcome.get("stdout") or outcome.get("output") or ""), str(outcome.get("stderr") or ""),
                check.stdout, a_success_line=check.exit_code == 0)
            if shows == "broken" and decided and (by := _the_passing_suite_expects(outcome, check, root)):
                unchecked.append(f"{check.line} (the specification's example differs from the locked suite: {why}, which "
                                 f"is exactly what the passing `{by}` expects)")
            elif shows == "broken" and decided:
                failed.append(f"{charged}{check.line} - {why}")
            elif shows == "broken":
                unchecked.append(f"{check.line} ({with_a_sample}, {why})")
            elif shows == "unchecked":
                unchecked.append(f"{check.line} ({why})")


#: What the product printed while the last probe ran in each project folder, read by `what_the_server_printed`.
_PRINTED: dict[str, str] = {}


def _what_the_product_printed(project: Path, outcome: Any) -> str:
    """What the product's server printed while a probe ran: the service log a pack's acceptance setup keeps (started
    afresh by each session), and the lines the runner marks as the server's in its own output. Never raises."""
    from app.acceptance import suite

    parts: list[str] = []
    try:
        parts.append((project / suite.SERVICE_LOG).read_text(encoding="utf-8", errors="replace")[-50_000:])
    except OSError:
        pass
    if isinstance(outcome, dict):
        said = "\n".join(str(outcome.get(k) or "") for k in ("error", "stdout", "stderr") if outcome.get(k))
        parts.append("\n".join(line for line in said.splitlines()[-2_000:] if line.lstrip().startswith("[WebServer]")))
    return "\n".join(part for part in parts if part.strip())


def what_the_server_printed(project: str | Path) -> str:
    """What the product printed while the last probe ran in `project` (the product's folder); "" when it is unknown."""
    return _PRINTED.get(str(Path(project)), "")


def _the_probe_s_report(project: Path, project_name: str, probe: dict[str, Any], web: list[Check], run: Any,
                        compiled_by: str = "checks", bodies: list[Any] | None = None) -> Any:
    """The runner's report of `web` checked against the product, the probe's own files removed after."""
    from app.acceptance import junit

    if probe.get("file"):
        # A runner whose checks sit in the suite's own folder and need no configuration of their own.
        target = project / probe["file"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text((probe[compiled_by](web, bodies) if compiled_by == "checks" else probe[compiled_by](web)), encoding="utf-8")
    else:
        target = None
        (project / CHECK_DIR).mkdir(parents=True, exist_ok=True)
        (project / CHECK_DIR / "contract.spec.js").write_text((probe[compiled_by](web, bodies) if compiled_by == "checks" else probe[compiled_by](web)), encoding="utf-8")
        (project / CONFIG_FILE).write_text(probe["config"](probe["base_config"]), encoding="utf-8")
    report_file = project / REPORT_FILE
    junit.clear(report_file)
    _PRINTED.pop(str(project), None)
    try:
        outcome = run(list(probe["command"]), "test", project_name)
        _PRINTED[str(project)] = _what_the_product_printed(project, outcome)
        return junit.read(report_file)
    finally:
        if target is not None:
            target.unlink(missing_ok=True)
        else:
            shutil.rmtree(project / CHECK_DIR, ignore_errors=True)
            (project / CONFIG_FILE).unlink(missing_ok=True)


#: What a failed status check reports it was given: `Received: 500`.
#: The status a failed probe received: `Received: 415`, or with `toContain` `Expected value: 415` against the array
#: of allowed statuses, which is how Playwright words the probe's own `expect([200, 404]).toContain(status)`.
_RECEIVED = re.compile(r"(?:Received|Expected value):\s*(?:\x1b\[[0-9;]*m)*\s*(\d{3})\b")
#: Which check a test of the probe is: `contract 4:` in its title.
_CHECK_NUMBER = re.compile(r"\bcontract (\d+):")
#: How a defect raised for a server error at the contract's checks begins; `still_raised` reads it back.
SERVER_FAILED = "The server fails on a request it should answer or refuse:"


#: What the last server-error probe of each workspace heard from one 5xx, read by `what_a_server_error_said`.
_SAID: dict[str, str] = {}


def what_a_server_error_said(repo_root: str | Path) -> str:
    """The route and the start of the body of one 5xx the last server-error probe of this workspace got; "" for none."""
    return _SAID.get(str(Path(repo_root)), "")


def _what_it_printed(project: Path, method: str, path: str) -> str:
    """` - the server printed: ...` for a request to `path` the last probe in `project` made fail; "" when unknown."""
    from app.tools.untrusted_text import defanged

    printed = what_the_server_printed(project)
    found = "" if _A_TEMPLATE.search(path) else what_went_wrong.what_the_server_printed_for(printed, path, method)
    if found:
        return f" - {what_went_wrong.THE_SERVER_PRINTED} {defanged(found, what_went_wrong.MOST_PRINTED)}"
    found = what_went_wrong.what_the_server_printed(printed)
    return (f" - while the probe ran, {what_went_wrong.THE_SERVER_PRINTED} "
            f"{defanged(found, what_went_wrong.MOST_PRINTED)}") if found else ""


def server_errors(repo_root: str | Path, *, runner: Any = None) -> list[tuple[Check, int]] | None:
    """Each HTTP line of the locked contract a bare request makes the product answer with a 5xx, with that status.

    None when the checks cannot run (no locked contract, no probe runner on the pack, no report). Measured on one
    run: a bare `POST /notes` and `PUT /notes/:id` - no body - answered 500 where the contract gives 400 and 404;
    the checks ran only at release, so the crash shipped as a gap no fixer was ever given. Only a 5xx is named: a
    4xx other than the line's may be a refusal the product makes first (a body checked before the record), but no
    line of any contract is a server failing.
    """
    try:
        from app.acceptance import suite
        from app.stacks import contract

        from app.acceptance import probe_coverage

        root = Path(repo_root)
        lines = the_locked_contract(root)[:MOST_CHECKS]
        web = [c for c in checkable(lines) if c.kind == "http"]
        asked_lines = {c.line for c in web}
        not_asked = [(c.line, probe_coverage.reason_a_line_is_not_probed(c)) for c in lines if c.line not in asked_lines]
        found = contract.the_pack(root)
        probe = PROBE_RUNNERS.get(found[0].probe_runner) if found else None
        if not web or probe is None:
            if lines:
                probe_coverage.write(root, "server_error", probe_coverage.coverage(
                    considered=len(lines), asked=[],
                    not_asked=not_asked + [(c.line, "no runner on this stack probes it") for c in web],
                ))
            return None
        project_name = str((found[1] or {}).get("project") or "")
        run = runner or suite._sandbox_runner(root)  # noqa: SLF001 - the suite's own runner
        # The lines as before, then each route once more with an id that is not a number: a 5xx there is a defect too,
        # and asked last, so the coverage of the lines reads as it did.
        asked = [*web, *with_an_id_that_is_not_a_number(lines)]
        report = _the_probe_s_report(root / project_name, project_name, probe, asked, run,
                                     bodies=bodies_for_the_probes(root))
        # The lines' coverage only: the variants are not lines (measured: "asked 12, probed 18" once they were counted).
        of_the_lines = None if report is None or not report.found else SimpleNamespace(
            found=True, tests=[t for t in report.tests if _the_check_of(t, web) is not None])
        probe_coverage.write(root, "server_error", probe_coverage.coverage(
            considered=len(lines), asked=web, report=of_the_lines,
            not_asked=not_asked, check_of=lambda test: _the_check_of(test, web),
        ))
        if report is None or not report.found:
            return None
        errors: list[tuple[Check, int]] = []
        _SAID.pop(str(root), None)
        for test in report.tests:
            check, status = _the_check_of(test, asked), _a_server_error(test)
            if getattr(test, "outcome", "") == "failed" and check is not None and status:
                errors.append((check, status))
                said = _IT_SAID.search(str(getattr(test, "message", "") or ""))
                if said and str(root) not in _SAID:
                    _SAID[str(root)] = (f"`{_the_call(check)}` answered {status}: "
                                        f"{what_went_wrong.the_page_in_words(said.group(1).strip())}"
                                        + _what_it_printed(root / project_name, check.method, check.path))
        return errors
    except Exception:  # noqa: BLE001 - a check that cannot run says nothing
        logger.debug("Could not probe the interface contract for server errors", exc_info=True)
        return None


def bad_body_errors(repo_root: str | Path, *, runner: Any = None) -> list[tuple[Check, int]] | None:
    """Each write call of the locked contract that answers a 5xx to a JSON body nothing can parse, with that status.

    None when off or when the checks cannot run. What could not be asked is kept for the release to name. Measured on
    one product: a write route answered 500 to unparsable JSON, the locked suite did not ask, and a hidden quality test
    found it. Any answer under 500 passes.
    """
    if not bad_body_switch.enabled():
        return None
    try:
        from app.acceptance import suite
        from app.stacks import contract

        root = Path(repo_root)
        bodies = bodies_for_the_probes(root)
        asked, unchecked = bad_body_checks(the_locked_contract(root)[:MOST_CHECKS], bodies)
        found = contract.the_pack(root)
        probe = PROBE_RUNNERS.get(found[0].probe_runner) if found else None
        if probe is None:
            unchecked += [f"{c.line} (no runner on this stack probes it)" for c in asked]
            asked = []
        errors: list[tuple[Check, int]] | None = []
        if asked:
            project_name = str((found[1] or {}).get("project") or "")
            run = runner or suite._sandbox_runner(root)  # noqa: SLF001 - the suite's own runner
            # Signed in with every example body, not only those a record-making write carries: a create on a contract
            # with no update carries none, and was answered 401 before its body was read.
            compiled = {**probe, "bad_body_checks": partial(probe["bad_body_checks"], bodies=bodies)}
            report = _the_probe_s_report(root / project_name, project_name, compiled, asked, run, "bad_body_checks")
            if report is None or not report.found:
                errors = None
                unchecked += [f"{c.line} (the probe's runner wrote no report)" for c in asked]
            else:
                for test in report.tests:
                    check, status = _the_check_of(test, asked), _a_server_error(test)
                    if check is None:
                        continue
                    outcome = getattr(test, "outcome", "")
                    if outcome == "skipped":
                        unchecked.append(f"{check.line} ({MADE_NO_RECORD}, or {SIGN_IN_ANSWERED_FIRST})" if check.made_through
                                         else f"{check.line} ({SIGN_IN_ANSWERED_FIRST})")
                        if not check.made_through:
                            _count_a_sign_in_the_probe_could_not_make(check)
                    elif outcome == "failed" and status:
                        errors.append((check, status))
                    elif outcome == "failed":
                        unchecked.append(f"{check.line} (the probe got no status back)")
        else:
            errors = None
        state = suite._state(root)  # noqa: SLF001 - read again: the runner's suite calls may have saved it
        state["interface_contract_bad_body_unchecked"] = list(dict.fromkeys(unchecked))
        suite._save_state(root, state)  # noqa: SLF001
        from app.acceptance import probe_coverage

        # The skipped and unasked lines are already in `unchecked`, each with its reason; the count probed is what
        # was asked less those.
        probe_coverage.write(root, "bad_body", {
            "considered": len(the_locked_contract(root)[:MOST_CHECKS]),
            "asked": len(asked),
            "probed": max(0, len(asked) - sum(1 for u in unchecked if any(u.startswith(c.line) for c in asked))),
            "skipped": [{"line": u.rsplit(" (", 1)[0], "reason": u.rsplit(" (", 1)[-1].rstrip(")")} for u in dict.fromkeys(unchecked)],
        })
        return errors
    except Exception:  # noqa: BLE001 - a check that cannot run says nothing
        logger.debug("Could not probe the contract with a bad body", exc_info=True)
        return None


def _count_a_sign_in_the_probe_could_not_make(check: Check) -> None:
    """Record (LR.46) a body probe the product refused 401/403 before reading it: the probe could not sign in.

    Either the contract has no sign-in the plan recognises, or the product's sign-in is not a JSON answer carrying a
    token under one of `_TOKEN_KEYS` that it then accepts as `Authorization: Bearer`. Changes nothing.
    """
    from app.observability import rule_coverage

    rule_coverage.could_not_apply(
        rule_coverage.CONTRACT_SIGN_IN,
        f"`{check.method} {check.path}` refused the body probe at sign-in (401/403): the probe signs in only with a "
        f"token from the sign-in's JSON answer ({', '.join(_TOKEN_KEYS)}) sent as `Authorization: Bearer`",
    )


#: What a failed refusal check reports it was given: `Received: 200`.
_RECEIVED_ANY = re.compile(r"Received:\s*(?:\x1b\[[0-9;]*m)*\s*(\d{3})\b")


def emptied_field_errors(repo_root: str | Path, *, runner: Any = None) -> list[tuple[Check, int]] | None:
    """Each write call of the locked contract that accepts a field the criteria refuse empty, with the status it gave.

    None when the checks cannot run. Measured on one run: a missing or empty title was refused on create only, the
    product accepted an update that emptied it, and a hidden test failed while the locked suite passed. Any 4xx passes.
    """
    try:
        from app.acceptance import suite
        from app.stacks import contract

        root = Path(repo_root)
        fields = fields_refused_when_empty([c.text for c in suite.criteria(root)])
        bodies = bodies_for_the_probes(root)
        from app.acceptance import probe_coverage

        lines = the_locked_contract(root)[:MOST_CHECKS]
        asked, unasked = emptied_field_checks(lines, bodies, fields)
        not_asked = [(u.rsplit(" (", 1)[0], u.rsplit(" (", 1)[-1].rstrip(")")) for u in unasked]
        if not fields:
            not_asked.append(("(every write)", "no criterion refuses a field empty"))
        elif not asked:
            not_asked.append(("(every write)", "no example body carries a field the criteria refuse empty"))
        found = contract.the_pack(root)
        probe = PROBE_RUNNERS.get(found[0].probe_runner) if found else None
        if not asked or probe is None or "emptied_field_checks" not in probe:
            if lines:
                probe_coverage.write(root, "emptied_field", probe_coverage.coverage(
                    considered=len(lines), asked=[],
                    not_asked=not_asked + [(c.line, "no runner on this stack probes it") for c in asked],
                ))
            return None
        project_name = str((found[1] or {}).get("project") or "")
        run = runner or suite._sandbox_runner(root)  # noqa: SLF001 - the suite's own runner
        report = _the_probe_s_report(root / project_name, project_name, probe, asked, run, "emptied_field_checks")
        probe_coverage.write(root, "emptied_field", probe_coverage.coverage(
            considered=len(lines), asked=asked, report=report if report is not None and report.found else None,
            not_asked=not_asked, check_of=lambda test: _the_check_of(test, asked),
        ))
        if report is None or not report.found:
            return None
        accepted: list[tuple[Check, int]] = []
        for test in report.tests:
            check = _the_check_of(test, asked)
            received = _RECEIVED_ANY.search(str(getattr(test, "message", "") or ""))
            if check is not None and getattr(test, "outcome", "") == "failed" and received \
                    and 200 <= int(received.group(1)) < 300:
                accepted.append((check, int(received.group(1))))
        return accepted
    except Exception:  # noqa: BLE001 - a check that cannot run says nothing
        logger.debug("Could not probe the contract with an emptied field", exc_info=True)
        return None


def emptied_field_description(accepted: list[tuple[Check, int]]) -> str:
    """The defect's description for writes that accepted a field the criteria refuse empty."""
    calls = "; ".join(f"`{c.method} {c.path}` with {'only spaces in' if c.blank else 'an empty'} `{c.emptied}` "
                      f"answered {status}" for c, status in accepted[:6])
    criteria = ", ".join(sorted({c.criterion for c, _ in accepted if c.criterion}))
    return (f"{EMPTIED_FIELD_ACCEPTED} {calls}. The criteria refuse that field empty on every write"
            f"{f' ({criteria})' if criteria else ''}, not only where the suite tried it.")


#: How the emptied-field defect's text starts; the round reads it to raise it once.
EMPTIED_FIELD_ACCEPTED = "A write accepts a field the specification refuses empty:"


#: Where the brief's text is kept for the probes that read it (kept-when-empty, round trips) asked again without it
#: (settling, release).
KEPT_EMPTY_BRIEF = "interface_contract_kept_empty_brief"
#: The brief is kept up to this many characters.
_MOST_BRIEF_KEPT = 40_000


def the_brief_kept(repo_root: str | Path, brief: str | None = None) -> str | None:
    """The brief's text for a probe that reads it: `brief`, kept for the probe asked again without it (settling,
    release); None reads what the last asking kept, and is None when nothing was kept."""
    from app.acceptance import suite

    state = suite._state(repo_root)  # noqa: SLF001 - one state file for the suite and its probes
    if brief is None:
        kept = state.get(KEPT_EMPTY_BRIEF)
        return None if kept is None else str(kept)
    if state.get(KEPT_EMPTY_BRIEF) != str(brief)[:_MOST_BRIEF_KEPT]:
        state[KEPT_EMPTY_BRIEF] = str(brief)[:_MOST_BRIEF_KEPT]
        suite._save_state(repo_root, state)  # noqa: SLF001
    return str(brief)


def kept_empty_errors(repo_root: str | Path, brief: str | None = None, *,
                      runner: Any = None) -> list[tuple[Check, int]] | None:
    """Each create or replace write of the locked contract that refuses an empty value of a field the brief does not
    refuse empty - or takes it and answers it back otherwise - with the status it gave.

    `brief` is the brief's text; None reads what the last asking kept, as the emptied-field defect is settled and the
    release asks again. None when the checks cannot run or nothing is asked. A 2xx in a finding is a write that took
    the empty value and answered it back as something else.
    """
    try:
        from app.acceptance import probe_coverage, suite
        from app.stacks import contract

        root = Path(repo_root)
        brief = the_brief_kept(root, brief)
        if brief is None:
            return None
        try:
            specification = (root / "docs" / "technical_specification.md").read_text(encoding="utf-8", errors="replace")
        except OSError:
            specification = ""
        lines = the_locked_contract(root)[:MOST_CHECKS]
        asked, why_not = kept_empty_checks(lines, bodies_for_the_probes(root),
                                           [str(brief), *(c.text for c in suite.criteria(root))], specification)
        found = contract.the_pack(root)
        probe = PROBE_RUNNERS.get(found[0].probe_runner) if found else None
        if not asked or probe is None or "kept_empty_checks" not in probe:
            if lines:
                probe_coverage.write(root, "kept_empty", probe_coverage.coverage(
                    considered=len(lines), asked=[],
                    not_asked=[("(every write)", reason) for reason in why_not]
                    + [(c.line, "no runner on this stack probes it") for c in asked],
                ))
            return None
        project_name = str((found[1] or {}).get("project") or "")
        run = runner or suite._sandbox_runner(root)  # noqa: SLF001 - the suite's own runner
        report = _the_probe_s_report(root / project_name, project_name, probe, asked, run, "kept_empty_checks")
        probe_coverage.write(root, "kept_empty", probe_coverage.coverage(
            considered=len(lines), asked=asked, report=report if report is not None and report.found else None,
            check_of=lambda test: _the_check_of(test, asked),
        ))
        if report is None or not report.found:
            return None
        refused: list[tuple[Check, int]] = []
        for test in report.tests:
            check = _the_check_of(test, asked)
            if check is None or getattr(test, "outcome", "") != "failed":
                continue
            message = str(getattr(test, "message", "") or "")
            status = _READ_BACK.search(message) or _RECEIVED_ANY.search(message)
            if status:
                refused.append((check, int(status.group(1))))
        return refused
    except Exception:  # noqa: BLE001 - a check that cannot run says nothing
        logger.debug("Could not probe the contract with a field kept empty", exc_info=True)
        return None


def _a_kept_empty_call(check: Check) -> str:
    return f"`{check.method} {check.path}` with an empty `{check.emptied}`"


def kept_empty_description(refused: list[tuple[Check, int]], brief_refuses: list[str] | None = None) -> str:
    """The defect's description for writes that refused, or did not answer back, a field the brief keeps when empty."""
    calls = "; ".join(f"{_a_kept_empty_call(c)} answered {status}"
                      + (f" but gave `{c.emptied}` back as something else" if 200 <= status < 300 else "")
                      for c, status in refused[:6])
    fields = ", ".join(f"`{f}`" for f in dict.fromkeys(c.emptied for c, _ in refused))
    only = ", ".join(f"`{f}`" for f in brief_refuses or ()) or "other fields"
    return (f"{KEPT_EMPTY_REFUSED} {calls}. The brief refuses only {only} empty, so an empty {fields} is a value to "
            "keep: the write takes it and the record answers it back as \"\", as any other value. Refuse it only "
            "where the brief or the specification says that field must not be empty.")


#: How the kept-when-empty defect's text starts; the round reads it to raise it once, and `still_raised` to settle it.
KEPT_EMPTY_REFUSED = "A write refuses a field the brief keeps when empty:"


def what_the_brief_refuses_empty(repo_root: str | Path) -> list[str]:
    """The fields of the example bodies the kept brief and the criteria refuse empty, for the defect to name; [] if unknown."""
    try:
        from app.acceptance import suite

        bodies = bodies_for_the_probes(repo_root)
        names = sorted({str(k) for b in bodies if isinstance(b, dict) for k in b})
        texts = [str(suite._state(repo_root).get(KEPT_EMPTY_BRIEF) or ""), *(c.text for c in suite.criteria(repo_root))]  # noqa: SLF001
        return fields_held_to_a_floor(texts, names)
    except Exception:  # noqa: BLE001 - the defect is raised without the names
        logger.debug("Could not read what the brief refuses empty", exc_info=True)
        return []


def what_the_bad_body_probe_did_not_ask(repo_root: str | Path) -> list[str]:
    """A completion gap naming the write lines the last bad-body probe could not ask; [] when none or it is off. Never raises."""
    try:
        from app.acceptance import suite

        if not bad_body_switch.enabled():
            return []
        lines = [str(line) for line in suite._state(repo_root).get("interface_contract_bad_body_unchecked") or []]  # noqa: SLF001
        if not lines:
            return []
        return [(f"{len(lines)} write line(s) of the interface contract were not asked with an unparsable body: "
                 + "; ".join(lines[:5]) + ("; ..." if len(lines) > 5 else ""))[:800]]
    except Exception:  # noqa: BLE001 - the release says nothing it cannot measure
        logger.debug("Could not read what the bad-body probe left unasked", exc_info=True)
        return []


#: Statuses only a particular request draws: a conflict with what is stored, a body too large, a body of the wrong
#: type, too many requests. Measured on one run: `AC-18 POST /notes -> 413` was failed at release for the 400 the
#: product rightly gave the probe's empty body. 401 and 403 are not here: a bare request is what draws them.
_DRAWN_BY_A_PARTICULAR_REQUEST = frozenset({409, 413, 415, 429})


def _only_what_a_bare_request_cannot_draw(check: Check) -> bool:
    return bool(_allowed(check)) and set(_allowed(check)) <= _DRAWN_BY_A_PARTICULAR_REQUEST


#: What a product rightly answers a write that has no body, before it looks anything up.
#: 415 too: a product that checks the content type before the body refuses the probe's bare request with it. Measured
#: on one run: `AC-4 PUT /notes/:id -> 200 | 404` was failed at release for a 415, at full hidden marks.
_A_REFUSED_BODY = frozenset({400, 415, 422})


def _a_bodiless_write_refused_first(check: Check, test: Any) -> bool:
    """Whether the probe's bodiless write was refused for its body before the record was looked up.

    Measured on one run: `AC-11 PUT /notes/999 -> 404` was failed at release for the 400 a product that checks the
    body first gives the probe's empty request; either order keeps the contract. Nor does it matter which refusal:
    `AC-7 POST /notes -> 400` was failed for the 422 given to a body that was not there, on a brief allowing either.
    """
    received = _RECEIVED.search(str(getattr(test, "message", "") or ""))
    return (check.method in ("POST", "PUT", "PATCH") and received is not None
            and int(received.group(1)) in _A_REFUSED_BODY)


def _the_check_of(test: Any, web: list[Check]) -> Check | None:
    """The check a test of the probe is, by `contract N:` in its title; None when it names none."""
    number = _CHECK_NUMBER.search(str(getattr(test, "name", "") or ""))
    return web[int(number.group(1)) - 1] if number and 0 < int(number.group(1)) <= len(web) else None


def _the_api_signs_in(checks: list[Check]) -> bool:
    """Whether the contract has a write that signs in, so its other lines describe a signed-in caller."""
    return any(c.kind == "http" and c.method == "POST" and _SIGNS_IN.search(c.path) for c in checks)


#: The refusals a malformed request may get, whichever the contract names.
_A_MALFORMED_REQUEST_S_REFUSALS = frozenset({400, 404, 422})


def _received(test: Any) -> int:
    """The status a failed check of the probe received, or 0."""
    received = _RECEIVED_ANY.search(str(getattr(test, "message", "") or ""))
    return int(received.group(1)) if received else 0


#: The most a gap for one contract line the product failed carries: its test, what was asked, what came back.
MOST_A_CONTRACT_GAP_SAYS = 600
#: The most of the product's answer such a gap quotes.
_MOST_OF_THE_ANSWER = 200


def what_it_asked_and_got(test: Any, web: list[Check]) -> str:
    """What the probe asked for a failed contract line and what the product answered, for the line's gap; "" when the
    test names no check.

    Measured on one run: the gap was `test_contract[[AC-05] contract 3: AC-05 DELETE /expenses/<int:expense_id> ->
    204]` and nothing more, so a reader could not tell the request sent (the placeholder as written) from the 404 the
    product gave it, nor tell a broken product from a probe that asked the wrong thing.
    """
    check = _the_check_of(test, web)
    if check is None or check.kind != "http":
        return ""
    asked = f"{check.method} {check.path}"
    if check.made_through:
        asked += f" on a record made through POST {check.made_through}"
    elif check.bodies:
        asked += " with the specification's example body"
    message = str(getattr(test, "message", "") or "")
    received = _RECEIVED.search(message)
    if received:
        answered = f"answered {received.group(1)}"
    else:
        first = next((line.strip() for line in message.splitlines() if line.strip()), "")
        answered = f"failed: {first[:_MOST_OF_THE_ANSWER]}" if first else "failed"
    said = _IT_SAID.search(message)
    quoted = f" {IT_SAID}{' '.join(said.group(1).split())[:_MOST_OF_THE_ANSWER]}" if said else ""
    return f" - asked `{asked}`, {answered}, where the line allows {'/'.join(map(str, _allowed(check)))}.{quoted}"


def _refused_another_way(check: Check, test: Any) -> bool:
    """Whether a bad-input line (every status it allows is 400 or 422) was answered with another such refusal."""
    allowed = set(check.statuses or (check.status,))
    received = _received(test)
    return (bool(allowed) and allowed <= {400, 422} and received in _A_MALFORMED_REQUEST_S_REFUSALS
            and received not in allowed)


def _a_server_error(test: Any) -> int:
    """The 5xx a failed test of the probe received, or 0."""
    received = _RECEIVED.search(str(getattr(test, "message", "") or ""))
    return int(received.group(1)) if received and int(received.group(1)) >= 500 else 0


def _the_call(check: Check) -> str:
    """`POST /notes`, as the line names it, with no criterion: a defect naming one is judged by that criterion's tests."""
    return f"{check.method} {check.path}"


def server_error_description(errors: list[tuple[Check, int]], bad_body: list[tuple[Check, int]] | None = None,
                             wrong_shape: list[tuple[Check, int, str]] | None = None) -> str:
    """The defect's description for `errors`: each call, the status it gave and what the contract gives; for each of
    `bad_body`, the call that failed on a body it could not parse; for each of `wrong_shape`, the call that failed on
    valid JSON that is not an object (`wrong_shape_body_probe`)."""
    from app.acceptance import wrong_shape_body_probe

    each = "; ".join([
        *(f"`{_the_call(check)}` sent with no body answered {status} where "
          + (f"a refusal under 500 is due: `{AN_ID_THAT_IS_NOT_A_NUMBER}` names no record"
             if AN_ID_THAT_IS_NOT_A_NUMBER in check.path else
             f"the contract gives {' or '.join(map(str, _allowed(check)))}")
          for check, status in errors[:6]),
        *(f"`{_the_call(check)}` {SENT_WITH_A_BAD_BODY} answered {status} where a refusal under 500 was due"
          for check, status in (bad_body or [])[:6]),
        *wrong_shape_body_probe.described(list(wrong_shape or [])),
    ])
    shapes = ", JSON that is not an object (a string, an array)" if wrong_shape else ""
    return (
        f"{SERVER_FAILED} {each}. A request the product cannot use - no body, a body that is not JSON{shapes}, a "
        "record that does not exist, an id of the wrong kind - is answered with the status the contract gives for it, "
        "or a refusal under 500 where it gives none, never by the server failing."
    )


def still_raised(repo_root: str | Path, description: str, *, runner: Any = None) -> bool | None:
    """Whether a server-error defect with this description would be raised again now; None when it is not one or the checks cannot run."""
    text = str(description or "")
    from app.acceptance import concurrent_write_probe, edge_probe, wrong_shape_body_probe

    if text.startswith(concurrent_write_probe.CONCURRENT_WRITES_LOST):
        return concurrent_write_probe.still_raised(repo_root, text, runner=runner)
    if text.startswith(edge_probe.EDGE_CASES_FAILED):
        return edge_probe.still_raised(repo_root, text, runner=runner)
    from app.acceptance import round_trip_probe

    if text.startswith(round_trip_probe.ROUND_TRIPS_FAILED):
        return round_trip_probe.still_raised(repo_root, text, runner=runner)
    from app.acceptance import kept_connection_probe

    if text.startswith(kept_connection_probe.CONNECTION_BROKEN):
        return kept_connection_probe.still_raised(repo_root, text, runner=runner)
    from app.acceptance import page_probe

    if text.startswith(page_probe.PAGE_CHECK_FAILED):
        return page_probe.still_raised(repo_root, text, runner=runner)
    from app.acceptance import foundation_smoke

    if text.startswith(foundation_smoke.FOUNDATION_FAILS):
        return foundation_smoke.still_raised(repo_root, text, runner=runner)
    from app.acceptance import encoding_mark_probe

    if text.startswith(encoding_mark_probe.ENCODING_MARK_READ):
        return encoding_mark_probe.still_raised(repo_root, text, runner=runner)
    if text.startswith(KEPT_EMPTY_REFUSED):
        refused = kept_empty_errors(repo_root, runner=runner)
        return None if refused is None else any(_a_kept_empty_call(c) in text for c, _ in refused)
    if not text.startswith(SERVER_FAILED):
        return None
    # A call may be named for any request; each kind is settled by asking the same request again.
    answers: list[bool] = []
    if "sent with no body" in text:
        errors = server_errors(repo_root, runner=runner)
        if errors is not None:
            answers.append(any(f"`{_the_call(check)}` sent with no body" in text for check, _ in errors))
    if SENT_WITH_A_BAD_BODY in text:
        if not bad_body_switch.enabled():
            # Switched off in mid-run: nothing can settle it, and an open defect would never close.
            answers.append(False)
        else:
            errors = bad_body_errors(repo_root, runner=runner)
            if errors is not None:
                answers.append(any(f"`{_the_call(check)}` {SENT_WITH_A_BAD_BODY}" in text for check, _ in errors))
    if wrong_shape_body_probe.SAID in text:
        if not wrong_shape_body_probe.enabled():
            answers.append(False)
        else:
            shaped = wrong_shape_body_probe.wrong_shape_errors(repo_root, runner=runner)
            if shaped is not None:
                answers.append(any(f"`{_the_call(check)}` {wrong_shape_body_probe.SAID}" in text for check, _, _ in shaped))
    return any(answers) if answers else None


def what_the_contract_checks_find(repo_root: str | Path, *, runner: Any = None, judge: Any = None) -> list[str]:
    """A completion gap for each contract check the product fails at release, and one for what went unchecked; [] when none.

    `judge` (`contract_example_judged.judge_with`) is asked whether the brief backs a product a call line failed; None
    asks nothing."""
    judged: list[str] = []
    try:
        from app.acceptance import junit, suite
        from app.stacks import contract

        root = Path(repo_root)
        # Read again with the forms as they are now: a line set aside at the
        # lock may be one a later reading takes.
        read_now, still_unread = parse(the_unreadable_lines(root))
        locked = [*the_locked_contract(root), *read_now][:MOST_CHECKS]
        # Lines no check can be compiled from: said at release, never dropped
        # in silence. Measured on one run: 32 of 58 lines at the lock.
        unreadable = [f"{line} (follows none of the contract's three forms)" for line in still_unread]
        if not locked:
            return (
                [f"{len(unreadable)} line(s) of the interface contract were not checked at release: "
                 + "; ".join(unreadable[:5]) + ("; ..." if len(unreadable) > 5 else "")]
                if unreadable else []
            )
        found = contract.the_pack(root)
        record = found[1] if found else (contract.read(root) or {})
        project_name = str(record.get("project") or "") or _the_folder_the_run_pinned(root)
        project = root / project_name
        run = runner or suite._sandbox_runner(root)  # noqa: SLF001 - the suite's own runner
        probe = PROBE_RUNNERS.get(found[0].probe_runner) if found else None
        web = checkable(locked)
        if record_first_switch.enabled():
            web += with_a_record_made_first(locked, bodies_for_the_probes(root))
        # A create line asked with the body the other probes already send, not listed as sent none (review item 8).
        web += with_its_example_body(locked, bodies_for_the_probes(root))
        settled = {c.line for c in web}
        # A page line naming no role a probe can find, or a message shown only after an action: never failed at a
        # bare visit, named unchecked with its reason.
        unprobed = [(c, why) for c in locked if (why := why_a_bare_visit_cannot_check(c))]
        settled |= {c.line for c, _ in unprobed}
        # A line naming only a server failure: named unchecked with its reason, never asked and failed for a success.
        server_failures = [c for c in locked if a_server_failure_only(c)]
        settled |= {c.line for c in server_failures}
        templated =[c for c in locked if c.kind in ("http", "page")
                     and _A_TEMPLATE.search(_a_literal_id_as_a_parameter(c).path) and c.line not in settled]
        # A write the locked suite's own tests of its criterion passed is covered there, and not listed as unchecked.
        writes = [c for c in locked if _a_write_that_needs_a_body(c) and c not in templated and c.line not in settled
                  and not _its_criterion_passed(repo_root, c.criterion)]
        unchecked = [
            *unreadable,
            *(f"{c.line} (a route with a parameter in it)" for c in templated),
            *(f"{c.line} (a write that succeeds only with a body; the probe sends none)" for c in writes),
            *(f"{c.line} ({why})" for c, why in unprobed),
            *(f"{c.line} ({A_SERVER_FAILURE_ONLY})" for c in server_failures),
        ]
        if probe is None:
            unchecked += [f"{c.line} (no runner on this stack probes a {c.kind} line)" for c in web]
            web = []
        report = _the_probe_s_report(
            project, project_name, probe, web, run,
            bodies=bodies_for_the_probes(repo_root),
        ) if web else None
        failures, not_run = _the_commands_kept([c for c in locked if c.kind == "command"], root, project_name, run,
                                               the_brief_kept(root))
        unchecked += not_run
        # A library's calls, made the way its caller makes them (`contract_calls`), each first held to the locked
        # suite's result of the same call, for a lock recorded before that was done (OR.23).
        calls, _ = contract_calls.held_to_the_suite([c for c in locked if c.kind == "call"], suite.directory(root))
        called_otherwise, not_called = contract_calls.made(
            calls, root, project_name, found[0] if found else None, record, run)
        # One the locked suite does not assert, on a product it passes in full, judged against the brief once
        # (`contract_example_judged`): a product the brief backs is told as a note, not failed on the example.
        from app.acceptance import contract_example_judged

        called_otherwise, judged = contract_example_judged.set_aside(called_otherwise, root, the_brief_kept(root), judge)
        failures += [contract_calls.failure_text(check, said) for check, said in called_otherwise]
        unchecked += not_called
    except Exception:  # noqa: BLE001 - the release says nothing it cannot measure
        logger.debug("Could not run the interface contract's checks", exc_info=True)
        return []
    from app.acceptance import concurrent_write_probe

    gaps: list[str] = [*what_the_bad_body_probe_did_not_ask(repo_root), *concurrent_write_probe.what_it_did_not_ask(repo_root)]
    if report is not None and not report.found:
        gaps.append("The interface contract's checks could not run at release: their runner wrote no report.")
    elif report is not None:
        failed = [t for t in report.tests if getattr(t, "outcome", "") not in ("passed", "skipped")]
        # A line that says what it is about ("(duplicate) -> 409", "with an invalid title -> 400") is about a request
        # the probe does not send: its bare request proves only that the server does not fail on it.
        about_another_request = [t for t in failed if (check := _the_check_of(t, web)) is not None
                                 and (check.note or _only_what_a_bare_request_cannot_draw(check)
                                      or _a_bodiless_write_refused_first(check, t))
                                 and not _a_server_error(t)]
        failed = [t for t in failed if t not in about_another_request]
        # A bad-input line (400 or 422) the product answered with another refusal of the same family (400, 404, 422):
        # which refusal a malformed request gets is seldom the brief's to say, and every hidden and quality test of an
        # id that is not a number accepts any of the three. Measured: a PHP run passed all 9 hidden and 8 quality tests
        # and was "not deliverable" on `GET /notes/{id} -> 400` answered 404. A missing record's 404 still binds.
        refused_otherwise = [t for t in failed if (check := _the_check_of(t, web)) is not None
                             and _refused_another_way(check, t)]
        failed = [t for t in failed if t not in refused_otherwise]
        unchecked += list(dict.fromkeys(
            f"{c.line} (answered {_received(t)}, another refusal of a malformed request)"
            for t in refused_otherwise if (c := _the_check_of(t, web)) is not None))
        # Behind a sign-in, a bare line answered 401 or 403 describes a signed-in caller the bare probe is not: the line
        # names no refusal of an unsigned call. Measured on a tasks-api run: 10/10 hidden and 7/7 quality, and "not
        # deliverable" on `GET /items -> 200` and three more lines answered 401 to the unsigned probe.
        behind_sign_in = [t for t in failed if _the_api_signs_in(locked) and (check := _the_check_of(t, web)) is not None
                          and _received(t) in (401, 403) and not {401, 403} & set(check.statuses or (check.status,))]
        failed = [t for t in failed if t not in behind_sign_in]
        unchecked += list(dict.fromkeys(
            f"{c.line} (answered {_received(t)} to the probe's unsigned call; the line is about a signed-in caller)"
            for t in behind_sign_in if (c := _the_check_of(t, web)) is not None))
        # A page control a bare visit cannot find, on a criterion whose own locked tests passed: the control appears
        # once the page holds a record or a person signed in, and the tests that create that state pass. Measured: 13
        # runs carried such a gap (50 lines) and 12 of them scored 1.0 on their hidden tests.
        shown_later = [t for t in failed if (check := _the_check_of(t, web)) is not None and check.kind == "page"
                       and not _a_server_error(t) and _its_criterion_passed(repo_root, check.criterion)]
        failed = [t for t in failed if t not in shown_later]
        unchecked += list(dict.fromkeys(
            f"{c.line} (not found at a bare visit; it appears once the page has records or a person signed in, "
            "and its criterion's own tests passed)"
            for c in (_the_check_of(t, web) for t in shown_later) if c is not None))
        unchecked += list(dict.fromkeys(
            f"{c.line} ({MADE_NO_RECORD})"
            for t in report.tests if getattr(t, "outcome", "") == "skipped"
            and (c := _the_check_of(t, web)) is not None and c.made_through))
        unchecked += list(dict.fromkeys(
            f"{c.line} ({NO_EXAMPLE_BODY_TAKEN})"
            for t in report.tests if getattr(t, "outcome", "") == "skipped"
            and (c := _the_check_of(t, web)) is not None and c.bodies and not c.made_through
            and not _its_criterion_passed(repo_root, c.criterion)))
        unchecked += list(dict.fromkeys(
            f"{c.line} (the probe sends a bare request; the line is about {c.note or 'a request it does not send'})"
            for c in (_the_check_of(t, web) for t in about_another_request) if c is not None))
        logger.info("Interface contract at release: %d of %d check(s) failed", len(failed), len(report.tests))
        gaps += [
            (
                f"At release the product does not keep its interface contract: {t.name}"
                + (" - at a bare visit; the control may be shown only to a signed-in user" if " page /" in t.name else "")
                + what_it_asked_and_got(t, web)
            )[:MOST_A_CONTRACT_GAP_SAYS]
            for t in failed[:10]
        ]
    gaps += [f"At release the product does not keep its interface contract: {failure}"[:400] for failure in failures[:10]]
    gaps += [note[:MOST_A_CONTRACT_GAP_SAYS] for note in judged]
    if unchecked:
        gaps.append(
            f"{len(unchecked)} line(s) of the interface contract were not checked at release: "
            + "; ".join(unchecked[:5]) + ("; ..." if len(unchecked) > 5 else "")
        )
    return gaps


def _its_criterion_passed(repo_root: str | Path, criterion: str) -> bool:
    """Whether the locked suite's last run passed every test of `criterion` (and ran at least one)."""
    if not criterion:
        return False
    try:
        from app.acceptance import suite

        entry = ((suite.last_result(repo_root) or {}).get("criteria") or {}).get(criterion) or {}
        tests = entry.get("tests") or []
        return bool(tests) and all(t.get("outcome") == "passed" for t in tests)
    except Exception:  # noqa: BLE001 - then the line is reported as before
        return False


class _ServerErrorsAtARound:
    """`CONTRACT_SERVER_ERRORS_AT_A_ROUND` as the switch registry reads one: off in code, the compose file turns it on."""

    ON_BY_DEFAULT = False
    #: What the admin page says this switch does.
    explanation = ("When a test round finds the locked suite green, the interface contract's checks are run against "
                   "the product, and a 5xx any of them gets is raised as a defect. Measured on one run: a bare POST "
                   "and PUT answered 500, found only at release, and shipped as a gap.")

    @staticmethod
    def enabled() -> bool:
        from app.switches import is_on

        return is_on("CONTRACT_SERVER_ERRORS_AT_A_ROUND", _ServerErrorsAtARound.ON_BY_DEFAULT)


server_errors_at_a_round_switch = _ServerErrorsAtARound()


class _Experiment:
    """One of plan item 17's switches, as the switch registry reads one: off until measured."""

    ON_BY_DEFAULT = False

    def __init__(self, name: str, explanation: str) -> None:
        self.name, self.explanation = name, explanation

    def enabled(self) -> bool:
        from app.switches import is_on

        return is_on(self.name, self.ON_BY_DEFAULT)


named_ids_switch = _Experiment(
    "CONTRACT_NON_NUMERIC_IDS",
    "A contract line whose id is no number (`AC-health GET /health -> 200`) is read and checked, charging no criterion.",
)
record_first_switch = _Experiment(
    "CONTRACT_PROBE_WITH_A_RECORD",
    "At release, a route line with a parameter that allows only a success is probed on a record made through the "
    "contract's own write line, instead of being left unchecked.",
)
probe_at_lock_switch = _Experiment(
    "CONTRACT_PROBE_AT_LOCK",
    "When the suite is locked and a product exists, the contract's checks run; a 5xx is raised as a defect in the next "
    "test round, green or not.",
)
unread_at_review_switch = _Experiment(
    "CONTRACT_UNREAD_LINES_AT_REVIEW",
    "The architect's review is given the contract lines the harness cannot read, instead of the release reporting them.",
)
bad_body_switch = _Experiment(
    "CONTRACT_PROBE_WITH_A_BAD_BODY",
    "When a test round finds the locked suite green, each POST, PUT and PATCH line of the contract is sent a JSON body "
    "nothing can parse; a 5xx is raised as a defect, and any other answer passes.",
)


def probe_at_the_lock(repo_root: str | Path, *, runner: Any = None) -> list[tuple[Check, int]]:
    """Run the contract's checks as the suite is locked, where a product exists, and keep any 5xx for the next round; what was found.

    Measured on one run: a bare POST and PUT answered 500, and the round's probe asks only when the suite is green, so
    a product that a re-locked suite found red kept its crash until the suite was green. The scaffold's stub is no
    product: at a first lock, nothing has been built for a request to reach. Never raises.
    """
    try:
        from app.acceptance import suite
        from app.stacks.scaffold import entrypoint_is_still_the_stub

        if not probe_at_lock_switch.enabled() or entrypoint_is_still_the_stub(repo_root):
            return []
        errors = server_errors(repo_root, runner=runner) or []
        state = suite._state(repo_root)  # noqa: SLF001 - one state file for the suite and its contract
        state["interface_contract_errors_at_lock"] = [[asdict(check), status] for check, status in errors]
        suite._save_state(repo_root, state)  # noqa: SLF001
        return errors
    except Exception:  # noqa: BLE001 - a check that cannot run says nothing
        logger.debug("Could not probe the contract at the lock", exc_info=True)
        return []


def errors_found_at_the_lock(repo_root: str | Path) -> list[tuple[Check, int]]:
    """What `probe_at_the_lock` kept, taken: the next round raises it once, and the checks settle it. Never raises."""
    try:
        from app.acceptance import suite

        state = suite._state(repo_root)  # noqa: SLF001 - one state file for the suite and its contract
        kept = state.pop("interface_contract_errors_at_lock", None)
        if kept is None:
            return []
        suite._save_state(repo_root, state)  # noqa: SLF001
        return [(Check(**{**item, "statuses": tuple(item.get("statuses") or ())}), int(status)) for item, status in kept]
    except Exception:  # noqa: BLE001 - nothing kept is nothing to raise
        logger.debug("Could not read what the lock's probe found", exc_info=True)
        return []


#: A command line in any section of a specification, with what it is said to give: `command <argv> -> <result>`.
_A_COMMAND_AND_ITS_RESULT = re.compile(r"\bcommand\s+(?P<argv>.+?)\s*->\s*(?P<result>.+?)\s*$", re.I | re.M)


def commands_that_differ_only_in_order(text: str) -> list[tuple[str, str]]:
    """Pairs of command lines whose arguments are the same in another order and whose results differ.

    The order of a command's options does not change what it does. Measured on two runs of one brief, both false
    acceptances: a specification said `--top N --json` prints only the top words and `--json --top N` prints the
    counts as well; the suite tested both, the product printed the counts, and the hidden test failed.
    """
    from app.acceptance.command_results import differ

    seen: dict[tuple[str, ...], list[tuple[tuple[str, ...], str, str]]] = {}
    pairs: list[tuple[str, str]] = []
    for found in _A_COMMAND_AND_ITS_RESULT.finditer(text or ""):
        argv = tuple(found.group("argv").replace("`", "").split())
        result = found.group("result")
        line = found.group(0).strip()
        for other_argv, other_result, other_line in seen.get(tuple(sorted(argv)), []):
            if other_argv != argv and differ(other_result, result) and (other_line, line) not in pairs:
                pairs.append((other_line, line))
        seen.setdefault(tuple(sorted(argv)), []).append((argv, result, line))
    return pairs[:4]


#: A line written in the call form, read or not: `AC-7 call storage.loadTasks(): Task[]`.
_WRITTEN_AS_A_CALL = re.compile(r"^\W*(?:AC|CR)-\d+\S*\s+call\s", re.I)


#: The openings of what `unread_lines_finding` says: a finding about the form of contract lines, which no statement of
#: the specification contradicts (LF.2030).
_A_FORM_FINDING = re.compile(
    r"\bline\(s\) of the interface contract (?:follow none of its forms|are calls of the product's own code)"
    r"|\bpage line\(s\) name (?:a control by a word that is no ARIA role|an element by its HTML id)")


def is_a_form_finding(text: str) -> bool:
    """Whether a finding is the harness's own about contract lines nothing can check (`unread_lines_finding`)."""
    return _A_FORM_FINDING.search(str(text or "")) is not None


def unread_lines_finding(lines: list[str] | tuple[str, ...], *, library: bool = False) -> str:
    """What the architect's review is told about contract lines nothing can check; "" when every line can be.

    The lines that follow none of the forms - a call line too, unless the product is a library - and the page lines
    naming a control by a word that is no ARIA role: a line naming several controls is read as one line each, and a
    part written so (`task-item display "title"`) is refused here, while the specification can still be rewritten,
    rather than named unchecked at release.
    """
    checks, unread = parse(lines)
    # A call line on a product that is no library is named apart (OR.21): told only that it follows no form, a page
    # product's architect rewrote its storage functions' lines as calls again, round after round.
    calls: list[str] = []
    if not library:
        calls = list(dict.fromkeys(c.line for c in checks if c.kind == "call"))
        written_as_calls = [line for line in unread if _WRITTEN_AS_A_CALL.match(line)]
        calls += [line for line in written_as_calls if line not in calls]
        unread = [line for line in unread if line not in written_as_calls]
    no_role = list(dict.fromkeys(c.line for c in checks if c.kind == "page" and why_a_bare_visit_cannot_check(c) == NAMES_NO_ROLE))
    said = []
    if calls:
        said.append(
            f"{len(calls)} line(s) of the interface contract are calls of the product's own code, and this product is "
            "no library: nothing at its release makes a call, so nothing checks them: "
            + "; ".join(f"`{line}`" for line in calls[:8])
            + (f"; and {len(calls) - 8} more" if len(calls) > 8 else "")
            + "."
        )
    if unread:
        said.append(
            f"{len(unread)} line(s) of the interface contract follow none of its forms, so nothing can check them: "
            + "; ".join(f"`{line}`" for line in unread[:8])
            + (f"; and {len(unread) - 8} more" if len(unread) > 8 else "")
            + "."
        )
    if no_role:
        said.append(
            f"{len(no_role)} page line(s) name a control by a word that is no ARIA role, so no check can find it: "
            + "; ".join(f"`{line}`" for line in no_role[:8])
            + (f"; and {len(no_role) - 8} more" if len(no_role) > 8 else "")
            + "."
        )
    return " ".join(said)


declare_switch("CONTRACT_SERVER_ERRORS_AT_A_ROUND", BUILT, reader="server_errors_at_a_round_switch")
#: Of the "Being measured" batch (LR.65, launch review, 2026-11-16): on in every run since release candidate 7 and
#: through the measurement runs of 11-16 (eight of nine full on hidden tests, every loss warned of); it checks what a
#: suite proves, so it is quality and keeps no switch.
declare_switch("CONTRACT_PROBE_AT_LOCK", BUILT, reader="probe_at_lock_switch")
declare_switch("CONTRACT_UNREAD_LINES_AT_REVIEW", BUILT, reader="unread_at_review_switch")
declare_switch("CONTRACT_NON_NUMERIC_IDS", BUILT, reader="named_ids_switch")
declare_switch("CONTRACT_PROBE_WITH_A_RECORD", BUILT, reader="record_first_switch")
declare_switch("CONTRACT_PROBE_WITH_A_BAD_BODY", BUILT, reader="bad_body_switch")
