"""A manifest whose `test` script leaves suites on disk unrun is refused.

`_the_test_command_will_not_run_this` says so at the write of each test file,
and that note is the right first response. One run delivered it twenty-
seven times across ten stages and still ended with

    "test": "node --test test_filter.mjs"

beside `app.test.mjs` and `filter.test.mjs`. Eleven of the fifty-four readable
stored manifests strand a suite this way. A note ignored twenty-seven times is
not a note that needs rewording - the same escalation the no-op write and the
edit that goes backwards already settled.

The refusal has to stay narrow, and most of what follows guards that: two of
its first thirteen hits were a jest config read as a suite and a shell glob
read as a literal filename.
"""

from __future__ import annotations

import json

import pytest

from app.tools.repository import RepositoryToolError, write_approved_artifact

A_SUITE = "import { test } from 'node:test';\ntest('x', () => {});\n"


def _project(tmp_path, suites: tuple[str, ...], others: dict[str, str] | None = None):
    (tmp_path / "proj").mkdir()
    for name in suites:
        write_approved_artifact(tmp_path, f"proj/{name}", A_SUITE)
    for name, body in (others or {}).items():
        write_approved_artifact(tmp_path, f"proj/{name}", body)
    return tmp_path


def _manifest(tmp_path, command: str, name: str = "package.json"):
    return write_approved_artifact(tmp_path, f"proj/{name}", json.dumps({"name": "p", "scripts": {"test": command}}))


@pytest.mark.parametrize("suites, others, command, named, not_named", [
    (("app.test.mjs", "filter.test.mjs", "test_filter.mjs"), {}, "node --test test_filter.mjs",
     ["app.test.mjs", "filter.test.mjs", "node --test"], []),
    # One run ran three suites with `&&` and stranded three more.
    (("a.test.mjs", "b.test.mjs", "c.test.mjs"), {}, "node --test a.test.mjs && node --test b.test.mjs",
     ["c.test.mjs"], []),
    (("add.test.mjs", "orphan.test.mjs"), {"run-tests.mjs": "import './add.test.mjs';\n"}, "node --test run-tests.mjs",
     ["orphan.test.mjs"], ["add.test.mjs"]),
], ids=["one-of-three-named", "a-chain-that-misses-one", "a-runner-not-credited-with-what-it-does-not-import"])
def test_a_command_that_strands_a_suite_is_refused_naming_it_and_the_way_out(tmp_path, suites, others, command, named,
                                                                             not_named):
    _project(tmp_path, suites, others)

    with pytest.raises(RepositoryToolError) as refusal:
        _manifest(tmp_path, command)

    assert all(name in str(refusal.value) for name in named)
    assert not any(name in str(refusal.value) for name in not_named)


@pytest.mark.parametrize("suites, others, command", [
    (("app.test.mjs", "filter.test.mjs"), {}, "node --test app.test.mjs filter.test.mjs"),
    (("app.test.mjs", "filter.test.mjs"), {}, "node --test"),
    # Read literally, `*.test.mjs` is a filename nothing matches; it is the shell's discovery.
    (("app.test.mjs", "data.test.mjs"), {}, "node --test *.test.mjs"),
    # `jest.config.js` is configuration, and jest with no pattern searches the project.
    (("app.test.mjs",), {"jest.config.js": "module.exports = {};"}, "npx jest --config=jest.config.js"),
    # One run's `run-tests.mjs` imported its suites; naming it is enough.
    (("add.test.mjs", "filter.test.mjs"), {"run-tests.mjs": "import './add.test.mjs';\nimport './filter.test.mjs';\n"},
     "node --test run-tests.mjs"),
    ((), {}, "node --test app.test.mjs"),
    # `tmp_flow_test.mjs` is debris, not a suite the project owes a run.
    (("app.test.mjs", "tmp_flow_test.mjs"), {}, "node --test app.test.mjs"),
], ids=["every-suite-named", "discovering", "a-glob", "a-config-flag", "a-runner-that-imports-them",
        "written-before-the-suites", "a-leftover-scratch-suite"])
def test_a_command_that_runs_every_suite_is_written(tmp_path, suites, others, command):
    _project(tmp_path, suites, others)

    _manifest(tmp_path, command)

    assert command in (tmp_path / "proj" / "package.json").read_text()


@pytest.mark.parametrize("name, text", [
    ("package.json", json.dumps({"name": "p", "scripts": {}})),
    ("package.json", "[]"),
    ("package.json", '{"scripts": "not an object"}'),
    # A `test` script in some other JSON file is not a manifest.
    ("config.json", json.dumps({"scripts": {"test": "node --test app.test.mjs"}})),
], ids=["no-test-script", "not-an-object", "scripts-not-an-object", "not-the-manifest"])
def test_a_file_with_no_test_script_to_read_is_never_refused_by_this_check(tmp_path, name, text):
    """This check has nothing to say about a file it cannot read as a manifest, and must not be what raises."""
    _project(tmp_path, ("app.test.mjs", "other.test.mjs"))

    write_approved_artifact(tmp_path, f"proj/{name}", text)

    assert (tmp_path / "proj" / name).read_text().strip() == text
