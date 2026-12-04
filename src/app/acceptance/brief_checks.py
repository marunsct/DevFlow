"""At release the delivered product is tried against what the brief itself says, read from the brief alone (L7, phase 1).

Launch plan L7. Every judge of a run reads the specification or the criteria: a misreading at intake or design is
inherited by the suite, the builders and every review, and the verdict is computed from the harness's own suite and
probes. Measured over 14 days: 13% of "delivered" runs had lost a hidden test or a brief edge - a text utility whose
brief says each run of any characters other than letters and digits becomes a single hyphen kept underscores; a notes
service whose brief says a refused write stores nothing. The hidden tests are written from the brief; so is this.

No model call. From the brief's text alone - its interface section (`ambiguity.interface_lines`) when it has one,
else the whole brief - only what the brief writes literally is read; anything vague is skipped, never guessed:

- **A call and its result**, both written out: `` `slugify("Hello, World!")` is `"hello-world"` ``, `` `f(1)` returns
  `2` ``, `` `f(0)` raises `ValueError` ``. Tried on a library through its language's call program
  (`languages.LanguageSupport.calls_a_function`), all calls in one run.
- **A rule stated over a class with such an example** (`CLASS_RULES`, one row: characters other than letters and digits
  becoming a single separator): a few members a naive implementation gets wrong (an underscore, a dot between digits,
  a run of several) are tried, each lower-case ASCII so case and transliteration never decide.
- **A request and its status**, both written out, on a service: `` `GET /health` answers 200 ``, `` `GET /notes`
  answers 200 with a JSON array ``.
- **A create and its status** (`` `POST /notes` with `{"title": ..., "body": ...}` ... answers 201 ``), its body filled
  from the brief's own shape with plain values when every text field is free text.
- **A refusal rule**: "A title that is missing or empty is refused with 400 or 422, and nothing is stored": the create
  sent with that field missing, then empty, after its plain body was taken; the brief's own list route read before and
  after when it says nothing is stored.

Requests go through the contract probe's runner (`interface_contract.PROBE_RUNNERS`: the product started the harness's
way, signed in as the contract's probes are); a refusal of a sign-in skips. What a check cannot settle is skipped.

A mismatch is a gap "Brief check: the brief says <quote>; the product answered <what>". It blocks only when the input
and the result are both the brief's own (a call or a bare request it writes out); a check whose input the harness
chose (a class member, a body it filled) is a named note, "Brief check, noted: ...", until calibrated on hidden tests.
"""
from __future__ import annotations

import ast
import json
import logging
import re
from functools import partial
from pathlib import Path
from typing import Any, Callable, Sequence

logger = logging.getLogger(__name__)

#: How a gap opens when the brief's own example is contradicted: it blocks.
BRIEF_CHECK = "Brief check: the brief says "
#: How a note opens when an input the harness chose under a rule the brief states is answered otherwise.
BRIEF_CHECK_NOTED = "Brief check, noted: the brief says "

#: What a failed test of the HTTP checks throws before its finding, as JSON.
MARKER = "BRIEF CHECK:"
#: What the call program prints before its results, as JSON.
CALLS_PRINTED = "BRIEF-CHECKS "

#: Requests compiled at most, and calls tried at most, so the check stays a seconds-long step.
MOST_CASES = 24
MOST_CALLS = 30
#: The most of a brief's statement a gap quotes, and of a product's answer.
MOST_QUOTED = 240
MOST_ANSWER = 160

#: Why a test of the HTTP checks skipped.
SIGNED_IN_FIRST = "the product asked for a sign-in first"
PLAIN_BODY_REFUSED = "the create did not take the plain body filled from the brief's shape"

_CASE_NUMBER = re.compile(r"\bbrief check (\d+):")

# --- reading the brief ---------------------------------------------------------------------------------------------

_FENCE = re.compile(r"^(```|~~~).*?^\1[ \t]*$", re.M | re.S)
_BULLET = re.compile(r"^(?:[-*+]|\d+[.)])\s+")
_TICKED = re.compile(r"`([^`\n]+)`")


def statements(brief: str) -> list[str]:
    """The brief's statements: each bullet item with its continuation lines, each paragraph; fenced blocks left out.

    Its interface section's lines (`ambiguity.interface_lines`) when it has one, else the whole brief."""
    from app.acceptance.ambiguity import interface_lines

    text = _FENCE.sub("", str(brief or ""))
    lines = interface_lines(text)
    # Its interface section lists one statement a line, a bullet's continuation lines aside; prose runs on.
    paragraphs = not lines
    if paragraphs:
        lines = ["" if raw.strip().startswith("#") else raw.strip() for raw in text.splitlines()]
    out: list[str] = []
    joins = False
    for line in lines:
        if not line or line.startswith("|"):
            joins = False
            continue
        if _BULLET.match(line):
            out.append(_BULLET.sub("", line, count=1))
            joins = True
        elif joins:
            out[-1] = f"{out[-1]} {line}"
        else:
            out.append(line)
            joins = paragraphs
    # Spaces inside a line are kept as written: `word_count("a  b")` holds two.
    return [s.strip() for s in out if s.strip()]


_NAMED_LITERALS = {"true": True, "false": False, "null": None, "None": None, "True": True, "False": False,
                   "nil": None, "undefined": None}


def _literal(node: ast.AST) -> tuple[bool, Any]:
    """(whether `node` is a literal value, that value with lists for tuples)."""
    if isinstance(node, ast.Name) and node.id in _NAMED_LITERALS:
        return True, _NAMED_LITERALS[node.id]
    if isinstance(node, (ast.List, ast.Tuple)):
        items = [_literal(item) for item in node.elts]
        return (all(ok for ok, _ in items), [value for _, value in items])
    if isinstance(node, ast.Dict):
        keys = [_literal(k) if k is not None else (False, None) for k in node.keys]
        values = [_literal(v) for v in node.values]
        ok = all(k[0] and isinstance(k[1], str) for k in keys) and all(v[0] for v in values)
        return ok, {k[1]: v[1] for k, v in zip(keys, values)} if ok else None
    try:
        value = ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return False, None
    if isinstance(value, (bytes, complex, set, frozenset)):
        return False, None
    return True, json.loads(json.dumps(value)) if isinstance(value, (list, tuple, dict)) else value


def a_call(text: str) -> dict[str, Any] | None:
    """`text` as a call of one function with literal arguments: {"name", "on", "args", "kwargs"}; None otherwise."""
    try:
        tree = ast.parse(str(text).strip(), mode="eval")
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        return None
    call = tree.body
    if not isinstance(call, ast.Call):
        return None
    on = ""
    if isinstance(call.func, ast.Name):
        name = call.func.id
    elif isinstance(call.func, ast.Attribute) and isinstance(call.func.value, ast.Name):
        name, on = call.func.attr, call.func.value.id
    else:
        return None
    args = [_literal(arg) for arg in call.args]
    kwargs = {k.arg: _literal(k.value) for k in call.keywords}
    if any(isinstance(arg, ast.Starred) for arg in call.args) or None in kwargs \
            or not all(ok for ok, _ in args) or not all(ok for ok, _ in kwargs.values()):
        return None
    return {"name": name, "on": on, "args": [v for _, v in args], "kwargs": {k: v for k, (_, v) in kwargs.items()}}


def a_value(text: str) -> tuple[bool, Any]:
    """(whether `text` is one literal value written out - a quoted text, a number, true/false/null, a list - its value).

    A bare word is no value: `hello-world` unquoted may be text or a name, so it is never guessed."""
    try:
        tree = ast.parse(str(text).strip(), mode="eval")
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        return False, None
    node = tree.body
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant):
        return _literal(node)
    if isinstance(node, ast.Name) and node.id not in _NAMED_LITERALS:
        return False, None
    return _literal(node)


_IS = r"(?:is|returns|gives|yields|equals|evaluates to|->|→|=>)"
#: A bare result after the verb: a number, or true/false/null, followed by the end of a clause.
_BARE = re.compile(r"(-?\d+(?:\.\d+)?|true|false|null|None|True|False)(?=\s*(?:$|[.,;)]|\s(?:and|while|but)\b))")
_A_RESULT = re.compile(rf"^\s+{_IS}\s+")
_RAISES = re.compile(r"^\s+(?:raises|throws)\s+(?:an?\s+)?`([A-Za-z_][\w.]*)`")
_EQUALS_INSIDE = re.compile(r"^(.*\))\s*(?:==|===)\s*(.+)$")


def call_examples(statement: str) -> list[dict[str, Any]]:
    """Each call with its result the statement writes out, in order; vague ones are left out.

    {"call": a_call(...), "expect": {"value": v} | {"raised": name}, "said": the brief's words}."""
    found: list[dict[str, Any]] = []
    for match in _TICKED.finditer(statement):
        inside = match.group(1)
        same = _EQUALS_INSIDE.match(inside)
        if same and (call := a_call(same.group(1))) is not None:
            ok, value = a_value(same.group(2))
            if ok:
                found.append({"call": call, "expect": {"value": value}, "said": f"`{inside}`"})
            continue
        call = a_call(inside)
        if call is None:
            continue
        rest = statement[match.end():]
        raised = _RAISES.match(rest)
        if raised:
            found.append({"call": call, "expect": {"raised": raised.group(1).rsplit(".", 1)[-1]},
                          "said": statement[match.start():match.end() + raised.end()]})
            continue
        verb = _A_RESULT.match(rest)
        if not verb:
            continue
        after = rest[verb.end():]
        ticked = re.match(r"`([^`\n]+)`", after)
        if ticked:
            ok, value = a_value(ticked.group(1))
            end = ticked.end()
        else:
            bare = _BARE.match(after)
            ok, value = a_value(bare.group(1)) if bare else (False, None)
            end = bare.end() if bare else 0
        if ok:
            found.append({"call": call, "expect": {"value": value},
                          "said": statement[match.start():match.end() + verb.end() + end]})
    return found


# --- a rule stated over a class, with members a naive implementation gets wrong ------------------------------------

#: The letters and digits a rule keeps.
_KEEPS = re.compile(r"\bletters (?:and|or) digits\b|\bletters (?:and|or) numbers\b|\balphanumerics?\b", re.I)
#: Everything else the rule names as one class.
_OTHERS = re.compile(
    r"\b(?:any|all|every|each)\s+other\s+characters?\b|\banything else\b|"
    r"\b(?:anything|any character|every character|characters?)\s+(?:that\s+(?:is|are)\s+)?not\s+(?:an?\s+)?"
    r"(?:letters?|alphanumeric)\b|\bnon[- ]?alphanumerics?\b", re.I)
#: What they become, and the separator: a hyphen, a dash or an underscore, named or quoted.
_BECOMES = re.compile(
    r"\b(?:turned|changed|converted|made)\s+into|\bbecomes?\b|\breplaced\s+(?:by|with)\b|\bturns?\s+into\b", re.I)
_SEPARATOR = re.compile(r"\b(?:a\s+single|one\s+single|a|one|single)\s+(?:(hyphen|dash|underscore)\b|`(-|_)`)", re.I)
#: Words that say a run of several becomes one.
_RUNS = re.compile(r"\bruns?\s+of\b|\bconsecutive\b|\bseveral\b|\brepeated\b", re.I)


def _separator_members(statement: str, separator: str) -> list[tuple[str, str]]:
    members = []
    if "underscore" not in statement.lower() or separator == "_":
        members.append(("a_b", f"a{separator}b"))  # an underscore is neither a letter nor a digit
    if not re.search(r"\b(?:dots?|periods?|full stops?|decimal)\b", statement, re.I):
        members.append(("v1.2", f"v1{separator}2"))  # punctuation between digits
    if _RUNS.search(statement):
        members.append(("a _ b", f"a{separator}b"))  # a run of several, one of them an underscore
    return members


def _separator_rule(statement: str) -> str | None:
    """The separator a statement says every character other than a letter or digit becomes; None if it says none."""
    if not (_KEEPS.search(statement) and _OTHERS.search(statement)):
        return None
    becomes = _BECOMES.search(statement)
    if not becomes:
        return None
    named = _SEPARATOR.search(statement, becomes.end())
    if not named or named.start() - becomes.end() > 20:
        return None
    word = (named.group(1) or named.group(2) or "").lower()
    return "_" if word in ("underscore", "_") else "-"


#: Rules stated over a class of inputs, each: (the rule's name, what it reads from a statement or None, the members
#: and what the rule gives each, from what it read). Small and obviously right, or not here: an accented letter is
#: left out, since whether a rule's "letters" are ASCII ones is the brief's to say.
CLASS_RULES: tuple[tuple[str, Callable[[str], str | None], Callable[[str, str], list[tuple[str, str]]]], ...] = (
    ("characters other than letters and digits become one separator", _separator_rule, _separator_members),
)


def class_members(statement: str, examples: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Calls a rule the statement states over a class gives a result for, tried beside its own example.

    Only for a function the statement shows taking one text and giving a text holding the separator."""
    tried: list[dict[str, Any]] = []
    for _, reads, members in CLASS_RULES:
        found = reads(statement)
        if found is None:
            continue
        for example in examples:
            call, value = example["call"], example["expect"].get("value")
            if len(call["args"]) != 1 or call["kwargs"] or not isinstance(call["args"][0], str) \
                    or not isinstance(value, str) or found not in value:
                continue
            for given, gives in members(statement, found):
                tried.append({"call": {**call, "args": [given]}, "expect": {"value": gives},
                              "said": _quoted(statement), "own": False})
            break
    return tried


# --- requests ------------------------------------------------------------------------------------------------------

_ROUTE = re.compile(r"`(GET|POST|PUT|PATCH|DELETE|HEAD)\s+(/[^`\s]*)`")
_A_PARAMETER = re.compile(r"[{:<*]")
_STATUS_VERB = re.compile(r"\b(?:answers|returns|responds|replies|gives)\b", re.I)
_STATUS = re.compile(r"\b([1-5]\d\d)\b")
_A_JSON_ARRAY = re.compile(r"\b(?:a|an)\s+(?:JSON\s+)?array\b", re.I)
_A_SHAPE = re.compile(r"`(\{[^`]*\})`")
_A_KEY = re.compile(r'"([A-Za-z_]\w*)"\s*:\s*([^,}]+)')
_TYPES = {"string": "string", "text": "string", "str": "string", "integer": "integer", "int": "integer",
          "number": "integer", "boolean": "boolean", "bool": "boolean"}


def _quoted(statement: str) -> str:
    text = statement.strip().rstrip(" .;")
    return text if len(text) <= MOST_QUOTED else text[:MOST_QUOTED - 3].rstrip() + "..."


def _shape_types(all_statements: Sequence[str]) -> dict[str, str]:
    """Each field's type the brief's shapes write as `<string>`, `<integer>` or `<boolean>`; a field two shapes type
    differently has none."""
    types: dict[str, str] = {}
    clashing: set[str] = set()
    for statement in all_statements:
        for shape in _A_SHAPE.findall(statement):
            for key, raw in _A_KEY.findall(shape):
                kind = _TYPES.get(raw.strip().strip("<>").strip().lower())
                if raw.strip().replace(" ", "") in ("true|false", "false|true"):
                    kind = "boolean"
                if kind is None:
                    continue
                if types.get(key, kind) != kind:
                    clashing.add(key)
                types[key] = kind
    return {k: v for k, v in types.items() if k not in clashing}


#: A plain value for each type a shape names.
_PLAIN = {"string": "Brief check", "integer": 1, "boolean": False}


def _body_of(statement: str, at: int, types: dict[str, str]) -> dict[str, Any] | None:
    """The body a route takes, from the shape written after it (`with {"title": ..., ...}`), each value the brief's
    own or a plain one of the type its shapes give; None when a field's type is unknown or there is none."""
    after = statement[at:at + 200]
    found = re.match(r"\s+with\s+`(\{[^`]*\})`", after)
    if not found:
        return None
    body: dict[str, Any] = {}
    for key, raw in _A_KEY.findall(found.group(1)):
        raw = raw.strip()
        ok, value = a_value(raw) if raw not in ("...", "…") else (False, None)
        if ok and value is not None:
            body[key] = value
            continue
        kind = _TYPES.get(raw.strip("<>").strip().lower())
        if raw.replace(" ", "") in ("true|false", "false|true"):
            kind = "boolean"
        kind = kind or types.get(key)
        if kind is None:
            return None
        body[key] = _PLAIN[kind]
    return body or None


_REFUSAL_FIELD_FIRST = re.compile(
    r"\b(?:an?|the|any)\s+`?(?P<field>[A-Za-z_]\w*)`?\s+(?:field\s+|value\s+)?that\s+is\s+"
    r"(?P<forms>(?:missing|empty|absent)(?:\s*(?:,|or)\s*(?:missing|empty|absent))*)\s+is\s+(?:refused|rejected)"
    r"(?P<rest>[^.]*)", re.I)
_REFUSAL_FORM_FIRST = re.compile(
    r"\b(?:an?|the|any)\s+(?P<forms>(?:missing|empty|absent)(?:\s*(?:,|or)\s*(?:missing|empty|absent))*)\s+"
    r"`?(?P<field>[A-Za-z_]\w*)`?(?:\s+or\s+`?(?P<field2>[A-Za-z_]\w*)`?)?\s+is\s+(?:refused|rejected)"
    r"(?P<rest>[^.]*)", re.I)
_NOTHING_STORED = re.compile(r"\bnothing\s+is\s+(?:stored|saved|created|kept|written)\b|\bstores\s+nothing\b|"
                             r"\b(?:is|are)\s+not\s+(?:stored|saved|created)\b", re.I)


def _signs_in(path: str) -> bool:
    from app.acceptance import interface_contract as ic

    return bool(ic._SIGNS_IN.search(path) or ic._SIGNS_UP.search(path))  # noqa: SLF001 - one reading of a sign-in


def _case(number: int, kind: str, method: str, path: str, what: str, **fields: Any) -> dict[str, Any]:
    return {"id": f"brief check {number}: {method} {path} {what}", "kind": kind, "method": method, "path": path,
            "what": what, "body": None, "field": "", "form": "", "expect": [], "array": False, "list": "",
            "said": "", "own": False, **fields}


def request_cases(brief: str) -> tuple[list[dict[str, Any]], list[tuple[str, str]]]:
    """(the requests the brief writes out with what it says comes back, each statement naming a route left and why)."""
    every = statements(brief)
    types = _shape_types(every)
    cases: list[dict[str, Any]] = []
    left: list[tuple[str, str]] = []
    creates: dict[str, tuple[dict[str, Any] | None, str]] = {}
    lists: set[str] = set()
    for statement in every:
        routes = list(_ROUTE.finditer(statement))
        if len(routes) != 1:
            if routes:
                left.append((_quoted(statement), "it names more than one route"))
            continue
        route = routes[0]
        method, path = route.group(1), route.group(2)
        if method == "GET" and not _A_PARAMETER.search(path) and _A_JSON_ARRAY.search(statement):
            lists.add(path.rstrip("/") or "/")
        if method == "POST" and not _A_PARAMETER.search(path) and not _signs_in(path):
            body = _body_of(statement, route.end(), types)
            creates.setdefault(path, (body, statement))
    for statement in every:
        routes = list(_ROUTE.finditer(statement))
        if len(routes) != 1:
            continue
        route = routes[0]
        method, path = route.group(1), route.group(2)
        after = statement[route.end():]
        verb = _STATUS_VERB.search(after)
        statuses = sorted({int(s) for s in _STATUS.findall(after[verb.start():])}) if verb else []
        if method == "GET" and not _A_PARAMETER.search(path) and statuses:
            cases.append(_case(len(cases) + 1, "status", method, path, "as the brief writes it", expect=statuses,
                               array=bool(_A_JSON_ARRAY.search(after)), said=_quoted(statement), own=True))
        elif method == "POST" and path in creates and statuses and creates[path][1] == statement:
            body = creates[path][0]
            from app.acceptance.round_trip_probe import free_text_fields

            texts = [k for k, v in (body or {}).items() if isinstance(v, str)]
            if body is None:
                left.append((_quoted(statement), "the body it takes has a field of no type the brief gives"))
            elif len(free_text_fields(body)) < len(texts):
                left.append((_quoted(statement), "a field of its body is not free text, so no plain value is sure"))
            else:
                cases.append(_case(len(cases) + 1, "create", method, path, "with a plain body", body=body,
                                   expect=[s for s in statuses if 200 <= s < 300] or statuses,
                                   said=_quoted(statement)))
        elif _A_PARAMETER.search(path):
            left.append((_quoted(statement), "its route takes a value the brief does not write out"))
    for statement in every:
        for rule in (*_REFUSAL_FIELD_FIRST.finditer(statement), *_REFUSAL_FORM_FIRST.finditer(statement)):
            fields = [rule.group("field")] + ([rule.groupdict().get("field2")] if rule.groupdict().get("field2") else [])
            forms = [f for f in ("missing", "empty") if re.search(rf"\b{f}\b", rule.group("forms"), re.I)
                     or (f == "missing" and re.search(r"\babsent\b", rule.group("forms"), re.I))]
            rest = rule.group("rest")
            statuses = sorted({int(s) for s in _STATUS.findall(rest)})
            said = _quoted(rule.group(0))
            own_routes = [r.group(2) for r in _ROUTE.finditer(statement) if r.group(1) == "POST" and r.group(2) in creates]
            for field in fields:
                holding = [p for p in (own_routes or creates) if (creates[p][0] or {}).get(field) is not None]
                if len(holding) != 1:
                    left.append((said, f"no one create the brief writes out takes `{field}`"))
                    continue
                path = holding[0]
                listed = path.rstrip("/") if _NOTHING_STORED.search(rest) and path.rstrip("/") in lists else ""
                for form in forms:
                    cases.append(_case(len(cases) + 1, "refusal", "POST", path, f"with `{field}` {form}",
                                       body=creates[path][0], field=field, form=form, expect=statuses, list=listed,
                                       said=said))
    return cases[:MOST_CASES], left


_PYTEST_TAIL = '''

BRIEF_CASES = json.loads(%r)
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


def _listed(base_url, path, extra):
    status, raw = _ask(base_url, "GET", path, None, extra, False)
    found = _json(raw) if 200 <= status < 300 else None
    if isinstance(found, dict):
        found = next((v for v in found.values() if isinstance(v, list)), None)
    return sorted(json.dumps(item, sort_keys=True) for item in found) if isinstance(found, list) else None


def _unique(body):
    tag = uuid.uuid4().hex[:6]
    return {k: (v + " " + tag if isinstance(v, str) else v) for k, v in (body or {}).items()}


def _said(raw):
    return " ".join((raw or b"").decode("utf-8", "replace")[:200].split())


def _expected(status, expect):
    return status in expect if expect else 400 <= status < 500


@pytest.mark.parametrize("case", BRIEF_CASES, ids=[case["id"] for case in BRIEF_CASES])
def test_brief(case, base_url):
    extra = _signed_in(base_url)
    found = None
    if case["kind"] == "status":
        status, raw = _ask(base_url, case["method"], case["path"], None, extra, False)
        if status in (401, 403) and status not in case["expect"]:
            pytest.skip(%r)
        if status not in case["expect"]:
            found = {"status": status, "said": _said(raw)}
        elif case["array"] and not isinstance(_json(raw), list):
            found = {"status": status, "said": _said(raw), "not_array": True}
    elif case["kind"] == "create":
        status, raw = _ask(base_url, "POST", case["path"], _unique(case["body"]), extra, True)
        if status in (401, 403) and status not in case["expect"]:
            pytest.skip(%r)
        if status not in case["expect"]:
            found = {"status": status, "said": _said(raw)}
    else:
        plain, _ = _ask(base_url, "POST", case["path"], _unique(case["body"]), extra, True)
        if plain in (401, 403):
            pytest.skip(%r)
        if not 200 <= plain < 300:
            pytest.skip(%r)
        before = _listed(base_url, case["list"], extra) if case["list"] else None
        sent = _unique(case["body"])
        if case["form"] == "missing":
            sent.pop(case["field"], None)
        else:
            sent[case["field"]] = ""
        status, raw = _ask(base_url, "POST", case["path"], sent, extra, True)
        if not _expected(status, case["expect"]):
            found = {"status": status, "said": _said(raw)}
        elif before is not None:
            after = _listed(base_url, case["list"], extra)
            if after is not None and after != before:
                found = {"status": status, "said": "", "stored": True, "before": len(before), "after": len(after)}
    if found is not None and found.get("status") == 0:
        found["error"] = _NO_ANSWER["error"]
    assert found is None, MARKER + " " + json.dumps(found)
'''


def pytest_brief_checks(cases: list[dict[str, Any]], plan: dict[str, Any] | None = None) -> str:
    """A pytest module with one test per case, using the contract probe's own calls and sign-in."""
    from app.acceptance import interface_contract as ic

    head = ic._PYTEST_PROBE.split("@pytest.mark.parametrize", 1)[0]  # noqa: SLF001 - its calls and its sign-in
    head = head % (json.dumps([]), json.dumps(plan), json.dumps(list(ic._TOKEN_KEYS)))  # noqa: SLF001
    return head + _PYTEST_TAIL % (json.dumps(cases), MARKER, SIGNED_IN_FIRST, SIGNED_IN_FIRST, SIGNED_IN_FIRST,
                                  PLAIN_BODY_REFUSED)


_JS_HELPERS = """
const BRIEF_CHECK = %s;
function parsed(text) { try { return JSON.parse(text); } catch { return null; } }
async function ask(request, method, path, body, headers, hasBody) {
  const options = { method, headers: { ...headers }, failOnStatusCode: false };
  if (hasBody) {
    options.headers['content-type'] = 'application/json';
    options.data = Buffer.from(JSON.stringify(body));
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
function unique(body) {
  const tag = Math.random().toString(16).slice(2, 8);
  return Object.fromEntries(Object.entries(body || {}).map(([k, v]) => [k, typeof v === 'string' ? `${v} ${tag}` : v]));
}
function said(text) { return text.slice(0, 200).replace(/\\s+/g, ' ').trim(); }
function expected(status, expect) { return expect.length ? expect.includes(status) : status >= 400 && status < 500; }
"""

_JS_TEST = """test(%s, async ({ request }) => {
  const c = %s;
  const headers = typeof signedIn === 'function' ? await signedIn(request) : {};
  let found = null;
  if (c.kind === 'status') {
    const got = await ask(request, c.method, c.path, null, headers, false);
    test.skip([401, 403].includes(got.status) && !c.expect.includes(got.status), %s);
    if (!c.expect.includes(got.status)) found = { status: got.status, said: said(got.text), error: got.error };
    else if (c.array && !Array.isArray(parsed(got.text))) found = { status: got.status, said: said(got.text), not_array: true };
  } else if (c.kind === 'create') {
    const got = await ask(request, 'POST', c.path, unique(c.body), headers, true);
    test.skip([401, 403].includes(got.status) && !c.expect.includes(got.status), %s);
    if (!c.expect.includes(got.status)) found = { status: got.status, said: said(got.text), error: got.error };
  } else {
    const plain = await ask(request, 'POST', c.path, unique(c.body), headers, true);
    test.skip([401, 403].includes(plain.status), %s);
    test.skip(plain.status < 200 || plain.status >= 300, %s);
    const before = c.list ? await listed(request, c.list, headers) : null;
    const sent = unique(c.body);
    if (c.form === 'missing') delete sent[c.field]; else sent[c.field] = '';
    const got = await ask(request, 'POST', c.path, sent, headers, true);
    if (!expected(got.status, c.expect)) {
      found = { status: got.status, said: said(got.text), error: got.error };
    } else if (before !== null) {
      const after = await listed(request, c.list, headers);
      if (after !== null && JSON.stringify(after) !== JSON.stringify(before)) {
        found = { status: got.status, said: '', stored: true, before: before.length, after: after.length };
      }
    }
  }
  if (found) throw new Error(BRIEF_CHECK + ' ' + JSON.stringify(found));
});
"""


def playwright_brief_checks(cases: list[dict[str, Any]], plan: dict[str, Any] | None = None) -> str:
    """A Playwright spec with one test per case, signed in as the contract's other body probes are."""
    from app.acceptance import interface_contract as ic

    js = ic._js  # noqa: SLF001
    head = "import { test, expect } from '@playwright/test';\n"
    tests = [_JS_TEST % (js(case["id"]), json.dumps(case), js(SIGNED_IN_FIRST), js(SIGNED_IN_FIRST),
                         js(SIGNED_IN_FIRST), js(PLAIN_BODY_REFUSED)) for case in cases]
    return ic._with_sign_in_js(head + _JS_HELPERS % js(MARKER) + "\n" + "\n".join(tests), plan)  # noqa: SLF001


#: The spec or module each probe runner compiles the cases into.
RUNNERS = {"playwright": playwright_brief_checks, "pytest": pytest_brief_checks}


def what_the_test_found(test: Any) -> dict[str, Any] | None:
    """The finding a failed test threw after `MARKER`, or None when it threw none."""
    text = str(getattr(test, "message", "") or "")
    at = text.find(MARKER)
    if at < 0:
        return None
    try:
        found, _ = json.JSONDecoder().raw_decode(text[at + len(MARKER):].lstrip())
    except ValueError:
        return None
    return found if isinstance(found, dict) else None


def the_case_of(test: Any, cases: list[dict[str, Any]]) -> dict[str, Any] | None:
    number = _CASE_NUMBER.search(str(getattr(test, "name", "") or ""))
    return cases[int(number.group(1)) - 1] if number and 0 < int(number.group(1)) <= len(cases) else None


def _answer(found: dict[str, Any]) -> str:
    from app.acceptance import what_went_wrong
    from app.tools.untrusted_text import defanged

    status = int(found.get("status") or 0)
    said = defanged(what_went_wrong.the_page_in_words(str(found.get("said") or "")), MOST_ANSWER)
    # The error a request that got no answer failed with (LF.2072): a refused connection is not a silent route.
    failed = defanged(" ".join(str(found.get("error") or "").split()), MOST_ANSWER) if status == 0 else ""
    return (("nothing" + (f" (the request failed: {failed})" if failed else "")) if status == 0 else str(status)) + (
        f" (`{said}`)" if said else "")


def request_finding(case: dict[str, Any], found: dict[str, Any]) -> str:
    """The gap for one request the product answered otherwise than the brief says."""
    asked = f"`{case['method']} {case['path']}`"
    if found.get("stored"):
        what = (f"{found.get('status')} to {asked} with `{case['field']}` {case['form']}, yet `GET {case['list']}` then "
                + (f"listed {found.get('after')} records where it listed {found.get('before')}"
                   if found.get("after") != found.get("before") else "listed its records with different content"))
    elif found.get("not_array"):
        what = f"{asked} with {_answer(found)}, not a JSON array"
    elif case["kind"] == "refusal":
        what = f"{_answer(found)} to {asked} with `{case['field']}` {case['form']}"
    elif case["kind"] == "create":
        what = f"{_answer(found)} to {asked} with a plain body filled from the brief's shape"
    else:
        what = f"{asked} with {_answer(found)}"
    return f"{BRIEF_CHECK if case.get('own') else BRIEF_CHECK_NOTED}{case['said']}; the product answered {what}."


# --- calls ---------------------------------------------------------------------------------------------------------


def call_checks(brief: str, package: str = "") -> list[dict[str, Any]]:
    """The calls the brief writes out with their results, then the class members a rule beside one gives.

    A call through a name other than `package` (`other.slugify(...)`) is left out."""
    checks: list[dict[str, Any]] = []
    for statement in statements(brief):
        examples = [e for e in call_examples(statement) if not e["call"]["on"] or not package
                    or e["call"]["on"] == package]
        checks += [{**e, "own": True} for e in examples]
        checks += class_members(statement, examples)
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for check in checks:
        key = json.dumps([check["call"]["name"], check["call"]["args"], check["call"]["kwargs"]], sort_keys=True)
        if key not in seen:
            seen.add(key)
            unique.append(check)
    return unique[:MOST_CALLS]


def _shown(call: dict[str, Any]) -> str:
    parts = [json.dumps(a, ensure_ascii=False) for a in call["args"]]
    parts += [f"{k}={json.dumps(v, ensure_ascii=False)}" for k, v in call["kwargs"].items()]
    return f"{call['name']}({', '.join(parts)})"


def _the_same(got: Any, want: Any) -> bool:
    if isinstance(want, bool) or isinstance(got, bool):
        return type(got) is type(want) and got == want
    if isinstance(want, (int, float)) and isinstance(got, (int, float)):
        return got == want
    if isinstance(want, list) and isinstance(got, list):
        return len(got) == len(want) and all(_the_same(g, w) for g, w in zip(got, want))
    if isinstance(want, dict) and isinstance(got, dict):
        return got.keys() == want.keys() and all(_the_same(got[k], want[k]) for k in want)
    return type(got) is type(want) and got == want


def call_finding(check: dict[str, Any], got: dict[str, Any]) -> str | None:
    """The gap for one call answered otherwise than the brief says; None when it answered as said or cannot be read."""
    from app.tools.untrusted_text import defanged

    want = check["expect"]
    if "raised" in want:
        if want["raised"] in (got.get("raised") or []):
            return None
        what = (f"`{_shown(check['call'])}` raised `{(got.get('raised') or ['?'])[0]}`" if got.get("raised")
                else f"`{_shown(check['call'])}` with " + (
                    f"`{defanged(json.dumps(got['value'], ensure_ascii=False), MOST_ANSWER)}`" if "value" in got
                    else "a value"))
        return f"{BRIEF_CHECK if check['own'] else BRIEF_CHECK_NOTED}{check['said']}; the product answered {what}."
    if "value" in got and _the_same(got["value"], want["value"]):
        return None
    if "value" in got:
        what = f"`{defanged(json.dumps(got['value'], ensure_ascii=False), MOST_ANSWER)}`"
    elif got.get("raised"):
        what = f"by raising `{got['raised'][0]}`"
    else:
        return None  # a value the call program cannot print as JSON: not compared
    if check["own"]:
        return f"{BRIEF_CHECK}{check['said']}; the product answered {what}."
    expected = json.dumps(want["value"], ensure_ascii=False)
    return (f"{BRIEF_CHECK_NOTED}{check['said']}; tried `{_shown(check['call'])}`, the product answered {what} where "
            f"the rule gives `{expected}`.")


CallRunner = Callable[[list[str], str], dict[str, Any]]


def _the_call_program(language: str, package: str, checks: list[dict[str, Any]]) -> list[str] | None:
    from app.stacks.languages import Gap, language as row_of

    row = row_of(language)
    program = getattr(row, "calls_a_function", None) if row else None
    if not program or isinstance(program, Gap):
        return None
    calls = json.dumps([[c["call"]["name"], c["call"]["args"], c["call"]["kwargs"]] for c in checks])
    return [part.replace("{{package}}", package).replace("{{calls}}", calls) for part in program]


def what_the_calls_answer(outcome: dict[str, Any], count: int) -> list[dict[str, Any]] | None:
    """Each call's answer as the call program printed it ({"value"}, {"raised": [names]} or {"other"}); None when it
    printed none (the package did not import, or the program did not run)."""
    printed = str((outcome or {}).get("stdout") or "")
    at = printed.rfind(CALLS_PRINTED)
    if at < 0:
        return None
    try:
        found = json.loads(printed[at + len(CALLS_PRINTED):].splitlines()[0])
    except (ValueError, IndexError):
        return None
    return found if isinstance(found, list) and len(found) == count else None


def _calls_tried(root: Path, project: str, pack: Any, record: dict[str, Any], brief: str,
                 call_runner: CallRunner | None) -> tuple[list[str], dict[str, Any]]:
    package = str(record.get("package") or "")
    checks = call_checks(brief, package)
    coverage: dict[str, Any] = {"calls": len(checks)}
    argv = _the_call_program(str(getattr(pack, "language", "")), package, checks) if checks and package else None
    if argv is None:
        if checks:
            coverage["skipped"] = "no program calls a function by name in this language, or no package is known"
        return [], coverage
    if call_runner is None:
        from app.acceptance import start_output

        def call_runner(command: list[str], folder: str) -> dict[str, Any]:
            return start_output._execute(root, command, folder, {})  # noqa: SLF001 - the way of use's own runner
    answers = what_the_calls_answer(call_runner(argv, project), len(checks))
    if answers is None:
        coverage["skipped"] = "the call program printed no answers"
        return [], coverage
    found = [(check, gap) for check, got in zip(checks, answers)
             if isinstance(got, dict) and (gap := call_finding(check, got))]
    # A function whose own example the brief contradicts is named once, by that example: its class members add nothing.
    contradicted = {check["call"]["name"] for check, _ in found if check["own"]}
    gaps = [gap for check, gap in found if check["own"] or check["call"]["name"] not in contradicted]
    coverage["found"] = len(gaps)
    return _grouped(gaps), coverage


def _grouped(gaps: list[str]) -> list[str]:
    """One gap per brief statement: a rule tried with several members is one note naming each."""
    out: list[str] = []
    by_said: dict[str, int] = {}
    for gap in gaps:
        if not gap.startswith(BRIEF_CHECK_NOTED) or "; tried " not in gap:
            out.append(gap)
            continue
        said, tried = gap.split("; tried ", 1)
        if said in by_said:
            out[by_said[said]] = out[by_said[said]].rstrip(".") + "; tried " + tried
        else:
            by_said[said] = len(out)
            out.append(gap)
    return out


def _requests_tried(root: Path, project: str, pack: Any, brief: str, runner: Any) -> tuple[list[str], dict[str, Any]]:
    from app.acceptance import interface_contract as ic
    from app.acceptance import suite

    cases, left = request_cases(brief)
    coverage: dict[str, Any] = {"requests": len(cases), "left": [{"said": s, "reason": r} for s, r in left[:10]]}
    name = str(getattr(pack, "probe_runner", "") or "")
    probe = ic.PROBE_RUNNERS.get(name)
    if not cases or probe is None or name not in RUNNERS:
        return [], coverage
    lines = ic.the_locked_contract(root)[:ic.MOST_CHECKS]
    plan = ic.sign_in_plan(lines, ic.bodies_for_the_probes(root))
    run = runner or suite._sandbox_runner(root)  # noqa: SLF001 - the suite's own runner
    compiled = {**probe, "brief_checks": partial(RUNNERS[name], plan=plan)}
    report = ic._the_probe_s_report(root / project, project, compiled, cases, run, "brief_checks")  # noqa: SLF001
    if report is None or not report.found:
        coverage["skipped"] = "the probe's runner wrote no report"
        return [], coverage
    from app.acceptance import what_went_wrong

    gaps: list[str] = []
    unsent: list[str] = []
    for test in report.tests:
        case = the_case_of(test, cases)
        if case is not None and getattr(test, "outcome", "") == "failed" and (found := what_the_test_found(test)):
            # A request that never left the probe - it had no address for the product - says nothing of the product
            # (LF.2072: "the product answered `GET /api/...` with nothing" blocked a release the probe never reached).
            if not int(found.get("status") or 0) and what_went_wrong.never_sent(str(found.get("error") or "")):
                unsent.append(str(found.get("error")))
                continue
            gaps.append(request_finding(case, found))
    coverage.update(tried=sum(1 for t in report.tests if getattr(t, "outcome", "") in ("passed", "failed")),
                    found=len(gaps))
    if unsent:
        coverage.update(never_sent=len(unsent), never_sent_because=unsent[0][:200])
        logger.warning("The brief checks never reached the product: %d request(s) were not sent (%s)", len(unsent),
                       unsent[0][:200])
    return list(dict.fromkeys(gaps)), coverage


def what_the_brief_checks_find(repo_root: str | Path, brief: str | None = None, *, runner: Any = None,
                               call_runner: CallRunner | None = None) -> list[str]:
    """A gap for each behaviour the brief writes out that the delivered product answers otherwise; [] when none or
    nothing could be tried. `brief` None reads the brief the probes kept. Never raises."""
    try:
        from app.acceptance import interface_contract as ic
        from app.acceptance import probe_coverage, suite
        from app.stacks import contract

        root = Path(repo_root)
        text = brief if brief else ic.the_brief_kept(root)
        if not text:
            return []
        found = contract.the_pack(root)
        if found is None:
            return []
        pack, record = found[0], found[1] or {}
        where = suite.location(root)
        project = str(record.get("project") or (where[0] if where else "") or "")
    except Exception:  # noqa: BLE001 - a check that cannot begin says nothing
        logger.debug("Could not begin the brief checks", exc_info=True)
        return []
    gaps: list[str] = []
    coverage: dict[str, Any] = {}
    try:
        if str(getattr(pack, "kind", "")) == "library":
            got, coverage = _calls_tried(root, project, pack, record, text, call_runner)
        else:
            got, coverage = _requests_tried(root, project, pack, text, runner)
        gaps += got
    except Exception:  # noqa: BLE001
        logger.debug("Could not try the brief's examples", exc_info=True)
    try:
        probe_coverage.write(root, "brief_checks", coverage)
    except Exception:  # noqa: BLE001
        logger.debug("Could not record the brief checks' coverage", exc_info=True)
    if gaps:
        logger.warning("At release the brief checks find %d gap(s)", len(gaps))
    return gaps


__all__ = [
    "BRIEF_CHECK", "BRIEF_CHECK_NOTED", "CALLS_PRINTED", "CLASS_RULES", "MARKER", "RUNNERS", "a_call", "a_value",
    "call_checks", "call_examples", "call_finding", "class_members", "playwright_brief_checks", "pytest_brief_checks",
    "request_cases", "request_finding", "statements", "the_case_of", "what_the_brief_checks_find",
    "what_the_calls_answer", "what_the_test_found",
]
