"""Catch a structurally broken source file at the moment it is written.

One run lost a whole sprint to one edit. `confirmDeletePrompt` had its
`return new Promise((resolve) => {` removed and its closing `});` left behind:

    export function confirmDeletePrompt(id, simulate = false) {
      if (simulate) return Promise.resolve(true);

        const modal = document.createElement('div');
        ...
      });     <- closes a callback that was never opened
    }

The write was accepted. The break surfaced later as a failing test, reported as
"Syntax error in app.mjs at line 206", and three remediation attempts edited
around line 206 - which is where the parser gave up, not where the mistake was.
The sprint exhausted its attempts and the run failed with the real fault
untouched.

Everything needed to catch it existed at the moment of the write: the file, and
the fact that `)` closed nothing. A specialist told that at the instant it
saved the file is looking at the edit it just made; one told two stages later
is looking at a stack trace.

Two checkers, by what can be known exactly:

- **Python** is compiled, which is the real grammar and the checks its compiler
  makes after parsing. A failure there is certain, so it is worth refusing over.
- **C-family** braces are counted, which is a structure check and not a parse.
  It cannot see a missing semicolon or a bad keyword, and it is deliberately
  conservative about what it does see - see `_confidently_unbalanced`.
- **Everything with a parser of its own** - TOML, YAML, XML, the scripts
  inside a page, and the languages whose grammar measured exact - is parsed
  by `app.analysis.grammar_parse`, and counted only where that says nothing.

Neither is a linter. The aim is the one failure that is cheap to detect,
impossible for the model to diagnose afterwards, and fatal to a run.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

#: Extensions whose brackets balance the C way.
_BRACED = frozenset({".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".mts", ".cts",
                     ".java", ".c", ".h", ".cpp", ".cc", ".cxx", ".hpp", ".hh", ".m", ".mm",
                     ".cs", ".go", ".rs", ".php", ".swift", ".kt", ".kts", ".dart",
                     ".scala", ".groovy", ".gradle", ".zig", ".sol"})

_OPEN = {"(": ")", "[": "]", "{": "}"}
_CLOSE = {")": "(", "]": "[", "}": "{"}


@dataclass(frozen=True)
class Imbalance:
    """One structural problem, and where to look for it."""

    line: int
    detail: str


def _scan(text: str, *, regex_opaque: bool) -> Imbalance | None:
    """First bracket problem in `text`, ignoring comments and string literals.

    `regex_opaque` skips anything that could be a regular expression literal.
    Telling `/` as division from `/` as a regex needs a parser, so the caller
    runs this both ways and believes only what both agree on.
    """
    stack: list[tuple[str, int]] = []
    line = 1
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        nxt = text[index + 1] if index + 1 < length else ""

        if char == "\n":
            line += 1
            index += 1
            continue
        if char == "/" and nxt == "/":
            while index < length and text[index] != "\n":
                index += 1
            continue
        if char == "/" and nxt == "*":
            index += 2
            while index < length - 1 and not (text[index] == "*" and text[index + 1] == "/"):
                if text[index] == "\n":
                    line += 1
                index += 1
            index += 2
            continue
        if regex_opaque and char == "/":
            # Everything to the next unescaped `/` on this line, or nothing.
            probe = index + 1
            while probe < length and text[probe] not in "\n":
                if text[probe] == "\\":
                    probe += 2
                    continue
                if text[probe] == "/":
                    index = probe + 1
                    break
                probe += 1
            else:
                index += 1
                continue
            if index <= probe:
                continue
        if char in "\"'`":
            quote = char
            index += 1
            while index < length:
                if text[index] == "\\":
                    index += 2
                    continue
                if text[index] == "\n":
                    line += 1
                if text[index] == quote:
                    index += 1
                    break
                index += 1
            continue
        if char in _OPEN:
            stack.append((char, line))
        elif char in _CLOSE:
            if not stack:
                return Imbalance(
                    line,
                    f"a '{char}' on line {line} closes something that was never opened",
                )
            opened, opened_line = stack.pop()
            if _OPEN[opened] != char:
                return Imbalance(
                    line,
                    f"a '{char}' on line {line} does not match the '{opened}' "
                    f"opened on line {opened_line}",
                )
        index += 1

    if stack:
        opened, opened_line = stack[-1]
        return Imbalance(
            opened_line,
            f"the '{opened}' opened on line {opened_line} is never closed",
        )
    return None


def _confidently_unbalanced(text: str) -> Imbalance | None:
    """A bracket problem both passes agree on, or None.

    A regular-expression literal can hold unmatched brackets - `/[)]/` is valid
    and a naive count reads it as a stray closer. Running the scan twice and
    believing only what survives both means a regex can cost a missed break but
    never a false accusation, which is the right way round for something that
    refuses a write.
    """
    plain = _scan(text, regex_opaque=False)
    if plain is None:
        return None
    guarded = _scan(text, regex_opaque=True)
    if guarded is None:
        return None
    return plain


#: What Node's own modules actually export by name. Fixed, documented, and the
#: thing a model guesses at most often - `assert` is the *default* export of
#: `node:assert`, not a named one, and `node:test` does not export it at all.
#:
#: One run wrote `import { assert } from 'node:test'` and
#: `import { assert } from 'node:assert'` more than ten times. Each one is
#: valid-looking, parses cleanly, and fails only when the test runs - so the
#: sprint spent all three remediation attempts on it and the run ended with the
#: defects still open. Nine of that run's twenty-six tool failures were this.
_NODE_NAMED_EXPORTS: dict[str, frozenset[str]] = {
    "node:test": frozenset({
        "test", "describe", "it", "suite", "before", "after", "beforeEach",
        "afterEach", "mock", "run", "snapshot", "skip", "todo", "only",
    }),
    "node:assert": frozenset({
        "ok", "equal", "notEqual", "deepEqual", "notDeepEqual", "strictEqual",
        "notStrictEqual", "deepStrictEqual", "notDeepStrictEqual", "throws",
        "doesNotThrow", "rejects", "doesNotReject", "ifError", "match",
        "doesNotMatch", "fail", "strict", "AssertionError", "CallTracker",
    }),
}
_NODE_NAMED_EXPORTS["assert"] = _NODE_NAMED_EXPORTS["node:assert"]
_NODE_NAMED_EXPORTS["node:assert/strict"] = _NODE_NAMED_EXPORTS["node:assert"]

#: Assertion names that belong to Jest and Vitest, not to Node's runner. A
#: model reaching for these has the right idea and the wrong library, and the
#: list of what `node:test` does export does not tell it that.
#:
#: One run wrote `import { test, expect } from "node:test"` and then spent
#: three `grep`s hunting `expect(` through its own test files.
_JEST_ONLY = frozenset({"expect", "jest", "vi", "vitest", "beforeAll", "afterAll"})

#: `import { a, b as c } from 'module'`
_NAMED_IMPORT = re.compile(r"import\s*\{([^}]*)\}\s*from\s*['\"]([^'\"]+)['\"]")

#: CommonJS in a file the runtime will load as ESM.
_REQUIRE = re.compile(r"(?<![\w.])require\s*\(")
_MODULE_EXPORTS = re.compile(r"(?<![\w.])module\.exports\b")


def _unknown_named_imports(content: str) -> str | None:
    """A named import Node does not provide, with the import that works.

    Only for modules whose exports are known exactly. Anything else is left
    alone: guessing at a package's exports would produce false accusations, and
    a false accusation on a write is worth more than a missed one.
    """
    for match in _NAMED_IMPORT.finditer(content):
        names, module = match.group(1), match.group(2)
        known = _NODE_NAMED_EXPORTS.get(module)
        if known is None:
            continue
        for raw in names.split(","):
            name = raw.strip().split(" as ")[0].strip()
            if not name or name in known:
                continue
            if name in _JEST_ONLY and module.startswith(("node:test", "node:assert")):
                return (
                    f"`{module}` does not export `{name}`: that is Jest's and "
                    "Vitest's API, and this project's runner is Node's own. "
                    "Import `assert` from 'node:assert' and write "
                    "`assert.strictEqual(actual, expected)`, "
                    "`assert.deepStrictEqual(...)` or `assert.ok(...)` instead of "
                    f"`{name}(actual).toBe(expected)`."
                )
            if name == "assert" and module in ("node:assert", "assert"):
                return (
                    f"`import {{ assert }} from '{module}'` stops the file "
                    "loading - the module never links, so no test in it runs "
                    "and the failure is a `SyntaxError`, not an assertion. "
                    "`assert` is that module's *default* export, not a named one. "
                    f"Use `import assert from '{module}'`, or import the checks by "
                    # Not an f-string, so the braces are literal: doubling them
                    # here printed `import {{ strictEqual }}`, which is not
                    # JavaScript - a suggested fix the model could not have used.
                    "name - `import { strictEqual, deepStrictEqual, ok } from "
                    f"'{module}'`."
                )
            return (
                f"`{module}` does not export `{name}`, so this import fails when "
                f"the file is loaded. It exports: {', '.join(sorted(known))}."
            )
    return None


def _commonjs_in_a_module(relative_path: str, content: str) -> str | None:
    """`require` or `module.exports` in a file Node will load as ESM."""
    if not relative_path.lower().endswith(".mjs"):
        return None
    if _REQUIRE.search(content):
        return (
            "`require(...)` in a .mjs file fails with \"require is not defined in "
            "ES module scope\" - the extension makes this a module. Use "
            "`import x from '...'` instead."
        )
    if _MODULE_EXPORTS.search(content):
        return (
            "`module.exports` in a .mjs file fails with \"module is not defined in "
            "ES module scope\". Use `export` instead."
        )
    return None


#: JSON files that are allowed to carry comments, and so are not strict JSON.
#: TypeScript's compiler, ESLint and devcontainers all document this, and
#: parsing them as JSON would refuse a file that is perfectly correct.
_TOLERATES_COMMENTS = frozenset({
    "tsconfig.json", "jsconfig.json", "devcontainer.json", ".eslintrc.json",
})


def _broken_json(relative_path: str, content: str) -> str | None:
    """A .json file that will not parse, with where it stops.

    JSON has a real grammar, so this is certain in the way `ast.parse` is
    certain for Python - which is what makes it worth refusing over rather than
    noting.

    `package.json` is the one that matters most: Node reads it to resolve every
    module in the directory, so a broken one does not fail the file that
    contains it, it fails everything near it. One run wrote one and got
    "Error parsing simple-to-do-list-app/package.json: Expected property name
    or '}' in JSON at position 73" from `package_json_reader` - a stack trace
    naming an internal Node module, two stages from the write.
    """
    name = relative_path.rsplit("/", 1)[-1]
    if name in _TOLERATES_COMMENTS:
        return None
    try:
        json.loads(content)
    except ValueError as failure:
        where = getattr(failure, "lineno", None)
        position = f" at line {where}" if where else ""
        return (
            f"This is not valid JSON{position}: {failure}. "
            + (
                "Node reads package.json to resolve every module in that "
                "directory, so a broken one breaks the whole project, not just "
                "this file. "
                if name == "package.json"
                else ""
            )
            + "Send the file again as complete, valid JSON."
        )
    twice = _a_key_given_twice(content)
    if twice:
        return (
            f"This JSON gives the key \"{twice}\" twice in one object. A parser "
            "keeps only the last and drops the other without a word, so one of "
            "the two blocks is not in effect - the usual result of adding a "
            "block that was already there. Keep one, with everything it needs "
            "in it. Send the file again as complete, valid JSON."
        )
    return None


#: Comma repairs tried on one file before it is called broken.
_MOST_COMMAS_PUT_RIGHT = 4


def json_with_its_commas_put_right(content: str) -> tuple[str, list[str]] | None:
    """JSON that fails only for its commas, repaired, with what was done; else None.

    A line edit to a JSON file changes which member is last. Adding a line after
    the last member leaves the old last one without its comma; adding one before
    a closing brace leaves the new one with a comma it must not have. Nothing
    else about the edit is wrong.

    Measured on one run, by the second session reading every failed call: 13 of
    24 were edits to `package.json`, by four stages, each adding one dependency
    or changing the test script - "Expecting ',' delimiter" five times over.
    It is the most expensive file in every run audited that day.

    Only commas, and only where the parser itself says one is missing or one
    too many: a comma is added at the end of the line before the one the parser
    stopped on, or the comma before a closing bracket is removed. The result
    must parse and give no key twice, or nothing is returned and the refusal
    stands exactly as before.
    """
    try:
        json.loads(content)
        return None
    except ValueError:
        pass
    text = content
    done: list[str] = []
    for _ in range(_MOST_COMMAS_PUT_RIGHT):
        try:
            json.loads(text)
            break
        except ValueError as failure:
            message = getattr(failure, "msg", str(failure))
            position = getattr(failure, "pos", None)
            if position is None:
                return None
            before = text[:position].rstrip()
            if message.startswith("Expecting ',' delimiter"):
                # The value before this point ended and another member follows.
                if not before or before[-1] in ",{[:":
                    return None
                line = before.count("\n") + 1
                text = before + "," + text[len(before):]
                done.append(f"a comma was added at the end of line {line}")
            elif (
                message.startswith(("Expecting property name", "Expecting value"))
                and position < len(text) and text[position] in "}]" and before.endswith(",")
            ):
                line = before.count("\n") + 1
                text = before[:-1] + text[len(before):]
                done.append(f"the comma at the end of line {line} was removed")
            elif message.startswith("Illegal trailing comma") and position < len(text) and text[position] == ",":
                # Python 3.13 and later name the comma itself and point at it.
                line = text[:position].count("\n") + 1
                text = text[:position] + text[position + 1:]
                done.append(f"the comma at the end of line {line} was removed")
            else:
                return None
    else:
        return None
    try:
        json.loads(text)
    except ValueError:
        return None
    if not done or _a_key_given_twice(text):
        return None
    return text, done


def _a_key_given_twice(content: str) -> str:
    """The first key that appears twice in one JSON object, or "".

    Legal to a parser and never what was meant. One run's `package.json` held
    two identical `"jest"` blocks after an edit added one that was already
    there, and a stage before it had been refused by the runner for "multiple
    configurations".
    """
    found: list[str] = []

    def pairs(items: list[tuple[str, object]]) -> dict:
        seen: set[str] = set()
        for key, _value in items:
            if key in seen and not found:
                found.append(key)
            seen.add(key)
        return dict(items)

    try:
        json.loads(content, object_pairs_hook=pairs)
    except ValueError:
        return ""
    return found[0] if found else ""


#: Stylesheets, plain and preprocessed. All of them nest with braces and
#: nothing else.
_STYLESHEETS = frozenset({".css", ".scss", ".less"})

_A_STYLE_COMMENT_OR_STRING = re.compile(
    r"/\*.*?\*/|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'", re.S
)


def _unbalanced_stylesheet(content: str) -> str | None:
    """A stylesheet whose braces do not pair, with the line to look at.

    A browser does not refuse one; it recovers, and what it recovers to is not
    what was written. A `}` with nothing open is read as the start of the next
    rule's selector, which makes that selector invalid and drops the whole
    rule - silently. One run shipped a stylesheet with a stray `}` after its
    list rule: every test passed, the review accepted it, and the rule styling
    each task was not applied.

    Braces only, with comments and quoted strings blanked first, so a `}` in a
    `content: "}"` or a comment is not counted. Certain in the way a parse is:
    there is no reading of CSS in which an unpaired brace is intended.
    """
    blanked = _A_STYLE_COMMENT_OR_STRING.sub(
        lambda found: re.sub(r"[^\n]", " ", found.group(0)), content
    )
    open_at: list[int] = []
    for number, line in enumerate(blanked.splitlines(), 1):
        for character in line:
            if character == "{":
                open_at.append(number)
            elif character == "}":
                if not open_at:
                    return (
                        f"The braces in this stylesheet do not pair: the '}}' on line "
                        f"{number} closes nothing. A browser reads it as the start of "
                        "the next rule's selector, which makes that selector invalid "
                        "and drops the rule that follows without any error. Remove "
                        "it, or restore the '{' it was meant to close."
                    )
                open_at.pop()
    if open_at:
        return (
            f"The braces in this stylesheet do not pair: the '{{' opened on line "
            f"{open_at[-1]} is never closed, so every rule after it is read as "
            "part of that block and none of them applies. Close it."
        )
    return None


def structural_problem(relative_path: str, content: str) -> str | None:
    """What is structurally wrong with this file, or None if nothing is.

    Returns prose for the agent, naming the line that actually needs looking
    at rather than the line a parser happens to stop on.
    """
    if not content or not content.strip():
        return None
    suffix = "." + relative_path.rsplit(".", 1)[-1].lower() if "." in relative_path else ""

    if suffix == ".json":
        return _broken_json(relative_path, content)

    if suffix in _STYLESHEETS:
        # The grammar where there is one measured exact, the count where not.
        from app.analysis.grammar_parse import reads_stylesheet, stylesheet_problem

        if reads_stylesheet(relative_path):
            parsed = stylesheet_problem(relative_path, content)
            # The grammar decides whether it is broken; where the fault is a
            # brace, the count says which one in plainer words.
            return None if parsed is None else (_unbalanced_stylesheet(content) or parsed)
        return _unbalanced_stylesheet(content)

    if suffix == ".py":
        try:
            # Compiled, not only parsed: `await` in a plain `def`, `return` or
            # `yield` outside a function and `break` outside a loop pass the
            # parser and fail as the module is imported. Measured live: a test
            # file with `await` in a plain `def` was written without a word,
            # and every test in it failed to collect. Nothing is run.
            compile(content, relative_path or "<file>", "exec", dont_inherit=True)
        except SyntaxError as failure:
            where = f" on line {failure.lineno}" if failure.lineno else ""
            # `def class(x)` reports "invalid syntax" and names a line, which is
            # the JavaScript failure in `app.analysis.reserved_words` with a
            # vaguer message: the line is legal everywhere the word is not
            # reserved, so the line is not the thing to look at.
            try:
                from app.analysis.reserved_words import why_the_name_cannot_work

                reserved = why_the_name_cannot_work(relative_path, content)
            except Exception:  # noqa: BLE001 - a hint on a hint must not fail
                reserved = ""
            return f"Python cannot parse this file{where}: {failure.msg}.{reserved}"
        except ValueError:
            # Null bytes and similar; not a syntax question.
            return None
        return None

    # A language with a parser of its own here is read by that - a grammar
    # sees the missing comma a bracket count cannot. See `grammar_parse` for
    # which languages those are, and why the rest stay with the count below.
    from app.analysis.grammar_parse import is_certain, parse_problem

    parsed = parse_problem(relative_path, content)
    if parsed:
        return parsed
    if is_certain(relative_path):
        # The grammar read it and found nothing: the count, which is cruder, does not overrule it. Measured on a Rust
        # release: `body: &'static str` read as a quote opened at the lifetime, so the count called a test file the
        # compiler had just built (and the grammar parsed) one whose '(' is never closed.
        return None

    if suffix not in _BRACED:
        return None

    # Cheap, exact checks first: these name the fix, where a bracket imbalance
    # can only name a line.
    if suffix in {".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx"}:
        for problem in (
            _commonjs_in_a_module(relative_path, content),
            _unknown_named_imports(content),
        ):
            if problem:
                return problem

    found = _confidently_unbalanced(content)
    if found is None:
        return None
    return (
        f"The brackets in this file do not balance: {found.detail}. "
        "Check the block that should contain line "
        f"{found.line} - when a parser reports a syntax error it names the "
        "line where it gave up, which is usually not the line that is wrong."
    )


#: What may come before a `/` that starts a regular expression literal rather than a division: an operator or an
#: opening, or one of these words.
_BEFORE_A_REGEX = frozenset("(,=:[!&|?{};+-*%<>~^")
_WORDS_BEFORE_A_REGEX = frozenset({"return", "typeof", "instanceof", "in", "of", "new", "delete", "void", "throw",
                                   "case", "do", "else", "yield", "await"})


def outside_every_bracket(text: str, offsets: "list[int] | tuple[int, ...] | set[int]") -> set[int]:
    """Of `offsets` into C-family source `text`, those in its code outside every bracket: a top-level statement.

    One scan that tells a regular expression literal from a division by what precedes the `/` - `_scan` reads
    `/^\\s*\\{/` as an opening brace one way and needs both ways to agree - and reads a template literal's `${...}`
    as code. An offset inside a string, a comment or a literal is not outside. Nothing is, when the scan does not
    find the whole text balanced: what it read is then not the structure a parser reads.
    """
    wanted = set(offsets)
    found: set[int] = set()
    stack: list[str] = []  # "(", "[", "{" or "${" - a template literal's expression
    index, length = 0, len(text)
    previous = ""  # the last significant character of code, or the last word

    def to_the_quote(at: int, quote: str) -> int:
        at += 1
        while at < length and text[at] != quote:
            at += 2 if text[at] == "\\" else 1
        return at + 1

    def through_a_template(at: int) -> tuple[int, bool]:
        """(where scanning resumes, whether it stopped at a `${`) from inside a template literal."""
        while at < length:
            if text[at] == "\\":
                at += 2
            elif text[at] == "`":
                return at + 1, False
            elif text.startswith("${", at):
                return at + 2, True
            else:
                at += 1
        return at, False

    while index < length:
        char = text[index]
        if index in wanted and not stack:
            found.add(index)
        if char.isspace():
            index += 1
        elif text.startswith("//", index):
            newline = text.find("\n", index)
            index = length if newline < 0 else newline
        elif text.startswith("/*", index):
            end = text.find("*/", index + 2)
            index = length if end < 0 else end + 2
        elif char == "/" and (not previous or previous in _BEFORE_A_REGEX or previous in _WORDS_BEFORE_A_REGEX):
            at, in_class = index + 1, False
            while at < length and text[at] != "\n" and (in_class or text[at] != "/"):
                if text[at] == "\\":
                    at += 1
                elif text[at] == "[":
                    in_class = True
                elif text[at] == "]":
                    in_class = False
                at += 1
            if at >= length or text[at] != "/":
                return set()  # not a literal this scan can read: trust nothing
            index = at + 1
            while index < length and (text[index].isalnum() or text[index] == "_"):
                index += 1
            previous = ")"
        elif char in "\"'":
            index, previous = to_the_quote(index, char), ")"
        elif char == "`" or (char == "}" and stack and stack[-1] == "${"):
            if char == "}":
                stack.pop()
            index, opened = through_a_template(index + 1)
            if opened:
                stack.append("${")
                previous = "{"
            else:
                previous = ")"
        elif char in _OPEN:
            stack.append(char)
            index, previous = index + 1, char
        elif char in _CLOSE:
            if not stack or stack[-1] != _CLOSE[char]:
                return set()
            stack.pop()
            index, previous = index + 1, char
        elif char.isalnum() or char in "_$":
            start = index
            while index < length and (text[index].isalnum() or text[index] in "_$"):
                index += 1
            previous = text[start:index]
        else:
            index, previous = index + 1, char
    return found if not stack else set()


__all__ = ["Imbalance", "json_with_its_commas_put_right", "outside_every_bracket", "structural_problem"]
