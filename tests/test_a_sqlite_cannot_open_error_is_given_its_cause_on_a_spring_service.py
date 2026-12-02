"""A Spring service that stops at start with `SQLITE_CANTOPEN` is given the cause: the data folder is not there yet.

Measured on one Java run: the service stopped at start with "[SQLITE_CANTOPEN] Unable to open the database file" for
three test rounds, and no fixer was told that the driver creates the file and never the folder.
"""
from __future__ import annotations

from app.agents.specialists import ReportedDefect
from app.stacks import contract, pack_named
from app.stacks.known_errors import KNOWN_CAUSE, with_known_causes


def test_a_cannot_open_error_at_start_is_given_its_cause(tmp_path):
    contract.write(tmp_path, pack_named("java-spring-api"), "notes-api", "Notes")
    said = ("Caused by: org.sqlite.SQLiteException: [SQLITE_CANTOPEN] Unable to open the database file "
            "(unable to open database file)")

    (defect,) = with_known_causes(tmp_path, [ReportedDefect(
        description="The product does not start.", severity="major", reproduction_steps="sh start.sh",
        expected_behavior="it starts", actual_behavior=said, affected_files=[], owner="backend")])

    assert KNOWN_CAUSE in defect.actual_behavior and "DATA_DIR" in defect.actual_behavior
