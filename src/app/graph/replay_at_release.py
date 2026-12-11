"""A stranger replay failing at release holds the release once, for one repair pass with what failed as its work.

Measured on a static-page product that passed every hidden test: its README said to start it with one command and its
project file defined no such command, so the release's stranger replay (`app.acceptance.stranger_replay`) failed as
written and the product shipped as not deliverable - a defect its own files could repair, found at the last step and
never sent back. Every gap the replay returns is of that kind: the README's start line, the README naming no start
line, the CI file's test command, the product's install on a fresh checkout - each a disagreement between what the
product's own files say and what it does.

Held as a review finding of a gating severity is (`open_findings_at_release`): once per run, while the release's
attempts allow, the last sprint goes again with the failing command and what it printed as the lead's work. The release
after that pass replays again, and whatever still fails is a gap as before. Never twice.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping

#: The state key that says the release was held once for the stranger replay: never again in the run.
HELD_ONCE = "stranger_replay_held_the_release"
#: How the work of that one pass opens, in the release's revision comments the lead's planning reads.
HELD_SAID = ("The release is held once because a reader who did not write the product, following only its README and "
             "its CI file, could not install, start or test it as written. Make the README's lines, the project's own "
             "start and test configuration and the product agree, so each command below runs as written and does what "
             "the README says. Change the product's files only: the locked acceptance tests stay as they are, and "
             "every acceptance test keeps passing. What failed, with the command and what it printed")


def gaps_to_hold_for(state: Mapping[str, Any], gaps: Iterable[str], *, attempts_left: bool) -> list[str]:
    """The release's stranger-replay gaps that hold it; [] when it was held for them once already in this run, the
    release has no attempts left, or the replay found nothing."""
    from app.acceptance.stranger_replay import STRANGER_REPLAY_FAILS

    if not attempts_left or state.get(HELD_ONCE):
        return []
    return [str(gap) for gap in gaps if str(gap).startswith(STRANGER_REPLAY_FAILS)]


def the_work(gaps: Iterable[str]) -> str:
    """The revision comment the held release hands the lead: `HELD_SAID`, then each gap whole."""
    return HELD_SAID + ":\n" + "\n".join(f"- {gap}" for gap in gaps)


__all__ = ["HELD_ONCE", "HELD_SAID", "gaps_to_hold_for", "the_work"]
