"""No role agent gets a general-purpose subagent spawner.

`create_deep_agent` installs a `task` tool by default. No stage here needs
one: each is a single stage with one structured answer, its filesystem tools
are narrowed to `ls`, `read_file`, `glob` and `grep`, and every mutating call
is gated. `task` arrived with none of that.

Measured on one run's `scrum_master`. The stage produced a valid sprint
plan at 15:23:30, then in the same turn called `task`, and the subagent it
spawned ran `glob {'pattern': '**/*'}` 835 times over eleven and a half
minutes - 802 tool calls in one stage against 21 assistant messages, with zero
globs before the first `task` call.

Nothing bounded it. The parent's `recursion_limit` does not reach inside a
subagent, so no GraphRecursionError was ever raised; and the settled-answer
middleware reads the LAST message, which by then was prose about creating
files the stage has no tools to create.
"""

from __future__ import annotations


def test_a_role_agent_built_on_a_fresh_process_has_no_task_tool_and_keeps_its_reading_tools(tmp_path, monkeypatch):
    """Reaching twelve of thirteen builders is the mistake this codebase has
    made four times, so the role agent's own build must take it away - not a
    registration some earlier build happened to leave behind. A guard that
    removed the filesystem tools would cost far more than the subagent ever did."""
    from deepagents.profiles.harness import harness_profiles

    from app.agents import role_agent
    from app.models import CompatibleChatOpenAI
    from workflow_nodes import a_role_agent, offered_tools

    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(harness_profiles, "_HARNESS_PROFILES", {})
    monkeypatch.setattr(role_agent, "_SUBAGENT_PROFILE_REGISTERED", False)
    # No call is made; the profile lookup only needs the provider and name.
    model = CompatibleChatOpenAI(model="Qwen3.5-9B-GGUF", api_key="unused", base_url="http://localhost:9/v1")

    _, agent = a_role_agent(tmp_path, name="scrum_master", can_write=False, model=model)

    assert "task" not in offered_tools(agent)
    assert {"ls", "read_file", "glob", "grep"} <= offered_tools(agent)
