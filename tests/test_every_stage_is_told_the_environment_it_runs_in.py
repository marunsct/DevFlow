"""Every stage is told the environment it actually runs in.

Only the stack selector heard the truth about the sandbox. Measured on one
run: the architect specified a database server and startup migrations on a
machine with no database (its own sandbox logged the readiness probe
refused), QA wrote a suite against services that cannot start, and a fixer
looped thirty calls on installs that landed in a user site the acceptance
server's interpreter never reads. The contract is one derived block,
byte-stable, appended to every role agent's calls ahead of the workspace
listing (Initiative K.1).
"""

from __future__ import annotations

import re

from app.agents import environment_contract
from app.agents.environment_contract import (
    build_environment_contract_middleware,
    environment_contract_text,
)
from app.agents.stack_selector import EXECUTION_ENVIRONMENT, describe_execution_environment
from app.tools.sandbox import allowed_executables


class _Request:
    def __init__(self, messages, system_message=None):
        self.messages, self.captured = messages, {}
        self.system_message = system_message

    def override(self, **changes):
        self.captured.update(changes)
        return self


def test_the_contract_lists_every_command_the_sandbox_allows():
    for command in allowed_executables("testing_specialist"):
        assert command in environment_contract_text(), f"{command} is permitted but not described"


def test_the_contract_is_the_same_bytes_on_every_call():
    """Byte-stable, or it breaks the prefix cache it is appended under."""
    assert environment_contract.the_environment_contract() == environment_contract_text()


def test_the_network_line_is_of_the_place_commands_run_in_now(monkeypatch):
    """Kept without that place, the first answer stood for both, and was false for the other."""
    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "container")
    apart = environment_contract_text()
    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "in-container")

    assert "There is no network except during dependency installation" in apart
    assert "Commands share this machine's network" in environment_contract_text()


def test_the_contract_goes_in_the_system_prompt_where_the_prefix_cache_holds_it():
    """Appended after the history, the same bytes were re-prefilled on every call."""
    from langchain_core.messages import SystemMessage

    request = _Request([{"role": "user", "content": "design it"}], SystemMessage(content="You are the architect."))

    build_environment_contract_middleware().wrap_model_call(request, lambda r: r)

    assert "messages" not in request.captured
    system = request.captured["system_message"].content
    assert system.startswith("You are the architect.") and system.endswith(environment_contract_text())


def test_with_no_system_prompt_it_is_appended_after_the_conversation():
    request = _Request([{"role": "user", "content": "design it"}])

    build_environment_contract_middleware().wrap_model_call(request, lambda r: r)

    messages = request.captured["messages"]
    assert messages[0]["content"] == "design it"
    assert messages[-1]["content"] == environment_contract_text()


def test_the_middleware_can_be_switched_off(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT_CONTRACT", "0")
    request = _Request([{"role": "user", "content": "design it"}])

    build_environment_contract_middleware().wrap_model_call(request, lambda r: r)

    assert request.captured == {}


def test_every_role_agent_carries_the_contract_ahead_of_the_listing(tmp_path, monkeypatch):
    """Ahead of the digest: the stable bytes come first, the listing that
    changes comes last, so the prefix cache breaks no earlier than before."""
    from a_role_agent import the_first_request

    (tmp_path / "README.md").write_text("# Notes\n", encoding="utf-8")

    sent = the_first_request(tmp_path, monkeypatch)

    assert "Container and deployment files can be WRITTEN but not BUILT" in sent[0].content
    assert "The workspace as it stands" in sent[-1].content
    assert "Container and deployment files can be WRITTEN" not in sent[-1].content


def test_the_contract_names_no_product_word():
    banned = ("task", "tasks", "to-do", "todo", "button", "click", "checkbox")
    for word in banned:
        assert not re.search(rf"\b{re.escape(word)}\b", environment_contract_text(), re.IGNORECASE), word


def test_the_selector_keeps_its_own_fuller_text():
    assert "Choose a testing approach" in EXECUTION_ENVIRONMENT
    assert "Choose a testing approach" not in environment_contract_text()


# The network line by where commands run: both texts said "no network except during dependency installation", true
# only where each command gets its own container; in the worker, commands share its network.
def test_the_network_line_depends_on_where_commands_run(monkeypatch):
    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "in-container")
    shared = environment_contract.the_environment_contract()
    assert "no network except during dependency installation" not in shared
    assert "share this machine's network" in shared and "reach no service" in shared
    assert "share this machine's network" in describe_execution_environment()
    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "container")
    assert "no network except during dependency installation" in environment_contract.the_environment_contract()


def test_every_stage_is_told_a_product_starts_from_port_and_data_dir_alone():
    text = environment_contract.the_environment_contract()
    assert "STARTS FROM `PORT` AND `DATA_DIR` ALONE" in text and "EMBEDDED DATABASE" in text
