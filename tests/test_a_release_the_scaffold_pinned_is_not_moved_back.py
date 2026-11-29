"""A release the scaffold pinned is not replaced by an older one from the model's memory (LF.1780-LF.1782).

Measured on a Java run: the scaffold pinned and installed Spring Boot 4.1.3 and the drafted `pom.xml` came back on
3.2.5, the model's own memory of the line; the code was written for one line and built on the other. Over the stored
transcripts a stage wrote a pin older than the scaffold's in half the Java runs, eight of fifteen C# runs, and some npm,
Python and PHP runs (Express 5 to 4, pytest 8 to 7, Slim 4.14 to 4.0). Nothing held a scaffold's pin.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from app.agents.principal_architect import TechnicalSpecificationOutput
from app.agents.technical_lead import SpecialistTask
from app.graph import drafting
from app.stacks import contract, pack_named, scaffold_pins

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

PARENT = "org.springframework.boot:spring-boot-starter-parent"


def _a_pom(version: str) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n<project xmlns="http://maven.apache.org/POM/4.0.0">\n'
        "  <modelVersion>4.0.0</modelVersion>\n  <parent>\n    <groupId>org.springframework.boot</groupId>\n"
        f"    <artifactId>spring-boot-starter-parent</artifactId>\n    <version>{version}</version>\n"
        "    <relativePath/>\n  </parent>\n  <groupId>app</groupId>\n  <artifactId>notes_api</artifactId>\n"
        "  <dependencies>\n    <dependency>\n      <groupId>org.springframework.boot</groupId>\n"
        "      <artifactId>spring-boot-starter-web</artifactId>\n    </dependency>\n  </dependencies>\n</project>\n"
    )


def _a_java_project(root, brief: str = "A notes service in Java, with Spring Boot."):
    """The Java pack's scaffold on disk, its contract written and its pins held as a proven scaffold's are."""
    pack = pack_named("java-spring-api")
    contract.write(root, pack, "notes-api", "Notes", None, scaffolded=True)
    for relative, text in pack.render("notes-api", "Notes", None).items():
        (root / "notes-api" / relative).parent.mkdir(parents=True, exist_ok=True)
        (root / "notes-api" / relative).write_text(text)
    scaffold_pins.keep(root, brief)
    return root / "notes-api" / "pom.xml"


def test_the_scaffold_stage_holds_what_its_proven_setup_pinned(tmp_path, monkeypatch):
    from app.graph import acceptance_nodes as nodes
    from app.stacks import scaffold

    def proven(root, pack, project, title, package=None):
        # What the scaffold leaves when its smoke tests pass: the pack's files and its contract.
        for relative, text in pack.render(project, title, package).items():
            (tmp_path / project / relative).parent.mkdir(parents=True, exist_ok=True)
            (tmp_path / project / relative).write_text(text)
        contract.write(root, pack, project, title, package)
        return SimpleNamespace(ok=True, problem="")

    monkeypatch.setattr(scaffold, "scaffold", proven)
    monkeypatch.setattr("app.graph.workflow._stop_if_cancelled", lambda run_id: None)
    (tmp_path / ".project-directory").write_text("notes\n")
    (tmp_path / "notes").mkdir()
    state = {"repository": SimpleNamespace(root_path=str(tmp_path)),
             "document": SimpleNamespace(text="# Notes API\n\nA small notes service in Java, with Spring Boot.\n"),
             "product_intake": SimpleNamespace(product_name="Notes", success_measures=[]),
             "stack_selection": SimpleNamespace(technology_stack=SimpleNamespace(product_kind="http_api")),
             "stack_pack": "java-spring-api"}

    nodes.scaffold(state, {"configurable": {"thread_id": "t"}},
                   nodes.Context(model=None, judgement_model=None, checkpointer=None, repo_root=None))
    (tmp_path / "notes" / "pom.xml").write_text(_a_pom("3.2.5"))
    contract.enforce(tmp_path)

    assert "<version>4.1.3</version>" in (tmp_path / "notes" / "pom.xml").read_text()


def test_a_drafted_pom_on_an_older_spring_boot_is_put_back_to_the_scaffold_s(tmp_path):
    pom = _a_java_project(tmp_path)
    pom.write_text(_a_pom("3.2.5"))

    repairs = contract.enforce(tmp_path)

    assert "<version>4.1.3</version>" in pom.read_text()
    assert "spring-boot-starter-web" in pom.read_text()  # the stage's own dependencies stay
    said = next(line for line in repairs if "pom.xml" in line)
    assert "3.2.5" in said and "4.1.3" in said


def test_a_pom_on_a_newer_release_is_the_stage_s_own(tmp_path):
    pom = _a_java_project(tmp_path)
    pom.write_text(_a_pom("4.2.0"))

    contract.enforce(tmp_path)

    assert "<version>4.2.0</version>" in pom.read_text()


def test_a_brief_asking_for_the_older_line_keeps_it(tmp_path):
    pom = _a_java_project(tmp_path, brief="A notes service in Java 21, on Spring Boot 3 (the 3.x line).")
    pom.write_text(_a_pom("3.5.6"))

    contract.enforce(tmp_path)

    assert "<version>3.5.6</version>" in pom.read_text()


def test_a_drafted_manifest_is_put_back_before_the_next_file_is_drafted(tmp_path, monkeypatch):
    pom = _a_java_project(tmp_path)
    monkeypatch.setattr(drafting, "_draft_one", lambda *a, **k: _a_pom("3.2.5"))

    def write(root, path, content):
        (tmp_path / path).write_text(content)

    drafting.draft_work_orders([SpecialistTask(specialist_role="backend", task_description="set up the build",
                                               acceptance_criteria=["builds"], files=["notes-api/pom.xml"])],
                               object(), None, str(tmp_path), object(), write=write)

    assert "<version>4.1.3</version>" in pom.read_text()


def test_every_drafted_file_and_every_builder_is_told_the_pinned_release(tmp_path):
    _a_java_project(tmp_path)

    drafted = drafting.draft_request(
        tmp_path, "notes-api/src/main/java/app/notes_api/NoteController.java",
        SimpleNamespace(task_description="Write the notes routes"), TechnicalSpecificationOutput(product_scope="Notes."),
        SimpleNamespace(language="Java", framework="Spring Boot"))
    described = contract.describe(tmp_path, with_reference_code=False)

    for request in (drafted, described):
        assert scaffold_pins.HEADING in request
        assert f"`notes-api/pom.xml`: {PARENT} 4.1.3" in request


def test_the_pinned_releases_rule_names_no_banned_word(tmp_path):
    _a_java_project(tmp_path)

    assert not BANNED.search(scaffold_pins.section(tmp_path))


def test_a_run_scaffolded_with_nothing_held_is_left_as_it_was(tmp_path):
    pom = _a_java_project(tmp_path)
    (tmp_path / scaffold_pins.HELD_FILE).unlink()
    pom.write_text(_a_pom("3.2.5"))

    contract.enforce(tmp_path)

    assert "<version>3.2.5</version>" in pom.read_text()
    assert scaffold_pins.section(tmp_path) == ""


@pytest.mark.parametrize("path, scaffold, written, expected", [
    ("package.json", '{"dependencies": {"express": "^5.1.0"}}', '{"dependencies": {"express": "^4.21.0"}}',
     '{"dependencies": {"express": "^5.1.0"}}'),
    ("requirements-dev.txt", "pytest>=8\n", "pytest==7.0\n", "pytest>=8\n"),
    ("pyproject.toml", '[project]\ndependencies = ["fastapi>=0.115"]\n',
     '[project]\ndependencies = ["fastapi==0.100.0", "uvicorn"]\n',
     '[project]\ndependencies = ["fastapi>=0.115", "uvicorn"]\n'),
    ("go.mod", "module app\n\nrequire github.com/gin-gonic/gin v1.10.0\n",
     "module app\n\nrequire (\n\tgithub.com/gin-gonic/gin v1.9.1\n)\n",
     "module app\n\nrequire (\n\tgithub.com/gin-gonic/gin v1.10.0\n)\n"),
    ("Cargo.toml", '[dependencies]\naxum = "0.8"\n', '[dependencies]\naxum = { version = "0.7", features = ["macros"] }\n',
     '[dependencies]\naxum = { version = "0.8", features = ["macros"] }\n'),
    ("Gemfile", 'gem "sinatra", "~> 4.1"\n', 'gem "sinatra", "~> 3.0"\n', 'gem "sinatra", "~> 4.1"\n'),
    ("composer.json", '{"require": {"slim/slim": "^4.14"}}', '{"require": {"slim/slim": "^4.0"}}',
     '{"require": {"slim/slim": "^4.14"}}'),
    ("tests/UnitTests/UnitTests.csproj", '<PackageReference Include="xunit" Version="2.9.3" />',
     '<PackageReference Include="xunit" Version="2.6.6" />', '<PackageReference Include="xunit" Version="2.9.3" />'),
], ids=["npm", "requirements", "pyproject", "go", "cargo", "gemfile", "composer", "csproj"])
def test_an_older_pin_is_put_back_in_every_manifest(path, scaffold, written, expected):
    held = scaffold_pins.held_from({path: scaffold})

    out, changed = scaffold_pins.put_back_in({path: written}, held)

    assert out[path] == expected
    assert len(changed) == 1


@pytest.mark.parametrize("written", ['{"dependencies": {"express": "^5"}}', '{"dependencies": {"express": "^5.2.0"}}',
                                     '{"dependencies": {"express": "latest"}}', '{"dependencies": {}}'],
                         ids=["a-range-that-takes-it", "newer", "no-number", "removed"])
def test_a_pin_that_is_not_older_is_left_alone(written):
    held = scaffold_pins.held_from({"package.json": '{"dependencies": {"express": "^5.1.0"}}'})

    out, changed = scaffold_pins.put_back_in({"package.json": written}, held)

    assert (out["package.json"], changed) == (written, [])


def test_a_package_the_brief_asks_for_on_another_line_is_not_held():
    held = scaffold_pins.held_from({"package.json": '{"dependencies": {"express": "^5.1.0", "zod": "^4.0.0"}}'},
                                   brief="A bookmarks service on Node with Express 4.")

    assert [entry["package"] for entry in held] == ["zod"]
