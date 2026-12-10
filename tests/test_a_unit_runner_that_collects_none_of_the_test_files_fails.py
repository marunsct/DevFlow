"""A unit runner that collects none of the test files on disk fails the unit command, and says which files.

Measured on one full-stack release: the page's unit tests sat in `tests/`, the page runner collects only
`tests/client/`, and it runs with "pass when there are no tests", so `npm test` passed with the page's tests never run;
its report said `tests="0"`, a milestone review raised it twice, and the run shipped as delivered.
"""
from __future__ import annotations

import shutil
import subprocess

import pytest

from app.stacks.packs import _fullstack

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")

_NO_TESTS = '<testsuites name="vitest tests" tests="0" failures="0" errors="0"></testsuites>'
_SERVICE = '<testsuites><testsuite name="pytest" tests="2" failures="0" errors="0"><testcase name="b"/></testsuite></testsuites>'


def _project(tmp_path, page_test: str | None):
    (tmp_path / "scripts").mkdir()
    (tmp_path / "node_modules" / ".bin").mkdir(parents=True)
    (tmp_path / "scripts" / "unit-tests.mjs").write_text(_fullstack.UNIT_TESTS % {"python": "'./fake-python'"})
    vitest = tmp_path / "node_modules" / ".bin" / "vitest"
    vitest.write_text(f"#!/bin/sh\necho '{_NO_TESTS}' > test-results/unit-page.xml\n")
    python = tmp_path / "fake-python"
    python.write_text(f"#!/bin/sh\necho '{_SERVICE}' > test-results/unit-service.xml\n")
    for script in (vitest, python):
        script.chmod(0o755)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_api.py").write_text("def test_b():\n    pass\n")
    if page_test:
        (tmp_path / page_test).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / page_test).write_text("it('renders', () => {});\n")
    return tmp_path


def _run(project):
    return subprocess.run(["node", "scripts/unit-tests.mjs"], cwd=project, capture_output=True, text=True, timeout=50)


def test_page_tests_the_page_runner_never_collects_fail_the_unit_command(tmp_path):
    done = _run(_project(tmp_path, "tests/test_page.test.js"))

    assert done.returncode == 1
    assert "tests/test_page.test.js" in done.stderr and "tests/client/" in done.stderr


def test_a_page_with_no_unit_tests_yet_still_passes(tmp_path):
    assert _run(_project(tmp_path, None)).returncode == 0
