"""A Spring Boot failure the stack knows the cause of is given that cause, in words a fixer can act on.

Each case was measured on one run: a controller test imported `MockBean` from a package that does not exist and the
first fix left it so; the code used `jakarta.validation` with no validation starter in the pom; SQLite's busy timeout
went into an H2 URL ("SQLite via H2's SQLite mode" - H2 has none) and the service exited at start for two attempts; a
hand-built Hibernate `SessionFactory` bean left Boot with no `entityManagerFactory` for the sprint's last round; and a
test used `@MockitoBean` (from 3.4 on) under Spring Boot 3.2.5, each fix swapping it for another missing package.
"""
from __future__ import annotations

import re

import pytest

from app.agents.specialists import ReportedDefect
from app.stacks import contract, pack_named
from app.stacks.known_errors import KNOWN_CAUSE, with_known_causes

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

#: The start's own words on the measured Java run (LF.1613): a hand-built Hibernate `SessionFactory` bean.
NO_ENTITY_MANAGER_FACTORY = (
    "The service exited with code 1 before answering. It printed:\n"
    "APPLICATION FAILED TO START\n\nDescription:\n\n"
    "Parameter 0 of constructor in app.notes_api.service.NoteService required a bean named 'entityManagerFactory' "
    "that could not be found.\n\nAction:\n\nConsider defining a bean named 'entityManagerFactory' in your "
    "configuration.")


@pytest.mark.parametrize("printed, cause_names", [
    pytest.param("notes-api/src/test/java/app/notes_api/NotesControllerTest.java line 12: package "
                 "org.springframework.boot.test.mock.bean does not exist",
                 ["org.springframework.boot.test.mock.mockito"], id="MockBean from a package that does not exist"),
    pytest.param("notes-api/src/main/java/app/notes_api/NoteController.java line 3: package jakarta.validation does "
                 "not exist", ["spring-boot-starter-validation"], id="no validation starter"),
    pytest.param('The service exited with code 1 before answering. It printed: ERROR o.h.engine.jdbc.spi.'
                 'SqlExceptionHelper   : Unsupported connection setting "BUSY_TIMEOUT" [90113-232]',
                 ["sqlite-jdbc"], id="a SQLite setting in an H2 URL"),
    pytest.param(NO_ENTITY_MANAGER_FACTORY, ["SessionFactory", "@Bean", "journal_mode=WAL"],
                 id="no entityManagerFactory beside a hand-built SessionFactory"),
    pytest.param("notes-api/src/test/java/app/notes_api/NoteControllerTest.java line 26: package "
                 "org.springframework.test.context.bean.override.mockito does not exist",
                 ["org.springframework.boot.test.mock.mockito", "3.4"], id="MockitoBean under a Boot before 3.4"),
])
def test_a_known_failure_is_given_its_cause(tmp_path, printed, cause_names):
    contract.write(tmp_path, pack_named("java-spring-api"), "notes-api", "Notes")

    (defect,) = with_known_causes(tmp_path, [ReportedDefect(
        description="The product does not start for the acceptance suite.", severity="major",
        reproduction_steps="sh start.sh", expected_behavior="it starts", actual_behavior=printed, affected_files=[],
        owner="backend")])

    cause = defect.actual_behavior.partition(KNOWN_CAUSE)[2]
    assert [name for name in cause_names if name not in cause] == []
    assert not BANNED.search(cause)
