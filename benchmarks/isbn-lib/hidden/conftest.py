"""Imports the library the way its brief says (`import isbn`) from the product's folder or its `src/`.

The same file is in `hidden/` and `quality/`. The brief names the package and every function, so the tests call them
as written. The package is imported inside a fixture, never at collection: a product without it fails every test with
"rig could not import the package ...", and the report still lists each test.
"""

from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

import pytest

PRODUCT = Path(os.environ.get("PRODUCT_DIR", "."))
MODULE = os.environ.get("BENCH_MODULE") or "isbn"

for folder in (PRODUCT / "src", PRODUCT):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))


@pytest.fixture(scope="session")
def lib():
    try:
        module = importlib.import_module(MODULE)
    except Exception as error:  # noqa: BLE001 - any failure to import is the product's
        pytest.fail(f"rig could not import the package {MODULE} from {PRODUCT} or its src/: {error!r}")
    missing = [name for name in ("is_valid", "to_isbn13", "to_isbn10") if not callable(getattr(module, name, None))]
    if missing:
        pytest.fail(f"rig could not find {', '.join(missing)} in the package {MODULE}")
    return module
