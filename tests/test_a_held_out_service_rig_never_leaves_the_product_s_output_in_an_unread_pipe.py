"""The rig that starts a held-out service product reads its output into a file, not into a pipe nobody reads.

Measured on a held-out pantry service: it logged a traceback to its error output on every request; the rig held that
output in a pipe it never read, the pipe filled after about eighteen requests, the service stopped answering and eight
of ten hidden tests timed out - a score of the rig, not of the product.
"""
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent / "benchmarks"


@pytest.mark.parametrize("kind", ["hidden", "quality"])
def test_the_pantry_rig_starts_the_service_with_its_output_in_a_file(kind):
    source = (ROOT / "pantry-api" / kind / "conftest.py").read_text()
    assert "stdout=subprocess.PIPE" not in source
    assert "tempfile.TemporaryFile()" in source
