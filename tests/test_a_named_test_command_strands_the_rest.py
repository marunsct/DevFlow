"""`node --test <file>` runs that file and nothing else.

One run reached its sixth milestone with `scripts.test` of `node --test main.test.js` and a second suite at
`tests/filter.test.js` that never ran once; every gate read "# tests 4  # pass 4". The check decided discovery by
name and looked only in the project directory. Verified against Node 24 in the run image: a FILE argument runs that
file whatever it is called, a quoted PATTERN runs what it matches, a DIRECTORY argument runs nothing at all
(`Could not find './'`, `ERR_UNSUPPORTED_DIR_IMPORT`), and bare `node --test` finds every name match recursively.
"""

import json

import pytest

from app.analysis.integration_checks import _severity_of, _tests_the_project_never_runs

A_TEST = "import {test} from 'node:test';\ntest('a',()=>{});\n"


@pytest.fixture
def project(tmp_path):
    app = tmp_path / "app"
    (app / "tests").mkdir(parents=True)
    (app / "main.test.js").write_text(A_TEST)
    (app / "tests" / "filter.test.js").write_text(A_TEST)
    return tmp_path


def _check(root, command):
    app = root / "app"
    (app / "package.json").write_text(json.dumps({"scripts": {"test": command}}))
    return _tests_the_project_never_runs(
        [app / "package.json", app / "main.test.js", app / "tests" / "filter.test.js"], root
    )


def _never_run(tmp_path, command, files: dict[str, str]):
    app = tmp_path / "app"
    for name, text in files.items():
        (app / name).parent.mkdir(parents=True, exist_ok=True)
        (app / name).write_text(text)
    (app / "package.json").write_text(json.dumps({"scripts": {"test": command}}))
    return _tests_the_project_never_runs([app / "package.json", *(app / name for name in files)], tmp_path)


def test_the_measured_case(project):
    found = _check(project, "node --test main.test.js")

    assert len(found) == 1
    assert "names main.test.js" in found[0]
    assert "is run directly and nothing else is searched" in found[0]
    assert "tests/filter.test.js" in found[0]
    assert _severity_of(found[0]) == "BREAKS"


@pytest.mark.parametrize("command", ["node --test ./", "node --test .", "node --test tests/",
                                     "node --test main.test.js tests"])
def test_a_directory_argument_runs_nothing(project, command):
    """Node 24 loads a directory argument as a module and fails before any test runs."""
    found = _check(project, command)

    assert len(found) == 1
    assert "loads a directory argument as a module" in found[0]
    assert "node --test '" in found[0], "the message gives the form that works"
    assert _severity_of(found[0]) == "BREAKS"


@pytest.mark.parametrize("command", [
    "node --test",  # recurses and finds the subdirectory suite by name
    "node --test main.test.js 'tests/**/*.test.js'",
    "node --test --experimental-test-coverage",  # a flag is not a path
    "jest",  # another runner decides discovery in configuration this cannot read
], ids=["bare", "both-named", "a-flag", "another-runner"])
def test_a_command_that_reaches_every_suite_strands_nothing(project, command):
    assert _check(project, command) == []


def test_a_pattern_covers_what_it_matches(project):
    found = _check(project, "node --test 'tests/**/*.test.js'")

    assert len(found) == 1
    assert "main.test.js" in found[0]
    assert "tests/filter.test.js" not in found[0]
    assert "`tests/**/*.test.js`" in found[0]


def test_a_file_argument_runs_a_name_node_would_not_collect(tmp_path):
    """`node --test badname.mjs` runs it; only the un-named files are stranded."""
    found = _never_run(tmp_path, "node --test test_bad.mjs", {"test_bad.mjs": A_TEST, "main.test.js": A_TEST})

    assert len(found) == 1
    assert "main.test.js" in found[0]
    assert "test_bad.mjs" not in found[0].split("Stranded:")[-1]


def test_the_packs_own_unit_command_strands_nothing(tmp_path):
    """The JavaScript packs' unit command: Node's own names under `tests/`, as a pattern."""
    from app.stacks.packs import _javascript as js

    assert _never_run(tmp_path, js.UNIT_SCRIPT,
                      {"tests/filter.test.js": A_TEST, "tests/deep/test-store.mjs": A_TEST}) == []


def test_a_badly_named_test_is_still_caught_under_a_bare_command(tmp_path):
    """The original finding, which must keep working: one run's six files."""
    found = _never_run(tmp_path, "node --test", {"test_add_task.mjs": A_TEST})

    assert len(found) == 1
    assert "test_add_task.mjs" in found[0]
    assert "the prefix form takes a hyphen" in found[0]


def test_an_aggregator_that_imports_the_suites_strands_nothing(tmp_path):
    """One run's `run-tests.mjs` installed a localStorage stub and imported the suites; without following that, four
    imported suites were reported as never executed - wrong findings for tests that run on every `npm test`."""
    found = _never_run(tmp_path, "node --test run-tests.mjs", {
        "run-tests.mjs": "global.localStorage = {};\nimport './tests/add.test.js';\nimport './tests/filter.test.js';\n",
        "tests/add.test.js": A_TEST, "tests/filter.test.js": A_TEST, "tests/orphan.test.js": A_TEST,
    })

    stranded = found[0].split("Stranded: ")[-1] if found else ""
    assert "tests/add.test.js" not in stranded
    assert "tests/filter.test.js" not in stranded
    assert "tests/orphan.test.js" in stranded


def test_an_aggregator_chain_is_followed_to_the_end(tmp_path):
    assert _never_run(tmp_path, "node --test run-tests.mjs", {
        "run-tests.mjs": "import './tests/index.js';\n",
        "tests/index.js": "import './deep.test.js';\n",
        "tests/deep.test.js": A_TEST,
    }) == []


def test_a_cycle_between_aggregators_terminates(tmp_path):
    found = _never_run(tmp_path, "node --test a.mjs", {
        "a.mjs": "import './b.mjs';\n", "b.mjs": "import './a.mjs';\n", "lonely.test.js": A_TEST,
    })

    assert "lonely.test.js" in found[0]
