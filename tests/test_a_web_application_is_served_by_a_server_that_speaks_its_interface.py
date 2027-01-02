"""The architect and the builders of a Python service are told which servers can serve a web framework's application.

Measured on one run: no pack covered the framework, the specification had the application handed to the standard
library's HTTP server as its request handler, and every request failed. The plan, two attempts and the unit tests were
all built on that design. Two more products of the framework also carried the standard library's server.
"""
from __future__ import annotations

import re

from app.plugins.seed import SEED_INSTRUCTIONS

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def test_python_guidance_names_the_servers_and_the_one_that_cannot_serve_an_application():
    [line] = [row for row in SEED_INSTRUCTIONS["python"].splitlines() if row.startswith("- Serving")]

    assert all(server in line for server in ("waitress", "gunicorn", "uvicorn"))
    assert "`http.server` speak neither interface" in line and "dependency" in line
    assert not BANNED.search(line)
