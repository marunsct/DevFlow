"""Requests at the edges of the interface contract, generated from its routes and example bodies (behind `EDGE_PROBE`).

Deep review 2026-11-18, item B1: the hidden quality tests most often lose on requests no locked test sends - a field
missing, null, empty, only spaces, of the wrong type, very long or in another script; an id that is not a number,
negative, huge or already deleted; a delete sent twice. Three hand-built probes covered part of this. This one is
compiled from the locked contract without a model: for each write line, each field of the example body it takes in
each of those forms; for each route with one parameter, each of those ids. Its invariants are narrow, so a brief's
leniency cannot make it red:

- the product never answers 5xx (or nothing);
- a body that cannot be parsed, sent to each write after its example made a record, is refused with a 4xx (LF.1906);
- a refused create stores, changes and loses nothing: the contract's list route reads the same records, by count and
  by content, after it as before (LF.1907; measured: a service answered a body it could not parse with a refusal
  and then listed fewer records than before, and no probe sent such a body or compared more than a count);
- a refused update changes nothing: the record read back is the same as before it;
- a create read back by its id holds each text field as it was sent, a very long one or one in several scripts too;
- where the contract refuses invalid input to a write (a 400 or 422 line for it, or for the create on its collection),
  a value its field cannot hold is refused, not accepted: a list or an object where the example holds one value, a
  text that is no number where it holds a number, a date that does not exist or a text that is no date where it holds
  a calendar date (LF.2000; measured: a service that turned a list and an object into text, and one that stored a
  31st of a 30-day month, were each delivered with that loss, and the probe had sent neither form);
  never against the specification's own word: where it says such a value is taken as something else, or the field is
  not read from a request, the product follows it and there is no finding (M2.30, M2.48).

With awkward data asked of the suite (`AWKWARD_DATA_IN_THE_SUITE`) and a criterion that computes or parses, each
field is also sent awkward data, held to the same invariants (LF.2132): a text holding a comma, a semicolon, a quote
and a bar - read back as it was sent; a number sent as a decimal that is not round, as zero and as a negative number -
never a 5xx, and a refusal stores nothing. A malformed record is the body that cannot be parsed, asked of every write
already. The probe sends HTTP requests only: a command-line or library product's awkward data is the suite's own
(`app.acceptance.awkward_data`).

Whether any other form is refused or accepted is the product's own choice; it is never judged. When a test round finds the
locked suite green, a finding is raised as one defect with each request and what the product said; the release asks
again (`probes_at_release`). A probe that sends many requests a round, so a switch until measured.
"""
from __future__ import annotations

import json
import logging
import re
from functools import partial
from pathlib import Path
from typing import Any

from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

#: Off in code like every switch; the compose file says whether it is on.
ON_BY_DEFAULT = False

#: How the defect's description begins; the audit's switch-firing check and `still_raised` read it.
EDGE_CASES_FAILED = "Requests at the edges of the interface contract are not handled:"

#: What a failed test of the probe throws before its finding, as JSON.
MARKER = "EDGE CASE:"

#: Requests compiled at most, so the probe stays a seconds-long step. Raised from 90 with the forms a field cannot
#: hold (LF.2000), so they do not push a later write's forms or the id cases past the cap.
MOST_CASES = 130
#: Requests compiled at most when awkward data is sent too (LF.2132): room for its forms before the id cases.
MOST_CASES_WITH_AWKWARD_DATA = 170

#: A very long text, and one in several scripts: the forms a product truncates or fails to store.
A_LONG_TEXT = "x" * 5000
TEXT_IN_SEVERAL_SCRIPTS = "Zürich – 日本語 – Ελληνικά – ✓ 🚀"
#: Awkward data (LF.2132): a text holding the separators a product that splits or parses text trips on, and a number
#: that is not round.
TEXT_WITH_SEPARATORS = 'Widget, large; "boxed" | 2'
A_NON_ROUND_DECIMAL = 19.99
#: The forms of a created record's text read back as they were sent.
_KEPT_FORMS = ("long", "scripts", "separators")
#: A superscript two as a URL carries it: a character many digit checks accept and no conversion to a number does.
A_DIGIT_THAT_IS_NO_NUMBER = "%C2%B2"
#: The id past any integer column.
A_HUGE_ID = "99999999999999999999"
#: Ids no record has that a route must answer under 500: not a number, one that only looks like a digit, negative, huge.
IDS = ("not-a-number", A_DIGIT_THAT_IS_NO_NUMBER, "-1", A_HUGE_ID)

#: Which case a test of the probe is: `edge 3:` in its title.
_CASE_NUMBER = re.compile(r"\bedge (\d+):")


def enabled() -> bool:
    return is_on("EDGE_PROBE", ON_BY_DEFAULT)


def _forms(value: Any, awkward: bool = False) -> list[tuple[str, str, Any, bool]]:
    """(the form's name, how a defect says it, the value sent - `_MISSING` for no field -, whether the field cannot hold
    it) for one field's example value. A value the field cannot hold is judged where the write refuses invalid input.
    `awkward`: the awkward data's forms too, after the others (LF.2132)."""
    forms: list[tuple[str, str, Any, bool]] = [("missing", "missing", _MISSING, False), ("null", "null", None, False)]
    if isinstance(value, str):
        forms += [("empty", "empty", "", False), ("blank", "only spaces", "   ", False),
                  ("wrong type", "a number (12345)", 12345, False),
                  ("long", f"{len(A_LONG_TEXT)} characters long", A_LONG_TEXT, False),
                  ("scripts", "in several scripts", TEXT_IN_SEVERAL_SCRIPTS, False)]
        if (impossible := a_date_that_does_not_exist(value)) is not None:
            forms += [("impossible date", f"a date that does not exist (`{impossible}`)", impossible, True),
                      ("not a date", f'the text "{NOT_A_DATE}"', NOT_A_DATE, True)]
    elif isinstance(value, bool):
        forms.append(("wrong type", 'the text "yes"', "yes", False))
    elif isinstance(value, (int, float)):
        forms.append(("wrong type", 'the text "not-a-number"', "not-a-number", True))
    else:
        forms.append(("wrong type", 'the text "text"', "text", False))
    if isinstance(value, (str, bool, int, float)):
        # A one-value field sent a list or an object holding its own example: what a product that turns any value
        # into text, or reads a list's first item, takes as valid.
        forms += [("list", "a list holding its example value", [value], True),
                  ("object", "an object holding its example value", {"value": value}, True)]
    if awkward and isinstance(value, str):
        forms.append(("separators", f"holding a comma, a semicolon, a quote and a bar (`{TEXT_WITH_SEPARATORS}`)",
                      TEXT_WITH_SEPARATORS, False))
    elif awkward and isinstance(value, (int, float)) and not isinstance(value, bool):
        forms += [("decimal", f"a decimal that is not round ({A_NON_ROUND_DECIMAL})", A_NON_ROUND_DECIMAL, False),
                  ("zero", "zero", 0, False), ("negative", "a negative number (-1)", -1, False)]
    return forms


#: A text that is no date, sent where the example holds a calendar date.
NOT_A_DATE = "not a date"

#: A calendar date as an example writes it - `2024-03-09` - or a date and a time in the same notation.
_A_CALENDAR_DATE = re.compile(
    r"^(?P<year>\d{4})-(?P<month>\d{2})-(?P<day>\d{2})"
    r"(?P<rest>[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?$")


def a_date_that_does_not_exist(example: str) -> str | None:
    """The example's date with a day its month does not have - the 31st of April, in the example's year and with its
    time - when the example is a real calendar date; None when it is not one."""
    import datetime

    found = _A_CALENDAR_DATE.match(str(example))
    if not found:
        return None
    try:
        datetime.date(int(found.group("year")), int(found.group("month")), int(found.group("day")))
    except ValueError:
        return None
    return f"{found.group('year')}-04-31{found.group('rest') or ''}"


_MISSING = object()


def _one_parameter(path: str) -> tuple[str, str, str] | None:
    """(the path before its parameter, after it, the parameter's name) for a route with exactly one; None otherwise."""
    from app.acceptance import interface_contract as ic

    found = list(ic._A_PARAMETER_NAMED.finditer(path))  # noqa: SLF001 - one reading of a route's parameter
    if len(found) != 1:
        return None
    return path[:found[0].start()], path[found[0].end():], found[0].group(1) or found[0].group(2)


def _a_case(number: int, check: Any, what: str, **fields: Any) -> dict[str, Any]:
    return {
        "id": f"edge {number}: {check.method} {check.path} {what}", "method": check.method, "shown": check.path,
        "path": check.path, "what": what, "made_through": "", "id_value": "", "before": "", "after": "",
        "parameter": "id", "bodies": [], "example": None, "send": None, "has_body": False, "list": "", "read": False,
        "round_trip": {}, "get_before": "", "get_after": "", "unparsable": False, "invalid": False, "field": "",
        "form": "", **fields,
    }


def _writes_that_refuse_invalid_input(lines: list[Any]) -> set[tuple[str, str]]:
    """(method, path) of each write a contract line gives a 400 or 422: the contract refuses invalid input to it."""
    return {(c.method, c.path.rstrip("/")) for c in lines if c.method in ("POST", "PUT", "PATCH")
            and {400, 422} & set(getattr(c, "statuses", ()) or (c.status,))}


#: How a case sent a body no parser can read is named, in its test's title and in the defect.
UNPARSABLE = "with a body that cannot be parsed"


def edge_cases(lines: list[Any], bodies: list[Any], *, awkward: bool = False) -> list[dict[str, Any]]:
    """The requests the probe sends, compiled from the contract's HTTP lines and example bodies; [] when none apply.
    `awkward`: each field is sent awkward data too (`awkward_data_is_asked`, LF.2132)."""
    from app.acceptance import interface_contract as ic

    lines = [ic._a_literal_id_as_a_parameter(c) for c in lines if getattr(c, "kind", "") == "http"]  # noqa: SLF001
    # A body carrying a secret is a sign-in's, sent by the sign-in plan, not one whose fields the probe varies.
    examples = [b for b in bodies or [] if isinstance(b, dict) and b and not any(k in b for k in ic._SECRETS)]  # noqa: SLF001

    def signs_in(path: str) -> bool:
        return bool(ic._SIGNS_IN.search(path) or ic._SIGNS_UP.search(path))  # noqa: SLF001

    templated = ic._A_TEMPLATE  # noqa: SLF001
    creates = {c.path.rstrip("/") for c in lines if c.method == "POST" and not templated.search(c.path)
               and ic._a_write_that_needs_a_body(c) and not signs_in(c.path)}  # noqa: SLF001
    lists = {c.path.rstrip("/") for c in lines if c.method == "GET" and not templated.search(c.path)}
    routes = {(c.method, c.path) for c in lines}
    refusing = _writes_that_refuse_invalid_input(lines)
    reads = {(p[0].rstrip("/"), p) for c in lines if c.method == "GET" and (p := _one_parameter(c.path))}
    read_at = {before: (b, a) for before, (b, a, _) in reads}
    cases: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for check in lines:
        if check.method not in ("POST", "PUT", "PATCH") or (check.method, check.path) in seen or signs_in(check.path):
            continue
        seen.add((check.method, check.path))
        at = {}
        if templated.search(check.path):
            parameter = _one_parameter(check.path)
            if parameter is None or parameter[0].rstrip("/") not in creates:
                continue
            at = {"made_through": parameter[0].rstrip("/"), "before": parameter[0], "after": parameter[1],
                  "parameter": parameter[2], "bodies": examples, "read": ("GET", check.path) in routes}
        a_create = not at and check.path.rstrip("/") in creates
        # An update takes the body its collection's create takes: a create that refuses invalid input says so for it.
        refuses = (check.method, check.path.rstrip("/")) in refusing or (
            bool(at) and ("POST", at["made_through"]) in refusing)
        got = read_at.get(check.path.rstrip("/")) if a_create else None
        back = {"get_before": got[0], "get_after": got[1]} if got else {}
        listed = check.path.rstrip("/") if a_create and check.path.rstrip("/") in lists else ""
        # First of the write's forms, so the cap never drops it: its example sent first makes a record the refusal
        # could lose, and the list (a create) or the record (an update) is read before and after.
        cases.append(_a_case(len(cases) + 1, check, UNPARSABLE, example=examples[0] if examples else None,
                             send=ic.A_BODY_NOTHING_CAN_PARSE, has_body=True, unparsable=True, list=listed, **at))
        if a_create and got and examples:
            texts = {k: v for k, v in examples[0].items() if isinstance(v, str)}
            cases.append(_a_case(len(cases) + 1, check, "with its example body", send=examples[0], has_body=True,
                                 round_trip=texts, **back))
        fields: dict[str, dict[str, Any]] = {}
        # A body carrying an `id` is a record as the store keeps and answers it: its fields are no request's to vary
        # (an `id` is given by the store), so while any body without one is known, only those bodies' fields are asked.
        for example in [e for e in examples if "id" not in e] or examples:
            for name in example:
                fields.setdefault(name, example)
        for name, example in fields.items():
            for form, said, value, cannot_hold in _forms(example[name], awkward):
                sent = {k: v for k, v in example.items() if k != name}
                if value is not _MISSING:
                    sent[name] = value
                kept = {name: value} if a_create and got and form in _KEPT_FORMS else {}
                cases.append(_a_case(len(cases) + 1, check, f"with `{name}` {said}", example=example, send=sent,
                                     has_body=True, list=listed, round_trip=kept, invalid=cannot_hold and refuses,
                                     field=name, form=form,
                                     **(back if kept else {}), **at))
    for check in lines:
        parameter = _one_parameter(check.path)
        if check.method not in ("GET", "PUT", "PATCH", "DELETE") or parameter is None or (check.method, check.path) in seen:
            continue
        seen.add((check.method, check.path))
        before, after, name = parameter
        body = {"send": examples[0] if examples else {}, "has_body": True} if check.method in ("PUT", "PATCH") else {}
        for value in IDS:
            cases.append(_a_case(len(cases) + 1, check, f"at id `{value}`", path=before + value + after, **body))
        if ("DELETE", check.path) in routes and before.rstrip("/") in creates and examples:
            cases.append(_a_case(len(cases) + 1, check, "at an id already deleted", made_through=before.rstrip("/"),
                                 id_value="deleted", before=before, after=after, parameter=name, bodies=examples, **body))
    return cases[:MOST_CASES_WITH_AWKWARD_DATA if awkward else MOST_CASES]


def awkward_data_is_asked(repo_root: str | Path) -> bool:
    """Whether the probe sends awkward data too: asked of the suite (`AWKWARD_DATA_IN_THE_SUITE`) and some criterion
    computes or parses. Never raises."""
    try:
        from app.acceptance import awkward_data, suite

        return awkward_data.enabled() and any(
            awkward_data.computes_or_parses(" ".join((c.text, *getattr(c, "covers", ())))) for c in suite.criteria(repo_root))
    except Exception:  # noqa: BLE001 - the probe's own forms, as before
        logger.debug("Could not read whether awkward data is asked", exc_info=True)
        return False


_PYTEST_TAIL = '''

EDGE_CASES = json.loads(%r)
MARKER = %r


#: What the last request that got no answer failed with, carried into the finding.
_NO_ANSWER = {"error": ""}


def _ask(base_url, method, path, body, extra, has_body):
    try:
        return _call(base_url, method, path, body if has_body else None, extra)
    except Exception as error:
        _NO_ANSWER["error"] = " ".join(f"{type(error).__name__}: {error}".split())[:200]
        return 0, b""


def _json(raw):
    try:
        return json.loads(raw or b"null")
    except ValueError:
        return None


def _record_of(found):
    if isinstance(found, dict) and "id" not in found and isinstance(found.get("data"), dict):
        return found["data"]
    return found


def _id_of(found, name):
    record = _record_of(found)
    if not isinstance(record, dict):
        return None
    value = record.get(name, record.get("id"))
    return None if value is None else str(value)


def _listed(base_url, path, extra):
    """The records the list reads, each as sorted JSON and in sorted order; None when it cannot be read."""
    status, raw = _ask(base_url, "GET", path, None, extra, False)
    if not 200 <= status < 300:
        return None
    found = _json(raw)
    if isinstance(found, dict):
        found = next((v for v in found.values() if isinstance(v, list)), None)
    if not isinstance(found, list):
        return None
    return sorted(json.dumps(item, sort_keys=True) for item in found)


def _at(before, after, value):
    return before + urllib.parse.quote(str(value), safe="") + after


@pytest.mark.parametrize("case", EDGE_CASES, ids=[case["id"] for case in EDGE_CASES])
def test_edge(case, base_url):
    extra = _signed_in(base_url)
    path = case["path"]
    if case["made_through"]:
        made = None
        for data in [*case["bodies"], {}]:
            status, raw = _ask(base_url, "POST", case["made_through"], data, extra, True)
            if 200 <= status < 300:
                made = _id_of(_json(raw), case["parameter"])
                break
        if made is None:
            pytest.skip(%r)
        path = _at(case["before"], case["after"], made)
        if case["id_value"] == "deleted":
            _ask(base_url, "DELETE", path, None, extra, False)
    if case["example"] is not None:
        plain, _ = _ask(base_url, case["method"], path, case["example"], extra, True)
        if plain in (401, 403):
            pytest.skip(%r)
        if plain >= 400 or plain == 0:
            pytest.skip(%r)
    before = _listed(base_url, case["list"], extra) if case["list"] else None
    held = _ask(base_url, "GET", path, None, extra, False) if case["read"] else None
    status, raw = _ask(base_url, case["method"], path, case["send"], extra, case["has_body"])
    if status in (401, 403):
        pytest.skip(%r)
    found = {"status": status, "said": " ".join((raw or b"").decode("utf-8", "replace")[:200].split())}
    if status == 0:
        found["error"] = _NO_ANSWER["error"]
    if status == 0 or status >= 500:
        found["kind"] = "server_error"
    elif case["unparsable"] and 200 <= status < 300:
        found["kind"] = "accepted_unparsable"
    elif case["invalid"] and 200 <= status < 300:
        found["kind"] = "accepted_invalid"
        made = _record_of(_json(raw))
        if isinstance(made, dict):
            found["holds"] = {case["field"]: made[case["field"]]} if case["field"] in made else {}
    elif 400 <= status < 500 and before is not None and (after := _listed(base_url, case["list"], extra)) is not None \\
            and after != before:
        found.update(kind="stored_on_refusal" if len(after) != len(before) else "changed_on_refusal",
                     before=len(before), after=len(after), listed=True)
    elif 400 <= status < 500 and held is not None and 200 <= held[0] < 300 \\
            and _json(_ask(base_url, "GET", path, None, extra, False)[1]) != _json(held[1]):
        found["kind"] = "changed_on_refusal"
    elif 200 <= status < 300 and case["round_trip"]:
        made = _id_of(_json(raw), case["parameter"])
        got = _ask(base_url, "GET", _at(case["get_before"], case["get_after"], made), None, extra, False) if made else None
        record = _record_of(_json(got[1])) if got and 200 <= got[0] < 300 else None
        for name, value in case["round_trip"].items():
            if isinstance(record, dict) and name in record and record[name] != value:
                found.update(kind="not_kept", field=name, sent=len(value), kept=str(record[name])[:60],
                             kept_length=len(str(record[name])))
                break
    assert "kind" not in found, MARKER + " " + json.dumps(found)
'''


def pytest_edge_checks(cases: list[dict[str, Any]], plan: dict[str, Any] | None = None) -> str:
    """A pytest module with one test per case, using the contract probe's own calls and sign-in."""
    from app.acceptance import interface_contract as ic

    head = ic._PYTEST_PROBE.split("@pytest.mark.parametrize", 1)[0]  # noqa: SLF001 - its calls and its sign-in
    head = head % (json.dumps([]), json.dumps(plan), json.dumps(list(ic._TOKEN_KEYS)))  # noqa: SLF001
    return head + _PYTEST_TAIL % (json.dumps(cases), MARKER, ic.MADE_NO_RECORD, ic.SIGN_IN_ANSWERED_FIRST,
                                  ic.NOT_THIS_WRITE_S_BODY, ic.SIGN_IN_ANSWERED_FIRST)


_JS_HELPERS = """
const EDGE_CASE = %s;
function parsed(text) { try { return JSON.parse(text); } catch { return null; } }
function recordOf(found) {
  return found && typeof found === 'object' && !Array.isArray(found) && !('id' in found) && found.data
    && typeof found.data === 'object' ? found.data : found;
}
function idOf(found, name) {
  const record = recordOf(found);
  if (!record || typeof record !== 'object') return null;
  const value = record[name] ?? record.id;
  return value === undefined || value === null ? null : String(value);
}
async function ask(request, method, path, body, headers, hasBody) {
  const options = { method, headers: { ...headers }, failOnStatusCode: false };
  if (hasBody) {
    options.headers['content-type'] = 'application/json';
    options.data = Buffer.from(typeof body === 'string' ? body : JSON.stringify(body));
  }
  let failed = '';
  const answer = await request.fetch(path, options)
    .catch((error) => { failed = String((error && error.message) || error); return null; });
  if (!answer) return { status: 0, text: '', error: failed.split('\\n')[0].slice(0, 200) };
  return { status: answer.status(), text: await answer.text().catch(() => '') };
}
function canonical(value) {
  return JSON.stringify(value, (key, v) => (v && typeof v === 'object' && !Array.isArray(v)
    ? Object.fromEntries(Object.entries(v).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))) : v));
}
async function listed(request, path, headers) {
  const got = await ask(request, 'GET', path, null, headers, false);
  if (got.status < 200 || got.status >= 300) return null;
  const found = parsed(got.text);
  const list = Array.isArray(found) ? found
    : (found && typeof found === 'object' ? Object.values(found).find(Array.isArray) : undefined);
  return list ? list.map(canonical).sort() : null;
}
function at(before, after, value) { return before + encodeURIComponent(String(value)) + after; }
"""

_JS_TEST = """test(%s, async ({ request }) => {
  const c = %s;
  const headers = typeof signedIn === 'function' ? await signedIn(request) : {};
  let path = c.path;
  if (c.made_through) {
    let made = null;
    for (const data of [...c.bodies, {}]) {
      const tried = await ask(request, 'POST', c.made_through, data, headers, true);
      if (tried.status >= 200 && tried.status < 300) { made = idOf(parsed(tried.text), c.parameter); break; }
    }
    test.skip(made === null, %s);
    path = at(c.before, c.after, made);
    if (c.id_value === 'deleted') await ask(request, 'DELETE', path, null, headers, false);
  }
  if (c.example !== null) {
    const plain = await ask(request, c.method, path, c.example, headers, true);
    test.skip([401, 403].includes(plain.status), %s);
    test.skip(plain.status >= 400 || plain.status === 0, %s);
  }
  const before = c.list ? await listed(request, c.list, headers) : null;
  const held = c.read ? await ask(request, 'GET', path, null, headers, false) : null;
  const got = await ask(request, c.method, path, c.send, headers, c.has_body);
  test.skip([401, 403].includes(got.status), %s);
  const found = { status: got.status, said: got.text.slice(0, 200).replace(/\\s+/g, ' ') };
  if (got.status === 0) found.error = got.error;
  if (got.status === 0 || got.status >= 500) {
    found.kind = 'server_error';
  } else if (c.unparsable && got.status >= 200 && got.status < 300) {
    found.kind = 'accepted_unparsable';
  } else if (c.invalid && got.status >= 200 && got.status < 300) {
    found.kind = 'accepted_invalid';
    const made = recordOf(parsed(got.text));
    if (made && typeof made === 'object' && !Array.isArray(made)) {
      found.holds = c.field in made ? { [c.field]: made[c.field] } : {};
    }
  } else if (got.status >= 400 && got.status < 500 && before !== null) {
    const after = await listed(request, c.list, headers);
    if (after !== null && JSON.stringify(after) !== JSON.stringify(before)) {
      Object.assign(found, { kind: after.length !== before.length ? 'stored_on_refusal' : 'changed_on_refusal',
                             before: before.length, after: after.length, listed: true });
    }
  } else if (got.status >= 400 && got.status < 500 && held && held.status >= 200 && held.status < 300) {
    const now = await ask(request, 'GET', path, null, headers, false);
    if (JSON.stringify(parsed(now.text)) !== JSON.stringify(parsed(held.text))) found.kind = 'changed_on_refusal';
  } else if (got.status >= 200 && got.status < 300 && Object.keys(c.round_trip).length) {
    const made = idOf(parsed(got.text), c.parameter);
    const back = made === null ? null : await ask(request, 'GET', at(c.get_before, c.get_after, made), null, headers, false);
    const record = back && back.status >= 200 && back.status < 300 ? recordOf(parsed(back.text)) : null;
    for (const [name, value] of Object.entries(c.round_trip)) {
      if (record && typeof record === 'object' && name in record && record[name] !== value) {
        Object.assign(found, { kind: 'not_kept', field: name, sent: value.length, kept: String(record[name]).slice(0, 60),
                               kept_length: String(record[name]).length });
        break;
      }
    }
  }
  if (found.kind) throw new Error(EDGE_CASE + ' ' + JSON.stringify(found));
});
"""


def playwright_edge_checks(cases: list[dict[str, Any]], plan: dict[str, Any] | None = None) -> str:
    """A Playwright spec with one test per case, signed in as the contract's other body probes are."""
    from app.acceptance import interface_contract as ic

    js = ic._js  # noqa: SLF001
    head = "import { test, expect } from '@playwright/test';\n"
    tests = [_JS_TEST % (js(case["id"]), json.dumps(case), js(ic.MADE_NO_RECORD), js(ic.SIGN_IN_ANSWERED_FIRST),
                         js(ic.NOT_THIS_WRITE_S_BODY), js(ic.SIGN_IN_ANSWERED_FIRST)) for case in cases]
    return ic._with_sign_in_js(head + _JS_HELPERS % js(MARKER) + "\n" + "\n".join(tests), plan)  # noqa: SLF001


#: The spec or module each probe runner compiles the cases into.
RUNNERS = {"playwright": playwright_edge_checks, "pytest": pytest_edge_checks}


def what_the_test_found(test: Any) -> dict[str, Any] | None:
    """The finding a failed test of the probe threw after `MARKER`, or None when it threw none."""
    text = str(getattr(test, "message", "") or "")
    at = text.find(MARKER)
    if at < 0:
        return None
    try:
        found, _ = json.JSONDecoder().raw_decode(text[at + len(MARKER):].lstrip())
    except ValueError:
        return None
    return found if isinstance(found, dict) and found.get("kind") else None


def _the_case_of(test: Any, cases: list[dict[str, Any]]) -> dict[str, Any] | None:
    number = _CASE_NUMBER.search(str(getattr(test, "name", "") or ""))
    return cases[int(number.group(1)) - 1] if number and 0 < int(number.group(1)) <= len(cases) else None


def edge_errors(repo_root: str | Path, *, runner: Any = None) -> list[tuple[dict[str, Any], dict[str, Any]]] | None:
    """Each case the product failed, with what the probe found; None when off or when the probe cannot run."""
    if not enabled():
        return None
    try:
        from app.acceptance import interface_contract as ic
        from app.acceptance import suite
        from app.stacks import contract

        root = Path(repo_root)
        bodies = ic.bodies_for_the_probes(root)
        lines = ic.the_locked_contract(root)[:ic.MOST_CHECKS]
        cases = edge_cases(lines, bodies, awkward=awkward_data_is_asked(root))
        found = contract.the_pack(root)
        name = found[0].probe_runner if found else ""
        probe = ic.PROBE_RUNNERS.get(name)
        if not cases or probe is None or name not in RUNNERS:
            return None
        project_name = str((found[1] or {}).get("project") or "")
        run = runner or suite._sandbox_runner(root)  # noqa: SLF001 - the suite's own runner
        compiled = {**probe, "edge_checks": partial(RUNNERS[name], plan=ic.sign_in_plan(lines, bodies))}
        report = ic._the_probe_s_report(root / project_name, project_name, compiled, cases, run,  # noqa: SLF001
                                        "edge_checks")
        if report is None or not report.found:
            return None
        errors: list[tuple[dict[str, Any], dict[str, Any]]] = []
        for test in report.tests:
            case = _the_case_of(test, cases)
            if case is not None and getattr(test, "outcome", "") == "failed" \
                    and (finding := what_the_test_found(test)) is not None:
                errors.append((case, finding))
        sent = the_product_s(errors)
        kept = those_the_specification_does_not_settle(sent, _the_specification_s_statements(root))
        from app.acceptance import probe_coverage

        # Requests that never left the probe are the probe's own failure, recorded where the audit reads coverage.
        unsent = [str(f.get("error")) for c, f in errors if not any(c is k for k, _ in sent)]
        probe_coverage.write(root, "edges", {
            "asked": len(cases), "failed": len(kept), "never_sent": len(unsent),
            "as_the_specification_says": [_the_request(c) for c, _ in sent if not any(c is k for k, _ in kept)],
            **({"never_sent_because": unsent[0][:200]} if unsent else {}),
        })
        return with_what_the_server_printed(kept, ic.what_the_server_printed(root / project_name))
    except Exception:  # noqa: BLE001 - a check that cannot run says nothing
        logger.debug("Could not probe the contract at its edges", exc_info=True)
        return None


def _the_specification_s_statements(root: Path) -> list[str]:
    """The criteria the suite was written from, and what the specification document states."""
    from app.acceptance import suite
    from app.acceptance.stated_for_a_field import statements_of

    path = root / "docs" / "technical_specification.md"
    text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    return [*(str(c.text) for c in suite.criteria(root)), *statements_of(text)]


def those_the_specification_does_not_settle(
    errors: list[tuple[dict[str, Any], dict[str, Any]]], statements: list[str],
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """`errors` less each accepted value the product is right to accept (M2.30, M2.48): the specification says in words
    what becomes of it (`stated_for_a_field`), or the write does not take the field at all - the record it answers has
    no such field, or a route for one part of a record answers the field as it was. Any other finding stands."""
    from app.acceptance.stated_for_a_field import what_is_stated

    kept = []
    for case, found in errors:
        if found.get("kind") == "accepted_invalid" and case.get("field"):
            fields = list(case.get("example") or {})
            said = what_is_stated(case["field"], "date" not in str(case.get("form")), statements, fields)
            if said or _the_write_does_not_take_it(case, found):
                logger.info("An edge finding follows the specification and is no defect: %s%s", _the_request(case),
                            f" - {said[:200]}" if said else " - the write does not take the field")
                continue
        kept.append((case, found))
    return kept


def _the_write_does_not_take_it(case: dict[str, Any], found: dict[str, Any]) -> bool:
    holds = found.get("holds")
    if not isinstance(holds, dict):
        return False
    if case["field"] not in holds:
        return True
    was = [body.get(case["field"]) for body in (case.get("example") or {}, *(case.get("bodies") or ())) if body]
    return bool(str(case.get("after") or "").strip("/")) and holds[case["field"]] in was


def the_product_s(errors: list[tuple[dict[str, Any], dict[str, Any]]]) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """`errors` less each request that was never sent - the probe had no address for the product - which says nothing
    of the product and is logged as the probe's own failure. Measured on one run (LF.2071): the probes' configuration
    lost the suite's server and base address, every request failed with "Invalid URL" before it left the probe, and
    the defect said three routes "got no answer"; the fixer found the routes right, and the harness rewrote them twice
    and re-planned the sprint twice before the release refused a product that passes every hidden test."""
    from app.acceptance import what_went_wrong

    unsent = [case for case, found in errors if not int(found.get("status") or 0)
              and what_went_wrong.never_sent(str(found.get("error") or ""))]
    if unsent:
        said = next(str(found.get("error")) for _, found in errors if what_went_wrong.never_sent(str(found.get("error") or "")))
        logger.warning("The edge probe never reached the product: %d request(s) were not sent (%s); not the product's "
                       "routes", len(unsent), said)
    return [(case, found) for case, found in errors if not any(case is c for c in unsent)]


def with_what_the_server_printed(errors: list[tuple[dict[str, Any], dict[str, Any]]],
                                 printed: str) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """`errors`, each server error given the error the server printed for its request (`printed`, its output while
    the probe ran); when none can be tied to its request, the first is given the last errors it printed at all."""
    from app.acceptance import what_went_wrong
    from app.tools.untrusted_text import defanged

    failed = [found for _, found in errors if found.get("kind") == "server_error"]
    if not printed or not failed:
        return errors
    for case, found in errors:
        if found.get("kind") == "server_error" and not case.get("made_through"):
            if said := what_went_wrong.what_the_server_printed_for(printed, case.get("path") or "",
                                                                  case.get("method") or ""):
                found["printed"] = defanged(said, what_went_wrong.MOST_PRINTED)
    if not any(found.get("printed") for found in failed):
        if said := what_went_wrong.what_the_server_printed(printed):
            failed[0]["printed_while"] = defanged(said, what_went_wrong.MOST_PRINTED)
    return errors


def _the_request(case: dict[str, Any]) -> str:
    """`POST /notes` with `title` missing - as the defect names it, and as `still_raised` reads it back."""
    return f"`{case['method']} {case['shown']}` {case['what']}"


def what_came_back(case: dict[str, Any], found: dict[str, Any]) -> str:
    """What the product did with one edge request, in words."""
    from app.acceptance import what_went_wrong

    status = int(found.get("status") or 0)
    # The error the request failed with: a refused connection says nothing was listening, a reset that the server
    # dropped it - not that this route was reached and stayed silent.
    from app.tools.untrusted_text import defanged

    failed = defanged(" ".join(str(found.get("error") or "").split()), 200) if found.get("error") else ""
    answered = (f"got no answer (the request failed: {failed})" if failed else "got no answer") if status == 0 \
        else f"answered {status}"
    said = f" (it said: {what_went_wrong.the_page_in_words(found['said'])})" if found.get("said") else ""
    if found.get("printed"):
        said += f" ({what_went_wrong.THE_SERVER_PRINTED} {found['printed']})"
    elif found.get("printed_while"):
        said += f" (while the probe ran, {what_went_wrong.THE_SERVER_PRINTED} {found['printed_while']})"
    kind = found.get("kind")
    if kind == "stored_on_refusal":
        return (f"was refused with {status}, yet `GET {case['list']}` then listed {found.get('after')} records where it "
                f"listed {found.get('before')}")
    if kind == "changed_on_refusal" and found.get("listed"):
        return (f"was refused with {status}, yet `GET {case['list']}` then listed its {found.get('after')} records "
                "with different content")
    if kind == "changed_on_refusal":
        return f"was refused with {status}, yet the record read back afterwards had changed"
    if kind == "accepted_unparsable":
        return f"was accepted with {status}{said}, where a body that cannot be parsed is refused with a 4xx"
    if kind == "accepted_invalid":
        return (f"was accepted with {status}{said}, where the contract refuses invalid input to this write and the "
                "field cannot hold such a value")
    if kind == "not_kept":
        return (f"{answered}, and the record read back holds `{found.get('field')}` as "
                f"{json.dumps(found.get('kept'))} ({found.get('kept_length')} characters) where "
                f"{found.get('sent')} characters were sent")
    return answered + said


#: Said when a request at a huge id failed: the store refuses a number beyond its integer range before any lookup runs,
#: the service's own error handler may print nothing, and the cause is then guessed at (measured on two runs: one
#: fixer searched the routing, the handler and the signup route for hours).
_A_HUGE_NUMBER = (
    " A number taken from the path or the body that is larger than the store's integer type (64 bits in most stores) "
    "fails inside the store before any lookup runs: check that it fits the store's range before it reaches the store, "
    "and answer as the specification does for a record that does not exist (usually 404) or for an invalid value."
)


_A_DIGIT_CHECK = (
    f" The id `{A_DIGIT_THAT_IS_NO_NUMBER}` is the character ², which a check for digits can accept although it converts to no "
    "number: allow the digits 0 to 9 alone, or answer a failed conversion as the specification answers an unknown id."
)


def _about(value: str, advice: str, found: list[tuple[dict[str, Any], dict[str, Any]]]) -> str:
    """`advice` when a request that failed sent the id `value`, else nothing."""
    return advice if any(value in f"{case.get('shown')} {case.get('what')}" for case, _ in found) else ""


def edge_description(found: list[tuple[dict[str, Any], dict[str, Any]]]) -> str:
    """The defect's description: each request, what came back, and what a product does with such a request."""
    each = "; ".join(f"{_the_request(case)} {what_came_back(case, f)}" for case, f in found[:8])
    more = f"; and {len(found) - 8} more" if len(found) > 8 else ""
    return (
        f"{EDGE_CASES_FAILED} {each}{more}.{_about(A_HUGE_ID, _A_HUGE_NUMBER, found)}"
        f"{_about(A_DIGIT_THAT_IS_NO_NUMBER, _A_DIGIT_CHECK, found)}"
        " A request at the edge of what the contract describes - a body that cannot be parsed; a field missing, "
        "null, empty, only spaces, of the wrong type, very long, in another script or holding separators; a number "
        "that is a decimal not round, zero or negative; an id that is not a number, "
        "negative, huge or already deleted - is answered with a status under 500, accepted or refused as the "
        "specification says, and a body that cannot be parsed is always refused with a 4xx; a value a field cannot "
        "hold - a list or an object where one value is due, a text that is no number where a number is due, a date "
        "that does not exist or a text that is no date where a date is due - is refused with a 4xx wherever the "
        "contract refuses invalid input, never converted to fit; a refused write stores, "
        "changes and loses nothing - every record reads back as it was before it; and a record created is read back "
        "with each text exactly as it was sent."
    )


def still_raised(repo_root: str | Path, description: str, *, runner: Any = None) -> bool | None:
    """Whether a defect with this description would be raised again now; None when it is not this probe's or it cannot run."""
    text = str(description or "")
    if not text.startswith(EDGE_CASES_FAILED):
        return None
    if not enabled():
        # Switched off in mid-run: nothing can settle it, and an open defect would never close.
        return False
    errors = edge_errors(repo_root, runner=runner)
    if errors is None:
        return None
    return any(_the_request(case) in text for case, _ in errors)


__all__ = [
    "EDGE_CASES_FAILED", "MARKER", "MOST_CASES", "ON_BY_DEFAULT", "RUNNERS", "edge_cases", "edge_description",
    "edge_errors", "enabled", "playwright_edge_checks", "pytest_edge_checks", "still_raised", "what_came_back",
    "what_the_test_found", "with_what_the_server_printed",
]


declare_switch(
    "EDGE_PROBE", "Contract probes",
    on=(
        "deep review 11-18 (B1): built switches go on, measured against the scored runs before them; off at once if "
        "a run it fires in loses a hidden test or takes 1.5x its family's 5-run active minutes (docs/measuring.md "
        "M15)"
    ),
    signal="Requests at the edges of the interface contract are not handled",
    review_by="2027-01-15",
)
