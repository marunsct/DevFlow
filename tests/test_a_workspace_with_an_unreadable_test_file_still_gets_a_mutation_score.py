"""A workspace where the product's own tests left an unreadable file is still copied for its mutation score.

Measured in the frozen week: a CLI's test made a file unreadable to check the product's error for it, and left it
under `.agent-home/tmp`. The scorer's copy of the workspace failed on that file, so the run got no mutation score.
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "bench" / "mutate.py"


def _mutate_module():
    spec = importlib.util.spec_from_file_location("mutate_copy", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception:  # the script's own imports need the app; the copy needs none of it
        pass
    return module


@pytest.mark.skipif(os.geteuid() == 0 if hasattr(os, "geteuid") else True, reason="root reads any file")
def test_an_unreadable_file_left_by_the_product_s_tests_is_left_out_and_the_rest_copied(tmp_path):
    workspace = tmp_path / "workspace-run"
    (workspace / "app" / "src").mkdir(parents=True)
    (workspace / "app" / "src" / "main.py").write_text("print('hello')\n")
    left = workspace / ".agent-home" / "tmp" / "pytest-1" / "photos"
    left.mkdir(parents=True)
    locked = left / "locked.txt"
    locked.write_text("secret")
    locked.chmod(0)
    shut = workspace / ".agent-home" / "tmp" / "shut"
    shut.mkdir()
    shut.chmod(0)
    copy = tmp_path / ".mutate-copy"
    try:
        _mutate_module().copy_of(workspace, copy)
    finally:
        locked.chmod(0o600)
        shut.chmod(0o700)

    assert (copy / "app" / "src" / "main.py").read_text() == "print('hello')\n"
    assert (copy / ".agent-home" / "tmp" / "pytest-1" / "photos").is_dir()
    assert not (copy / ".agent-home" / "tmp" / "pytest-1" / "photos" / "locked.txt").exists()
    assert not (copy / ".agent-home" / "tmp" / "shut").exists()
