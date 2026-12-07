"""The lead is told which role owns test files, and why it matters.

Only the `testing` specialist is given the validation tool that runs a suite;
every other role falls back on a raw terminal command, and it is the only role
told which runner this run's stack chose.

Measured across the stored transcripts: 18 of 143 delegated specialist tasks
were test-only work handed to another role, across 14 runs - most often
`backend`, including on products with no backend at all. On one run that
stage ran 47 model calls, wrote its tests in a different module system from the
suite already in the project, and the testing specialist spent the next stage
undoing it.
"""

from __future__ import annotations

import pytest

from app.agents.specialists import create_specialist_agent
from app.agents.technical_lead import _SYSTEM_PROMPT
from workflow_nodes import tool_names

#: The prompt is line-wrapped, so a phrase may span a newline.
FLAT = " ".join(_SYSTEM_PROMPT.split())


@pytest.mark.parametrize(
    "said",
    [
        "Test files are the `testing` role's work",
        # A UI component's tests are testing work, not ui_ux work.
        "whatever part of the product the tests cover",
        # A rule with no reason is one a model weighs against its own judgement.
        "validation tool",
        # No work invented for an absent role.
        "has nothing to delegate",
    ],
)
def test_the_lead_is_told_test_files_belong_to_the_testing_role(said):
    assert said in FLAT


@pytest.mark.parametrize(("role", "given"), [("testing", True), ("backend", False), ("ui_ux", False)])
def test_only_the_testing_role_has_the_validation_tool(tmp_path, role, given):
    """The claim the prompt makes must stay true of the specialists."""
    agent = create_specialist_agent(role, model="gpt-4o-mini", repo_root=str(tmp_path))

    assert ("run_validation" in tool_names(agent)) is given
