"""A folder a program made for a home it could not find is no part of the product.

Measured in six runs: a test started the product with no HOME in its environment, and the web server wrote its control
socket under a folder really named `~` inside the project; copying the product for its score then failed.
"""
from __future__ import annotations

import subprocess

import pytest

from app.tools import version_control


@pytest.fixture
def project(tmp_path):
    (tmp_path / "app.py").write_text("x = 1\n")
    (tmp_path / "~" / ".server").mkdir(parents=True)
    (tmp_path / "~" / ".server" / "state.py").write_text("x = 1\n")
    return tmp_path


def test_it_is_not_delivered(project):
    from app.sprint.product_archive import files_of

    assert files_of(project) == ["app.py"]


def test_no_listing_shows_it(project):
    from app.tools.repository import list_repository_files

    assert [str(path) for path in list_repository_files(project)] == ["app.py"]


@pytest.mark.parametrize("commit", ["commit_all", "snapshot_workspace"])
def test_it_is_never_committed(project, commit):
    version_control.initialise_repository(project)
    (project / "more.py").write_text("x = 1\n")

    ref = getattr(version_control, commit)(project, "a stage")
    tree = subprocess.run(["git", "ls-tree", "-r", "--name-only", str(ref)], cwd=project, capture_output=True, text=True)

    assert "app.py" in tree.stdout and "state.py" not in tree.stdout
