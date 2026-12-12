"""A library's contract call line the product fails, judged once against the brief (behind `CONTRACT_EXAMPLE_JUDGED`).

Measured on a library run: 8 of 8 hidden tests, 7 of 7 edge tests and all 37 locked tests passed, and the release was
"not deliverable" on one line, `AC-6 call textkit.title_case("HELLO world\\tmixed CASE") -> "Hello World\\tmixed Case"`
("it returned 'Hello World\\tMixed Case'"). The brief says a word is a run of non-whitespace and each word's first
letter is upper-cased, so the product was right; the specification's example, which the architect made up, was not.
The locked suite did not make that call, so the rule that holds a line to the suite's own assertion of its call
(`contract_calls.held_to_the_suite`) could not reach it.

So where a call line's call returned another value than the line gives, the whole locked suite passes, and no locked
test asserts that call, one model call reads the brief, the line and what the product returned, and says whether the
product follows the brief. Only a clear "yes" makes the line a note (`NOTE_START`, which `completion_verdict` reads as
a note); "no", a failed call or a reply that cannot be read leaves the line blocking, as before. A model's judgement can
be wrong, so a switch until measured.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Callable

from pydantic import BaseModel

from app.switches import BUILT_SWITCHES_GO_ON, declare_switch, is_on

logger = logging.getLogger(__name__)

#: Off in code like every switch; the compose file says whether it is on.
ON_BY_DEFAULT = False

#: The start of the note a line judged against the brief leaves; `completion_verdict` reads it as a note.
NOTE_START = "The specification's example "
#: The words its note gives, which the audit's switch-firing check reads.
SAID = "disagrees with the brief; the product follows the brief"
#: The stage its model call is recorded under.
STAGE = "release"
#: The most lines one release asks about; any past them stay blocking.
MOST_JUDGED = 5
#: The most tokens the verdict's reply may take, its reasoning included.
REPLY_TOKENS = 8_000
#: What the product said when it returned another value (`contract_calls`' script).
_RETURNED = "it returned "

SYSTEM = ("You judge one example in a product's specification against the product's brief. The brief is the "
          "authority: the specification was written from it and may be wrong.")


class Verdict(BaseModel):
    """Whether the product's result, not the example's, is the one the brief asks for."""

    product_follows_brief: bool
    reason: str = ""


#: Given the brief, the call, the result the line gives and what the product returned: the verdict, or None.
Judge = Callable[[str, str, str, str], "Verdict | None"]


def enabled() -> bool:
    return is_on("CONTRACT_EXAMPLE_JUDGED", ON_BY_DEFAULT)


def request(brief: str, call: str, expected: str, returned: str) -> str:
    """What the model is asked about one call line."""
    return (
        f"The brief:\n\n{brief.strip()}\n\n"
        "The specification gives this example of the library's interface, a call and the result it gives:\n\n"
        f"    {call} -> {expected}\n\n"
        f"The delivered product gives instead:\n\n    {returned}\n\n"
        "Both are written as source-code literals: \\t is a tab and \\n a newline.\n\n"
        "Read what the brief itself says of this behaviour and decide whether the product's result is the one the "
        "brief asks for and the example's is not. Answer true only when the brief's own words settle it for the "
        "product. Answer false when they back the example, say nothing of it, or could be read either way.\n\n"
        'Reply with one JSON object and nothing else: {"product_follows_brief": true or false, '
        '"reason": "one sentence that quotes the brief"}'
    )


def judge_with(model_for: Callable[[], Any]) -> Judge:
    """A judge that asks the model `model_for()` builds, built at its first question. Never raises."""
    built: list[Any] = []

    def judge(brief: str, call: str, expected: str, returned: str) -> Verdict | None:
        try:
            if not built:
                built.append(model_for())
            model = built[0]
            if model is None:
                return None
            from langchain_core.messages import HumanMessage, SystemMessage

            from app.agents.answered_in_parts import _read
            from app.models.reply_text import reply_text
            from app.observability.direct_calls import config_for_this_run

            reply = model.invoke([SystemMessage(content=SYSTEM),
                                  HumanMessage(content=request(brief, call, expected, returned))],
                                 max_tokens=REPLY_TOKENS, **config_for_this_run(STAGE))
            found = _read(reply_text(reply), Verdict)
            return found if isinstance(found, Verdict) else None
        except Exception:  # noqa: BLE001 - no verdict: the line stays as it was
            logger.warning("Could not judge a contract call line against the brief", exc_info=True)
            return None

    return judge


def _the_suite_passes(root: Path) -> bool:
    from app.acceptance import suite

    result = suite.last_result(root) or {}
    return (bool(result.get("ran")) and int(result.get("exit_code") or 0) == 0
            and int(result.get("failed") or 0) == 0 and int(result.get("passed") or 0) > 0)


def set_aside(failed: list[tuple[Any, str]], root: str | Path, brief: str | None,
              judge: Judge | None) -> tuple[list[tuple[Any, str]], list[str]]:
    """(the call lines still failed, a note for each the brief backs the product on) from `failed`, each a line and
    what its call said. Only a line whose call returned another value, on a product that passes the whole locked suite,
    whose call no locked test asserts, is asked about; every other line, and any line when the switch is off, there is
    no brief or no judge, stays failed. Never raises."""
    if not failed or judge is None or not str(brief or "").strip() or not enabled():
        return list(failed), []
    try:
        from app.acceptance import contract_calls, suite

        root = Path(root)
        if not _the_suite_passes(root):
            return list(failed), []
        asserted = contract_calls.what_the_suite_asserts(suite.directory(root))
        still: list[tuple[Any, str]] = []
        notes: list[str] = []
        asked = 0
        for check, said in failed:
            key = contract_calls.call_key(check.call)
            if (asked >= MOST_JUDGED or not check.returns or check.raises or not said.startswith(_RETURNED)
                    or key is None or key in asserted):
                still.append((check, said))
                continue
            asked += 1
            returned = said[len(_RETURNED):].strip()
            verdict = judge(str(brief), check.call, check.returns, returned)
            if verdict is None or verdict.product_follows_brief is not True:
                still.append((check, said))
                continue
            reason = " ".join(str(verdict.reason or "").split())[:300] or "no reason given"
            charged = f"[{check.criterion}] " if check.criterion else ""
            notes.append(f"{NOTE_START}{charged}{check.call} -> {check.returns} {SAID}, which gives {returned}: "
                         f"{reason}")
        return still, notes
    except Exception:  # noqa: BLE001 - nothing judged: every line stays failed
        logger.debug("Could not judge the contract's failed call lines", exc_info=True)
        return list(failed), []


__all__ = ["MOST_JUDGED", "NOTE_START", "ON_BY_DEFAULT", "SAID", "SYSTEM", "Verdict", "enabled", "judge_with",
           "request", "set_aside"]


declare_switch("CONTRACT_EXAMPLE_JUDGED", "Contract probes", on=BUILT_SWITCHES_GO_ON, signal=SAID,
               review_by="2027-01-15")
