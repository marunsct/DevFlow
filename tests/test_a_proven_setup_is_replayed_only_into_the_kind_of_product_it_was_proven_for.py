"""A proven setup is replayed only into the kind of product it was proven for.

Measured: a service's setup (a stub web server in a package named for another product, a start line that runs it) was
replayed into a library of plain functions because the language, framework and runner matched. The library shipped
the stub and a start line that failed for a stranger, and the mutation probe changed the stub, not the library.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.stacks import custom_setup


@pytest.fixture(autouse=True)
def _library(tmp_path, monkeypatch):
    monkeypatch.setenv("PROVEN_SETUP_LIBRARY", str(tmp_path / "library"))
    (tmp_path / "library").mkdir()
    return tmp_path


def _stack():
    return SimpleNamespace(language="Python 3", framework="None", frontend_framework="", testing_framework="pytest")


def _keep(directory, name, kind, marker):
    path = directory / "library" / f"{name}.json"
    path.write_text(json.dumps({"format": custom_setup.ENTRY_FORMAT, "declaration": json.dumps({"kind": kind}),
                                "files": {"start.sh": marker}}))
    return path


def test_a_service_setup_is_not_replayed_into_a_library(_library, tmp_path):
    _keep(_library, "language-python-framework-none-testing-pytest", "http_api", "service")
    project = tmp_path / "project"
    project.mkdir()

    assert custom_setup.replay(project, _stack(), None, "library") == []
    assert not (project / "start.sh").exists()


def test_the_entry_of_the_same_kind_is_used_when_an_older_other_kind_exists(_library, tmp_path):
    import os

    other = _keep(_library, "language-python-framework-none-testing-pytest-a", "http_api", "service")
    _keep(_library, "language-python-framework-none-testing-pytest-b", "library", "library")
    os.utime(other, None)
    project = tmp_path / "project"
    project.mkdir()

    assert "start.sh" in custom_setup.replay(project, _stack(), None, "library")
    assert (project / "start.sh").read_text() == "library"


def test_a_run_whose_kind_is_not_known_replays_nothing(_library, tmp_path):
    """Measured: a run whose kind was misread found a service's entry; an unknown kind is no licence to replay one."""
    _keep(_library, "language-python-framework-none-testing-pytest", "http_api", "service")
    project = tmp_path / "project"
    project.mkdir()

    assert custom_setup.replay(project, _stack()) == []
    assert not (project / "start.sh").exists()
