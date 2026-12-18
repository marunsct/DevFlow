"""Python stages are told a package others import is a folder inside the project, never the project folder itself.

Measured on one library run: the package's files sat at the project's top and the manifest mapped the package to ".",
so only the project's own editable install imported it; the run's suites passed and every hidden test, which copies
the tree and looks for the package folder in it, failed at import.
"""
from __future__ import annotations

import re

from app.plugins.seed import SEED_INSTRUCTIONS

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


def _the_layout_line() -> str:
    return next(line for line in SEED_INSTRUCTIONS["python"].splitlines() if line.startswith("- Package layout"))


def test_the_python_guidance_puts_the_package_in_a_folder_of_its_own():
    line = _the_layout_line()

    assert "`<project>/<package>/`" in line and "`<project>/src/<package>/`" in line
    assert "no `__init__.py` at the project's top" in line and "mapping the package to `.`" in line


def test_the_layout_line_avoids_the_banned_words():
    assert not BANNED.search(_the_layout_line())
