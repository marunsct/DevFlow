"""A stage may reach its model-call budget before its superstep ceiling.

Two limits in two units, chosen independently, that disagreed.
`MODEL_CALLS_PER_STAGE` bounds model calls and is measured: across 71 stage
executions the largest stage that ever finished used 36, so 40 leaves margin.
`INNER_AGENT_RECURSION_LIMIT` bounds LangGraph supersteps, and a superstep is
not a model call - a react agent spends one node on the call and one on each
tool it invokes.

Measured across 88 stage executions in the stored runs: 2.41 supersteps per
model call at the median, 3.14 at the 90th percentile, 3.67 at the maximum. At
2.41, the old ceiling of 60 supersteps is about 25 model calls - well under the
40 the budget allows and under the 36 a healthy stage has actually used.

One run died of it. Its `specialist_ui_ux_0` spun out three times at
roughly 32 calls an attempt, never once reaching its model-call budget, and
took the run with it.

The cost is not only the healthy stage. `MODEL_CALLS_PER_STAGE` ends a stage by
looking for an answer already written into the conversation and returning it;
the superstep ceiling ends it with a `GraphRecursionError` and a restart, the
stage's conversation discarded. The tighter limit was stopping the better guard
from ever acting. At 3.2 supersteps a call the ceiling was 128, which the
worst-ratio stage on record (3.87) reaches at 33 model calls - five before the
guard withholds tools at 38: measured live, one run's `defect_fix_1_1` hit the
ceiling and restarted while the guard sat unreached.
"""

from __future__ import annotations

from app.agents.settled_answer import MODEL_CALLS_PER_STAGE
from app.graph.workflow import INNER_AGENT_RECURSION_LIMIT

#: The worst supersteps-per-model-call ratio of any stage on record (the median is 2.41, the 90th percentile 3.14).
WORST_MEASURED_SUPERSTEPS_PER_CALL = 3.87


def test_the_call_budget_is_reached_before_the_ceiling_even_at_the_worst_measured_ratio():
    """The budget can salvage an answer; the ceiling cannot. So every stage on record meets the budget first."""
    calls_before_the_ceiling = INNER_AGENT_RECURSION_LIMIT / WORST_MEASURED_SUPERSTEPS_PER_CALL

    assert calls_before_the_ceiling > MODEL_CALLS_PER_STAGE, (
        f"the worst stage on record reaches the superstep ceiling at {calls_before_the_ceiling:.0f} model calls, "
        f"at or before the {MODEL_CALLS_PER_STAGE}-call budget that can salvage its answer"
    )


def test_it_still_bounds_a_spinning_stage():
    """Raised, not removed. A stage that loops for ever is still stopped."""
    assert INNER_AGENT_RECURSION_LIMIT < 1000


def test_the_ceiling_is_derived_not_restated(monkeypatch) -> None:
    """A second copy of the number is how the two drifted apart before.

    The workflow is loaded afresh under another call budget: its ceiling follows the budget.
    """
    import importlib.util
    import sys

    from app.agents import settled_answer
    from app.graph import workflow

    monkeypatch.setattr(settled_answer, "MODEL_CALLS_PER_STAGE", MODEL_CALLS_PER_STAGE + 10)
    spec = importlib.util.spec_from_file_location("_a_fresh_workflow", workflow.__file__)
    fresh = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "_a_fresh_workflow", fresh)
    spec.loader.exec_module(fresh)

    assert fresh.INNER_AGENT_RECURSION_LIMIT == int((MODEL_CALLS_PER_STAGE + 10) * fresh.SUPERSTEPS_PER_MODEL_CALL)
