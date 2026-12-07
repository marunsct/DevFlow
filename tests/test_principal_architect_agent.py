"""An architecture revision is told to change nothing it was not asked to.

The instruction guarded removal and said nothing about addition. On one run four consecutive architecture reviews
returned changes_required with 5, then 4, then 6, then 8 findings, escalating from minor to blocking, each round
raising subjects the round before had not mentioned - an export prompt, a persistent banner, a quota warning. The
instruction forbade dropping unflagged content and permitted adding unreviewed content.
"""

from __future__ import annotations

from types import SimpleNamespace

from app.agents.principal_architect import build_architecture_revision_request


def test_a_revision_is_told_to_change_nothing_else() -> None:
    document = SimpleNamespace(source_path="/uploads/brief.md", source_type="markdown", text="build a list",
                               truncated=False, truncation_note=None)
    repository = SimpleNamespace(branch="master", commit="abc1234", root_path="/app/data/workspaces/t29", files=[])

    brief = build_architecture_revision_request(
        "previous spec", ["fix the testing framework contradiction"],
        "intake", "tools", "stack", repository, document,
    )["messages"][0]["content"]

    assert "do not add scope that was not asked for" in brief
    assert "changes nothing else" in brief
    # The existing half must survive.
    assert "Do not silently drop specification content" in brief
