"""A quality rig that looks for a password stored as given reads past a file removed while it looks.

Measured on a service delivered with every hidden test passing: the quality test listed the data folder, the database
removed its write-ahead log (`tasks.db-wal`) once the sign-in was written, and reading the listed file raised
FileNotFoundError, so "a password is never stored as given" was scored a loss - a silent loss under the delivered
verdict - with nothing wrong in the product. Every rig with that check reads what is still there and passes over what
is gone; a password left in a file that stays is still found.
"""
from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RIGS = ["tasks-api/quality/test_tasks_api_quality.py", "tasks-api-change/quality/test_tasks_api_quality.py",
        "medium-1/quality/test_task_dashboard_quality.py", "medium-2/quality/test_shop_quality.py"]


def _rig(relative: str, monkeypatch: pytest.MonkeyPatch, sign_up) -> types.ModuleType:
    stand_in = types.ModuleType("conftest")
    stand_in.sign_up_and_in = sign_up
    stand_in.make_task = stand_in.make_product = stand_in.product = lambda *a, **k: None
    monkeypatch.setitem(sys.modules, "conftest", stand_in)
    spec = importlib.util.spec_from_file_location(f"rig_{abs(hash(relative))}", ROOT / "benchmarks" / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _a_log_removed_once_listed(monkeypatch: pytest.MonkeyPatch) -> None:
    """The database removes its log between the folder's listing and the read, as a checkpoint does."""
    read = Path.read_bytes

    def racing(path: Path) -> bytes:
        if path.name.endswith("-wal"):
            path.unlink()
        return read(path)

    monkeypatch.setattr(Path, "read_bytes", racing)


@pytest.mark.parametrize("relative", RIGS)
def test_a_log_removed_while_the_rig_looks_is_no_loss(relative, tmp_path, monkeypatch):
    def sign_up(api, *args, password="", **kwargs):
        (tmp_path / "app.db").write_bytes(b"$argon2id$v=19$hashed")
        (tmp_path / "app.db-wal").write_bytes(b"pages")

    check = _rig(relative, monkeypatch, sign_up).test_a_password_is_never_stored_as_given
    _a_log_removed_once_listed(monkeypatch)

    check(None, types.SimpleNamespace(data_dir=str(tmp_path)))


@pytest.mark.parametrize("relative", RIGS)
def test_a_password_kept_as_given_is_still_found(relative, tmp_path, monkeypatch):
    def sign_up(api, *args, password="", **kwargs):
        (tmp_path / "app.db").write_bytes(b"row:" + password.encode())
        (tmp_path / "app.db-wal").write_bytes(b"pages")

    check = _rig(relative, monkeypatch, sign_up).test_a_password_is_never_stored_as_given
    _a_log_removed_once_listed(monkeypatch)

    with pytest.raises(AssertionError, match="app.db holds the password as given"):
        check(None, types.SimpleNamespace(data_dir=str(tmp_path)))
