"""A Spring service's data folder is created in `main`, before the context starts, not in a runner that runs after it.

Measured on two Java learning runs: the folder named by `DATA_DIR` did not exist, the model created it in a
`CommandLineRunner`, and the repositories connected earlier, while the context started: the service stopped at start for
three test rounds each. (The known cause that says a runner is too late is checked with the other known causes.)
"""
from app.stacks.packs import java_spring_api as pack


def test_the_scaffold_creates_the_folder_before_the_context_starts():
    text = pack.APPLICATION
    assert text.index("Files.createDirectories(") < text.index("SpringApplication.run(")
    assert "DATA_DIR" in text
