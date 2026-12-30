"""The line that opens each document of a combined brief: the harness's own, never a statement of the brief.

`app.documents` writes it between uploaded documents; readers of the brief's statements (`graph.run_fit`) leave it out.
"""
from __future__ import annotations

import re

#: Matches the separator line, stripped.
SEPARATOR = re.compile(r"^--- Document \d+ ---$")


def separator(ordinal: int) -> str:
    """The line that opens the `ordinal`-th document of a combined brief (matched by `SEPARATOR`)."""
    return f"--- Document {ordinal} ---"
