"""What a release hold was for, and whether the pass it ordered changed the product.

Measured over 37 holds of one batch of runs: three passes planned a fix nobody built, the release after each judged the
same files again, and nothing said so. Here each hold keeps the product's fingerprint and its reason, and the next
release names a hold whose pass changed nothing. Pure but for reading the fingerprint.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

#: The state key a hold is kept under.
HELD_ON = "release_held_on"
#: How the release's note begins; a note, never a gap that blocks (`completion_verdict`).
CHANGED_NOTHING = "The release was held for one more pass and that pass changed no file of the product. It was held for"


def held_on(root: str | Path, what_for: str) -> dict[str, Any]:
    """The state update of a hold made now."""
    from app.acceptance.unstable import fingerprint

    return {HELD_ON: {"product": fingerprint(root), "for": " ".join(str(what_for or "").split())[:400]}}


def changed_nothing(state: Mapping[str, Any], product: str) -> list[str]:
    """The note of a hold whose pass left the product exactly as it was; [] otherwise, or when it cannot be told."""
    held = state.get(HELD_ON) or {}
    if not product or held.get("product") != product:
        return []
    return [f"{CHANGED_NOTHING}: {held.get('for')}"]


__all__ = ["CHANGED_NOTHING", "HELD_ON", "changed_nothing", "held_on"]
