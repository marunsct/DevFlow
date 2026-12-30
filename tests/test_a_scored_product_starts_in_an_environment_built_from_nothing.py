"""A scored product starts in an environment built from nothing: no secret of the worker's, no tool of the harness's
(LF.2407, LF.2408).

Measured: the scorer started each product with the worker's whole environment, less `VIRTUAL_ENV`. Every scored
product, a program a model wrote, saw the names and values of the database's, the signing key's and the model
providers' secrets, and a PATH led by the harness's own virtualenv: a start file that ran `gunicorn` by its bare name
got the harness's copy, without the product's framework, and lost every hidden test of a product the harness had
delivered; a product whose own install was broken could have passed on the harness's packages.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

#: Names the worker's environment holds (read by name only), each given a value here.
_SECRETS = ("JWT_SECRET_KEY", "DB_URL", "ADMIN_PASSWORD", "OPENAI_API_KEY", "OBJECT_STORE_SECRET_KEY")


def _score_module():
    spec = importlib.util.spec_from_file_location("bench_score_from_nothing", ROOT / "scripts" / "bench" / "score.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _the_harness_s_own_environment(tmp_path: Path) -> Path:
    """An interpreter environment like the worker's own, holding a server program no product ships."""
    programs = tmp_path / "harness-env" / "bin"
    programs.mkdir(parents=True)
    (tmp_path / "harness-env" / "pyvenv.cfg").write_text("home = /usr/bin\n")
    (programs / "serve-anything").write_text("#!/bin/sh\nexit 0\n")
    (programs / "serve-anything").chmod(0o755)
    return programs


def _a_library_and_its_hidden_test(tmp_path: Path, test: str) -> tuple[Path, Path]:
    product = tmp_path / "lib"
    (product / "kit").mkdir(parents=True)
    (product / "kit" / "__init__.py").write_text("ANSWER = 42\n")
    bench = tmp_path / "from-nothing-bench"
    (bench / "hidden").mkdir(parents=True)
    (bench / "bench.json").write_text(json.dumps({"kind": "library", "runner": "pytest", "module": "kit", "tests": 1}))
    (bench / "hidden" / "test_kit.py").write_text(test)
    return product, bench


def test_the_product_s_environment_holds_no_secret_of_the_worker_s(tmp_path, monkeypatch):
    score = _score_module()
    monkeypatch.setattr(score, "_python_runner", lambda: Path(sys.executable))
    for name in _SECRETS:
        monkeypatch.setenv(name, "a-value-no-product-may-read")
    product, bench = _a_library_and_its_hidden_test(tmp_path, (
        "import os\n\n\ndef test_it_sees_none_of_the_worker_s_secrets():\n"
        f"    assert [name for name in {_SECRETS!r} if name in os.environ] == []\n"
        "    assert 'a-value-no-product-may-read' not in repr(dict(os.environ))\n"))

    result = score.score(product, bench, tmp_path / "out.json")

    assert (result["passed"], result["total"]) == (1, 1), result["tests"]


def test_a_tool_only_the_harness_s_environment_holds_is_not_on_the_product_s_path(tmp_path, monkeypatch):
    score = _score_module()
    monkeypatch.setattr(score, "_python_runner", lambda: Path(sys.executable))
    monkeypatch.setenv("PATH", str(_the_harness_s_own_environment(tmp_path)) + ":/usr/local/bin:/usr/bin:/bin")
    product, bench = _a_library_and_its_hidden_test(tmp_path, (
        "import shutil\n\n\ndef test_a_bare_name_finds_only_what_a_stranger_s_machine_has():\n"
        "    assert shutil.which('serve-anything') is None\n"
        "    assert shutil.which('sh') is not None\n"))

    result = score.score(product, bench, tmp_path / "out.json")

    assert (result["passed"], result["total"]) == (1, 1), result["tests"]
