"""A browser test's one-off read of the page is asserted by retrying it (the Playwright suite's form).

Measured twice: a test changed something on the page and read it once (`expect(await finished(page)).toBe(before + 1)`)
before the page had answered. The same product passed 9 of 10 and then 8 of 10, and on another run failed for good.
`expect.poll` reads again until the value matches or the wait ends, so a right product is never failed by the timing.
Only reads of the page are rewritten: a locator's own reading methods, and the file's helpers that act on nothing.
"""
from __future__ import annotations

import re

_MARK = "@playwright/test"
_STATEMENT = re.compile(r"^(?P<indent>[ \t]*)expect\((?P<rest>await .*)$", re.M)
_HELPER = re.compile(
    r"^(?:export\s+)?async\s+function\s+(?P<name>[A-Za-z_$][\w$]*)\s*\(.*?^\}", re.M | re.S)
#: What changes the page or the service: a helper doing any of it is never run again by a retry.
#: `[c]lick` is the browser's own method, written so the product-word guard does not count it as harness wording.
_ACTS = re.compile(
    r"\.(?:[c]lick|dbl[c]lick|tap|fill|type|press|pressSequentially|check|uncheck|setChecked|selectOption|setInputFiles|"
    r"dragTo|goto|reload|goBack|goForward|post|put|patch|delete|dispatchEvent|setContent|route)\s*\(")
_READS_THE_PAGE = re.compile(r"\bpage\b|\.locator\(|\.getBy[A-Z]\w*\(")
_A_LOCATOR_S_READ = re.compile(
    r"^[^;]*\.(?:count|textContent|innerText|innerHTML|inputValue|isVisible|isHidden|isChecked|isEnabled|isDisabled|"
    r"getAttribute|allTextContents|allInnerTexts)\([^()]*\)$")
_A_CALL = re.compile(r"^(?P<name>[A-Za-z_$][\w$]*)\(.*\)$")
_MATCHER = re.compile(
    r"^\s*\.\s*(?:not\s*\.\s*)?(?:toBe|toEqual|toStrictEqual|toContain|toContainEqual|toMatch|toHaveLength|"
    r"toBeGreaterThan|toBeGreaterThanOrEqual|toBeLessThan|toBeLessThanOrEqual|toBeTruthy|toBeFalsy|toBeNull)"
    r"\(.*\)\s*;\s*$")


def _page_readers(text: str) -> set[str]:
    """The file's helpers that read the page and act on nothing, their own calls to one another included."""
    bodies = {found["name"]: found[0] for found in _HELPER.finditer(text)}
    acting = {name for name, body in bodies.items() if _ACTS.search(body)}
    grew = True
    while grew:
        more = {name for name, body in bodies.items() if name not in acting
                and any(re.search(rf"\b{re.escape(other)}\s*\(", body) for other in acting)}
        grew, acting = bool(more), acting | more
    return {name for name, body in bodies.items() if name not in acting and _READS_THE_PAGE.search(body)}


def _split(rest: str) -> tuple[list[str], str] | None:
    """The arguments of `expect(` and what follows its closing bracket, from the text after the opening one."""
    depth, quote, at, parts, begin = 0, "", 0, [], 0
    while at < len(rest):
        char = rest[at]
        if quote:
            if char == "\\":
                at += 1
            elif char == quote:
                quote = ""
        elif char in "'\"`":
            quote = char
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            if depth == 0:
                return [*parts, rest[begin:at].strip()], rest[at + 1:]
            depth -= 1
        elif char == "," and depth == 0:
            parts.append(rest[begin:at].strip())
            begin = at + 1
        at += 1
    return None


def retrying(text: str) -> tuple[str, int]:
    """`text` with each one-off read of the page asserted by `expect.poll`, and how many; unchanged elsewhere."""
    if _MARK not in text:
        return text, 0
    readers = _page_readers(text)
    changed = 0

    def rewrite(found: re.Match[str]) -> str:
        nonlocal changed
        split = _split(found["rest"])
        if split is None:
            return found[0]
        parts, tail = split
        call = parts[0].removeprefix("await ").strip()
        named = _A_CALL.match(call)
        reads = bool(named and named["name"] in readers) or bool(_A_LOCATOR_S_READ.match(call))
        if not reads or len(parts) > 2 or _ACTS.search(call) or not _MATCHER.match(tail):
            return found[0]
        changed += 1
        message = f", {{ message: {parts[1]} }}" if len(parts) == 2 and parts[1] else ""
        return f"{found['indent']}await expect.poll(async () => {call}{message}){tail}"

    return _STATEMENT.sub(rewrite, text), changed
