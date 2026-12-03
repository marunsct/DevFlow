"""A project whose `package.json` has a `start` script is told to start with it, though its pack keeps none.

Measured on one React release: the README said how to install and test the page and not how to start it; the stranger
replay found no line that starts the product and refused the release, with every hidden test passed.
"""
from __future__ import annotations

import json

from app.stacks import pack_named
from app.stacks.release_docs import _the_pack_s_start


def test_a_start_script_of_the_project_is_the_start_line(tmp_path):
    (tmp_path / "package.json").write_text(json.dumps({"scripts": {"start": "vite --host 127.0.0.1"}}))

    assert _the_pack_s_start(pack_named("browser-react"), tmp_path) == ["npm start"]


def test_a_project_with_no_start_script_whose_pack_keeps_none_is_not_given_one(tmp_path):
    (tmp_path / "package.json").write_text(json.dumps({"scripts": {"test": "ng test"}}))

    assert _the_pack_s_start(pack_named("browser-angular"), tmp_path) == []
