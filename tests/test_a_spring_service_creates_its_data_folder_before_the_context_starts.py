"""A Spring service's data folder is created in `main`, before the context starts, not in a runner that runs after it.

Measured on two Java learning runs: the folder named by `DATA_DIR` did not exist, the model created it in a
`CommandLineRunner`, and the repositories connected earlier, while the context started: the service stopped at start for
three test rounds each, and the known cause did not say that a runner is too late.
"""
from app.stacks.packs import java_spring_api as pack


def test_the_scaffold_creates_the_folder_before_the_context_starts():
    text = pack.APPLICATION
    assert text.index("Files.createDirectories(") < text.index("SpringApplication.run(")
    assert "DATA_DIR" in text


def test_the_known_cause_says_a_runner_is_too_late():
    for key in ("path to '", "SQLITE_CANTOPEN"):
        cause = pack.SPRING_KNOWN_ERRORS[key]
        assert "CommandLineRunner" in cause and "before those run" in cause
