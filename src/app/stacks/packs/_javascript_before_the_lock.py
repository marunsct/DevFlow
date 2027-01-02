"""What a JavaScript suite's tests expect, type and narrow by, read from their code before the suite is locked.

The readings behind `app.acceptance.read_before_the_lock`. Each says nothing of what it does not read with confidence:
a control found by no name, a value put together at run time, a step made by a helper of the suite's own."""
from __future__ import annotations

import re
from dataclasses import dataclass, replace

from app.stacks.packs._javascript import (
    _A_LOCATOR_BOUND,
    _A_NAMED_LOOKUP,
    _A_PLAIN_STRING,
    _A_PRESS,
    _AN_EXPECT_OF,
    _functions_of,
    _the_arguments,
    _the_closing_paren,
    _the_control_named,
    _the_locator_named,
    _the_spec_tests,
    _the_string,
    _statements,
    _what_a_matcher_says,
    code_only,
)

_A_CALL = re.compile(r"""(?:await\s+)?([A-Za-z_$][\w$]*)\s*\(""")
_A_RETURNED = re.compile(r"""\breturn\s+([^;]+);?\s*$""")
_TO_HAVE_TEXT = re.compile(r"""\s*\.\s*toHaveText\s*\(""")
#: A number and nothing else: `'3'`, `0`, `String(before + 1)`, `` `${before + 1}` ``, `/^\\d+$/`.
_A_NUMBER_ALONE = re.compile(
    r"""(['"`])\s*\d+\s*\1|\d+|String\(\s*[\w$.]+(?:\s*[-+*]\s*[\w$.]+)*\s*\)"""
    r"""|`\$\{\s*[\w$.]+\s*[-+]\s*\d+\s*\}`|/\^\s*(?:\\s\*)?(?:\\d[+*]?|\d+)(?:\\s\*)?\$/""")
#: What may follow a lookup and leave it the same control.
_THE_SAME_CONTROL = re.compile(r"""(?:\s*\.\s*(?:first|last)\s*\(\s*\))?\s*""")


def _the_name_found(expression: str, body: str, before: int, functions: dict[str, str], depth: int = 0) -> str:
    """The name of the control `expression` ends at - not one it only looks inside of; "" when that is not plain."""
    expression = expression.strip().removeprefix("await ").strip()
    if depth > 3:
        return ""
    if re.fullmatch(r"[A-Za-z_$][\w$]*", expression):
        bound = _the_locator_named(body, expression, before)
        return _the_name_found(bound, body, before, functions, depth + 1) if bound else ""
    called = _A_CALL.match(expression)
    if called and called.group(1) in functions and _the_closing_paren(expression, called.end()) == len(expression) - 1:
        inside = functions[called.group(1)].strip()
        returned = _A_RETURNED.search(inside)
        if returned is None and re.search(r"[;{]", inside):
            return ""
        return _the_name_found(returned.group(1) if returned else inside, inside, len(inside), functions, depth + 1)
    lookups = list(_A_NAMED_LOOKUP.finditer(expression))
    if not lookups or not _THE_SAME_CONTROL.fullmatch(_after_its_call(expression, lookups[-1])):
        return ""
    return _the_control_named(expression[lookups[-1].start():], {})


def _after_its_call(expression: str, lookup: re.Match[str]) -> str:
    """What follows the call `lookup` is the start of."""
    closes = _the_closing_paren(expression, expression.index("(", lookup.start()) + 1)
    return expression[closes + 1:] if closes >= 0 else "?"


def numbers_expected_alone(text: str, helpers: str = "") -> list[tuple[int, str, str]]:
    """(line, title, control) where a test expects the whole text of a control found by name to be a number and nothing
    else: `expect(page.getByRole('region', { name: 'Finished' })).toHaveText(String(before + 1))`. The control may be a
    name bound to one, or a function of the file or of `helpers` that returns one."""
    code = code_only(text)
    functions = {**_functions_of(code_only(helpers)), **_functions_of(code)}
    found = []
    for line, title, body in _the_spec_tests(code):
        for expects in _AN_EXPECT_OF.finditer(body):
            closes = _the_closing_paren(body, expects.end())
            matcher = _TO_HAVE_TEXT.match(body, closes + 1) if closes > 0 else None
            ends = _the_closing_paren(body, matcher.end()) if matcher else -1
            given = _the_arguments(body[matcher.end():ends]) if ends > 0 else []
            if not given or not _A_NUMBER_ALONE.fullmatch(given[0]):
                continue
            subject = (_the_arguments(body[expects.end():closes]) or [""])[0]
            if name := _the_name_found(subject, body, expects.start(), functions):
                found.append((line + body.count("\n", 0, expects.start()), title, name))
    return found


_A_BOUND_VALUE = re.compile(r"""\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(""" + _A_PLAIN_STRING + r""")\s*[;\n]""")
_ANY_STRING = re.compile(_A_PLAIN_STRING)
#: A filter by containment: `.includes(marker)`, `.startsWith(marker)`.
_HOLDS_IT = r"""\.\s*(?:includes|startsWith|endsWith)\s*\(\s*{name}\s*(?:\.\s*to(?:Lower|Upper)Case\s*\(\s*\)\s*)?\)"""
_NOTHING_EXPECTED = re.compile(
    r"""toHaveLength\(\s*0\s*\)|toHaveCount\(\s*0\s*\)|\.\s*(?:toBe|toEqual|toStrictEqual)\(\s*(?:0|\[\s*\])\s*\)|toBeFalsy""")
_A_PARAMETER_LIST = r"""(?:function\s+{name}\s*|\b(?:const|let|var)\s+{name}\s*=\s*(?:async\s*)?)\(([^()]*)\)"""


def markers_no_value_holds(text: str) -> list[tuple[int, str, str, str]]:
    """(line, title, marker, a value sent that shares a word with it) where a test narrows what it read to the records
    holding a text, and neither the test nor the rest of the file writes any value that holds it.

    Only where every value is plain: a marker written out and used for nothing but the narrowing, a test that writes
    records and builds no text at run time, and no expectation that nothing is found."""
    code = code_only(text)
    filters: dict[str, int] = {}
    for name, body in _functions_of(code).items():
        listed = re.search(_A_PARAMETER_LIST.format(name=re.escape(name)), code)
        for index, parameter in enumerate(_the_arguments(listed.group(1)) if listed and ".filter" in body else []):
            if re.fullmatch(r"[\w$]+", parameter) and re.search(_HOLDS_IT.format(name=re.escape(parameter)), body):
                filters[name] = index
    every = [_the_string(m.group(0)) for m in _ANY_STRING.finditer(code)]
    found = []
    for line, title, body in _the_spec_tests(code):
        if not re.search(r"\.\s*post\s*\(", body) or "${" in body or _NOTHING_EXPECTED.search(body):
            continue
        # A value a function gives may hold anything.
        if any(name not in filters and re.search(rf"(?<![\w$.]){re.escape(name)}\s*\(", body)
               for name in _functions_of(code)):
            continue
        for bound in _A_BOUND_VALUE.finditer(body):
            name, marker = bound.group(1), _the_string(bound.group(2))
            uses = [m for m in re.finditer(rf"(?<![\w$.]){re.escape(name)}(?![\w$])", body) if m.start() != bound.start(1)]
            narrowing = [m for call, index in filters.items()
                         for m in re.finditer(rf"(?<![\w$.]){re.escape(call)}\s*\(", body)
                         if (given := _the_arguments(body[m.end():_the_closing_paren(body, m.end())])) and index < len(given)
                         and given[index] == name]
            if not narrowing or len(uses) != len(narrowing) or len(marker) < 4:
                continue
            lowered = marker.lower()
            if sum(lowered in value.lower() for value in every) > sum(value == marker for value in every):
                continue
            words = {word for word in re.findall(r"\w{3,}", lowered)}
            sent = next((value for value in (_the_string(m.group(0)) for m in _ANY_STRING.finditer(body, body.find("=>")))
                         if value != marker and words & set(re.findall(r"\w{3,}", value.lower()))), "")
            if sent:
                found.append((line + body.count("\n", 0, bound.start()), title, marker, sent))
    return found


_NARROWED_BY = re.compile(r"""\.\s*filter\s*\(\s*\{\s*hasText\s*:\s*([^{}]+?|`[^`]*`)\s*\}\s*\)\s*$""")
_A_WORD_EXPECTED = re.compile(r"""\s*\.\s*toContainText\s*\(\s*(?:/([\w -]+)/i|(['"])([\w -]+)\2\s*,\s*\{[^{}]*\bignoreCase\s*:\s*true\b[^{}]*\})""")
_AN_ACT_ON_IT = re.compile(r"""\.\s*(?:(?:dbl)?clic[k]|tap|check|uncheck|setChecked|selectOption|fill|press)\s*\(""")


def _the_fixed_text(expression: str) -> str:
    """The text a string or template literal writes out, each value put in at run time one blank mark; "" for others."""
    expression = expression.strip()
    if re.fullmatch(_A_PLAIN_STRING, expression):
        return _the_string(expression)
    if re.fullmatch(r"`(?:[^`\\$]|\$\{[^{}`]*\})*`", expression):
        return re.sub(r"\$\{[^{}`]*\}", "\x00", expression[1:-1])
    return ""


def waits_its_own_text_meets(text: str, helpers: str = "") -> list[tuple[int, str, str, str]]:
    """(line, title, word, own text) where a test acts on an item it found by its own text and then waits for that item
    to show a word, ignoring case, which the text it was found by already holds: the wait is over before the act has
    done anything. A word in the case the test wrote it in, or the whole of its text, is a check that the item is
    still shown, and is left alone."""
    code = code_only(text)
    functions = {**_functions_of(code_only(helpers)), **_functions_of(code)}
    whole = code_only(helpers) + "\n" + code
    found = []
    for line, title, body in _the_spec_tests(code):
        items: dict[str, str] = {}
        acted: set[str] = set()
        for offset, statement in _statements(body[body.find("=>") + 2:].lstrip().removeprefix("{")):
            bound = _A_LOCATOR_BOUND.match(statement)
            if bound and (own := _the_fixed_text(_narrowed_by(bound.group(2).strip(), functions, whole))):
                items[bound.group(1)] = own
                continue
            for name, own in items.items():
                expects = re.search(rf"\bexpect\s*\(\s*{re.escape(name)}\s*\)", statement)
                if expects is None:
                    if re.search(rf"(?<![\w$.]){re.escape(name)}\s*\.", statement) and _AN_ACT_ON_IT.search(statement):
                        acted.add(name)
                    continue
                waits = _A_WORD_EXPECTED.match(statement, expects.end())
                word = (waits.group(1) or waits.group(3)).strip() if waits else ""
                plain = own.replace("\x00", " ").strip()
                if (word and name in acted and word not in plain and word.lower() in plain.lower()
                        and word.lower() != plain.lower()):
                    at = body.find(statement.strip())
                    found.append((line + body.count("\n", 0, max(at, 0)), title, word, own.replace("\x00", "...")))
    return found


def _narrowed_by(expression: str, functions: dict[str, str], code: str) -> str:
    """The expression of the text `expression` is narrowed by, itself or through a function that returns such an item."""
    direct = _NARROWED_BY.search(expression)
    if direct:
        return direct.group(1)
    called = _A_CALL.match(expression)
    if not called or called.group(1) not in functions or _the_closing_paren(expression, called.end()) != len(expression) - 1:
        return ""
    inside = functions[called.group(1)].strip().rstrip(";").strip()
    returned = _A_RETURNED.search(inside)
    given = _NARROWED_BY.search((returned.group(1) if returned else inside).strip())
    listed = re.search(_A_PARAMETER_LIST.format(name=re.escape(called.group(1))), code)
    parameters = [p.split("=")[0].strip() for p in _the_arguments(listed.group(1))] if listed else []
    arguments = _the_arguments(expression[called.end():-1])
    if not given or given.group(1) not in parameters or parameters.index(given.group(1)) >= len(arguments):
        return ""
    return arguments[parameters.index(given.group(1))]


@dataclass(frozen=True)
class FormSent:
    """One control pressed by a page test, with the fields it gave a value since the press before."""

    line: int
    title: str
    fields: tuple[str, ...]
    press: str
    #: The texts the assertions up to the next step name, and "(none)" where one wants something not shown.
    said: str
    #: Whether nothing but opening the page came before the first field.
    first: bool = False


_A_VALUE_GIVEN = re.compile(
    r"""\.\s*(?:fill|type|pressSequentially|selectOption|check|uncheck|setChecked|setInputFiles)\s*\(""")
_OPENS_THE_PAGE = re.compile(r"""\.\s*goto\s*\(""")
#: A step that is not one of these may fill anything: a helper of the suite's own given the page, a key, a script.
_UNREAD_STEP = re.compile(r"""\bawait\s+(?!expect\b)(?:[A-Za-z_$][\w$]*\s*\([^()]*\b\w*[pP]age\b|[\w$.]*\bkeyboard\b)|\.\s*evaluate\s*\(""")


_NONE_SHOWN = re.compile(r"""toHaveCount\(\s*0|toBeHidden|\bnot\s*\.\s*toBe(?:Visible|Attached)""")


def forms_sent(text: str) -> list[FormSent]:
    """Each control a page test presses after giving fields found by name a value, in order; a press after a step this
    does not read is left out."""
    found: list[FormSent] = []
    for line, title, body in _the_spec_tests(code_only(text)):
        held: dict[str, str] = {}
        fields: list[str] = []
        known = opened = True
        begins = body.find("=>") + 2
        sent = False
        for offset, statement in _statements(body[begins:]):
            at = line + body.count("\n", 0, begins + offset + len(statement) - len(statement.lstrip()))
            bound = _A_LOCATOR_BOUND.match(statement)
            if _AN_EXPECT_OF.search(statement):
                if sent:
                    more = _what_a_matcher_says(statement) + (" (none)" if _NONE_SHOWN.search(statement) else "")
                    found[-1] = replace(found[-1], said=f"{found[-1].said} {more}".strip())
            elif _UNREAD_STEP.search(statement):
                known, fields, opened = False, [], False
            elif given := _A_VALUE_GIVEN.search(statement):
                name = _the_control_named(re.sub(r"^\s*await\s+", "", statement[:given.start()]), held)
                known = known and bool(name)
                fields.append(name)
            elif pressed := _A_PRESS.search(statement):
                press = _the_control_named(re.sub(r"^\s*await\s+", "", statement[:pressed.start()]), held)
                sent = bool(known and press and fields)
                if sent:
                    found.append(FormSent(at, title, tuple(fields), press, "", opened))
                fields, known, opened = [], True, False
            elif _OPENS_THE_PAGE.search(statement):
                fields, known, opened = [], True, True
            elif bound:
                held[bound.group(1)] = _the_control_named(bound.group(2), held)
    return found
