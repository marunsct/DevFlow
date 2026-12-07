"""A runner asked for a name its manifest does not declare must be told what is.

`npm error Missing script: "test"` does not say which file was read, that the file declares nothing at all, or that
the fix is one line in it. Measured on one run, which failed its first sprint: `package.json` was written as
`{"type": "module"}` - no `scripts` table - and `npm test` failed so in all three test rounds; eighteen model turns
and not one added the script, and the sprint summary reported one test case, zero passed.

Nothing here is about npm: a runner, a name, and a file listing the names it accepts is `make`, `just`, `rake`,
`composer`, `deno task`, `pdm run`, `tox -e` and `nox -s` as much as `npm run`.
"""

from __future__ import annotations

import json

import pytest

from app.tools.sandbox import MAX_TASKS_NAMED, _the_tasks_this_project_defines

NO_SCRIPTS = json.dumps({"type": "module"})


def _package(tmp_path, content: str, relative: str = "package.json"):
    path = tmp_path / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)


def test_a_manifest_with_no_scripts_at_all_is_named_with_the_entry_to_add(tmp_path):
    _package(tmp_path, NO_SCRIPTS, "app/package.json")

    note = _the_tasks_this_project_defines(str(tmp_path), ["npm", "test"], "app")

    assert "app/package.json" in note and "declares no scripts at all" in note
    # The distinction the npm error hides: nothing to look the name up in.
    assert "nothing to look it up in" in note and "`test` entry" in note
    # Three rounds reported a suite while the command for it did not exist.
    assert "Every gate in this pipeline" in note


def test_a_build_script_is_not_said_to_be_what_the_gates_measure(tmp_path):
    _package(tmp_path, json.dumps({"scripts": {"test": "node --test"}}), "app/package.json")

    note = _the_tasks_this_project_defines(str(tmp_path), ["npm", "run", "build"], "app")

    assert "`build` is not one of the scripts" in note and "Every gate in this pipeline" not in note


def test_the_declared_scripts_are_listed(tmp_path):
    _package(tmp_path, json.dumps({"scripts": {"build": "tsc", "dev": "vite", "lint": "eslint ."}}))

    note = _the_tasks_this_project_defines(str(tmp_path), ["npm", "test"])

    assert "`build`" in note and "`dev`" in note and "`lint`" in note


def test_a_long_list_is_capped_and_counted(tmp_path):
    _package(tmp_path, json.dumps({"scripts": {f"s{index}": "true" for index in range(MAX_TASKS_NAMED + 5)}}))

    assert "and 5 more" in _the_tasks_this_project_defines(str(tmp_path), ["npm", "test"])


@pytest.mark.parametrize("working_directory", ["src/deep", "no/such/place"],
                         ids=["above the directory it ran in", "a directory that does not exist"])
def test_the_manifest_is_found_from_where_the_command_ran(tmp_path, working_directory):
    _package(tmp_path, json.dumps({"scripts": {"build": "tsc"}}))
    (tmp_path / "src" / "deep").mkdir(parents=True)

    assert "`build`" in _the_tasks_this_project_defines(str(tmp_path), ["npm", "test"], working_directory)


@pytest.mark.parametrize("manifest, content, command, expected", [
    ("Makefile", "build:\n\tgcc -o app main.c\n\n.PHONY: build\ninstall: build\n\tcp app /usr/bin\n", ["make", "test"],
     "`build`"),
    ("justfile", "build:\n    cargo build\n\nfmt target:\n    cargo fmt\n", ["just", "test"], "`fmt`"),
    ("Rakefile", "task :build do\n  sh 'javac Main.java'\nend\n\ntask 'package' => :build do\nend\n", ["rake", "test"],
     "`build`"),
    ("composer.json", json.dumps({"scripts": {"lint": "phpcs", "fix": "phpcbf"}}), ["composer", "run", "test"],
     "`lint`"),
    ("deno.json", json.dumps({"tasks": {"dev": "deno run -A main.ts"}}), ["deno", "task", "test"], "`dev`"),
    ("pyproject.toml", '[tool.pdm.scripts]\nlint = "ruff check"\n', ["pdm", "run", "test"], "`lint`"),
    ("pyproject.toml", '[tool.poetry.scripts]\nserve = "app:main"\n', ["poetry", "run", "test"], "`serve`"),
    ("pyproject.toml", '[tool.hatch.envs.default.scripts]\nfmt = "black ."\n', ["hatch", "run", "test"], "`fmt`"),
    ("tox.ini", "[tox]\nenvlist = py311\n\n[testenv:py311]\ncommands = pytest\n", ["tox", "-e", "py312"], "`py311`"),
    ("noxfile.py", "import nox\n\n@nox.session\ndef lint(session):\n    pass\n", ["nox", "-s", "tests"], "`lint`"),
    # A make target is not called a script.
    ("Makefile", "build:\n\ttrue\n", ["make", "test"], "targets"),
    # An explicit run asks for the name even where the bare word is the package manager's own.
    ("package.json", NO_SCRIPTS, ["npm", "run", "install"], "declares no scripts at all"),
])
def test_the_names_every_runner_declares_are_read(tmp_path, manifest, content, command, expected):
    _package(tmp_path, content, manifest)

    assert expected in _the_tasks_this_project_defines(str(tmp_path), command)


def test_a_flag_glued_to_its_value_is_the_same_request(tmp_path):
    """`tox -epy311` and `tox -e py311` ask for the same environment."""
    _package(tmp_path, "[testenv:py311]\ncommands = pytest\n", "tox.ini")

    assert _the_tasks_this_project_defines(str(tmp_path), ["tox", "-epy312"]) != ""
    assert _the_tasks_this_project_defines(str(tmp_path), ["tox", "-epy311"]) == ""


@pytest.mark.parametrize("command", [
    ["node", "--test", "main.test.js"], ["npm", "install"], ["npm", "ci"], ["pnpm", "install"],
    ["pnpm", "add", "-D", "vitest"], ["yarn", "install", "--frozen-lockfile"], ["npx", "playwright", "test"],
    ["python3", "-m", "pytest"], ["cargo", "test"], ["go", "test", "./..."], ["dotnet", "test"], ["./gradlew", "test"],
    ["git", "status"], [],
])
def test_a_command_that_names_no_script_is_told_nothing(tmp_path, command):
    _package(tmp_path, NO_SCRIPTS)
    _package(tmp_path, "build:\n\ttrue\n", "Makefile")

    assert _the_tasks_this_project_defines(str(tmp_path), command) == ""


@pytest.mark.parametrize("content", [json.dumps({"scripts": {"test": "node --test"}}), "{not json", "[1, 2, 3]"],
                         ids=["the name is declared", "unparseable", "not an object"])
def test_nothing_is_said_where_there_is_nothing_to_say(tmp_path, content):
    """A declared name failed for another reason; invalid JSON is its own reported problem."""
    _package(tmp_path, content)

    assert _the_tasks_this_project_defines(str(tmp_path), ["npm", "test"]) == ""


@pytest.mark.parametrize("root", ["gone", "workspace"], ids=["a missing workspace", "no manifest but one outside it"])
def test_the_search_stays_inside_the_workspace(tmp_path, root):
    (tmp_path / "package.json").write_text(json.dumps({"scripts": {"build": "tsc"}}))
    (tmp_path / "workspace").mkdir()

    assert _the_tasks_this_project_defines(str(tmp_path / root), ["npm", "test"]) == ""


@pytest.mark.parametrize("returncode, noted", [(1, True), (0, False)], ids=["a failing command", "a passing one"])
def test_only_a_failing_command_carries_the_note(tmp_path, monkeypatch, returncode, noted):
    """The hint is worth nothing unless the stage that ran the command sees it."""
    from app.tools import sandbox

    _package(tmp_path, NO_SCRIPTS)
    monkeypatch.setattr(sandbox.SandboxExecutor, "_run", classmethod(
        lambda cls, *args, **kwargs: {"returncode": returncode, "stdout": "", "stderr": 'Missing script: "test"'}))

    outcome = sandbox.SandboxExecutor.execute(["npm", "test"], str(tmp_path), role_name="testing_specialist")

    assert ("declares no scripts at all" in outcome.get("note", "")) is noted


class TestANameInTheWrongPlace:
    """`{"test": "node --test"}` is answered `Missing script: "test"`: present, one level too high.

    Found in one run's stored workspace; the correction is a move, not the addition the plain note asks for.
    """

    def test_a_top_level_script_is_reported_as_misplaced(self, tmp_path):
        _package(tmp_path, json.dumps({"test": "node --test ./tests"}))

        note = _the_tasks_this_project_defines(str(tmp_path), ["npm", "test"])

        assert "does declare `test`" in note and "top level" in note and "Move it into `scripts`" in note
        assert "declares no scripts at all" not in note

    @pytest.mark.parametrize("manifest", [{"test": "node --test"}, {"build": {"outDir": "dist"}}],
                             ids=["only the name asked for is looked for", "a non-string value is another field"])
    def test_another_name_still_reads_as_absent(self, tmp_path, manifest):
        _package(tmp_path, json.dumps(manifest))

        assert "does declare" not in _the_tasks_this_project_defines(str(tmp_path), ["npm", "run", "build"])
