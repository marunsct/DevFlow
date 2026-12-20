"""A README names the settings a product reads even when none of their descriptions can be made whole.

Measured on one release (hidden 9/9, handoff 0.875): the specification described `PORT`, `DATA_DIR` and `HOST` in
long sentences naming files and code, every row was left out as unreadable, and the README named no setting. A word of
a platform's name (`.NET`) was also read as a setting.
"""
from __future__ import annotations

import pytest

from app.stacks import release_docs

_LONG = "read in `app/main.py` through the application configuration (`config[\"%s\"]`), whose provider chain " \
        "includes the environment variables, so the service still starts from the `%s` environment variable alone " \
        "and a unit test can override it with its own value for the whole of that test run without any other change"
SPEC = ("# Spec\n\n## Configuration\n"
        f"- `PORT` — {_LONG % ('PORT', 'PORT')}\n"
        f"- `DATA_DIR` — {_LONG % ('DATA_DIR', 'DATA_DIR')}\n"
        "- No other variable exists: the .NET SDK reads the environment for itself and the product reads no other.\n")


@pytest.fixture(autouse=True)
def _on(monkeypatch):
    monkeypatch.setenv("RELEASE_DOCS_REQUIRED", "on")


def _released(tmp_path) -> str:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technical_specification.md").write_text(SPEC, encoding="utf-8")
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "main.py").write_text(
        'port = config["PORT"]\ndata = config["DATA_DIR"]  # from the environment, on any .NET\n')
    (tmp_path / "start.sh").write_text('export DATA_DIR="${DATA_DIR:-data}"\nexec python app/main.py\n')
    (tmp_path / "README.md").write_text("# Notes\n\nA notes service.\n")
    release_docs.complete_the_handoff(tmp_path)
    return (tmp_path / "README.md").read_text()


def test_each_setting_the_product_reads_is_named_with_its_start_default(tmp_path):
    readme = _released(tmp_path)

    assert "## Configuration" in readme
    assert "| `DATA_DIR` | data | a setting the product reads |" in readme
    assert "| `PORT` |  | a setting the product reads |" in readme


def test_a_word_of_a_platform_s_name_is_no_setting(tmp_path):
    assert "`NET`" not in _released(tmp_path)
