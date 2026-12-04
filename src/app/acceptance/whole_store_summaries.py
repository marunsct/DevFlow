"""Python tests that hold a summary of the whole store to exact values, on a service every test writes to (LF.2068).

Measured on one service run: a summary route answered one total per category for every record stored. Locked tests
created two or three records and asserted the summary held exactly their sums - `set(totals.keys()) == {"games"}`
("no other categories"), `totals == {}` after deleting their own record, `totals["books"] == 50.0` on a category
every other test also wrote - while the suite started the service once for all its tests. No product could pass them:
the dispute called six wrong, three went past its cap, two criteria shipped deferred and fix rounds ran for an hour
against a right product. The list-count checks read none of it: they follow a length (`len(x) == n`, `x == []`) of a
list read from a route other tests write to, and a summary is an object read from a route nobody writes.

Named here, on a shared-service suite, an assertion on a summary route (a read of a route no test writes, not narrowed
by a query, an id or a value of the test's own) of:

- an entry at a key another test also writes (`totals["books"] == 50.0`, `.get("food", 0) == 0`,
  `pytest.approx(...)`, `abs(totals["x"] - 5.0) < 0.01`, or `"books" not in totals`);
- a figure over every record (`stats["total"] == 3`, a key named as a total, count or sum, keyed by no value of a
  record);
- the whole summary, on a route keyed by values records carry (`totals == {}`, `== {"games": 30.0}`,
  `set(totals.keys()) == {...}`, `sorted(totals) == [...]`, `len(totals) == 2`).

Left alone: a test that removes every record first (a loop deleting each record of a read, a clearing call, a fixture
that does it), keys only it writes (a unique category), a summary read before its first write (compared before and
after), anything not a literal expected value, a test scoped to a signed-in user, and a suite on a service of its own.

Once results are known, a passing test is never named. Once the product answers (the suite is locked, or anything
passed), a failing test is named only on evidence that other tests' records broke it: an entry or figure larger than
expected, or a key in the failure that another test writes and this one does not.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

#: The most tests named at once.
MOST_FINDINGS = 20
#: A key that names a figure over records: `total`, `count`, `sum`, `grand_total`, `total_amount`, `note_count`,
#: `number_of_notes`, `totalAmount`, `noteCount`.
_A_TOTAL_KEY = re.compile(
    r"(?:[Tt]otal|[Cc]ount|[Ss]um|[Bb]alance|grand_?[Tt]otal)|(?:total|count|sum)_[a-z0-9_]+|[a-z0-9_]+_(?:total|count|sum)"
    r"|number_of_[a-z0-9_]+|(?:total|count|sum)[A-Z]\w*|[a-z]\w*(?:Total|Count|Sum)")
#: A string on one line, quotes kept, and what it holds.
_A_STRING = re.compile(r"""(?P<prefix>[rRbBuUfF]{0,2})(?P<q>["'])(?P<text>(?:\\.|(?!(?P=q))[^\\\n])*)(?P=q)""")
#: A string spanning lines, or a docstring.
_A_LONG_STRING = re.compile(r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'')
_A_NUMBER = r"-?\d+(?:\.\d+)?"
#: One step into an object: `["k"]`, `[0]`, `.get("k")`, `.get("k", 0)`.
_A_STEP = re.compile(r"""\[\s*(?:(?P<q>["'])(?P<key>[^"'\n]*)(?P=q)|(?P<at>-?\d+))\s*\]"""
                     r"""|\.get\(\s*(?P<q2>["'])(?P<key2>[^"'\n]*)(?P=q2)\s*(?:,[^()\n]*)?\)""")
#: An expression a summary is read through: a name, `resp.json()`, or a read of a route with `.json()`, then its steps.
_A_BASE = re.compile(
    r"(?P<base>(?:await\s+)?[\w.]+\.get\(\s*(?:[\w.]+\s*\+\s*)?f?[\"'][^\"'\n]*[\"'][^()\n]*\)\s*\.json\(\)"
    r"|[A-Za-z_]\w*(?:\.json\(\))?)"
    r"(?P<steps>(?:\[\s*(?:[\"'][^\"'\n]*[\"']|-?\d+)\s*\]|\.get\(\s*[\"'][^\"'\n]*[\"']\s*(?:,[^()\n]*)?\))*)")
#: What a whole summary is compared through: `set(x)`, `set(x.keys())`, `sorted(x)`, `list(x.keys())`, `len(x)`, `x.keys()`.
_A_WRAPPER = re.compile(r"^(?P<wrap>set|sorted|list|len|dict|frozenset)\((?P<inner>.+)\)$")
_KEYS = re.compile(r"\.keys\(\)$")
#: A literal expected value: a number, `pytest.approx(n)`.
_A_NUMBER_EXPECTED = re.compile(rf"^(?:(?P<n>{_A_NUMBER})|(?:pytest\.)?approx\(\s*(?P<a>{_A_NUMBER})\s*(?:,[^()]*)?\))$")
#: A collection written out: `{}`, `{"a": 1.0}`, `{"a", "b"}`, `["a", "b"]`, `[]`.
_A_COLLECTION = re.compile(r"^[\[{].*[\]}]$", re.S)
#: `abs(x - 5.0) < 0.01`, `abs(5.0 - x) <= 1e-6`.
_AN_ABS = re.compile(rf"^abs\(\s*(?:(?P<e>.+?)\s*-\s*(?P<n>{_A_NUMBER})|(?P<n2>{_A_NUMBER})\s*-\s*(?P<e2>.+?))\s*\)\s*<=?\s*[\d.e-]+$")
#: `"k" not in x`, `"k" not in x.keys()`.
_NOT_IN = re.compile(r"""^(?P<q>["'])(?P<key>[^"'\n]+)(?P=q)\s+not\s+in\s+(?P<e>.+)$""")
#: pytest's words for a failed equality of numbers, `assert 199.5 == 50.0`, or of `approx`, and for an `abs` difference.
_COMPARED = re.compile(rf"\bassert ({_A_NUMBER}) == ({_A_NUMBER})\b")
_OBTAINED = re.compile(rf"Obtained:\s*({_A_NUMBER})\s*\n\s*E?\s*Expected:\s*({_A_NUMBER})")
_ABS_SHOWN = re.compile(rf"abs\(\(?\s*({_A_NUMBER})\s*-\s*({_A_NUMBER})\s*\)?\)")
#: A read of a route: `httpx.get(f"{base_url}/totals")`, `await client.get("/totals", timeout=5)`.
_A_READ_CALL = re.compile(r"(?:await\s+)?[\w.]+\.get\(\s*(?:[\w.]+\s*\+\s*)?f?[\"'][^\"'\n]*[\"'][^()\n]*\)")
#: What leaves a number as it is for an exact comparison: `round(x, 2)`, `float(x)`.
_A_ROUNDING = re.compile(r"^(?:round\((?P<r>.+?)\s*(?:,\s*\d+)?\)|(?:float|int|Decimal)\((?P<f>.+)\))$")
#: A quoted value in a failure: `'books'`.
_QUOTED_IN_A_FAILURE = re.compile(r"'((?:\\.|[^'\\\n])*)'")


def _blank_strings(text: str) -> str:
    """The text with what each string holds blanked, every position kept."""
    return _A_STRING.sub(lambda s: s.group(0)[: len(s.group("prefix")) + 1] + " " * len(s.group("text")) + s.group("q"),
                         text)


def _without_long_strings(text: str) -> str:
    return _A_LONG_STRING.sub(lambda s: "\n" * s.group(0).count("\n"), text)


def _top_level_split(text: str, sep: str) -> list[str]:
    """`text` split at `sep` outside brackets and strings."""
    blanked = _blank_strings(text)
    parts, depth, start, at = [], 0, 0, 0
    while at < len(blanked):
        char = blanked[at]
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif depth == 0 and blanked.startswith(sep, at):
            parts.append(text[start:at])
            start = at + len(sep)
            at += len(sep)
            continue
        at += 1
    parts.append(text[start:])
    return parts


def _assertions(body: str) -> list[tuple[int, str]]:
    """(offset, expression) of each `assert` of a block, joined over its lines, without its message or comment."""
    found = []
    blanked = _blank_strings(body)
    for mark in re.finditer(r"^[ \t]*assert\b[ \t]*", body, re.M):
        end, depth = mark.end(), 0
        while end < len(body):
            char = blanked[end]
            if char in "([{":
                depth += 1
            elif char in ")]}":
                depth -= 1
            elif char == "#" and depth == 0:
                break
            elif char == "\n" and depth <= 0:
                break
            end += 1
        statement = body[mark.end():end]
        expression = _top_level_split(statement, ",")[0]
        found.append((mark.start(), " ".join(expression.split())))
    return found


def _steps(text: str) -> list[str | int]:
    """The keys (str) and positions (int) of `["k"][0].get("j")`."""
    return [int(m.group("at")) if m.group("at") is not None else (m.group("key") if m.group("q") else m.group("key2"))
            for m in _A_STEP.finditer(text)]


def _keys_of(collection: str) -> set[str]:
    """The string keys a written-out dict names, or the members of a set or list: `{"a": "x"}` -> {"a"}."""
    strings = [m for m in _A_STRING.finditer(collection) if not m.group("prefix").lower().startswith("f")]
    keys = [m for m in strings if collection[m.end():].lstrip().startswith(":")]
    return {m.group("text") for m in (keys or strings)}


def findings(repo_root: str | Path, result: Any = None) -> list[str]:
    """Each test that holds a summary of the whole shared store to exact values; see the module. Never raises."""
    try:
        return _findings(repo_root, result)
    except Exception:  # noqa: BLE001 - a check that cannot read the suite names nothing
        import logging

        logging.getLogger(__name__).debug("Could not read the suite for whole-store summaries", exc_info=True)
        return []


def _findings(repo_root: str | Path, result: Any) -> list[str]:
    from app.acceptance import suite  # noqa: PLC0415 - suite imports this module
    from app.acceptance.requests import _A_SHARED_SERVICE  # noqa: PLC0415 - requests imports suite
    from app.stacks import contract  # noqa: PLC0415

    found = contract.the_pack(repo_root)
    if found is None or getattr(found[0], "kind", "") not in _A_SHARED_SERVICE:
        return []
    root = Path(repo_root)
    files: dict[Path, dict[str, str]] = {}
    texts: dict[Path, str] = {}
    for path in suite.suite_files(repo_root):
        if path.suffix.lower() != ".py":
            continue
        try:
            raw = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        # Comments blanked to their line ends, docstrings to their line breaks: line numbers stay those of the file.
        text = _without_long_strings(re.sub(r"^[ \t]*#.*$", "", raw, flags=re.M))
        files[path], texts[path] = suite._python_defs(text), text
    helpers = {name: body for defs in files.values() for name, body in defs.items() if not name.startswith("test")}
    by_helper: dict[str, set[str]] = {}

    def writes(block: str, seen: frozenset[str] = frozenset()) -> set[str]:
        routes = {m.group(1).rstrip("/") or "/" for m in suite._A_PYTHON_WRITE.finditer(block)}
        for name, helper in helpers.items():
            if name not in seen and re.search(rf"(?<![.\w]){re.escape(name)}\s*\(", block):
                if name not in by_helper:
                    by_helper[name] = writes(helper, seen | {name})
                routes |= by_helper[name]
        return routes

    def first_write(block: str) -> int | None:
        at = [m.start() for m in suite._A_PYTHON_WRITE.finditer(block)]
        at += [m.start() for name in helpers if writes(helpers[name], frozenset({name}))
               for m in re.finditer(rf"(?<![.\w]){re.escape(name)}\s*\(", block)]
        return min(at) if at else None

    def signature_left_out(block: str) -> str:
        """The block with its decorators and `def` line blanked, every position kept: a name says nothing it does."""
        return re.sub(r"\A(?:[ \t]*@[^\n]*\n)*[^\n]*\bdef[ \t]+\w+[^\n]*\n?",
                      lambda m: re.sub(r"[^\n]", " ", m.group(0)), block, count=1)

    def values_written(block: str) -> set[str]:
        """The values a block writes: every plain string outside its assertions that is no key, path or address."""
        lines = [line for line in signature_left_out(block).splitlines() if not re.match(r"[ \t]*assert\b", line)]
        values = set()
        for line in lines:
            for m in _A_STRING.finditer(line):
                value, after, before = m.group("text"), line[m.end():].lstrip(), line[:m.start()].rstrip()
                if (m.group("prefix").lower().startswith("f") or not value.strip() or value.startswith(("/", "http"))
                        or after.startswith((":", "]")) or before.endswith(("[", ".get(")) or "{" in value):
                    continue
                values.add(value)
        for name, helper in helpers.items():
            if re.search(rf"(?<![.\w]){re.escape(name)}\s*\(", block) and writes(helper, frozenset({name})):
                values |= {m.group(2) for m in re.finditer(r"""["'][\w -]+["']\s*:\s*(["'])([^"'\n{}]+)\1""", helper)}
        return values

    def clears(block: str, seen: frozenset[str] = frozenset()) -> bool:
        """Whether a block removes every record: a clearing call, a loop deleting each record of a read, or a call to a
        helper that does either (`_delete_all_records(base_url)`, measured on a stored suite)."""
        if re.search(suite._A_CLEARING_CALL, block, re.I) or re.search(r"\b\w*(?:delete|remove)_all\w*\s*\(", block, re.I):
            return True
        if any(name not in seen and re.search(rf"(?<![.\w]){re.escape(name)}\s*\(", block)
               and clears(helper, seen | {name}) for name, helper in helpers.items()):
            return True
        for loop in re.finditer(r"\bfor\s+[\w, ()]+?\s+in\s+(?P<it>[^\n]+?):[ \t]*\n[^\n]*\.delete\s*\(", block):
            listed = loop.group("it")
            if ".json()" in listed or re.search(r"\.get\(", listed):
                return True
            bound = re.match(r"\s*([A-Za-z_]\w*)\s*$", listed)
            binding = bound and list(re.finditer(rf"(?m)^[ \t]*{bound.group(1)}[ \t]*=(?!=)[ \t]*([^\n]+)",
                                                 block[:loop.start()]))
            if binding and (".json()" in binding[-1].group(1) or re.search(r"\.get\(", binding[-1].group(1))):
                return True
        return False

    def read_route(expression: str) -> str | None:
        """The route a read with `.json()` names, unnarrowed; None otherwise."""
        chained = suite._A_PYTHON_READ.fullmatch(f"_ = {expression.removeprefix('await ').strip()}")
        return (chained.group(2).rstrip("/") or "/") if chained is not None and chained.group("json") else None

    def resolve(block: str, base: str, at: int, depth: int = 0) -> tuple[str, list[str | int]] | None:
        """(the route, the steps into what it answered) that `base` holds at `at`; None when it holds anything else."""
        if depth > 4:
            return None
        if "(" in base and ".get(" in base:
            route = read_route(base)
            return (route, []) if route else None
        name = base.removesuffix(".json()")
        before = _blank_strings(block[:at])
        bindings = list(re.finditer(rf"(?m)^[ \t]*{re.escape(name)}[ \t]*(?::[^=\n]+)?=(?!=)[ \t]*(?P<value>[^\n]*)$",
                                    before))
        if not bindings:
            return None
        value = block[bindings[-1].start("value"):bindings[-1].end("value")].strip()
        if base.endswith(".json()"):
            read = suite._A_PYTHON_READ.fullmatch(f"{name} = {value}")
            return (read.group(2).rstrip("/") or "/", []) if read is not None and not read.group("json") else None
        comprehension = re.fullmatch(r"\{[^{}]+:[^{}]+\bfor\b[^{}]+\bin\s+(?P<source>[^{}]+?)\s*\}", value)
        if comprehension is not None:
            if re.search(r"\bif\b", value) or len(re.findall(r"\bfor\b", value)) != 1:
                return None
            source = _A_BASE.fullmatch(comprehension.group("source"))
            if source is None or source.group("steps"):
                return None
            return resolve(block, source.group("base"), bindings[-1].start(), depth + 1)
        held = _A_BASE.fullmatch(value)
        if held is None:
            return None
        inner = resolve(block, held.group("base"), bindings[-1].start(), depth + 1)
        return (inner[0], [*inner[1], *_steps(held.group("steps"))]) if inner else None

    def summary(block: str, expression: str, at: int) -> tuple[str, list[str | int]] | None:
        held = _A_BASE.fullmatch(expression.strip())
        if held is None:
            return None
        inner = resolve(block, held.group("base"), at)
        return (inner[0], [*inner[1], *_steps(held.group("steps"))]) if inner else None

    # Every test: what it writes, and each of its assertions read as a shape on a summary.
    tests = {(path, name): body for path, defs in files.items() for name, body in defs.items() if name.startswith("test")}
    written_routes = {route for body in tests.values() for route in writes(body)}
    written = {key: values_written(body) if writes(body) else set() for key, body in tests.items()}
    writers = {key for key, body in tests.items() if writes(body)}
    every_value = set().union(*written.values()) if written else set()

    def shape(block: str, at: int, expression: str) -> dict | None:
        """What an assertion holds a summary to: its kind, route, steps, keys named and the value expected."""
        absent = _NOT_IN.fullmatch(expression)
        if absent:
            held = summary(block, _KEYS.sub("", absent.group("e")), at)
            return held and {"kind": "absent", "route": held[0], "steps": held[1], "keys": {absent.group("key")},
                             "wanted": None, "read": absent.group("e")}
        near = _AN_ABS.fullmatch(expression)
        if near:
            read, number = (near.group("e"), near.group("n")) if near.group("e") else (near.group("e2"), near.group("n2"))
            held = summary(block, read, at)
            return held and {"kind": "entry", "route": held[0], "steps": held[1], "keys": set(), "wanted": number,
                             "read": read}
        sides = _top_level_split(expression, "==")
        if len(sides) != 2:
            return None
        for read, expected in ((sides[0].strip(), sides[1].strip()), (sides[1].strip(), sides[0].strip())):
            number = _A_NUMBER_EXPECTED.fullmatch(expected)
            wrapped = _A_WRAPPER.fullmatch(read)
            if wrapped and wrapped.group("wrap") == "len" and number and number.group("n"):
                held = summary(block, _KEYS.sub("", wrapped.group("inner").strip()), at)
                return held and {"kind": "whole", "route": held[0], "steps": held[1], "keys": set(),
                                 "wanted": number.group("n"), "read": read, "length": True}
            if number:
                rounded = _A_ROUNDING.fullmatch(read)
                read = (rounded.group("r") or rounded.group("f")).strip() if rounded else read
                held = summary(block, read, at)
                return held and {"kind": "entry", "route": held[0], "steps": held[1], "keys": set(),
                                 "wanted": number.group("n") or number.group("a"), "read": read}
            if _A_COLLECTION.fullmatch(expected) and not re.search(r"\bfor\b", expected):
                inner = wrapped.group("inner").strip() if wrapped and wrapped.group("wrap") != "len" else read
                held = summary(block, _KEYS.sub("", inner), at)
                return held and {"kind": "whole", "route": held[0], "steps": held[1], "keys": _keys_of(expected),
                                 "wanted": expected, "read": read}
        return None

    shapes: dict[tuple[Path, str], list[tuple[int, dict]]] = {}
    keyed: set[str] = set()
    for key, body in tests.items():
        for at, expression in _assertions(body):
            found_shape = shape(body, at, expression)
            if found_shape is None or found_shape["route"] in written_routes:
                continue
            if any(isinstance(step, int) for step in found_shape["steps"]):
                continue
            found_shape["keys"] |= {step for step in found_shape["steps"] if isinstance(step, str)}
            # A route read at a path holding a value a test writes is that record's, not the store's.
            if set(found_shape["route"].strip("/").split("/")) & every_value:
                continue
            shapes.setdefault(key, []).append((at, found_shape))
            if found_shape["keys"] & every_value:
                keyed.add(found_shape["route"])

    known = result is not None and getattr(result, "ran", False) and bool(result.report.tests)
    failing = {t.name: str(t.message or "") for t in result.report.tests if t.outcome == "failed"} if known else {}
    needs_proof = known and (suite.is_locked(repo_root) or any(t.outcome == "passed" for t in result.report.tests))

    def failed(test: str, name: str) -> bool:
        test = re.sub(r"\[.*\]$", "", test)
        return test == name or test.endswith(("." + name, "::" + name, " " + name))

    problems: list[str] = []
    for (path, name), found_shapes in shapes.items():
        body = tests[(path, name)]
        fixtures = "\n".join(b for b in files[path].values() if "fixture" in b.split("def", 1)[0])
        if suite._SCOPED_TO_SOMEONE.search(body) or clears(fixtures):
            continue
        own = written[(path, name)]
        others = set().union(*(values for key, values in written.items() if key != (path, name)))
        others_write = bool(writers - {(path, name)})
        if not others_write:
            continue
        first = first_write(signature_left_out(body))
        messages = [m for test, m in failing.items() if failed(test, name)]
        if known and not messages:
            continue
        for at, found_shape in found_shapes:
            route, keys = found_shape["route"], found_shape["keys"]
            if clears(signature_left_out(body[:at])):
                continue
            # A summary read before the test's first write is compared before and after: left alone.
            reads = [m.start() for m in _A_READ_CALL.finditer(body) if read_route(m.group(0) + ".json()") == route]
            if first is not None and reads and min(reads) < first:
                continue
            if keys & (own - others):
                continue
            shared = sorted(keys & others)
            kind = found_shape["kind"]
            last = next((step for step in reversed(found_shape["steps"]) if isinstance(step, str)), None)
            if kind in ("entry", "absent") and shared:
                why = "shared"
            elif kind == "entry" and last is not None and _A_TOTAL_KEY.fullmatch(last) and not keys & every_value:
                why = "total"
            elif kind == "whole" and (route in keyed or (keys and all(_A_TOTAL_KEY.fullmatch(k) for k in keys))):
                why = "whole"
            else:
                continue
            if needs_proof and not _other_tests_records_in(messages, found_shape, own, others):
                continue
            line = texts[path].count("\n", 0, max(texts[path].find(body), 0) + at) + 1
            problems.append(_the_finding(path.relative_to(root).as_posix(), line, name, route, found_shape, why, shared))
            break
    # Not cut at six as the list checks are: a dispute treats as proven only the tests a finding names, and one
    # measured suite held nine such tests.
    return problems[:MOST_FINDINGS]


def _other_tests_records_in(messages: list[str], found_shape: dict, own: set[str], others: set[str]) -> bool:
    """Whether a failure shows other tests' records in the summary: more than expected, or a key only they write."""
    for message in messages:
        if found_shape["kind"] == "entry" or found_shape.get("length"):
            wanted = float(found_shape["wanted"])
            pairs = [*_COMPARED.findall(message), *_OBTAINED.findall(message)]
            if any(abs(float(expected) - wanted) < 1e-9 and float(got) > wanted + 1e-9 for got, expected in pairs):
                return True
            if any(abs(float(b) - wanted) < 1e-9 and float(a) > wanted + 1e-9 for a, b in _ABS_SHOWN.findall(message)):
                return True
            continue
        shown = set(_QUOTED_IN_A_FAILURE.findall(message))
        if shown & (others - own - found_shape["keys"]):
            return True
    return False


def _the_finding(file: str, line: int, name: str, route: str, found_shape: dict, why: str, shared: list[str]) -> str:
    where = f"`{file}` line {line}: `{name}`"
    read = found_shape["read"]
    common = (" They all share one service and its data for the whole run, so the summary holds their records as well "
              "and no product can be made to answer it.")
    if why == "shared" and found_shape["kind"] == "absent":
        value = shared[0]
        return (f"{where} expects \"{value}\" absent from the summary at `{route}`, and other tests in the suite write "
                f"\"{value}\" too.{common} Give this test's records a value no other test uses and expect that "
                "value's entry gone. Keep what the assertion checks: only which value it looks for changes.")
    if why == "shared":
        value = shared[0]
        return (f"{where} expects exactly {found_shape['wanted']} at `{read}` of the summary at `{route}`, an entry "
                f"every record holding \"{value}\" adds to, and other tests in the suite write \"{value}\" too.{common} "
                "Give this test's records a value no other test uses and assert only the entries those values make, "
                "or read the entry before the test's own change and expect it to move by exactly what the test did. "
                "Keep what the assertion checks: only which records it sums changes.")
    if why == "total":
        return (f"{where} expects exactly {found_shape['wanted']} at `{read}` of `{route}`, a figure over every record "
                f"stored, and other tests in the suite write records too.{common} Read the figure before the test's "
                "own change and expect it to move by exactly what the test did. Keep what the assertion checks: only "
                "which records it counts changes.")
    compared = f"{found_shape['wanted']} entries" if found_shape.get("length") else f"`{found_shape['wanted']}`"
    return (f"{where} compares the whole summary at `{route}` (`{read}`) with {compared}, and other tests in the suite "
            f"write records into the same store.{common} Assert only the entries this test's own unique values make - "
            "never that nothing else is there - or compare the summary before and after the test's own change; a "
            "test of the summary with no records removes every record through the product first.")
