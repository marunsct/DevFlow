"""A brief built in parts has one verdict, given on its last part about the whole product (LF.2594).

Each part is a run of its own, so its release reads the part's own brief and its own record: the last part's said
"delivered" of a product an earlier part had left a criterion out of, and a middle part's said "delivered" or "not
deliverable" of a third of a product. So the last part's release reads the whole brief (`with_the_whole_brief`) and names
what the earlier parts left open that nothing proved since (`what_the_earlier_parts_left`); a middle part the next one is
built on has no verdict (`no_verdict_yet`); and one that ends its chain says so and blocks (`the_chain_ends_here`).

Every function answers as if it were not there for a run that builds no part. None raises.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

from app.observability.degraded import degraded

#: The line on a middle part's page in place of a verdict.
NO_VERDICT = ("No verdict is given on it: the next part is built on it, and the verdict is given on the last part, about "
              "the whole product.")
#: How the gap of a part its chain cannot go on from begins; it blocks (`completion_verdict._BLOCKS`).
ENDS_HERE = "The product is not ready to release, nor to build the next part on"
#: The gap of a whole product that no longer does what an earlier part built; it blocks too. A criterion is judged by its
#: own part's tests, so no other line of the release says it.
EARLIER_TESTS_FAIL = "The product is not ready to release: tests of the earlier parts of this brief fail"
#: A review's finding is the state of the run that read it: no check of a later part's release measures it again.
_A_REVIEW_S = re.compile(r"\breview\b", re.I)


def _part_of(chained: Any) -> tuple[list[dict[str, Any]], int] | None:
    parts = chained.get("parts") if isinstance(chained, Mapping) else None
    index = chained.get("this_part") if isinstance(chained, Mapping) else None
    if not parts or not isinstance(index, int) or not 0 <= index < len(parts):
        return None
    return list(parts), index


def _of_the_state(state: Any) -> tuple[list[dict[str, Any]], int] | None:
    return _part_of(state.get("chained_parts") if hasattr(state, "get") else None)


def with_the_whole_brief(state: Any) -> Any:
    """`state` with its document the whole brief's text when its run builds the last part of one; `state` itself for
    any other run."""
    try:
        here = _of_the_state(state)
        document = state.get("document") if here else None
        if here is None or document is None or here[1] != len(here[0]) - 1:
            return state
        texts = [str(part.get("adds") or "").strip() for part in here[0]]
        return {**state, "document": replace(document, text="\n\n".join(texts) + "\n")} if all(texts) else state
    except Exception as error:  # noqa: BLE001 - the release reads the part's own brief, as before
        degraded("whole_product.brief", error)
        return state


def what_the_earlier_parts_left(state: Any, root: str | Path) -> list[str]:
    """The gaps the last part's release adds to its own: the earlier parts' tests that fail now, each criterion an earlier part left unproven that nothing has
    proven since, as a stated cut, and each review finding of an earlier part's release. [] for any other run."""
    try:
        here = _of_the_state(state)
        if here is None or here[1] == 0 or here[1] != len(here[0]) - 1:
            return []
        from app.acceptance import suite
        from app.graph import part_ending
        from app.graph.ruled_wrong import is_ruled_wrong

        parts, index = here
        result = suite.last_result(root) or {}
        broken = part_ending.earlier_tests_broken(
            result, [name for entry in parts[index - 1].get("open") or []
                     for name in [*(entry.get("tests") or []), *(entry.get("ruled_wrong") or [])]],
            lambda name: is_ruled_wrong(root, name))
        # This run's own criterion of the same text is measured, and named when it is open, by its own release.
        own = {part_ending.key_of(criterion.text) for criterion in suite.criteria(root)}
        gaps = [f"{EARLIER_TESTS_FAIL}: {'; '.join(broken[:5])}"] if broken else []
        for entry in part_ending.still_open(parts[index - 1].get("open") or [], result):
            if part_ending.key_of(entry.get("text")) in own:
                continue
            number = int(entry.get("part") or 0)
            title = str(parts[number - 1].get("title") or "") if 0 < number <= len(parts) else ""
            gaps.append(f"{entry.get('id')} ships deferred, unproven by the suite: of part {number} ({title}), "
                        f"\"{' '.join(str(entry.get('text') or '').split())}\""
                        + (f" - {entry['why']}" if entry.get("why") else ""))
        for number, part in enumerate(parts[:index], start=1):
            gaps += [f"Found when part {number} of this brief was released, and not read again since: {found}"
                     for found in part.get("findings") or [] if _A_REVIEW_S.search(str(found)[:160])]
        return gaps
    except Exception as error:  # noqa: BLE001 - the release's own gaps stand
        degraded("whole_product.earlier_parts", error)
        return []


def the_chain_ends_here(number: int, of: int, why: str) -> str:
    """The gap of a released part the next one cannot be built on."""
    return f"{ENDS_HERE}: part {number} of {of} of this brief, {why}"


def no_verdict_yet(state: Any, gaps: Any) -> bool:
    """Whether a completed run built a part that is not the last and that the next part is built on."""
    here = _of_the_state(state)
    return here is not None and here[1] < len(here[0]) - 1 and not any(
        str(gap).startswith(ENDS_HERE) for gap in gaps or [])


def on_its_page(plan: Any) -> str:
    """The line that stands for the verdict on the page of a middle part the next one is built on; "" for any other.
    The plan kept with a part names the runs up to that part's own."""
    from app.graph.chained_parts import goes_on

    parts = list((plan or {}).get("parts") or [])
    here = max((n for n, part in enumerate(parts) if part.get("run_id")), default=-1)
    if here < 0 or here == len(parts) - 1 or not goes_on(parts[here].get("outcome")):
        return ""
    return f"**Part {here + 1} of {len(parts)} of a brief built in parts, not the whole product.** {NO_VERDICT}"


__all__ = ["EARLIER_TESTS_FAIL", "ENDS_HERE", "NO_VERDICT", "no_verdict_yet", "on_its_page", "the_chain_ends_here",
           "what_the_earlier_parts_left", "with_the_whole_brief"]
