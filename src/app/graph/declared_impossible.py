"""The locked tests a fixer declared impossible are the first a dispute shows, and none is lost (LF.2472).

Measured on a medium run: a fixer quoted the line of a locked test no product could pass and changed nothing. The
dispute held for it was shown six other failing tests, its most at once, and ruled none wrong. Nothing said the one it
was held for had not been shown, the harness took it as ruled for the test, and the product shipped not deliverable.

So a failing test that a builder's or fixer's answer names - by its title, or by quoting a line of its code - or that
waits for a ruling (`locked_test_judged_first`) is shown before any other. One that still finds no room is kept and is
first at the next dispute, and the dispute's record names it. Never raises.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Mapping, Sequence

logger = logging.getLogger(__name__)

#: In the rulings' file: the tests declared impossible that no dispute has shown yet, each with what was said.
NOT_REACHED = "declared_not_reached"
MOST_SAID_CHARS = 600
#: A quoted piece this long is a line of one test, not a word many share.
LEAST_QUOTED_CHARS = 20
_QUOTED = re.compile(r"`([^`\n]+)`")


def _said(state: Any) -> list[str]:
    """What builders and fixers said stood in their way: every blocker, and the decisions of an answer that changed no
    file."""
    from app.graph.locked_test_judged_first import _blockers, _field

    outputs = state.get("specialist_outputs") or {}
    idle = [line for output in (outputs.values() if isinstance(outputs, dict) else ())
            if not _field(output, "changed_files") for line in _field(output, "decisions")]
    return [" ".join(str(line).split()) for line in [*_blockers(state), *idle]]


def _quotes(said: str, code: str) -> bool:
    flat = " ".join(code.split())
    return any(len(piece := " ".join(quoted.split())) >= LEAST_QUOTED_CHARS and piece in flat
               for quoted in _QUOTED.findall(said))


def declared(state: Any, root: str | Path, failing: Sequence[tuple[str, str, str]]) -> dict[str, str]:
    """{failing test's name: what was said of it}, those a dispute has not reached yet first."""
    try:
        from app.acceptance import suite
        from app.graph.locked_test_judged_first import _read, names_the_test, title_of

        kept = _read(root)
        unreached, awaiting = kept.get(NOT_REACHED) or {}, kept.get("awaiting") or {}
        found = {name: str(unreached[title_of(name)]) for name, _, _ in failing if title_of(name) in unreached}
        said = _said(state)
        bodies = suite.test_bodies(root) if said else {}
        for name, _, _ in failing:
            if name in found:
                continue
            code = suite._the_body_of(name, bodies) or ""  # noqa: SLF001 - the suite's own reading of a test
            line = next((s for s in said if names_the_test(s, name) or (code and _quotes(s, code))), "")
            if line:
                found[name] = line[:MOST_SAID_CHARS]
            elif title_of(name) in awaiting:
                found[name] = "; ".join(map(str, (awaiting[title_of(name)] or {}).get("why") or []))[:MOST_SAID_CHARS]
        return found
    except Exception:  # noqa: BLE001 - the tests are shown in their order, as before
        logger.debug("Could not read which locked tests were declared impossible", exc_info=True)
        return {}


def not_reached(root: str | Path, said: Mapping[str, str], shown: Sequence[str]) -> list[str]:
    """The declared tests this dispute did not show, kept for the next one; those it showed are kept no longer."""
    try:
        from app.graph.locked_test_judged_first import _read, _write, title_of

        left = {name: why for name, why in said.items() if name not in shown}
        data = _read(root)
        kept = {title_of(name): why for name, why in left.items()}
        if kept != (data.get(NOT_REACHED) or {}):
            data[NOT_REACHED] = kept
            _write(root, data)
        if left:
            logger.warning("Declared impossible and not shown to this dispute, first at the next: %s", "; ".join(left))
        return list(left)
    except Exception:  # noqa: BLE001 - not recorded
        logger.debug("Could not keep the declared tests a dispute did not show", exc_info=True)
        return []


def for_the_judge(said: Mapping[str, str], shown: Sequence[str]) -> str:
    """What was said of the tests shown, for the judge's request; "" when nothing was."""
    lines = [f"- `{name}`: {why}" for name, why in said.items() if name in shown and why]
    return ("--- What a builder or fixer said of these tests ---\n" + "\n".join(lines) + "\n"
            "Each says the test cannot pass. It is a claim, not proof: check it against the test's code and the brief, "
            "and rule on each of these tests.\n\n") if lines else ""


__all__ = ["NOT_REACHED", "declared", "for_the_judge", "not_reached"]
