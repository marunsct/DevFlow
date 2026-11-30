"""A drafted or fixed manifest keeps what the project's own setup uses, and names versions, never descriptions of them
(LF.1876-LF.1879).

Measured on a React run: the drafted `package.json` replaced the scaffold's, wrote `"@testing-library/react": "Latest
compatible with React 19"` - the specification's configuration default, copied - and dropped `jsdom`,
`@testing-library/jest-dom` and `axe-core`, which the harness's `vite.config.ts`, the scaffold's `vitest.setup.ts` and
`playwright.setup.mjs` load. The guard on the scaffold's pins did not act: a description holding "19" read as newer than
the held `^16.1.0`, a removed entry was the stage's choice, and the brief's "built with React" followed by "2. Features"
read as "React 2", so `@testing-library/react` was not held at all. The install failed, no unit test ran, and each fix
that made the install work again was reverted for the tests the missing packages then broke. Over 935 stored
transcripts a stage dropped a package the setup uses about 80 times, in every ecosystem.
"""
from __future__ import annotations

import json
import re

import pytest

from app.agents.specialists import specification_for_the_work_order
from app.agents.stack_reconciled import configuration
from app.analysis.manifests import is_a_version
from app.stacks import contract, pack_named, scaffold_pins
from app.stacks.stated_releases import asked_line

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

#: The benchmark's brief, as far as it names the stack: a numbered requirement ends on "React".
BRIEF = ("# Product Brief: Simple List App\n\n## Requirements\n1. **User Interface**: Simple web-based interface built "
         "with React\n2. **Features**:\n   - Add new items\n\n## Technical Constraints\n- React with TypeScript, built "
         "with Vite\n")

#: The React scaffold's `package.json` as its setup installed it.
SCAFFOLD = {
    "name": "app", "version": "0.1.0", "private": True, "type": "module",
    "scripts": {"test": "vitest run --reporter=default --reporter=junit --outputFile.junit=test-results/unit.xml",
                "test:acceptance": "playwright test"},
    "dependencies": {"react": "^19.0.0", "react-dom": "^19.0.0"},
    "devDependencies": {"@playwright/test": "1.64.0", "@testing-library/dom": "^10.4.0",
                        "@testing-library/jest-dom": "^6.6.3", "axe-core": "4.14.0",
                        "@testing-library/react": "^16.1.0", "@types/react": "^19.0.0", "@types/react-dom": "^19.0.0",
                        "@vitejs/plugin-react": "^5.0.0", "jsdom": "^26.0.0", "typescript": "^5.6.0", "vite": "^7.0.0",
                        "vitest": "^3.2.0"},
}

#: What the drafting stage wrote in its place.
DRAFTED = {
    "name": "app", "version": "0.1.0", "private": True, "type": "module",
    "scripts": {"dev": "vite", "build": "tsc && vite build", "test": "vitest run", "test:acceptance": "playwright test"},
    "dependencies": {"react": "19.3.1", "react-dom": "19.3.1"},
    "devDependencies": {"@testing-library/react": "Latest compatible with React 19", "@types/react": "^19.0.0",
                        "@types/react-dom": "^19.0.0", "@playwright/test": "1.65.1", "typescript": "^5.6.0",
                        "vite": "8.4.0", "vitest": "Latest compatible with Vite 8"},
}


def _a_project(root, pack_name: str, manifests: dict[str, str], brief: str = "", package: str | None = None):
    """The pack's scaffold on disk with `manifests` as its setup installed them, proven, and its pins held."""
    pack = pack_named(pack_name)
    contract.write(root, pack, "app", "App", package, scaffolded=True)
    for relative, text in {**pack.render("app", "App", package), **manifests}.items():
        (root / "app" / relative).parent.mkdir(parents=True, exist_ok=True)
        (root / "app" / relative).write_text(text)
    scaffold_pins.keep(root, brief)
    return root / "app"


def _react_project(root):
    return _a_project(root, "browser-react", {"package.json": json.dumps(SCAFFOLD, indent=2) + "\n"}, BRIEF)


def test_a_drafted_manifest_from_the_measured_run_is_put_back_to_what_installs(tmp_path):
    project = _react_project(tmp_path)
    (project / "package.json").write_text(json.dumps(DRAFTED, indent=2) + "\n")

    repairs = contract.enforce(tmp_path)

    written = json.loads((project / "package.json").read_text())
    versions = {**written["dependencies"], **written["devDependencies"]}
    assert versions["@testing-library/react"] == "^16.1.0"
    assert {"jsdom", "@testing-library/jest-dom", "axe-core"} <= set(versions)
    assert all(is_a_version(spec) for spec in versions.values())
    said = " ".join(repairs)
    assert "Latest compatible with React 19" in said and "jsdom" in said and "axe-core" in said


def test_a_package_nothing_of_the_setup_uses_stays_removed(tmp_path):
    """A stage may remove what it replaced: `@testing-library/dom` is named by none of the setup's files or commands."""
    project = _react_project(tmp_path)
    (project / "package.json").write_text(json.dumps(DRAFTED, indent=2) + "\n")

    contract.enforce(tmp_path)

    assert "@testing-library/dom" not in (project / "package.json").read_text()


def test_a_package_the_setup_uses_stays_removed_once_its_setup_file_no_longer_loads_it(tmp_path):
    project = _react_project(tmp_path)
    (project / "vitest.setup.ts").write_text("// no page matchers here\n")
    (project / "package.json").write_text(json.dumps(DRAFTED, indent=2) + "\n")

    contract.enforce(tmp_path)

    assert "@testing-library/jest-dom" not in (project / "package.json").read_text()


def test_a_python_requirement_the_test_setup_uses_is_put_back(tmp_path):
    """`pytest.ini`'s per-test time limit is `pytest-timeout`'s: 16 drafts dropped it."""
    project = _a_project(tmp_path, "python-http-api", {}, package="app")
    (project / "requirements-dev.txt").write_text("pytest>=8\nhttpx>=0.27\n")

    repairs = contract.enforce(tmp_path)

    assert (project / "requirements-dev.txt").read_text() == "pytest>=8\nhttpx>=0.27\npytest-timeout>=2\n"
    assert any("pytest-timeout" in line for line in repairs)


@pytest.mark.parametrize("path, scaffold, written, expected", [
    ("requirements-dev.txt", "pytest>=8\nhttpx>=0.27\npytest-timeout>=2\n", "pytest>=8\nhttpx>=0.27\nfreezegun>=1\n",
     "pytest>=8\nhttpx>=0.27\npytest-timeout>=2\nfreezegun>=1\n"),
    ("Cargo.toml", '[dependencies]\naxum = "0.8"\n\n[dev-dependencies]\nhttp-body-util = "0.1"\n',
     '[dependencies]\naxum = "0.8"\nrusqlite = "0.32"\n\n[dev-dependencies]\ntokio-test = "0.4"\n',
     '[dependencies]\naxum = "0.8"\nrusqlite = "0.32"\n\n[dev-dependencies]\nhttp-body-util = "0.1"\ntokio-test = "0.4"\n'),
    ("Gemfile", 'source "https://rubygems.org"\ngem "sinatra", "~> 4.1"\ngem "rackup", "~> 2.2"\n',
     'source "https://rubygems.org"\ngem "sinatra", "~> 4.1"\ngem "sqlite3", "~> 2.0"\n',
     'source "https://rubygems.org"\ngem "sinatra", "~> 4.1"\ngem "rackup", "~> 2.2"\ngem "sqlite3", "~> 2.0"\n'),
    ("composer.json", '{"require": {"slim/slim": "^4.14", "slim/psr7": "^1.7"}}',
     '{\n  "require": {\n    "slim/slim": "^4.14"\n  }\n}\n',
     '{\n  "require": {\n    "slim/slim": "^4.14",\n    "slim/psr7": "^1.7"\n  }\n}\n'),
    ("tests/UnitTests/UnitTests.csproj",
     '<ItemGroup>\n  <PackageReference Include="xunit" Version="2.9.3" />\n'
     '  <PackageReference Include="JunitXml.TestLogger" Version="6.1.0" />\n</ItemGroup>\n',
     '<ItemGroup>\n  <PackageReference Include="xunit" Version="2.9.3" />\n</ItemGroup>\n',
     '<ItemGroup>\n  <PackageReference Include="xunit" Version="2.9.3" />\n'
     '  <PackageReference Include="JunitXml.TestLogger" Version="6.1.0" />\n</ItemGroup>\n'),
], ids=["requirements", "cargo", "gemfile", "composer", "csproj"])
def test_a_dropped_entry_the_setup_uses_is_put_back_in_every_manifest(path, scaffold, written, expected):
    held = scaffold_pins.held_from({path: scaffold})
    dropped = next(entry["package"] for entry in held if entry["package"] not in written)

    out, changed = scaffold_pins.put_back_in({path: written}, held, needed={dropped}, scaffold={path: scaffold})

    assert out[path] == expected
    assert [put.package for put in changed] == [dropped]


def test_a_dropped_entry_with_nowhere_sure_to_go_is_said_not_guessed():
    pom = ("<project><dependencies>\n<dependency>\n<groupId>org.junit</groupId>\n<artifactId>junit-jupiter</artifactId>"
           "\n<version>5.11.0</version>\n</dependency>\n</dependencies></project>\n")
    held = scaffold_pins.held_from({"pom.xml": pom})
    written = "<project><dependencies>\n</dependencies></project>\n"

    out, changed = scaffold_pins.put_back_in({"pom.xml": written}, held, needed={"org.junit:junit-jupiter"},
                                             scaffold={"pom.xml": pom})

    assert out["pom.xml"] == written
    assert [(put.package, put.why) for put in changed] == [("org.junit:junit-jupiter", scaffold_pins.UNPLACED)]


def test_a_version_written_as_words_for_a_package_nothing_holds_takes_any_release():
    held = scaffold_pins.held_from({"package.json": '{"dependencies": {"express": "^5.1.0"}}'})
    written = '{"dependencies": {"express": "^5.1.0", "zod": "Latest stable release"}}'

    out, changed = scaffold_pins.put_back_in({"package.json": written}, held)

    assert json.loads(out["package.json"])["dependencies"] == {"express": "^5.1.0", "zod": "*"}
    assert [put.package for put in changed] == ["zod"]


@pytest.mark.parametrize("spec", ["^5.1.0", ">=8, <9", "~> 4.1", "1.x || ^2.0", "1.2.3 - 2.3.4", "[1.0, 2.0)",
                                  ">= 1.0 < 2", "latest", "${spring.version}", "workspace:*", "dev-main as 1.0.x-dev",
                                  "", "*", "v1.10.0", "^1.0@dev"])
def test_a_version_or_range_in_any_ecosystem_s_grammar_is_a_version(spec):
    assert is_a_version(spec)


@pytest.mark.parametrize("spec", ["Latest compatible with React 19", "Latest compatible with Vite 8",
                                  "latest stable", "19 or newer"])
def test_a_description_of_a_version_is_not_one(spec):
    assert not is_a_version(spec)


def test_a_numbered_line_after_a_name_is_not_a_release_the_brief_asks_for():
    from types import SimpleNamespace

    react = SimpleNamespace(names=("react",))

    assert asked_line(BRIEF, react) == ()
    assert asked_line("A page built with React 18.", react) == (18,)


def test_every_package_of_the_scaffold_is_held_under_the_measured_brief(tmp_path):
    _react_project(tmp_path)

    held = {entry["package"] for entry in json.loads((tmp_path / scaffold_pins.HELD_FILE).read_text())["held"]}

    assert {"react", "@types/react", "@testing-library/react"} <= held


def _with_installed(root, packages: dict[str, str]):
    (root / ".harness").mkdir(parents=True, exist_ok=True)
    (root / ".harness" / "stack-facts.json").write_text(json.dumps(
        {"dependencies": [{"package": name, "version": version} for name, version in packages.items()]}))


def test_a_configuration_default_that_is_no_version_never_reaches_the_manifest_s_writer(tmp_path):
    entries = ["name: Testing Library React Version; default: Latest compatible with React 19; description: Version "
               "of @testing-library/react specified in package.json devDependencies.",
               "name: Widget Version; default: Latest compatible with Vite 8; description: Version of widget specified "
               "in package.json devDependencies.",
               "name: PORT; default: 3000; description: The port the page is served on."]
    _with_installed(tmp_path, {"@testing-library/react": "16.3.0"})

    shown = configuration(entries, tmp_path)

    assert "Latest compatible" not in shown[0].split("(installed here")[0]
    assert "16.3.0" in shown[0]
    assert "none decided" in shown[1]
    assert shown[2] == entries[2]


def test_a_configuration_version_that_differs_from_the_installed_one_is_given_as_installed(tmp_path):
    from types import SimpleNamespace

    _with_installed(tmp_path, {"vite": "7.3.8"})
    specification = SimpleNamespace(configuration=["name: Vite Version; default: 8.4.0; description: Version of Vite "
                                                   "specified in package.json devDependencies."])
    order = SimpleNamespace(files=["app/package.json"], interfaces=[])

    shown = specification_for_the_work_order(specification, order, tmp_path)

    assert "default: 7.3.8 (installed here; the specification wrote 8.4.0)" in shown


def test_a_dropped_entry_of_a_manifest_that_does_not_parse_is_said(tmp_path):
    project = _react_project(tmp_path)
    (project / "package.json").write_text(json.dumps(DRAFTED, indent=2)[:-2] + ",\n}\n")  # a comma JSON refuses

    said = " ".join(scaffold_pins.put_back(tmp_path))

    assert "jsdom ^26.0.0" in said and "again" in said


def test_what_a_put_back_and_a_configuration_say_names_no_banned_word(tmp_path):
    drafted = _react_project(tmp_path / "drafted")
    (drafted / "package.json").write_text(json.dumps({**DRAFTED, "dependencies": {"react": "1.0.0"}}, indent=2))
    broken = _react_project(tmp_path / "broken")
    (broken / "package.json").write_text(json.dumps(DRAFTED, indent=2)[:-2] + ",\n}\n")

    said = [*scaffold_pins.put_back(tmp_path / "drafted"), *scaffold_pins.put_back(tmp_path / "broken"),
            *configuration(["name: X Version; default: Latest of it; description: in package.json."], tmp_path)]

    assert len(said) == 3 and not any(BANNED.search(line) for line in said)
