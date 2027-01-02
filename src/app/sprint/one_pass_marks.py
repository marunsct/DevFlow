"""What the Sprint Record says of a review finding answered in one pass over a green product (`graph.one_pass_when_green`)."""
from __future__ import annotations

from typing import Any, Mapping

#: The key a finding carries once it was in a pass.
MARK = "one_pass"
#: What became of it: its fix kept and the code it quoted gone; its fix kept and nothing to check it by; open.
FIXED, GIVEN, OPEN = "fixed", "given one fix", "open"


def became(finding: Mapping[str, Any]) -> str:
    """What a pass made of the finding; "" when it was in none."""
    return str((finding.get(MARK) or {}).get("became") or "")


def disposition(finding: Mapping[str, Any]) -> str:
    """What the record says of a finding still standing that a pass answered; "" when it is open."""
    return {FIXED: "fixed in one pass", GIVEN: "given one fix, not reviewed again"}.get(became(finding), "")


__all__ = ["FIXED", "GIVEN", "MARK", "OPEN", "became", "disposition"]
