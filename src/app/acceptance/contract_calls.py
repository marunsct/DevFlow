"""A library's interface-contract lines: each a call of its public interface and what it gives (OR.4).

A library has no route, page or command: its interface is the calls a caller makes. Measured on two library runs: ten
and five contract lines were written as calls - `AC-2 textkit.word_count("a b\\nc") -> 3`,
`AC-3 import textkit; textkit.truncate('hello', 2) raises ValueError` - followed none of the contract's three forms and
went unchecked at release. A fourth form reads them:

    AC-2 call ledger.total([1, 2]) -> 3
    AC-3 call ledger.parse("") raises ValueError

`call` may be left out, and an import written before the call (`import ledger; ...`) is kept. At release each call is
made the way a caller makes it - the package imported by its name, its public names in scope - by a short script in
the product's own language (`RUNNERS`, one entry per language; a language with none leaves its call lines unchecked,
said so), and the result compared with the one the line gives, in that language. A line whose result is described
rather than given, whose call is not code of that language, or which names something the package does not export, is
unchecked, never failed: only a call that ran and gave another result, raised where it should not, or did not raise
where it should, is a broken contract. A result written as an error value (`-> ValueError("time is empty")`) is the
raise of that type, with that message when one is given; the right type with another message breaks the line only
where the line's message is a literal (`interface_contract.is_a_pure_literal`), and is unchecked where it is prose.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Callable

logger = logging.getLogger(__name__)

#: The criterion a line serves, as `interface_contract` reads it.
_CRITERION = r"((?:AC|CR)-\d+)(?:[\s,]+(?:AC|CR)-\d+)*"
#: Imports written before the call: `import ledger;`, `from ledger import total;`, `import { total } from 'ledger';`.
_IMPORTS = re.compile(
    r"^((?:\s*(?:import\s+[\w.]+(?:\s+as\s+\w+)?(?:\s*,\s*[\w.]+(?:\s+as\s+\w+)?)*|from\s+[\w.]+\s+import\s+[\w\s,*]+"
    r"|import\s+[^;]*?\s+from\s+['\"][^'\"]+['\"]|const\s+[^;=]+=\s*require\([^)]*\))\s*;\s*)+)")
#: A bare import and that it works: `AC-5 import ledger -> success`.
_AN_IMPORT_ALONE = re.compile(r"^(?:import\s+[\w.]+|from\s+[\w.]+\s+import\s+[\w\s,*]+)$")
#: A call of the package's interface: a name, perhaps dotted, called - `ledger.total(...)`, `total(...)`,
#: `ledger.Book().add(...)`.
_A_CALL = re.compile(r"^(?:await\s+)?[A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*\s*\(.*\)(?:\s*\.\s*[A-Za-z_$][\w$]*(?:\s*\(.*\))?)*$")
#: The line after its criterion: the call, then its result or the error it raises.
_A_CALL_LINE = re.compile(
    _CRITERION + r"\s+(?:(?:call|command|function|api)\s+)?(?P<call>.+?)\s*"
    r"(?:->\s*(?:(?:raises|throws|raise|throw)\s+(?P<error>[A-Za-z_$][\w$.]*)|(?P<result>.+?))"
    r"|(?:raises|throws)\s+(?P<error2>[A-Za-z_$][\w$.]*))\s*\.?\s*$",
    re.I)
#: A result that says only that the call works: `-> success`, `-> ok`, `-> no error`.
_ONLY_THAT_IT_WORKS = re.compile(r"^(?:success(?:ful|fully)?|succeeds|ok|works|no\s+error|imports?(?:\s+cleanly)?)$", re.I)


def read(line: str) -> dict[str, str] | None:
    """The call line's parts - criterion, imports, call, the result it gives, the error it raises - or None.

    A line with neither a result nor an error asks only that the call, or the import, works. None for a line that is
    no call of a library: an HTTP, page or command line, or text that names no call.
    """
    match = _A_CALL_LINE.match(line.strip())
    if not match:
        return None
    call = match["call"].strip().strip("`")
    imports = ""
    if found := _IMPORTS.match(call):
        imports, call = found.group(1).strip().rstrip(";").strip(), call[found.end():].strip()
    result = (match["result"] or "").strip().strip("`")
    error = match["error"] or match["error2"] or ""
    only_that_it_works = bool(result) and _ONLY_THAT_IT_WORKS.match(result) is not None
    if only_that_it_works and not imports and _AN_IMPORT_ALONE.match(call):
        imports, call = call, ""
    if not call:
        if not (imports and only_that_it_works):
            return None
    elif not _A_CALL.match(call) or re.match(r"(?:GET|POST|PUT|PATCH|DELETE|page)\b", call):
        return None
    return {"criterion": match[1], "imports": imports, "call": call,
            "returns": "" if only_that_it_works or error else result, "raises": error}


#: The call form, said only to a library's architect and the writer of its contract (OR.21). Offered to every product
#: in the section's own description (LF.1750), a browser page's architect wrote its storage module's functions as
#: call lines (`AC-7 call storage.loadTasks(): Task[]`), which nothing at its release can make; the design review
#: refused them each round and the design escalated.
LIBRARY_RULE = (
    "\n\nThis product is a library: its interface is the calls other code makes into it, so each line of "
    "`interface_contract` is a call of its public interface and what it gives, written in the library's language - "
    "`AC-2 call ledger.total([1, 2]) -> 3`, or `AC-4 call ledger.parse(\"\") raises ValueError` - and not a route, a "
    "page or a command."
)


def is_a_library(state: Any) -> bool:
    """Whether the product being built is a library, by the stack chosen and the brief. Never raises."""
    try:
        from app.stacks import product_kind

        stack = getattr(state.get("stack_selection"), "technology_stack", None)
        return product_kind(stack, getattr(state.get("document"), "text", "") or "") == "library"
    except Exception:  # noqa: BLE001 - nothing to judge by: no library assumed
        return False


def rule_for(state: Any) -> str:
    """`LIBRARY_RULE` for a library, else ""."""
    return LIBRARY_RULE if is_a_library(state) else ""


#: The script is written here, in the product's folder, run, and removed.
PYTHON_FILE = "harness_contract_calls.py"
NODE_FILE = "harness-contract-calls.mjs"
#: How the script marks one call's outcome on its own line.
MARK = "HARNESS-CALL "

_PYTHON = '''"""Written by the harness for the interface contract's call lines, then removed."""
import ast, builtins, importlib, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
CASES = json.loads(%r)
PACKAGE = %r


def said(n, outcome, text="", want=""):
    print(%r + json.dumps({"n": n, "outcome": outcome, "said": str(text)[:300], "want": str(want)[:300]}), flush=True)


def named(error, name):
    last = name.rsplit(".", 1)[-1]
    return any(cls.__name__ == last for cls in type(error).__mro__)


def scope():
    module = importlib.import_module(PACKAGE)
    names = getattr(module, "__all__", None) or [n for n in dir(module) if not n.startswith("_")]
    found = {"__builtins__": builtins, PACKAGE: module}
    found.update({n: getattr(module, n) for n in names if isinstance(n, str) and hasattr(module, n)})
    return found


def unknown(code, names):
    tree = ast.parse(code, mode="eval")
    bound = {node.arg for node in ast.walk(tree) if isinstance(node, ast.arg)}
    bound |= {node.id for node in ast.walk(tree) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}
    used = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)}
    return sorted(n for n in used - bound if n not in names and not hasattr(builtins, n))


for case in CASES:
    n = case["n"]
    try:
        names = scope()
    except Exception as error:
        said(n, "fail", "importing %%s raised %%s: %%s" %% (PACKAGE, type(error).__name__, error))
        continue
    try:
        if case["imports"]:
            exec(case["imports"], names)
    except Exception as error:
        said(n, "unchecked" if case["call"] else "fail", "its import raised %%s: %%s" %% (type(error).__name__, error))
        continue
    if not case["call"]:
        said(n, "pass")
        continue
    try:
        missing = unknown(case["call"], names)
        code = compile(case["call"], "<contract>", "eval")
    except SyntaxError:
        said(n, "unchecked", "the call is not Python")
        continue
    if missing:
        said(n, "unchecked", "it names %%s, which the package does not export" %% ", ".join(missing))
        continue
    want, wanted, error_named, message = None, False, case["raises"], None
    if case["returns"]:
        try:
            want, wanted = eval(case["returns"], dict(names)), True
        except Exception:
            said(n, "unchecked", "its result is described, not given")
            continue
        if isinstance(want, type) and issubclass(want, BaseException):
            want, wanted, error_named = None, False, want.__name__
        elif isinstance(want, BaseException):
            # An error value, `ValueError("time is empty")`: the call raises that type, with that message if given.
            message = str(want) if want.args else None
            want, wanted, error_named = None, False, type(want).__name__
    try:
        got = eval(code, names)
    except Exception as error:
        if error_named and named(error, error_named) and (message is None or str(error).strip() == message.strip()):
            said(n, "pass")
        elif error_named and named(error, error_named):
            said(n, "message", "it raised %%s: %%s" %% (type(error).__name__, error), message)
        else:
            said(n, "fail", "it raised %%s: %%s" %% (type(error).__name__, error))
        continue
    if error_named:
        said(n, "fail", "it returned %%r and raised nothing" %% (got,))
        continue
    try:
        same = not wanted or bool(got == want)
    except Exception:
        same = False
    said(n, "pass" if same else "fail", "" if same else "it returned %%r" %% (got,))
'''

_NODE = '''// Written by the harness for the interface contract's call lines, then removed.
import { isDeepStrictEqual, inspect } from 'node:util';

const CASES = %s;
const PACKAGE = %s;
const said = (n, outcome, text = '', want = '') => console.log(%s + JSON.stringify({ n, outcome, said: String(text).slice(0, 300), want: String(want).slice(0, 300) }));
const named = (error, name) => {
  const last = name.split('.').pop();
  for (let p = error; p; p = Object.getPrototypeOf(p)) {
    if (p.constructor?.name === last || (Object.hasOwn(p, 'name') && p.name === last)) return true;
  }
  return false;
};
const Async = (async () => {}).constructor;
let lib;
try {
  lib = await import(PACKAGE);
} catch (error) {
  for (const c of CASES) said(c.n, 'fail', `importing ${PACKAGE} failed: ${error}`);
  process.exit(0);
}
const scope = { ...(lib.default && typeof lib.default === 'object' ? lib.default : {}), ...lib };
const names = Object.keys(scope).filter((k) => /^[A-Za-z_$][\\w$]*$/.test(k) && k !== 'default');
const alias = PACKAGE.replace(/^@[^/]+\\//, '').replace(/[^\\w$]/g, '_');
const params = [...names, ...(names.includes(alias) ? [] : [alias])];
const values = [...names.map((k) => scope[k]), ...(names.includes(alias) ? [] : [scope])];
for (const c of CASES) {
  if (!c.call) { said(c.n, 'pass'); continue; }
  const root = (c.call.match(/^(?:await\\s+)?([A-Za-z_$][\\w$]*)/) || [])[1];
  if (root && !params.includes(root) && !(root in globalThis)) {
    said(c.n, 'unchecked', `it names ${root}, which the package does not export`);
    continue;
  }
  let run;
  try { run = new Async(...params, `return (${c.call});`); } catch { said(c.n, 'unchecked', 'the call is not JavaScript'); continue; }
  let want, wanted = false, errorNamed = c.raises, message = null;
  if (c.returns) {
    try { want = new Function(...params, `return (${c.returns});`)(...values); wanted = true; } catch {
      said(c.n, 'unchecked', 'its result is described, not given');
      continue;
    }
    if (typeof want === 'function' && (want === Error || want.prototype instanceof Error)) {
      errorNamed = want.name; wanted = false;
    } else if (want instanceof Error) {
      // An error value, `RangeError("time is empty")`: the call throws that type, with that message if given.
      errorNamed = want.name; message = want.message || null; wanted = false;
    }
  }
  let got;
  try { got = await run(...values); } catch (error) {
    const threw = `it threw ${error?.name ?? typeof error}: ${error?.message ?? error}`;
    if (errorNamed && named(error, errorNamed) && (message === null || String(error?.message).trim() === message.trim())) said(c.n, 'pass');
    else if (errorNamed && named(error, errorNamed)) said(c.n, 'message', threw, message);
    else said(c.n, 'fail', threw);
    continue;
  }
  if (errorNamed) { said(c.n, 'fail', `it returned ${inspect(got)} and threw nothing`); continue; }
  const same = !wanted || isDeepStrictEqual(got, want);
  said(c.n, same ? 'pass' : 'fail', same ? '' : `it returned ${inspect(got)}`);
}
'''


def _python_script(cases: list[dict], package: str) -> str:
    return _PYTHON % (json.dumps(cases), package, MARK)


def _node_script(cases: list[dict], package: str) -> str:
    return _NODE % (json.dumps(cases), json.dumps(package), json.dumps(MARK))


#: How each language's library makes a contract's calls: the script, its file, and the program that runs it. The
#: package is imported by its own name - the Python package's name, the Node package's (`exports`, which a package's
#: own files reach by its name) - so only what a caller can reach is called.
RUNNERS: dict[str, dict[str, Any]] = {
    "python": {"script": _python_script, "file": PYTHON_FILE, "program": (".venv/bin/python",), "name": "package",
               "conditions": True},
    "javascript": {"script": _node_script, "file": NODE_FILE, "program": ("node",), "name": "project"},
    "typescript": {"script": _node_script, "file": NODE_FILE, "program": ("node",), "name": "project"},
}


def _outcomes(output: str) -> dict[int, tuple[str, str, str]]:
    """Each call's (outcome, what it did, the message the line gives for an error of the right type but another
    message) as the script marked them."""
    found: dict[int, tuple[str, str, str]] = {}
    for line in str(output or "").splitlines():
        at = line.find(MARK)
        if at < 0:
            continue
        try:
            said = json.loads(line[at + len(MARK):])
            found[int(said["n"])] = (str(said.get("outcome") or ""), str(said.get("said") or ""),
                                     str(said.get("want") or ""))
        except (ValueError, KeyError, TypeError):
            continue
    return found


def failure_text(check: Any, said: str) -> str:
    """How a call line its call broke is said: its criterion, the line, and what the call did."""
    charged = f"[{check.criterion}] " if check.criterion else ""
    return f"{charged}{check.line} - {said}"


def kept(checks: list[Any], root: Path, project: str, pack: Any, record: dict[str, Any],
         runner: Callable[..., Any]) -> tuple[list[str], list[str]]:
    """(failures, unchecked) for the contract's call lines, each made through the product's own language. Never raises."""
    failed, unchecked = made(checks, root, project, pack, record, runner)
    return [failure_text(check, said) for check, said in failed], unchecked


def made(checks: list[Any], root: Path, project: str, pack: Any, record: dict[str, Any],
         runner: Callable[..., Any]) -> tuple[list[tuple[Any, str]], list[str]]:
    """As `kept`, each failure the line and what its call did. Never raises."""
    if not checks:
        return [], []
    language = str(getattr(pack, "language", "") or "")
    how = RUNNERS.get(language) if pack is not None and str(getattr(pack, "kind", "")) == "library" else None
    if how is None:
        return [], [f"{c.line} (no runner on this stack makes a library's calls)" for c in checks]
    from app.stacks import python_package_name

    name = (str(record.get("package") or "") or python_package_name(project)) if how["name"] == "package" else project
    if how["name"] == "package" and language == "python":
        from app.stacks import package_on_disk

        name = package_on_disk(root, project, name)
    # A value followed by further conditions is checked as the value and then each condition (`value_and_conditions`).
    cases: list[dict[str, Any]] = []
    conditions: dict[int, list[int]] = {}
    for n, c in enumerate(checks):
        value, further = value_and_conditions(c.returns) if how.get("conditions") and c.returns else (c.returns, [])
        cases.append({"n": n, "imports": c.imports, "call": c.call, "returns": value, "raises": c.raises})
        for condition in further:
            conditions.setdefault(n, []).append(len(checks) + sum(map(len, conditions.values())))
            cases.append({"n": conditions[n][-1], "imports": c.imports, "call": f"bool({condition})",
                          "returns": "True", "raises": ""})
    from app.acceptance.interface_contract import _put_back_what_the_commands_wrote, _what_git_sees_changed

    script = root / project / how["file"]
    failed: list[tuple[Any, str]] = []
    unchecked: list[str] = []
    before = _what_git_sees_changed(root)
    try:
        script.write_text(how["script"](cases, name), encoding="utf-8")
        outcome = runner([*how["program"], how["file"]], "test", project) or {}
        heard = _outcomes(str(outcome.get("stdout") or outcome.get("output") or ""))
        for n, check in enumerate(checks):
            verdict, said, want = heard.get(n, ("", "", ""))
            if verdict == "pass":
                answers = [heard.get(number, ("", "", "")) for number in conditions.get(n, [])]
                if any(answer[0] == "fail" and answer[1].startswith("it returned False") for answer in answers):
                    failed.append((check, "it returned that value, and a condition the line adds does not hold"))
                elif any(answer[0] != "pass" for answer in answers):
                    unchecked.append(f"{check.line} (it returned that value; a condition the line adds could not be "
                                     f"worked out)")
                continue
            if verdict == "message":
                # The error the line names, with another message: a broken contract only where the line's message is
                # the literal text itself; a message written as prose decides nothing (`is_a_pure_literal`).
                from app.acceptance.interface_contract import is_a_pure_literal

                if is_a_pure_literal(want):
                    failed.append((check, f"{said}, where the line gives the message {want!r}"))
                else:
                    unchecked.append(f"{check.line} ({said[:120]}; the line's message is prose, not the text itself)")
                continue
            if verdict == "fail":
                failed.append((check, said))
            else:
                why = said or str(outcome.get("error") or outcome.get("stderr") or "the call made no report")
                unchecked.append(f"{check.line} ({why.strip()[:160]})")
    except Exception:  # noqa: BLE001 - a call nothing could make is unchecked, never failed
        logger.debug("Could not make the contract's calls", exc_info=True)
        unchecked = [f"{c.line} (the calls could not be made)" for c in checks]
        failed = []
    finally:
        script.unlink(missing_ok=True)
        # A call that writes a file writes it in the product; the release does not ship what its own check wrote.
        _put_back_what_the_commands_wrote(root, before)
    return failed, unchecked


# --- a call line held to the locked suite ---------------------------------------------------------------------------
#
# Measured on a library run (OR.23): 8 of 8 hidden tests and 37 locked tests passed, and the release was not deliverable
# on one line, `AC-9 call textkit.title_case('test') -> 'Text'` - "it returned 'Test'". The locked suite made the same
# call and asserted `"Test"`, and passed. The two documents disagreed on one call and the line, which nothing reviews
# against the brief, was the one that was wrong. So where a locked test makes exactly the line's call - the same
# function, the same literal arguments - and asserts one literal result other than the line's, the line is held to
# the suite's result: the suite is what the product is judged by, written from the brief and reviewed, and a product
# that does not give the suite's result fails the suite anyway. A call no locked test makes, or one the suite asserts
# as the line does, is checked as the line gives it, so a broken behaviour still breaks the contract.

#: The test files read for the suite's own assertions.
_TEST_FILES = ("*.py", "*.js", "*.mjs", "*.cjs", "*.ts", "*.mts")
#: A JavaScript assertion of a call's result: `expect(f(1)).toBe(2)`, `assert.strictEqual(f(1), 2)`.
_JS_EXPECT = re.compile(r"expect\(\s*(?P<call>.+?)\s*\)\s*\.\s*(?:toBe|toEqual|toStrictEqual)\(\s*(?P<want>.+?)\s*\)\s*;?\s*$")
_JS_ASSERT = re.compile(r"assert\s*\.\s*(?:strictEqual|equal|deepStrictEqual|deepEqual)\(\s*(?P<call>.+?)\s*,\s*(?P<want>.+?)\s*\)\s*;?\s*$")
#: A string literal, so the JavaScript words outside one can be read as Python's.
_A_STRING = re.compile(r"""'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*\"""")
_JS_WORDS = {"true": "True", "false": "False", "null": "None", "undefined": "None"}
#: A name given a value on a line of its own: `result = f(1)`, `const result = await f(1);`.
_GIVEN = re.compile(r"^(?:(?:const|let|var)\s+)?(?P<name>[A-Za-z_$][\w$]*)\s*(?::\s*[\w\[\]<>| ]+)?=(?!=)\s*"
                    r"(?:await\s+)?(?P<call>.+?)\s*;?\s*$")


def _as_python(text: str) -> str:
    """JavaScript's literal words as Python's, outside string literals; a template literal is left unreadable."""
    out, at = [], 0
    for match in _A_STRING.finditer(text):
        out.append(re.sub(r"\b(true|false|null|undefined)\b", lambda m: _JS_WORDS[m.group(1)], text[at:match.start()]))
        out.append(match.group(0))
        at = match.end()
    out.append(re.sub(r"\b(true|false|null|undefined)\b", lambda m: _JS_WORDS[m.group(1)], text[at:]))
    return "".join(out)


_NOT_READ = object()
#: The most items a repeated string or sequence in a test may hold for its value to be worked out.
_MOST_ITEMS = 10_000
#: Values a name keeps until it is given another: a list or dict a test changes in place is not followed.
_KEPT_TYPES = (str, bytes, int, float, complex, bool, type(None))


def _kept(value: Any) -> bool:
    """Whether `value` cannot be changed in place, so a name given it stands for it until given another."""
    if isinstance(value, (tuple, frozenset)):
        return all(_kept(item) for item in value)
    return isinstance(value, _KEPT_TYPES)


def _evaluated(node: Any, known: dict[str, Any]) -> Any:
    """The value of an expression of literals and names in `known` - `text[:5] + "..."` - or `_NOT_READ`.

    Only literals, those names, containers of them, arithmetic, indexing, slicing and plain f-strings are worked out;
    nothing is called, and a repeat too long to hold is not worked out.
    """
    import ast
    import operator

    binary = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
              ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod}
    unary = {ast.USub: operator.neg, ast.UAdd: operator.pos, ast.Not: operator.not_}

    def value_of(item: Any) -> Any:
        if isinstance(item, ast.Constant):
            return item.value
        if isinstance(item, ast.Name):
            if item.id not in known:
                raise ValueError(item.id)
            return known[item.id]
        if isinstance(item, (ast.Tuple, ast.List, ast.Set)):
            items = [value_of(element) for element in item.elts]
            return tuple(items) if isinstance(item, ast.Tuple) else items if isinstance(item, ast.List) else set(items)
        if isinstance(item, ast.Dict) and None not in item.keys:
            return {value_of(k): value_of(v) for k, v in zip(item.keys, item.values)}
        if isinstance(item, ast.UnaryOp) and type(item.op) in unary:
            return unary[type(item.op)](value_of(item.operand))
        if isinstance(item, ast.BinOp) and type(item.op) in binary:
            left, right = value_of(item.left), value_of(item.right)
            if isinstance(item.op, ast.Mult) and any(isinstance(side, int) and abs(side) > _MOST_ITEMS
                                                    for side in (left, right)) \
                    and any(isinstance(side, (str, bytes, list, tuple)) for side in (left, right)):
                raise ValueError("too long a repeat")
            if isinstance(item.op, ast.Mod) and isinstance(left, (str, bytes)):
                raise ValueError("a format is not worked out")
            return binary[type(item.op)](left, right)
        if isinstance(item, ast.Subscript):
            whole = value_of(item.value)
            if isinstance(item.slice, ast.Slice):
                bounds = [None if b is None else value_of(b)
                          for b in (item.slice.lower, item.slice.upper, item.slice.step)]
                return whole[slice(*bounds)]
            return whole[value_of(item.slice)]
        if isinstance(item, ast.JoinedStr):
            parts = []
            for part in item.values:
                if isinstance(part, ast.Constant):
                    parts.append(str(part.value))
                elif isinstance(part, ast.FormattedValue) and part.conversion == -1 and part.format_spec is None:
                    parts.append(str(value_of(part.value)))
                else:
                    raise ValueError("a formatted part is not worked out")
            return "".join(parts)
        raise ValueError(type(item).__name__)

    try:
        return value_of(node)
    except (ValueError, TypeError, KeyError, IndexError, ZeroDivisionError, OverflowError, RecursionError, MemoryError):
        return _NOT_READ


def _a_value(text: str, known: dict[str, Any] | None = None) -> Any:
    """The value `text` gives, in either language, from literals and the names in `known` - or `_NOT_READ`."""
    import ast

    if "`" in text:
        return _NOT_READ
    try:
        node = ast.parse(_as_python(text.strip()), mode="eval").body
    except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
        return _NOT_READ
    return _evaluated(node, known or {})


def _a_call_of_values(text: str,
                      known: dict[str, Any] | None = None) -> tuple[str, list[Any], list[tuple[str, Any]]] | None:
    """(the function as written, its argument values, its keyword values) for a call whose every argument is worked
    out from literals and the names in `known`; None for anything else."""
    import ast

    try:
        node = ast.parse(_as_python(re.sub(r"^\s*await\s+", "", text.strip())), mode="eval").body
    except (SyntaxError, ValueError, MemoryError, RecursionError):
        return None
    if not isinstance(node, ast.Call) or not isinstance(node.func, (ast.Attribute, ast.Name)) \
            or any(isinstance(a, ast.Starred) for a in node.args) or any(k.arg is None for k in node.keywords):
        return None
    args = [_evaluated(a, known or {}) for a in node.args]
    kwargs = [(k.arg or "", _evaluated(k.value, known or {})) for k in node.keywords]
    if any(v is _NOT_READ for v in args) or any(v is _NOT_READ for _, v in kwargs):
        return None
    return ast.unparse(node.func), args, kwargs


def _the_call_s_key(text: str) -> tuple[str, str] | None:
    """(the function's own name, its literal arguments) for a call of literals - `textkit.title_case('test')` and
    `title_case("test")` are one call; None for anything else."""
    found = _a_call_of_values(text)
    if found is None:
        return None
    function, args, kwargs = found
    return function.rpartition(".")[2], repr((args, sorted((k, repr(v)) for k, v in kwargs)))


def call_key(text: str) -> tuple[str, str] | None:
    """The key `what_the_suite_asserts` files a call of literals under; None for any other call."""
    return _the_call_s_key(text)


#: A new test or function, whose names are its own: `def test_x(text):`, `test('x', () => {`.
_A_NEW_SCOPE = re.compile(r"^\s*(?:async\s+)?def\s+\w+\s*\((?P<params>[^)]*)(?P<closed>\))?|^\s*(?:test|it)(?:\.\w+)?\s*\(")
#: A line that gives names a value in a way not followed: `text += "!"`, `a, b = ...`, `for text in ...`,
#: `with open(p) as text`, `text++`.
_REBOUND = (
    re.compile(r"^(?P<names>[A-Za-z_$][\w$]*)\s*(?:[-+*/%&|^@]|//|\*\*|<<|>>)=(?!=)"),
    re.compile(r"^(?:(?:const|let|var)\s+)?(?P<names>[\w$\s()\[\]{}*]*,[\w$\s,()\[\]{}*]*)=(?!=)"),
    re.compile(r"\bfor\s+(?:(?:const|let|var)\s+)?(?P<names>[\w$\s,()\[\]]+?)\s+(?:in|of)\b"),
    re.compile(r"\bas\s+(?P<names>[A-Za-z_]\w*)"),
    re.compile(r"(?P<names>[A-Za-z_$][\w$]*)\s*(?:\+\+|--)"),
    re.compile(r"\b(?:global|nonlocal)\s+(?P<names>[\w\s,]+)"),
)


def _names_rebound(line: str) -> set[str]:
    """The names `line` gives a value in a way the suite reader does not follow."""
    names: set[str] = set()
    for pattern in _REBOUND:
        for match in pattern.finditer(line):
            names |= set(re.findall(r"[A-Za-z_$][\w$]*", match["names"])) - {"const", "let", "var"}
    return names


def _assertions_in(text: str) -> list[tuple[str, str]]:
    """(the call, the result) for each assertion of a call's result in one test file's text.

    A name given a call (`result = f(text)`) stands for that call, and a name given a value that cannot change in place
    (`text = "Hello"`, `expected = text[:5] + "..."`) for that value, until the name is given another value or a new
    test begins; a call or result so written is returned with those values put in, so `f(text)` reads as `f('Hello')`.
    A name given at the top of a file stands in every test that takes no parameter of the same name.
    """
    import ast

    found: list[tuple[str, str]] = []
    named: dict[str, str] = {}
    known: dict[str, Any] = {}
    local: set[str] = set()
    # The top-level names the current test's parameters hide; None when its parameters could not be read (all hidden).
    hidden: set[str] | None = set()

    def seen(name: str) -> bool:
        return name in local or (hidden is not None and name not in hidden)

    def forget(names: set[str]) -> None:
        for name in names:
            named.pop(name, None)
            known.pop(name, None)

    def the_side(side: str) -> str:
        """`side` with the call or value each name in it stands for put in."""
        if side.strip() in named and seen(side.strip()):
            return named[side.strip()]
        values = {k: v for k, v in known.items() if seen(k)}
        call = _a_call_of_values(side, values)
        if call is not None:
            function, args, kwargs = call
            return f"{function}({', '.join([*map(repr, args), *(f'{k}={v!r}' for k, v in kwargs)])})"
        value = _a_value(side, values)
        return repr(value) if value is not _NOT_READ else side

    for line in text.splitlines():
        stripped = line.strip()
        if (scope := _A_NEW_SCOPE.match(line)) is not None:
            forget(local)
            local.clear()
            params = scope["params"]
            hidden = (None if params is not None and scope["closed"] is None
                      else set(re.findall(r"[A-Za-z_]\w*", re.sub(r"[:=][^,]*", "", params or ""))))
            continue
        if (given := _GIVEN.match(stripped)) is not None:
            name = given["name"]
            call = the_side(given["call"])
            value = _a_value(call) if _the_call_s_key(call) is None else _NOT_READ
            forget({name})
            if _the_call_s_key(call) is not None:
                named[name] = call
            elif value is not _NOT_READ and _kept(value):
                known[name] = value
            if line[:1].isspace():
                local.add(name)
            continue
        forget(_names_rebound(stripped))
        for pattern in (_JS_EXPECT, _JS_ASSERT):
            if (match := pattern.search(stripped)) is not None:
                found.append((the_side(match["call"]), the_side(match["want"])))
        if not stripped.startswith(("assert ", "self.assert")):
            continue
        try:
            statement = ast.parse(stripped).body[0]
        except (SyntaxError, ValueError, IndexError, MemoryError, RecursionError):
            continue
        pair = None
        if isinstance(statement, ast.Assert) and isinstance(statement.test, ast.Compare) \
                and len(statement.test.ops) == 1 and isinstance(statement.test.ops[0], ast.Eq):
            pair = (statement.test.left, statement.test.comparators[0])
        elif isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call) \
                and isinstance(statement.value.func, ast.Attribute) \
                and statement.value.func.attr in ("assertEqual", "assertEquals") and len(statement.value.args) >= 2:
            pair = (statement.value.args[0], statement.value.args[1])
        if pair is None:
            continue
        first, second = (the_side(ast.unparse(side)) for side in pair)
        call, want = (first, second) if _the_call_s_key(first) is not None else (second, first)
        if _the_call_s_key(call) is not None:
            found.append((call, want))
    return found


#: Rows of one test's table read.
MOST_ROWS = 60


def _the_tables_written_out(text: str) -> str:
    """Each row of a parametrized Python test as a test of its own, its parameters put in; "" when there is none.

    Measured on a library release: a dispute had the suite's example corrected, as a row of such a table, and the
    release still failed the product on the specification's wrong one, since no row was read.
    """
    import ast

    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError):
        return ""

    class PutIn(ast.NodeTransformer):
        def __init__(self, values: dict[str, Any]) -> None:
            self.values = values

        def visit_Name(self, node: ast.Name) -> Any:  # noqa: N802 - the visitor's own name
            return self.values.get(node.id, node) if isinstance(node.ctx, ast.Load) else node

    written: list[str] = []
    for test in (n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))):
        tables = [d for d in test.decorator_list if isinstance(d, ast.Call)
                  and isinstance(d.func, ast.Attribute) and d.func.attr == "parametrize" and len(d.args) >= 2]
        if len(tables) != 1 or not isinstance(tables[0].args[1], (ast.List, ast.Tuple)):
            continue
        try:
            given = ast.literal_eval(tables[0].args[0])
        except ValueError:
            continue
        names = [n.strip() for n in given.split(",") if n.strip()] if isinstance(given, str) else [str(n) for n in given]
        rebound = {n.id for n in ast.walk(test) if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load)}
        if not names or rebound & set(names):
            continue
        for row in tables[0].args[1].elts[:MOST_ROWS]:
            named_row = isinstance(row, ast.Call) and isinstance(row.func, ast.Attribute) and row.func.attr == "param"
            cells = (row.args if named_row else [row] if len(names) == 1
                     else list(row.elts) if isinstance(row, (ast.Tuple, ast.List)) else [])
            if len(cells) != len(names):
                continue
            values = dict(zip(names, cells))
            body = [ast.unparse(PutIn(values).visit(ast.parse(ast.unparse(line)))) for line in test.body]
            written.append("def test_row():\n" + "\n".join(f"    {line}" for part in body for line in part.splitlines()))
    return "\n".join(written)


def value_and_conditions(returns: str) -> tuple[str, list[str]]:
    """A call line's result as (the value it gives, the further conditions it adds): `"ab..." and len(f("abc")) == 5`
    gives `"ab..."` and one condition. (`returns`, []) when it is not a literal value followed by conditions."""
    import ast

    try:
        node = ast.parse(str(returns or "").strip(), mode="eval").body
    except (SyntaxError, ValueError, RecursionError):
        return returns, []
    if not isinstance(node, ast.BoolOp) or not isinstance(node.op, ast.And):
        return returns, []
    first, *others = node.values
    value = ast.unparse(first)
    if _a_value(value) is _NOT_READ or any(_a_value(ast.unparse(other)) is not _NOT_READ for other in others):
        return returns, []
    return value, [ast.unparse(other) for other in others]


def what_the_suite_asserts(folder: Path | None) -> dict[tuple[str, str], list[tuple[str, str]]]:
    """For each call of literals the locked suite in `folder` asserts a literal result of: [(result as written, file)].
    {} when there is no folder. Never raises."""
    asserted: dict[tuple[str, str], list[tuple[str, str]]] = {}
    if folder is None or not Path(folder).is_dir():
        return asserted
    try:
        for pattern in _TEST_FILES:
            for path in sorted(Path(folder).rglob(pattern)):
                if any(part in ("node_modules", ".venv", "__pycache__") for part in path.parts):
                    continue
                try:
                    text = path.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                if path.suffix == ".py":
                    text = f"{text}\n{_the_tables_written_out(text)}"
                for call, want in _assertions_in(text):
                    key = _the_call_s_key(call)
                    if key is not None and _a_value(want) is not _NOT_READ:
                        asserted.setdefault(key, []).append((want, path.name))
    except Exception:  # noqa: BLE001 - nothing read: every line is checked as written
        logger.debug("Could not read the locked suite's assertions", exc_info=True)
    return asserted


def held_to_the_suite(checks: list[Any], folder: Path | None) -> tuple[list[Any], list[str]]:
    """(`checks` with each call line the locked suite contradicts given the suite's result, what was changed and why).

    A line is changed only where every locked assertion of its exact call gives one result, and the line gives
    another; a line whose call no test asserts, or whose result the suite shares, or which raises, stands as written.
    """
    from dataclasses import replace

    asserted = what_the_suite_asserts(folder) if any(getattr(c, "kind", "") == "call" for c in checks) else {}
    if not asserted:
        return list(checks), []
    held: list[Any] = []
    said: list[str] = []
    for check in checks:
        key = _the_call_s_key(check.call) if getattr(check, "kind", "") == "call" and check.returns else None
        theirs = asserted.get(key) if key is not None else None
        mine = _a_value(value_and_conditions(check.returns)[0]) if theirs else _NOT_READ
        if not theirs or mine is _NOT_READ:
            held.append(check)
            continue
        values = [_a_value(want) for want, _ in theirs]
        if any(v == mine and type(v) is type(mine) for v in values) or any(v != values[0] for v in values[1:]):
            held.append(check)
            continue
        want, file = theirs[0]
        head, arrow, _ = check.line.rpartition("->")
        held.append(replace(check, returns=want, line=f"{head}{arrow} {want}" if arrow else check.line))
        said.append(f"{check.line} (the locked suite's {file} asserts {check.call} gives {want}: held to the suite)")
    return held, said


__all__ = ["MARK", "NODE_FILE", "PYTHON_FILE", "RUNNERS", "call_key", "failure_text", "held_to_the_suite", "kept",
           "made", "read", "what_the_suite_asserts"]
