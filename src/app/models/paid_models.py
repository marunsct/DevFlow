"""Which models a run would pay for, and the confirmation a paid one needs before a run starts on it.

Found in the 12-22 deep review: the new-run form ticked the hosted frontier model by default, and one unconfirmed
click spent a hosted run's whole credit. A paid model is now never chosen by default and never started on without the
person's explicit yes, naming the model and the run's spending ceiling. The API asks for the same yes
(`confirm_paid_model`), so a script that leaves `use_frontier_model` out cannot spend by accident; one that says
`use_frontier_model: false` keeps every stage on the build model and needs none.

Paid is told from the provider and its address, never from a model's name: a hosted provider's API, or an
OpenAI-compatible address that is not one of the owner's own servers (`endpoints.is_self_hosted`).
"""

from __future__ import annotations

import os
from typing import Any, Mapping

from app.models.endpoints import default_address, is_self_hosted
from app.models.roles import judgement_environment, judgement_model_name

#: Providers whose own API bills per use.
HOSTED_PROVIDERS = frozenset({"anthropic", "gemini", "google"})


def is_paid(provider: str | None, base_url: str | None = None, environment: Mapping[str, str] | None = None) -> bool:
    """Whether a model on `provider` at `base_url` is billed per use: a hosted provider, or a public address."""
    name = str(provider or "local").strip().lower()
    if name in HOSTED_PROVIDERS:
        return True
    address = str(base_url or "").strip() or default_address(name)
    if not address:
        return False
    # The operator's declaration of the build endpoint's kind (OPENAI_ENDPOINT_KIND) speaks for that address only.
    values = dict(environment if environment is not None else os.environ)
    if address.rstrip("/") != str(values.get("OPENAI_BASE_URL") or "").strip().rstrip("/"):
        values.pop("OPENAI_ENDPOINT_KIND", None)
    return not is_self_hosted(address, values)


def paid_frontier_model(environment: Mapping[str, str] | None = None) -> dict[str, str] | None:
    """{model, provider} of the configured frontier (judgement) model when it is paid; None when none is or it is free."""
    if environment is None:
        from app.server.runtime_settings import effective_environment

        environment = effective_environment(ignore_run=True)
    built = judgement_environment(environment)
    if not built:
        return None
    provider = str(built.get("LLM_PROVIDER") or "local").strip().lower()
    if not is_paid(provider, str(built.get("OPENAI_BASE_URL") or ""), environment):
        return None
    return {"model": judgement_model_name(environment), "provider": provider}


def spending_ceiling_usd() -> float | None:
    """The per-run spending ceiling (`MAX_RUN_COST_USD`) in US dollars, or None when no ceiling is set."""
    from app.server.runner import _max_run_cost_usd

    ceiling = _max_run_cost_usd()
    return ceiling if ceiling > 0 else None


def ceiling_words(ceiling: float | None) -> str:
    """The run's spending ceiling in words, for a confirmation."""
    if ceiling is None:
        return "No spending ceiling is set (MAX_RUN_COST_USD): the run spends until it ends."
    return f"The run is paused when its known spend reaches ${ceiling:.2f} (MAX_RUN_COST_USD)."


def start_refused(
    *,
    use_frontier_model: bool | None,
    local_only: bool,
    llm_provider: str | None,
    openai_base_url: str | None,
    confirmed: bool,
    environment: Mapping[str, str] | None = None,
) -> str | None:
    """Why a start must be confirmed first, or None: it would use a paid model and `confirmed` is not given.

    The frontier model is used when asked for, or when left unsaid on a run not kept to the build model. An explicit
    `use_frontier_model: false` (the operator loop's `FRONTIER=false`) uses none and is never refused here. A per-run
    provider override that is paid is refused unconfirmed whatever the frontier choice.
    """
    if confirmed:
        return None
    paid: list[str] = []
    uses_frontier = use_frontier_model is True or (use_frontier_model is None and not local_only)
    if uses_frontier:
        frontier = paid_frontier_model(environment)
        if frontier:
            paid.append(f"the frontier model {frontier['model']} on {frontier['provider']} (specification, reviews, "
                        "escalated fixes)")
    if llm_provider and is_paid(llm_provider, openai_base_url, environment):
        paid.append(f"the build model on {str(llm_provider).strip().lower()} (every stage)")
    if not paid:
        return None
    return (
        f"This run would spend money on {' and '.join(paid)}. {ceiling_words(spending_ceiling_usd())} "
        "To start it anyway, confirm the paid model (confirm_paid_model: true); to keep every stage on the local "
        "build model, start it with use_frontier_model: false."
    )


def status_fields(environment: Mapping[str, str] | None = None) -> dict[str, Any]:
    """What a start form shows beside the frontier choice: whether it is paid, and the run's spending ceiling."""
    return {"paid": paid_frontier_model(environment) is not None, "ceiling_usd": spending_ceiling_usd()}


__all__ = ["HOSTED_PROVIDERS", "ceiling_words", "is_paid", "paid_frontier_model", "spending_ceiling_usd",
           "start_refused", "status_fields"]
