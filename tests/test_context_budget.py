"""Every context budget must stay inside the window it was derived from.

The bugs this exists to prevent all had the same shape: two numbers that had to
agree were kept in different files and drifted apart. A compaction trigger set
for a 262K model while a 115K model was loaded. A per-command output cap
multiplied by a protected tail into more context than the window held. A
document budget tuned for one model still in force under another.

None of those are visible by reading either number alone, which is why the tests
here assert *relationships* rather than values. A future retune that keeps the
relationships is fine and should not break anything; one that breaks them should
fail here rather than in the middle of an eight-hour run.
"""

from __future__ import annotations

import pytest

from app.agents.context_budget import (
    CHARS_PER_TOKEN,
    MIN_VIABLE_WINDOW,
    DEFAULT_CONTEXT_WINDOW,
    FRAMING_TOKENS,
    MIN_ARTIFACT_REPLY_TOKENS,
    MIN_TOOL_OUTPUT_BYTES,
    TAIL_FRACTION,
    ContextBudget,
    context_window,
)

#: Windows that real models actually have, plus the extremes either side.
#: Anything below `MIN_VIABLE_WINDOW` is clamped up to it - the framing plus a
#: minimum reply leaves no room for a request below that, whatever is configured.
WINDOWS = [8_000, 16_000, 32_000, 64_000, 100_000, 128_000, 131_072, 200_000, 262_144, 1_000_000]


@pytest.mark.parametrize("window", WINDOWS)
def test_every_window_s_budget_keeps_its_invariants(window):
    """The protected tail and a reply fit (the failure that killed `specialist_backend_1`: compaction keeps the most
    recent messages untouched, so if that floor plus a reply does not fit, the stage overflows late); arguments are
    trimmed before a summary is paid for, which fires before the ceiling; one document cannot fill the ceiling; the
    tail keeps to its share; a reply is always large enough to write an artifact whole."""
    budget = ContextBudget.from_window(window)

    assert budget.fits(), budget.describe()
    assert budget.protected_tail_tokens + budget.max_output_tokens + FRAMING_TOKENS <= budget.window_tokens
    assert 0 < budget.truncate_args_trigger_tokens < budget.trigger_tokens < budget.input_ceiling_tokens
    assert budget.input_ceiling_tokens < budget.window_tokens
    assert budget.document_budget_chars / CHARS_PER_TOKEN < budget.input_ceiling_tokens * 0.5
    assert budget.protected_tail_tokens / budget.input_ceiling_tokens <= TAIL_FRACTION + 0.01, budget.describe()
    assert budget.max_output_tokens >= MIN_ARTIFACT_REPLY_TOKENS


def test_a_small_window_keeps_fewer_messages_rather_than_overflowing():
    """The output-cap floor binds on a small window; `keep` gives way, not the invariant."""
    small = ContextBudget.from_window(20_000)
    large = ContextBudget.from_window(262_144)

    assert small.keep_recent_messages < large.keep_recent_messages
    assert small.tool_output_bytes == MIN_TOOL_OUTPUT_BYTES
    assert small.fits()


def test_every_budget_grows_with_the_window():
    """The point of the exercise: one number carries all the others."""
    small = ContextBudget.from_window(64_000)
    large = ContextBudget.from_window(262_144)

    assert large.input_ceiling_tokens > small.input_ceiling_tokens
    assert large.document_budget_chars > small.document_budget_chars
    assert large.specification_budget_chars > small.specification_budget_chars
    assert large.tool_output_bytes > small.tool_output_bytes


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("environment", [{}, {"MODEL_CONTEXT_WINDOW": "one hundred thousand"}])
def test_an_unset_or_malformed_window_falls_back_to_the_default(environment):
    """A typo must not stop every agent from starting."""
    assert context_window(environment) == DEFAULT_CONTEXT_WINDOW


def test_a_window_too_small_to_run_anything_is_raised():
    """Below the framing plus a minimum reply there is no room for a request."""
    assert context_window({"MODEL_CONTEXT_WINDOW": "100"}) == MIN_VIABLE_WINDOW
    # Clamped when a budget is built directly too, not only when read from env.
    assert ContextBudget.from_window(100).window_tokens == MIN_VIABLE_WINDOW


def test_an_explicit_override_wins_over_the_derivation():
    budget = ContextBudget.resolve({"MODEL_CONTEXT_WINDOW": "100000", "CTX_MAX_TOKENS": "12345"})

    assert budget.input_ceiling_tokens == 12_345


def test_an_override_still_cannot_break_the_floors():
    """A deliberate exception is not a licence to corrupt an artifact."""
    budget = ContextBudget.resolve(
        {"MODEL_MAX_OUTPUT_TOKENS": "10", "SANDBOX_MAX_OUTPUT": "5"}
    )

    assert budget.max_output_tokens >= MIN_ARTIFACT_REPLY_TOKENS
    assert budget.tool_output_bytes >= MIN_TOOL_OUTPUT_BYTES


def test_describe_reports_a_budget_that_does_not_fit():
    """An operator who breaks the invariant by hand should be told."""
    broken = ContextBudget.resolve(
        {"MODEL_CONTEXT_WINDOW": "32000", "CTX_KEEP_MESSAGES": "40", "SANDBOX_MAX_OUTPUT": "65536"}
    )

    assert not broken.fits()
    assert "WARNING" in broken.describe()


# ---------------------------------------------------------------------------
# The consumers must all follow the same window
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("window", [64_000, 262_144])
def test_every_consumer_follows_the_configured_window(window, monkeypatch):
    """The whole point: one setting moves all of them, with no second edit."""
    for name in (
        "CTX_MAX_TOKENS", "CTX_KEEP_MESSAGES", "MODEL_MAX_OUTPUT_TOKENS",
        "SANDBOX_MAX_OUTPUT", "CTX_SPECIFICATION_BUDGET",
        "CTX_ARCHITECT_DOCUMENT_BUDGET", "CTX_REVISION_DOCUMENT_BUDGET",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("MODEL_CONTEXT_WINDOW", str(window))

    from app.agents.context_policy import ContextPolicy
    from app.agents.text_budget import specification_budget
    from app.models import _max_output_tokens
    from app.tools.sandbox import _max_output_size

    budget = ContextBudget.resolve()

    assert ContextPolicy.from_environment().max_context_tokens == budget.input_ceiling_tokens
    assert ContextPolicy.from_environment().keep_recent_messages == budget.keep_recent_messages
    assert _max_output_tokens() == budget.max_output_tokens
    assert _max_output_size() == budget.tool_output_bytes
    assert specification_budget() == budget.specification_budget_chars


def test_the_agent_truncation_helpers_follow_the_window(monkeypatch):
    """Four agents carried their own copy of an 80,000-character default."""
    monkeypatch.delenv("CTX_ARCHITECT_DOCUMENT_BUDGET", raising=False)
    monkeypatch.setenv("MODEL_CONTEXT_WINDOW", "64000")

    from app.agents.product_manager import _truncate as pm_truncate
    from app.agents.stack_selector import _truncate as stack_truncate
    from app.agents.technical_lead import _truncate as lead_truncate
    from app.agents.tools_models import _truncate_for_llm

    budget = ContextBudget.resolve().document_budget_chars
    huge = "x" * 10_000_000
    for truncate in (pm_truncate, stack_truncate, lead_truncate, _truncate_for_llm):
        # The marker it inserts is the only thing above the budget.
        assert len(truncate(huge)) < budget + 500, truncate.__module__


# --- an explicit reply ceiling ------------------------------------------
#
# The reply, the conversation and the framing share one window. An override
# applied *after* derivation raised the reply ceiling while leaving the input
# ceiling derived from the old one:
#
#     window 125,000  output 40,000  input 87,750  + framing 6,000 = 133,750
#
# which is 8,750 tokens more than the model has - the exact overflow this
# module exists to prevent. The ceiling is now chosen during derivation, so
# everything measured from it stays consistent.


@pytest.mark.parametrize("ceiling", ["40000", "200000"])
def test_an_explicit_reply_ceiling_still_fits_the_window(ceiling):
    """A ceiling that would eat the window is capped: a conversation still has to exist for a reply to answer."""
    from app.agents.context_budget import MIN_INPUT_CEILING_TOKENS

    budget = ContextBudget.resolve({"MODEL_CONTEXT_WINDOW": "125000", "MODEL_MAX_OUTPUT_TOKENS": ceiling})

    assert budget.max_output_tokens <= int(ceiling)
    assert budget.input_ceiling_tokens >= MIN_INPUT_CEILING_TOKENS
    assert budget.max_output_tokens + budget.input_ceiling_tokens + FRAMING_TOKENS <= budget.window_tokens


def test_raising_the_reply_ceiling_shrinks_everything_measured_from_what_is_left():
    """The trade-off is the point: the reply and the conversation come out of the same window."""
    derived = ContextBudget.resolve({"MODEL_CONTEXT_WINDOW": "125000"})
    raised = ContextBudget.resolve({"MODEL_CONTEXT_WINDOW": "125000", "MODEL_MAX_OUTPUT_TOKENS": "40000"})

    assert raised.max_output_tokens == 40_000 > derived.max_output_tokens
    assert raised.input_ceiling_tokens < derived.input_ceiling_tokens
    assert raised.trigger_tokens < derived.trigger_tokens
    assert raised.document_budget_chars < derived.document_budget_chars
    assert raised.tool_output_bytes < derived.tool_output_bytes


def test_a_reply_ceiling_below_the_floor_is_raised_to_it():
    from app.agents.context_budget import MIN_OUTPUT_TOKENS

    budget = ContextBudget.resolve({"MODEL_CONTEXT_WINDOW": "125000", "MODEL_MAX_OUTPUT_TOKENS": "10"})

    assert budget.max_output_tokens == MIN_OUTPUT_TOKENS


# ---------------------------------------------------------------------------
# `CHARS_PER_TOKEN` was 4 and described as conservative. Measured across every
# stored transcript - 10,841 request pairs from 49 runs, pairing the characters
# sent against the `input_tokens` the server counted - the real figure is:
#
#     mean 2.98    median 2.99    p10 2.63    p90 3.37
#
# 4 is the unsafe direction in both places the constant is used, so every
# budget derived through it allowed about a third more text than it accounted
# for, on exactly the content this harness handles most.
# ---------------------------------------------------------------------------


def test_the_token_ratio_matches_what_was_measured():
    assert 2.6 <= CHARS_PER_TOKEN <= 3.1, (
        "the measured median is 2.99; a ratio above it over-fills every budget "
        "and one far below it wastes the window"
    )
