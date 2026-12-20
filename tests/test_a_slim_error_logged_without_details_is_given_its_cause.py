"""A Slim error whose log carries only its title is given the way to see the exception.

Measured: the error middleware was added with detail logging off, every request failed, the log said only
"Slim Application Error", and three rounds of fixers rewrote files without seeing what was thrown.
"""
from __future__ import annotations

import json
import re

from app.stacks import known_errors

LOG = ('[WebServer] Slim Application Error\n[WebServer] \n[WebServer] Tips: To display error details in HTTP response '
       'set "displayErrorDetails" to true in the ErrorHandler constructor.')


def _project(root):
    (root / ".harness").mkdir()
    (root / ".harness" / "stack-pack.json").write_text(json.dumps({"pack": "php-slim-api"}))
    return root


def test_the_failure_is_told_to_switch_on_detail_logging(tmp_path):
    told = known_errors.known_causes_of(_project(tmp_path), LOG)

    assert "addErrorMiddleware(false, true, true)" in told
    assert not re.search(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", told, re.IGNORECASE)
