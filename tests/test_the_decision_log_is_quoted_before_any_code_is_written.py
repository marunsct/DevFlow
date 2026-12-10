"""Before any code is written, every stage's listing quotes the short decision log (Fable review 2026-12-10, B6).

Measured over 15 runs: `docs/decision_log.md`, 27-34 lines, was read 83 times by the stages before the specification
and its review (every tools-and-models stage, the stack selector, the architect, the advisers); 75 replies did nothing
else. The listing named the file and its size, never what it said.
"""
from __future__ import annotations

import re
from pathlib import Path

from app.agents.workspace_digest import render_workspace_digest

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

LOG = "\n".join([
    "# Decision log",
    "",
    "## Run start",
    "- **Decision:** build from the brief as given",
    "- **Decided by:** auto",
    "- **Why:** the brief names its language and its storage",
    *(f"- note {n}: the intake's assumption {n} stands" for n in range(1, 24)),
])


def _documents(root: Path, log: str = LOG) -> Path:
    (root / ".gitignore").write_text("node_modules\n", encoding="utf-8")
    (root / "docs").mkdir()
    (root / "docs" / "product_intake.md").write_text("# Intake\n\nA small service.\n", encoding="utf-8")
    (root / "docs" / "decision_log.md").write_text(log, encoding="utf-8")
    return root


def test_before_any_code_the_listing_quotes_the_decision_log_whole(tmp_path):
    digest = render_workspace_digest(_documents(tmp_path))

    assert "the brief names its language and its storage" in digest
    assert "the intake's assumption 23 stands" in digest
    quoted_from = digest.index("decision_log.md as it stands")
    assert not BANNED.search(digest[quoted_from:quoted_from + 120])


def test_once_code_exists_the_decision_log_is_listed_not_quoted(tmp_path):
    root = _documents(tmp_path)
    (root / "svc").mkdir()
    (root / "svc" / "main.py").write_text("def main():\n    return 0\n", encoding="utf-8")

    digest = render_workspace_digest(root)

    assert "docs/decision_log.md" in digest
    assert "the brief names its language and its storage" not in digest


def test_a_long_decision_log_is_listed_not_quoted(tmp_path):
    long_log = LOG + "\n" + "\n".join(f"- a later decision {n}, with its reasons" for n in range(200))

    digest = render_workspace_digest(_documents(tmp_path, long_log))

    assert "docs/decision_log.md" in digest
    assert "a later decision 150" not in digest
