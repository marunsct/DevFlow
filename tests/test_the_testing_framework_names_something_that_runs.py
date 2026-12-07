"""The stack's testing framework must name something that runs, judged by the thing and not the wording.

Matching on words alone rejected answers that named a real runner: the same shape as finding 83, where `grep`
exiting 1 because it matched nothing was reported as a failed command.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.agents.tools_models import TechnologyStack


def _stack(testing_framework: str) -> TechnologyStack:
    return TechnologyStack(language="JavaScript", framework="vanilla", database="localStorage",
                           testing_framework=testing_framework)


@pytest.mark.parametrize("value", [
    "node --test (no manual steps required)",
    "pytest, not manual verification",
    "jest with jsdom instead of manual browser testing",
])
def test_a_named_runner_survives_a_forbidden_word(value) -> None:
    assert _stack(value).testing_framework == value


@pytest.mark.parametrize("value", ["Manual browser testing", "visual inspection", "by hand", "none"])
def test_a_value_that_names_no_runner_is_still_refused(value) -> None:
    with pytest.raises(ValidationError):
        _stack(value)
