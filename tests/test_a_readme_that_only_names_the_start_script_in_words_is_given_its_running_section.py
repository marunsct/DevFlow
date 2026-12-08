"""A README that names the start script only in a sentence is still given the line that starts the product.

Measured on a service that passed every hidden test: its README's title said the service is "started by `start.sh`",
so the harness took the README for one that already says how to run it, wrote no Running or Testing section, and a
stranger found no line that starts the product. A command counts as shown only inside a fenced block.
"""
from __future__ import annotations

import os
from unittest import mock

from app.stacks import release_docs

ON = {"RELEASE_DOCS_REQUIRED": "on"}


def _project(tmp_path, readme):
    (tmp_path / ".project-directory").write_text("app")
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "server.py").write_text("print('serving')\n")
    (tmp_path / "app" / "start.sh").write_text("#!/bin/sh\nexec python3 server.py\n")
    (tmp_path / "app" / "README.md").write_text(readme)
    return tmp_path


def test_a_title_that_names_the_start_script_does_not_stand_for_a_start_line(tmp_path):
    root = _project(tmp_path, "# Service - small, started by `start.sh` on the port in `PORT`\n\nIt serves notes.\n")
    with mock.patch.dict(os.environ, ON):
        release_docs.complete_the_handoff(root)
    text = (root / "app" / "README.md").read_text()
    assert "## Running it" in text
    assert "sh start.sh" in text.split("## Running it", 1)[1]


def test_a_README_that_shows_the_start_line_in_a_block_gets_no_second_one(tmp_path):
    readme = "# Service\n\n## Running it\n\n```sh\nsh start.sh\n```\n"
    root = _project(tmp_path, readme)
    with mock.patch.dict(os.environ, ON):
        release_docs.complete_the_handoff(root)
    assert (root / "app" / "README.md").read_text().count("sh start.sh") == 1


def test_the_commands_shown_are_only_those_inside_a_fence():
    shown = release_docs._the_commands_shown("Start with `sh start.sh`.\n\n```sh\npip install -r r.txt\n```\n")
    assert "pip install" in shown and "start.sh" not in shown
