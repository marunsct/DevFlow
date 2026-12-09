"""The lookup store's name (`LOOKUPS_STORE_PREFIX`) covers the files it falls back to, not only its Redis keys.

Measured: the suite gives each test a store of its own by name, and one test's install check flaked about one run in
two under the parallel suite. Under that load the suite's Redis did not answer once (a 3 s socket timeout), so for the
next 30 s the store kept its values in this machine's files - one folder for every name - and a value is read from
those files whenever the store holds none. An earlier test's empty release list for a package (its stand-in registry
had no page for it) was kept there for an hour, and the next test, under another name, read it: "no release fits".
Two deployments sharing one Redis under two names had the same fault on one machine's files.
"""
from __future__ import annotations

import pytest

from app.tools import lookup_store


@pytest.fixture
def store_not_answering(monkeypatch, tmp_path):
    """No store answers, so every value is kept in this machine's files under `DATA_DIR`."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:9/0")
    monkeypatch.delenv("LOOKUPS_FROZEN", raising=False)
    return tmp_path


def test_a_value_kept_in_the_files_under_one_name_is_not_read_under_another(store_not_answering, monkeypatch):
    monkeypatch.setenv("LOOKUPS_STORE_PREFIX", "one-deployment")
    lookup_store.kept("releases", "npm\nframework", lambda: [], days=1)

    monkeypatch.setenv("LOOKUPS_STORE_PREFIX", "another-deployment")
    value, was_kept = lookup_store.kept("releases", "npm\nframework", lambda: [["5.5.1", "", ">=22", ""]], days=1)

    assert (value, was_kept) == ([["5.5.1", "", ">=22", ""]], False)


def test_the_default_name_keeps_the_folder_a_deployment_already_has(store_not_answering, monkeypatch):
    monkeypatch.delenv("LOOKUPS_STORE_PREFIX", raising=False)

    lookup_store.kept("releases", "npm\nframework", lambda: [["5.5.1", "", ">=22", ""]], days=1)

    assert list((store_not_answering / "lookups" / "live").rglob("*.json"))
