"""A locked test's expected value, once a repair corrects it, corrected the same in every other locked test (LF.2111).

Measured on a library run: two locked files each expected the same wrong value of one call with one input, a pair no
product meeting the criterion gives. A dispute ruled the test wrong and the repair corrected the copy it was sent for;
the other copy stayed locked, failed at the release, and the criterion shipped as not delivered.

So when a repair is open, the harness reads, with no model, each test the repair was sent for as it was locked and as it
is now. A line changed in one literal only - the same text around it, one string or number replaced - whose line makes
a call with arguments that does not hold the literal (`fmt("a  b")`, the input) is a corrected expectation: (that
call, the old literal, the new one). Every other test of the suite's locked files whose line makes
the same call, character for character, and holds the same old literal once, has that literal replaced on that line and
joins the repair, so the put-back of tests the repair was not sent for keeps it. Nothing else is changed: a different
input, a different old value, a call spread over lines, or a literal written with other quotes is left to the dispute.
"""

from __future__ import annotations

import difflib
import logging
import re
from pathlib import Path
from typing import NamedTuple

from app.acceptance import suite

logger = logging.getLogger(__name__)

#: A literal a test expects: a quoted string (no template in it) or a number.
_A_LITERAL = re.compile(r"""'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"|`(?:\\.|[^`\\$\n])*`"""
                        r"|(?<![\w.])-?\d+(?:\.\d+)?(?![\w.])")
#: A call's name and its opening bracket: `fmt(`, `lib.fmt(`.
_A_CALL = re.compile(r"(?<![\w.])((?:[A-Za-z_]\w*\.)*[A-Za-z_]\w*)\s*\(")
#: Calls that check, not calls that compute the value checked.
_CHECKS = re.compile(r"^(?:expect|assert\w*|to[A-Z]\w*|should\w*|equal\w*|eq|is|not|ok|deepEqual|strictEqual)$")


class Correction(NamedTuple):
    """An expected value a repair corrected: where it is read (the call), what it was, what it is."""

    call: str
    old: str
    new: str


def _the_close(line: str, opening: int) -> int:
    """Where the bracket opened at `opening` closes, strings read past; -1 when it does not on this line."""
    depth, quote, at = 0, "", opening
    while at < len(line):
        char = line[at]
        if quote:
            if char == "\\":
                at += 1
            elif char == quote:
                quote = ""
        elif char in "'\"`":
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return at
        at += 1
    return -1


def _the_call_read(line: str, literal: tuple[int, int]) -> str:
    """The longest call with arguments on `line` that is not a check and does not hold the span `literal`; ""."""
    found = []
    for match in _A_CALL.finditer(line):
        name = match.group(1)
        if _CHECKS.match(name.rsplit(".", 1)[-1]):
            continue
        close = _the_close(line, match.end() - 1)
        if close < 0 or not line[match.end():close].strip():
            continue
        if match.start() < literal[1] and literal[0] <= close:
            continue
        # Read without the module it is called through: `wordlib.headline(` and `headline(` are one call.
        found.append(line[match.start() + len(name) - len(name.rsplit(".", 1)[-1]):close + 1])
    return max(found, key=len, default="")


def _one_literal_changed(old: str, new: str) -> tuple[tuple[int, int], str, str] | None:
    """(the old literal's span, the old literal, the new) when `new` is `old` with one literal replaced; else None."""
    olds, news = list(_A_LITERAL.finditer(old)), list(_A_LITERAL.finditer(new))
    if len(olds) != len(news) or not olds:
        return None
    masked = lambda text, found: "".join(  # noqa: E731 - the text between the literals
        text[(found[i - 1].end() if i else 0):m.start()] for i, m in enumerate(found)) + text[found[-1].end():]
    if masked(old, olds) != masked(new, news):
        return None
    differ = [(o, n) for o, n in zip(olds, news) if o.group(0) != n.group(0)]
    if len(differ) != 1:
        return None
    o, n = differ[0]
    return (o.start(), o.end()), o.group(0), n.group(0)


def corrections(locked: str, repaired: str) -> list[Correction]:
    """Each expected value the repair of one test corrected, read from its text as locked and as repaired."""
    before, after = locked.splitlines(), repaired.splitlines()
    found: list[Correction] = []
    for kind, i1, i2, j1, j2 in difflib.SequenceMatcher(a=before, b=after, autojunk=False).get_opcodes():
        if kind != "replace" or i2 - i1 != j2 - j1:
            continue
        for old, new in zip(before[i1:i2], after[j1:j2]):
            changed = _one_literal_changed(old, new)
            if changed is None:
                continue
            span, was, now = changed
            call = _the_call_read(old, span)
            if call:
                found.append(Correction(call, was, now))
    return list(dict.fromkeys(found))


def _corrected(block: str, made: list[Correction]) -> str:
    """`block` with each line that makes a corrected call and holds its old value once given the new value."""
    lines = block.split("\n")
    for at, line in enumerate(lines):
        for correction in made:
            call = re.compile(r"(?<![\w])" + re.escape(correction.call))
            literals = [m for m in _A_LITERAL.finditer(line) if m.group(0) == correction.old]
            if not call.search(line) or len(literals) != 1:
                continue
            hit = literals[0]
            if any(m.start() <= hit.start() < m.start() + len(correction.call) for m in call.finditer(line)):
                continue  # the old value is the call's own argument here, not what it is expected to give
            line = line[:hit.start()] + correction.new + line[hit.end():]
        lines[at] = line
    return "\n".join(lines)


def repaired_alike(repo_root: str | Path) -> list[str]:
    """Correct, in every other test of the suite's locked files, each expected value the open repair corrected; one
    line for each test changed. Those tests join the repair. Never raises."""
    try:
        state = suite._state(repo_root)  # noqa: SLF001 - the suite's own record
        under_repair = [str(name) for name in state.get("repairing") or []]
        if "lock" in state or not under_repair:
            return []
        root = Path(repo_root)
        locked = suite._the_files_of(root / suite.SNAPSHOT_DIR)  # noqa: SLF001
        now = {path.relative_to(root).as_posix(): path.read_text(encoding="utf-8", errors="replace")
               for path in suite.suite_files(repo_root)}
        sent = lambda title: any(suite._same_test(title, name) for name in under_repair)  # noqa: E731, SLF001
        made: list[Correction] = []
        for relative, text in now.items():
            if relative not in locked or text == locked[relative]:
                continue
            before = suite._tests_by_name(relative, locked[relative])  # noqa: SLF001
            after = suite._tests_by_name(relative, text)  # noqa: SLF001
            for title, block in after.items():
                if title in before and block != before[title] and sent(title):
                    made.extend(corrections(before[title], block))
        if not made:
            return []
        changed: list[str] = []
        joined: list[str] = []
        for relative, text in now.items():
            if relative not in locked:
                continue
            result = text
            for title, block in suite._tests_by_name(relative, text).items():  # noqa: SLF001
                if sent(title):
                    continue
                fixed = _corrected(block, made)
                if fixed != block and result.count(block) == 1:
                    result = result.replace(block, fixed, 1)
                    joined.append(title)
                    changed.append(f"`{relative}` › `{title}`")
            if result != text:
                (root / relative).write_text(result, encoding="utf-8")
        if joined:
            state = suite._state(repo_root)  # noqa: SLF001
            state["repairing"] = sorted({*state.get("repairing", []), *joined})
            suite._save_state(repo_root, state)  # noqa: SLF001
            logger.warning("Corrected the same expected value in %d other locked test(s): %s", len(changed),
                           "; ".join(changed[:8]))
        return changed
    except Exception:  # noqa: BLE001 - the other copies stay as locked, as before
        logger.debug("Could not correct the same expected value in the other locked tests", exc_info=True)
        return []


__all__ = ["Correction", "corrections", "repaired_alike"]
