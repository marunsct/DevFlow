"""A Spring service that stops at start on a cycle of beans is given the cause.

Measured on one Java run: a `@Configuration` class took through its constructor a bean it declared itself; no test
could reach the product through two sprint attempts, and the fixes rewrote the same class without breaking the cycle.
"""
from __future__ import annotations

from app.agents.specialists import ReportedDefect
from app.stacks import contract, pack_named
from app.stacks.known_errors import KNOWN_CAUSE, with_known_causes


def test_a_cycle_of_beans_at_start_is_given_its_cause(tmp_path):
    contract.write(tmp_path, pack_named("java-spring-api"), "notes-api", "Notes")
    said = ("APPLICATION FAILED TO START\nDescription:\n\nThe dependencies of some of the beans in the application "
            "context form a cycle:\n\n|  databaseConfig defined in URL [jar:nested:/workspace/app.jar]")

    (defect,) = with_known_causes(tmp_path, [ReportedDefect(
        description="The product does not start.", severity="major", reproduction_steps="sh start.sh",
        expected_behavior="it starts", actual_behavior=said, affected_files=[], owner="backend")])

    assert KNOWN_CAUSE in defect.actual_behavior and "`@Bean` method" in defect.actual_behavior
