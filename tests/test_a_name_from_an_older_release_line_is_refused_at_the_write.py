"""A name the project's pack says belongs to another release line is refused at the write, with the pack's cause.

Measured on a Java service on Spring Boot 4 (Jackson 3, `tools.jackson.*`): in both runs of a batch the code and its
unit tests were written with Jackson 2's `com.fasterxml.jackson` imports, although the pack's golden example imports
Jackson 3; the pack's known error reached the fixers only after the compiler had failed on it, a build and a test
round later. The annotations, which stay in `com.fasterxml.jackson.annotation` on Jackson 3, are written as before.
"""
from __future__ import annotations

import re

import pytest

from app.stacks import contract, pack_named
from app.stacks.known_errors import KNOWN_CAUSE, known_causes_of
from app.stacks.packs.java_spring_api import SPRING_4_KNOWN_ERRORS
from app.tools.repository import RepositoryToolError, edit_approved_artifact, write_approved_artifact

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
STORE = "src/main/java/app/notes/NoteStore.java"
TEST = "src/test/java/app/notes/NoteStoreTest.java"

JACKSON_2 = """package app.notes;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;

public class NoteStore {
    private final ObjectMapper mapper = new ObjectMapper();
}
"""
JACKSON_3 = """package app.notes;

import com.fasterxml.jackson.annotation.JsonProperty;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.json.JsonMapper;

public class NoteStore {
    private final JsonMapper mapper = JsonMapper.builder().build();
}
"""


def _project(tmp_path, releases: dict[str, str] | None = None):
    contract.write(tmp_path, pack_named("java-spring-api"), "notes", "Notes",
                   extra={"releases": releases} if releases else None)
    return tmp_path / "notes"


def test_a_jackson_2_import_on_spring_boot_4_is_refused_with_the_cause_the_compiler_path_gives(tmp_path):
    root = _project(tmp_path)

    with pytest.raises(RepositoryToolError) as refused:
        write_approved_artifact(tmp_path, f"notes/{STORE}", JACKSON_2)

    said = str(refused.value)
    # The same cause, in the same words, as a compile error naming the package is given.
    compiler = known_causes_of(tmp_path, "error: package com.fasterxml.jackson.databind does not exist")
    assert compiler and compiler.splitlines()[0] in said
    assert f"{KNOWN_CAUSE} {SPRING_4_KNOWN_ERRORS['package com.fasterxml.jackson.core']}" in said
    assert "Nothing was written" in said and not (root / STORE).exists()
    assert not BANNED.search(said)


def test_a_unit_test_file_is_refused_the_same_way(tmp_path):
    _project(tmp_path)

    with pytest.raises(RepositoryToolError, match="com.fasterxml.jackson.databind"):
        write_approved_artifact(tmp_path, f"notes/{TEST}", "import com.fasterxml.jackson.databind.ObjectMapper;\n"
                                "class NoteStoreTest {}\n")


def test_jackson_3_and_the_annotations_are_written(tmp_path):
    root = _project(tmp_path)

    write_approved_artifact(tmp_path, f"notes/{STORE}", JACKSON_3)

    assert (root / STORE).read_text() == JACKSON_3


def test_an_edit_that_adds_one_is_refused_and_one_that_removes_one_is_not(tmp_path):
    root = _project(tmp_path)
    (root / STORE).parent.mkdir(parents=True)
    (root / STORE).write_text(JACKSON_2)

    with pytest.raises(RepositoryToolError, match="another release line"):
        edit_approved_artifact(tmp_path, f"notes/{STORE}", "public class NoteStore {",
                               "import com.fasterxml.jackson.databind.JsonNode;\npublic class NoteStore {")
    edit_approved_artifact(tmp_path, f"notes/{STORE}", "import com.fasterxml.jackson.databind.ObjectMapper;",
                           "import tools.jackson.databind.ObjectMapper;")

    assert "tools.jackson.databind.ObjectMapper" in (root / STORE).read_text()


def test_a_file_written_again_with_as_many_of_them_is_refused(tmp_path):
    root = _project(tmp_path)
    (root / STORE).parent.mkdir(parents=True)
    (root / STORE).write_text(JACKSON_2)

    with pytest.raises(RepositoryToolError, match="another release line"):
        write_approved_artifact(tmp_path, f"notes/{STORE}", JACKSON_2.replace("NoteStore {", "NoteStore {\n    // kept"))


def test_a_build_file_naming_the_annotations_group_is_written(tmp_path):
    root = _project(tmp_path)
    pom = ("<project><dependencies><dependency><groupId>com.fasterxml.jackson.core</groupId>"
           "<artifactId>jackson-annotations</artifactId></dependency></dependencies></project>\n")

    write_approved_artifact(tmp_path, "notes/pom.xml", pom)

    assert (root / "pom.xml").read_text() == pom


def test_on_the_spring_boot_3_line_jackson_2_is_written(tmp_path):
    root = _project(tmp_path, {"org.springframework.boot:spring-boot-starter-parent": "3.5.8"})

    write_approved_artifact(tmp_path, f"notes/{STORE}", JACKSON_2)

    assert (root / STORE).read_text() == JACKSON_2


def test_a_project_of_another_pack_is_not_checked(tmp_path):
    contract.write(tmp_path, pack_named("node-hono-native-api"), "notes", "Notes")

    write_approved_artifact(tmp_path, "notes/src/notes.java", JACKSON_2)
