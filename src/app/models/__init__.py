"""Shared chat-model factory for Deep Agents role workers.

Every role agent (Product Manager, Tools and Models Architect, Principal
Architect, Scrum Master, Technical Lead, specialists) needs the same provider
connection details: base URL, API key, and model name. Centralizing that
lookup here means each new agent module does not re-implement environment
loading or default handling; only this module changes if the provider setup
changes.
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from collections import deque
from typing import Any, Mapping

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI

from app.config import Settings, load_settings
from .cache_hints import CachingChatAnthropic
from .router import ModelRouter
from app.switches import declare_switch


DEFAULT_MAX_OUTPUT_TOKENS = 32_000
"""Ceiling on what a model may emit in one turn.

Unbounded, one confused turn can consume a whole run. Measured on
one run: asked for its structured response, `specialist_ui_ux_0` instead
wrote the heading `## Structured Response` in prose and kept going for 431,469
characters - roughly 108,000 tokens - over 38 minutes, then failed the stage
because no structured response was ever emitted. Nothing stopped it, because
nothing was asking it to stop.

Sized from the largest *legitimate* output this pipeline produces, not from the
window: the biggest artifact observed is a 51 KB specification written in a
single `write_artifact` call, about 13,000 tokens. 32,000 leaves well over
double that headroom while cutting the pathological case off early.

Raising `CTX_MAX_TOKENS` does not substitute for this. That governs when the
conversation is compacted; it places no bound on a single response, so a larger
window buys a longer ramble rather than a shorter one.
"""


#: Twice the longest legitimate model call measured across the stored runs
#: (`principal_architect` at 162 seconds).
DEFAULT_REQUEST_TIMEOUT_SECONDS = 300.0

#: Below this, real work starts being cancelled and retried.
MIN_REQUEST_TIMEOUT_SECONDS = 180.0


DEFAULT_MIN_TOKENS_PER_SECOND = 30.0
"""The slowest sustained generation rate this deployment should plan for.

A floor, not an average, because it decides how long to *wait*: too pessimistic
costs a little extra patience on a wedge, too optimistic cancels work that was
about to succeed and retries it into the same wall.

Measured on this endpoint over 800-1,200 token completions:

    Qwen3.5-9B                  40.9 tok/s
    Qwen2.5-Coder-7B-128K       51.7 tok/s
    North-Mini-Code-1.0         33.0 tok/s

It was 40.0, taken from the first of those, and the third model broke it - at
33 tok/s a full-length answer needs 394 seconds against the 325 the floor
derived, which is precisely the mismatch this whole mechanism exists to
prevent. A constant measured on one model is not a floor, it is that model's
rate wearing a floor's name.

30.0 sits below every rate observed so far. `MODEL_TOKENS_PER_SECOND` overrides
it for a model slower still, and lowering it only ever lengthens the timeout,
so a wrong value here degrades patience rather than correctness.
"""


def _tokens_per_second() -> float:
    """The generation-rate floor, from the environment or the default."""
    import logging
    import os

    raw = os.environ.get("MODEL_TOKENS_PER_SECOND", "").strip()
    if not raw:
        # The slowest rate the serving model was measured at (`speed_profile`, DX.6), where it is slower than the
        # default: a floor only ever lowered lengthens patience, so it applies with no switch.
        try:
            from app.models.diagnosis_profile import applied

            measured = applied("timeout_floor")
            if isinstance(measured, (int, float)) and 0 < measured < DEFAULT_MIN_TOKENS_PER_SECOND:
                return float(measured)
        except Exception:  # noqa: BLE001 - the default floor
            pass
        return DEFAULT_MIN_TOKENS_PER_SECOND
    try:
        value = float(raw)
    except ValueError:
        logging.getLogger(__name__).warning(
            "MODEL_TOKENS_PER_SECOND=%r is not a number; using %s",
            raw, DEFAULT_MIN_TOKENS_PER_SECOND,
        )
        return DEFAULT_MIN_TOKENS_PER_SECOND
    # A rate at or below zero would divide the budget into an infinite wait.
    return value if value > 0 else DEFAULT_MIN_TOKENS_PER_SECOND

#: The largest reply this pipeline has ever legitimately produced: a 51 KB
#: specification written in one `write_artifact` call, about 13,000 tokens.
#:
#: Deliberately NOT `_max_output_tokens()`, which is 32,000. That number is a
#: ceiling on pathology - it exists so one confused turn cannot emit 108,000
#: tokens over 38 minutes, as `specialist_ui_ux_0` did on one run - and
#: sizing the timeout from it means waiting for a ramble nobody wants.
#:
#: Measured on one run, 206 model calls: 185 finished inside 10 seconds,
#: 11 more inside 60, 8 more inside 170, and the longest legitimate call was
#: 141.7 seconds. Nothing at all landed between 170 and 800 seconds. The one
#: call past 800s was a wedge, and its retry succeeded in 2.5 seconds.
#:
#: So the distribution is bimodal and the gap between the two modes is where
#: this timeout belongs: long enough for the largest real answer, short enough
#: that a wedge is caught quickly.
LARGEST_LEGITIMATE_OUTPUT_TOKENS = 13_000


def _time_to_generate_a_full_answer() -> float:
    """Seconds the largest *legitimate* reply would take to produce.

    A timeout shorter than this is not a timeout, it is a length limit wearing
    the wrong name - and one that reports itself as a transport failure and
    retries, rather than as the truncation it is.

    Sized from real output rather than from the pathology ceiling, which is the
    correction to an earlier version of this function. Deriving it from
    `_max_output_tokens()` gave 800 seconds and made the only failure mode that
    actually occurs - a wedged request - take 2.7 times longer to detect, in
    order to permit long answers that the measured distribution says never
    happen.
    """
    return LARGEST_LEGITIMATE_OUTPUT_TOKENS / _tokens_per_second()


def _request_timeout() -> float:
    """Seconds to wait for one model call before giving up on it.

    Set explicitly because the alternative is not "no timeout" but the OpenAI
    SDK's default, `Timeout(connect=5, read=600, write=600, pool=600)` - a
    value nobody here chose and which does not match this deployment.

    Measured on a local llama.cpp server. Twice now a request has wedged: the
    server reported `llamacpp:requests_processing 1` with
    `prompt_tokens_total` AND `tokens_predicted_total` both frozen across a
    25-second sample, while the GPU sat at 88%. A slow generation still moves
    those counters; a wedged one moves neither. One run lost 22 minutes to
    that in `tools_models`, and one run never produced a single event.

    The retry is the cheap part: on one run the identical request
    succeeded in 66 seconds once the first attempt was abandoned.

    300 seconds is roughly twice the longest legitimate call measured across
    the stored runs - `principal_architect` at 162s, everything else well
    under - so it bounds a wedge without touching real work. Override with
    MODEL_REQUEST_TIMEOUT_SECONDS.

    300 seconds alone is not enough, because httpx applies this as a *total*:
    the whole answer arrives in one read, so the number is also a cap on how
    long a reply may be. This deployment generates at about 41 tokens per
    second, so 300 seconds cuts off every reply beyond roughly 12,000 tokens -
    including the 13,000-token specification the pipeline legitimately
    produces, and far short of the 32,000-token ceiling `max_tokens`
    advertises. One run hit exactly that twice in its first hour, each
    costing 300 seconds and a retry that could only time out the same way.

    So the floor is raised to whatever a full-length answer actually needs -
    see `_time_to_generate_a_full_answer`. The two numbers were chosen
    independently and never against each other; this makes one derive from the
    other so they cannot drift apart again.

    Streaming was the better answer and does not work here. On a streamed call
    httpx applies the timeout per-read, so silence still fails fast while
    length stops being bounded at all, and a direct test against this server
    confirmed it: the identical 4,000-token request failed at exactly 60.0s
    unstreamed and returned in 120.9s streamed, with structured output and
    tool calling both intact. But setting `streaming` on the model puts
    `stream: true` in the payload while langchain still routes through the
    non-streaming `_generate`, which is handed an `openai.Stream` it cannot
    read:

        ValueError: Unexpected response type from OpenAI-compatible endpoint.
        Expected a dict or openai.BaseModel, got Stream

    That killed one run on its first model call. It passes when the model
    is built and invoked directly, which is why it reached a deploy; the agent
    invokes a bound model and takes a different path. Revisit only with a
    reproduction through `langchain.agents`, not through a bare model.

    Revisited 2026-10-19 (Initiative T): `scripts/loop/streaming_spike.py`
    reproduces that path - `create_agent`, a tool call, this module's
    `CompatibleChatOpenAI` - against a local fake server, and it passes on
    langchain 1.4.0 / langchain-openai 1.6.0 / openai 3.8.0, in the worker
    image too (`tests/test_streaming_through_the_agent_path_works.py`).
    Streaming stays off until it is switched on behind a setting and measured
    against these runs; until then the timeout above stands.
    """
    import logging
    import os

    needed = _time_to_generate_a_full_answer()

    raw = os.environ.get("MODEL_REQUEST_TIMEOUT_SECONDS", "").strip()
    if not raw:
        return max(DEFAULT_REQUEST_TIMEOUT_SECONDS, needed)
    try:
        value = float(raw)
    except ValueError:
        logging.getLogger(__name__).warning(
            "MODEL_REQUEST_TIMEOUT_SECONDS=%r is not a number; using %s",
            raw, DEFAULT_REQUEST_TIMEOUT_SECONDS,
        )
        return max(DEFAULT_REQUEST_TIMEOUT_SECONDS, needed)
    # A timeout below the longest legitimate call measured would turn real work
    # into retries, which is the more expensive mistake. An explicit setting is
    # still honoured above the floor, but never below what a full-length answer
    # needs: that is not a preference, it is a guarantee of failure.
    return max(value, MIN_REQUEST_TIMEOUT_SECONDS, needed)


def _max_output_tokens(environment: Mapping[str, str] | None = None) -> int:
    """Read `MODEL_MAX_OUTPUT_TOKENS` without ever raising at import time.

    `environment` is the one the model is built from. The judgement model's
    holds its own window and reply ceiling (`roles.judgement_environment`);
    reading the process environment instead gave it the default model's.
    """
    from app.agents.context_budget import ContextBudget

    # Derived from the configured window, so a bigger model gets a bigger reply
    # allowance and a smaller one is held back, without anybody retuning this.
    return ContextBudget.resolve(environment).max_output_tokens


logger = logging.getLogger(__name__)

#: The reply cap in force for the call this thread is making, if any.
_REPLY_CAP = threading.local()
#: The longest reply a defect-fix stage is asked for, behind `FIX_STAGE_REPLY_CAP`. Measured on one run: a fix stage's
#: fourteen calls took thirteen minutes, eight of them in two replies of 28,448 and 23,446 tokens (mostly reasoning),
#: while its other replies averaged under a thousand. A cut reply is answered by reply salvage from its kept reasoning;
#: every other stage keeps the length it had (an architect's correct specification reply measured 22,810).
FIX_STAGE_REPLY_TOKENS = 12_000


def fix_stage_reply_cap(ceiling: int | None) -> int | None:
    """`FIX_STAGE_REPLY_TOKENS` (or `ceiling` when smaller) for a `defect_fix_*` stage with the switch on; else None."""
    try:
        if not fix_stage_reply_cap_switch.enabled():
            return None
        from app.observability.transcript import _stage_from_config

        if not _stage_from_config("").startswith("defect_fix_"):
            return None
        return min(FIX_STAGE_REPLY_TOKENS, ceiling) if ceiling and ceiling > 0 else FIX_STAGE_REPLY_TOKENS
    except Exception:  # noqa: BLE001 - a cap that cannot be read asks for no cap
        return None


class _FixStageReplyCap:
    """`FIX_STAGE_REPLY_CAP` as the switch registry reads one: off in code, the compose file turns it on."""

    ON_BY_DEFAULT = False
    #: What the admin page says this switch does.
    explanation = ("A defect-fix stage's replies are capped at 12,000 tokens; reply salvage answers a cut reply from its "
                   "reasoning. Measured on one run, two fix-stage replies of 28k and 23k tokens took eight minutes.")

    @staticmethod
    def enabled() -> bool:
        from app.switches import is_on

        return is_on("FIX_STAGE_REPLY_CAP", _FixStageReplyCap.ON_BY_DEFAULT)


fix_stage_reply_cap_switch = _FixStageReplyCap()

#: The longest reply a planning or review stage is asked for, behind `PLAN_REVIEW_REPLY_CAP` (owner 2026-10-29).
#: Measured on one model over ten runs: the technical lead's replies reached 30,000-46,000 tokens, about five minutes
#: each, mostly reasoning; a cut reply is answered by reply salvage as a fix stage's is. The architect is left out:
#: its correct specification replies measured up to 22,810.
PLAN_REVIEW_REPLY_TOKENS = 20_000
#: The stages it applies to, by the start of their names.
PLAN_REVIEW_STAGES = ("technical_lead", "scrum_master", "architecture_review", "acceptance_review", "acceptance_dispute",
                      "milestone_review", "security_review", "advice_review")


#: The longest reply an intake stage is asked for, under the same switch. Measured over 60 runs: of 660 intake
#: replies the median was 992 tokens and 95% were under 8,403, but 23 ran past 12,000 - most to the model's
#: 32,000-35,000 ceiling, five to twelve minutes each; one wrote its answer and then the closing tags of a tool call
#: over and over until the ceiling. Twice the 95th percentile, so an ordinary reply is never cut.
INTAKE_REPLY_TOKENS = 16_000
#: The intake stages, by the start of their names.
INTAKE_STAGES = ("product_manager", "tools_models", "stack_selector", "consult_", "research_brief")


def plan_review_reply_cap(ceiling: int | None) -> int | None:
    """`PLAN_REVIEW_REPLY_TOKENS` for a planning or review stage, `INTAKE_REPLY_TOKENS` for an intake stage (or `ceiling`
    when smaller), with the switch on; else None."""
    try:
        if not plan_review_reply_cap_switch.enabled():
            return None
        from app.observability.transcript import _stage_from_config

        stage = _stage_from_config("")
        tokens = (PLAN_REVIEW_REPLY_TOKENS if stage.startswith(PLAN_REVIEW_STAGES)
                  else INTAKE_REPLY_TOKENS if stage.startswith(INTAKE_STAGES) else None)
        if tokens is None:
            return None
        return min(tokens, ceiling) if ceiling and ceiling > 0 else tokens
    except Exception:  # noqa: BLE001 - a cap that cannot be read asks for no cap
        return None


class _PlanReviewReplyCap:
    """`PLAN_REVIEW_REPLY_CAP` as the switch registry reads one: off in code, the compose file turns it on."""

    ON_BY_DEFAULT = False
    #: What the admin page says this switch does.
    explanation = ("The planning and review stages' replies are capped at 20,000 tokens; reply salvage answers a cut "
                   "reply from its reasoning. Measured on one model, the technical lead's replies reached 30-46k "
                   "tokens, about five minutes each.")

    @staticmethod
    def enabled() -> bool:
        from app.switches import is_on

        return is_on("PLAN_REVIEW_REPLY_CAP", _PlanReviewReplyCap.ON_BY_DEFAULT)


plan_review_reply_cap_switch = _PlanReviewReplyCap()

#: The longest reply a stage is asked for with thinking off, once one of its replies wrote its reasoning in prose to the
#: cap (behind `THINKING_OFF_REPLY_CAP`; reasoning-cost review M3, L3). Measured over 25 runs: 57 of 57 thinking-off fix
#: replies that hit the 12,000 cap were prose reasoning, 344 minutes of wall time. `THINKING_OFF_REPLY_TOKENS` overrides.
THINKING_OFF_REPLY_TOKENS = 4_000
#: (run, stage family) -> whether a reply of that family has reasoned in prose to its cap; read once from the transcript.
_REASONED_IN_PROSE: dict[tuple[str, str], bool] = {}


def _the_family(stage: str) -> str:
    """A stage's family: `defect_fix_2_12` -> `defect_fix`; a stage without numbers is its own."""
    return re.sub(r"(?:_\d+)+$", "", stage)


def _the_run_and_stage() -> tuple[str, str] | None:
    """(run, stage family) of the running call. By family, not stage: measured on one run, every new fix stage paid one
    full-cap reply of prose reasoning before its own flag was set, though a dozen earlier fix stages had shown it."""
    try:
        from app.observability.transcript import _run_id_from_config, _stage_from_config

        run, stage = _run_id_from_config(), _stage_from_config("")
        return (str(run), _the_family(str(stage))) if run and stage else None
    except Exception:  # noqa: BLE001
        return None


def note_reasoned_in_prose() -> None:
    """Record that the running stage's reply wrote its reasoning in prose to the cap. Never raises."""
    key = _the_run_and_stage()
    if key is not None:
        if len(_REASONED_IN_PROSE) > 2000:
            _REASONED_IN_PROSE.clear()
        _REASONED_IN_PROSE[key] = True


def _has_reasoned_in_prose(key: tuple[str, str]) -> bool:
    """Whether a reply of this stage reasoned in prose to its cap: a reply salvaged with no reasoning of its own."""
    if key not in _REASONED_IN_PROSE:
        try:
            from app.observability.transcript import read_transcript

            _REASONED_IN_PROSE[key] = any(
                _the_family(str(e.get("stage") or "")) == key[1] and str(e.get("salvaged") or "") in ("reasoning", "failed")
                and not int(e.get("reasoning_chars") or 0)
                for e in read_transcript(key[0], {"model_response"})
            )
        except Exception:  # noqa: BLE001
            return False
    return _REASONED_IN_PROSE[key]


def _thinking_is_off_in(kwargs: dict) -> bool:
    """Whether a call's settings switch thinking off (`app.agents.thinking.answering_without_reasoning`)."""
    body = kwargs.get("extra_body") or {}
    template = body.get("chat_template_kwargs") or {}
    if template.get("enable_thinking") is False or str(body.get("reasoning_effort") or "") == "none":
        return True
    # The effort as the chat template's own argument (IK.2), and a switched-off call's reasoning budget (IK.4).
    from app.models.reasoning_budget import is_off

    return str(template.get("reasoning_effort") or "") == "none" or is_off(body)


def thinking_off_reply_cap(cap: int | None, ceiling: int | None, kwargs: dict) -> int | None:
    """`cap`, lowered to `THINKING_OFF_REPLY_TOKENS` for a thinking-off call in a stage that has reasoned in prose to its cap.

    Thinking off does not stop a model that writes its reasoning in its text: measured, every such capped reply
    burned the whole cap, then salvage answered from it. Behind `THINKING_OFF_REPLY_CAP`, off until measured: a
    shorter reply can cut prose reasoning that would have found the fix.
    """
    try:
        if not thinking_off_reply_cap_switch.enabled() or not _thinking_is_off_in(kwargs):
            return cap
        key = _the_run_and_stage()
        if key is None or not _has_reasoned_in_prose(key):
            return cap
        lower = max(SMALLEST_REPLY_CAP, int(os.environ.get("THINKING_OFF_REPLY_TOKENS") or THINKING_OFF_REPLY_TOKENS))
        return min(x for x in (cap, ceiling, lower) if x and x > 0)
    except Exception:  # noqa: BLE001 - the cap as it was
        return cap


class _ThinkingOffReplyCap:
    """`THINKING_OFF_REPLY_CAP` as the switch registry reads one: off in code, measured before it is kept."""

    ON_BY_DEFAULT = False
    #: What the admin page says this switch does.
    explanation = ("Once a stage's reply has written its reasoning in plain text to the cap with thinking off, its later "
                   "thinking-off replies are capped at 4,000 tokens and salvage answers from that. Measured over 25 runs: "
                   "every capped thinking-off fix reply was prose reasoning, 344 minutes in all.")

    @staticmethod
    def enabled() -> bool:
        from app.switches import is_on

        return is_on("THINKING_OFF_REPLY_CAP", _ThinkingOffReplyCap.ON_BY_DEFAULT)


thinking_off_reply_cap_switch = _ThinkingOffReplyCap()

#: A failure after this long is the reply being cut off, not the call failing.
SLOW_FAILURE_SECONDS = 60.0

#: How often a call that fails at once is tried again, as the client would.
QUICK_RETRIES = 3

#: Below this a reply is too short to be worth asking for.
SMALLEST_REPLY_CAP = 2_000

#: Status codes a proxy answers with when the server behind it took too long.
_PROXY_GAVE_UP = frozenset({502, 504, 524})

#: How many of a server's recent replies its pace is judged from.
PACE_SAMPLES = 8

#: A reply shorter than this measures the prompt more than the generation.
PACE_MIN_TOKENS = 1_000

#: How many times longer than its slowest recent pace a call may take.
PACE_MARGIN = 2.0

#: Recent generation rates, tokens per second, per (server, model).
_PACE: dict[tuple[str, str], deque[float]] = {}
_PACE_LOCK = threading.Lock()


def record_pace(server: tuple[str, str], tokens: int, seconds: float) -> None:
    """Remember how fast a server produced a reply long enough to measure it."""
    if tokens < PACE_MIN_TOKENS or seconds <= 0:
        return
    with _PACE_LOCK:
        _PACE.setdefault(server, deque(maxlen=PACE_SAMPLES)).append(tokens / seconds)


def expected_reply_tokens(cap: int | None, ceiling: int | None) -> int:
    """The longest reply a call may be expected to need: its cap, else the model's ceiling, else the longest real one.

    A model with no reply ceiling (one whose replies are short, so none was set) had no pace to measure a call
    against, so a request the server never answered kept the configured limit - thirty minutes - before it was
    asked again. Measured: a run sat 13 minutes on one request while the same server answered new ones in 0.3 s.
    """
    return cap or ceiling or LARGEST_LEGITIMATE_OUTPUT_TOKENS


def paced_timeout(server: tuple[str, str], reply_tokens: int | None, configured: Any) -> float | None:
    """Seconds a call may take given how fast this server has been, or None to keep the configured limit.

    The configured limit has to allow for any model this deployment might run,
    so on a fast server it lets a wedged call stall a run for many times what
    any real reply needs. Measured on one run: every reply came at 54-188
    tokens a second, so the 25,000-token cap needed about five minutes, and
    one call sat open for sixteen with the configured limit at thirty.

    Once the server has been measured, a call may take twice what its own
    token cap needs at the slowest recent pace - never below the floor for
    real work, never above the configured limit. A reply cut off this way is
    asked for again at half the length, as any cut-off reply is.
    """
    if not isinstance(configured, (int, float)) or not reply_tokens:
        return None
    with _PACE_LOCK:
        rates = list(_PACE.get(server) or ())
    if len(rates) < 2:
        return None
    needed = PACE_MARGIN * reply_tokens / min(rates)
    return min(float(configured), max(MIN_REQUEST_TIMEOUT_SECONDS, needed))


def _reply_tokens(result: Any) -> int:
    """How many tokens a chat result's reply took, reasoning included, or 0."""
    usage = (getattr(result, "llm_output", None) or {}).get("token_usage") or {}
    tokens = usage.get("completion_tokens") if isinstance(usage, dict) else None
    if not isinstance(tokens, int):
        generations = getattr(result, "generations", None) or []
        metadata = getattr(getattr(generations[0], "message", None), "usage_metadata", None) if generations else None
        tokens = (metadata or {}).get("output_tokens")
    return tokens if isinstance(tokens, int) else 0


def _refusals_file():
    from pathlib import Path

    return Path(os.environ.get("FORCED_TOOL_REFUSALS_FILE") or "/app/data/loop/no-forced-tool.json")


def _refusals_remembered() -> set[tuple[str, str]]:
    """Servers found refusing a forced tool call, kept across restarts.

    Learned once per process, it was learned again after every deploy and
    restart: one failed request to the frontier model each time.
    """
    try:
        return {(str(a), str(b)) for a, b in json.loads(_refusals_file().read_text(encoding="utf-8"))}
    except (OSError, ValueError, TypeError):
        return set()


def _remember_the_refusal(server: tuple[str, str]) -> None:
    _NO_FORCED_TOOL_WHILE_THINKING.add(server)
    try:
        path = _refusals_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(sorted(_refusals_remembered() | {server})), encoding="utf-8")
    except OSError:
        pass


#: (address, model) of servers that refuse a forced tool call while the model reasons.
_NO_FORCED_TOOL_WHILE_THINKING: set[tuple[str, str]] = _refusals_remembered()


#: (address, model) of servers that take only the strings none, auto and required as a tool choice: a named choice is
#: sent to them as `required`. Learnt from a refusal, or from the model's diagnosis (`diagnostics.apply`).
_NAMED_CHOICE_BECOMES_REQUIRED: set[tuple[str, str]] = set()


def anthropic_client_arguments(base_url: str, workspace_id: str) -> dict:
    """The address and workspace an Anthropic client is given, when the settings name them."""
    from app.models.endpoints import anthropic_address

    address = anthropic_address(base_url)
    return {
        **({"anthropic_api_url": address} if address else {}),
        **({"default_headers": {"anthropic-workspace-id": workspace_id}} if workspace_id else {}),
    }


def takes_only_string_tool_choices(error: Exception) -> bool:
    """Whether `error` is a server refusing a named tool choice because it takes only strings, `required` among them."""
    status = getattr(error, "status_code", None)
    text = str(error)
    return status == 400 and "tool_choice" in text and "Supported string values" in text and "required" in text


def refuses_a_forced_tool_while_thinking(error: Exception) -> bool:
    """Whether `error` is a server refusing a forced tool call because the model is reasoning."""
    status = getattr(error, "status_code", None)
    text = str(error).lower()
    # A server that says what it takes ("tool_choice must be auto or none") refuses a forced call the same way.
    return status == 400 and "tool_choice" in text and (
        "thinking" in text or "reasoning" in text or "auto or none" in text
    )


def takes_only_auto_or_none(error: Exception) -> bool:
    """Whether `error` is a server refusing any forced tool choice: it names `auto` and `none` as all it takes.

    Measured: a run whose model moved mid-run to a self-hosted server never diagnosed in its process sent a forced
    choice, and the server's 400 "tool_choice must be auto or none" matched neither refusal above, so the same
    request was refused until the stage failed. Offered instead of forced, as for a refusal while reasoning.
    """
    status = getattr(error, "status_code", None)
    text = str(error).lower()
    return (status == 400 and "tool_choice" in text and "auto" in text and "none" in text
            and "required" not in text)


def after_a_failed_call(
    error: Exception, elapsed: float, reply_tokens: int | None, quick_failures: int
) -> tuple[float, int | None, int] | None:
    """What to do after a model call failed: (wait, reply cap, quick failures), or None to give up.

    A slow failure with a proxy's status, or a timeout, is the reply taking
    too long: try again asking for half as much, until that is too little to
    be an answer. A failure that came back at once is tried again unchanged a
    few times, as the client's own retry did. Anything else is raised.
    """
    from app.models.image_refusal import says_images_are_refused

    if says_images_are_refused(error):
        # The same images would be refused again: the request goes again without them instead (`_generate_once`).
        return None
    status = getattr(error, "status_code", None)
    timed_out = "timeout" in type(error).__name__.lower()
    if elapsed >= SLOW_FAILURE_SECONDS and (status in _PROXY_GAVE_UP or timed_out):
        if not reply_tokens or reply_tokens // 2 < SMALLEST_REPLY_CAP:
            return None
        return 1.0, reply_tokens // 2, quick_failures
    retryable = status is None or status == 429 or (isinstance(status, int) and status >= 500)
    if elapsed < SLOW_FAILURE_SECONDS and retryable and quick_failures < QUICK_RETRIES:
        return min(8.0, 0.5 * 2**quick_failures), None, quick_failures + 1
    return None


#: What stands in for a tool call that was cut off before it was whole.
CUT_OFF_CALL_NOTE = (
    "[A tool call here was cut off at the output limit before its arguments were "
    "complete. It was not run.]"
)


def _is_json(text: Any) -> bool:
    try:
        json.loads(text if isinstance(text, str) else "")
    except (TypeError, ValueError):
        return False
    return True


def without_cut_off_tool_calls(messages: list[Any]) -> None:
    """Take half-written tool calls out of the request's history, in place.

    A reply cut off at its output limit in the middle of a tool call leaves that
    call in the conversation with arguments that are not JSON. Some servers
    accept such a history; llama-server refuses the whole request with 500
    "Failed to parse tool call arguments as JSON". Measured on one run: the
    technical lead's plan was cut off inside its answer, and the nudge, the
    retry and the recovery call with tools withheld each re-sent that history
    and were refused within milliseconds - four 500s in three seconds, and the
    run failed on a stage that had never been given a chance to answer.

    A cut-off call nobody answered is removed and said to have been cut off; one
    a tool message answers keeps its place with empty arguments, because a
    tool message must follow the call it answers.
    """
    answered = {
        message.get("tool_call_id")
        for message in messages
        if isinstance(message, dict) and message.get("role") == "tool"
    }
    for message in messages:
        if not isinstance(message, dict) or message.get("role") != "assistant":
            continue
        calls = message.get("tool_calls")
        if not isinstance(calls, list) or not calls:
            continue
        kept = []
        dropped = False
        for call in calls:
            function = call.get("function") if isinstance(call, dict) else None
            if not isinstance(function, dict) or _is_json(function.get("arguments")):
                kept.append(call)
            elif call.get("id") in answered:
                function["arguments"] = "{}"
                kept.append(call)
            else:
                dropped = True
        if not dropped:
            continue
        if kept:
            message["tool_calls"] = kept
        else:
            message.pop("tool_calls", None)
        text = message.get("content")
        if isinstance(text, str) or text is None:
            message["content"] = f"{text}\n\n{CUT_OFF_CALL_NOTE}".strip() if text else CUT_OFF_CALL_NOTE


class CompatibleChatOpenAI(ChatOpenAI):
    """`ChatOpenAI` that omits ``name`` on everything except tool messages.

    LangChain serializes a message's ``name`` onto the wire for ``system``,
    ``user`` and ``assistant`` roles. The OpenAI API tolerates that - it is an
    optional participant label - but several OpenAI-*compatible* servers apply
    the stricter reading and reject the whole request:

        400 - messages.2: Value error, "name" is only valid on role="tool" messages.

    That is fatal rather than cosmetic: the request never reaches the model, so
    the stage fails outright. Nothing here needs the field either - deepagents
    sets it to the agent's own name as bookkeeping, and no prompt in this
    workflow addresses a named participant - so it is dropped on the way out
    rather than being made a setting nobody would know to turn on.

    ``_get_request_payload`` is the single place the request dict is assembled,
    so overriding it covers invoke, stream, batch, tool calls and structured
    output alike.
    """

    def _served_by(self) -> tuple[str, str]:
        """(address, model) the next request goes to: where this client was built for, unless its run's model pin
        sends it elsewhere (`app.models.model_pin`). Memos of what a server refused or how fast it is are kept
        under it, so one server's habits are never applied to another."""
        built = (str(self.openai_api_base or ""), str(self.model_name or ""))
        try:
            from app.models.model_pin import served_by

            return served_by(self, built)
        except Exception:  # noqa: BLE001
            return built

    def _get_request_payload(self, input_, *, stop=None, **kwargs):  # type: ignore[override]
        payload = super()._get_request_payload(input_, stop=stop, **kwargs)
        for message in payload.get("messages", []):
            if isinstance(message, dict) and message.get("role") != "tool":
                message.pop("name", None)
        try:
            with_the_reasoning_carried(
                self._convert_input(input_).to_messages(), payload.get("messages") or []
            )
        except Exception:  # noqa: BLE001 - a missing note must never cost the call
            pass
        try:
            without_cut_off_tool_calls(payload.get("messages") or [])
        except Exception:  # noqa: BLE001 - a repair that cannot run changes nothing
            pass
        if not self.max_tokens or self.max_tokens <= 0:
            payload.pop("max_tokens", None)
            payload.pop("max_completion_tokens", None)
        cap = getattr(_REPLY_CAP, "tokens", None)
        if cap and cap > 0:
            for key in ("max_tokens", "max_completion_tokens"):
                if isinstance(payload.get(key), int):
                    payload[key] = min(payload[key], cap)
            if "max_tokens" not in payload and "max_completion_tokens" not in payload:
                payload["max_tokens"] = cap
        if "max_tokens" not in payload and "max_completion_tokens" not in payload:
            # The deployment leaves replies uncapped: the ceiling the serving
            # model's diagnosis chose, if any (`app.models.model_guidance`).
            try:
                from app.models.model_guidance import ceiling_for

                chosen = ceiling_for(self._served_by())
                if chosen:
                    payload["max_tokens"] = chosen
            except Exception:  # noqa: BLE001
                pass
        deadline = getattr(_REPLY_CAP, "deadline", None)
        if deadline:
            payload["timeout"] = deadline
        # The effort sent as the chat template's own argument (IK.2): the server lets a top-level value overwrite it,
        # so the client's own (`thinking.ThinkingPolicy`, "medium") is not sent beside it.
        extra = payload.get("extra_body") if isinstance(payload.get("extra_body"), dict) else {}
        if (extra.get("chat_template_kwargs") or {}).get("reasoning_effort") and "reasoning_effort" not in extra:
            payload.pop("reasoning_effort", None)
        # A reasoning budget of the cap less the answer's room, where the server enforces one (IK.3).
        try:
            from app.models.reasoning_budget import with_the_reasoning_budget

            try:
                conversation = self._convert_input(input_).to_messages()
            except Exception:  # noqa: BLE001 - sized from the payload's messages
                conversation = None
            with_the_reasoning_budget(payload, self._served_by(), conversation)
            # The effort, budget and reply cap the model's diagnosis measured for this kind of call (DX.7), behind
            # `PROFILE_FROM_DIAGNOSIS` unless the owner set them; an effort the run sends itself stays.
            from app.models.dose_response import with_the_profile

            with_the_profile(payload, self._served_by(), conversation)
            # A call held by a budget that turns reasoning off keeps its conversation's effort name, where the server
            # enforces that budget (`ONE_EFFORT_NAME_A_CONVERSATION`, off until measured).
            from app.models.effort_kept import with_the_effort_kept

            with_the_effort_kept(payload, self._served_by())
        except Exception:  # noqa: BLE001 - the request as it was
            pass
        # The answer tool by name on a call where only the answer is allowed, where the server honours that (PA.16);
        # before the downgrades below, which still apply to a server later found to refuse it.
        try:
            from app.models.named_answer import with_the_answer_named

            with_the_answer_named(payload, self._served_by())
        except Exception:  # noqa: BLE001 - the call as it was
            pass
        # Before the downgrade below: `required` is the form this engine enforces; `auto` made its parser reject the
        # model's output (measured, 0-1 of 3 replies answered) and `required` never did.
        if self._served_by() in _NAMED_CHOICE_BECOMES_REQUIRED:
            if isinstance(payload.get("tool_choice"), dict):
                payload["tool_choice"] = "required"
        if self._served_by() in _NO_FORCED_TOOL_WHILE_THINKING:
            if payload.get("tool_choice") not in (None, "auto", "none"):
                payload["tool_choice"] = "auto"
        # The sampling the owner turned on for the serving model on the
        # settings page, and the DRY sampler (`capabilities`); nothing unless
        # turned on - sampling is the owner's (ADR-0008).
        try:
            from app.models.capabilities import with_the_owner_s_sampling
            from app.models.sampling_modes import with_the_mode_s_sampling

            # The call's own mode first (thinking on or off), once the owner turned sampling by mode on; the one
            # setting for every call fills in only what the mode leaves unset.
            with_the_mode_s_sampling(payload, self._served_by()[1])
            with_the_owner_s_sampling(payload, self._served_by()[1])
        except Exception:  # noqa: BLE001 - the request as it was
            pass
        # The run and stage this request's conversation belongs to, for a balancer in front of several self-hosted
        # servers to keep it on one (`app.models.session_header`; the header never goes to a hosted API), and as
        # `prompt_cache_key` for a server's prompt cache (`app.models.cache_hints`).
        try:
            from app.models.session_header import with_the_session_named

            with_the_session_named(payload, self._served_by()[0], model=self._served_by()[1])
        except Exception:  # noqa: BLE001 - the request as it was
            pass
        return payload

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):  # type: ignore[override]
        """One call; asked again without forcing a tool where the server refuses that while reasoning.

        A structured answer is asked for by forcing a tool call. Some servers
        refuse that while the model reasons ("The tool_choice parameter does not
        support being set to required or object in thinking mode"), and one
        run failed on its first call to such a model. Rather than switch its
        reasoning off for every call, the tool is offered instead of forced:
        a stage that answers in prose is reminded to use its answer tool
        (`settled_answer`).
        """
        from app.models.call_gate import _stop_if_this_run_was_stopped, a_model_call
        from app.models.session_header import as_a_helper_s_call

        _stop_if_this_run_was_stopped()
        # The owner's direction, for a call no agent middleware gave it to (drafting, rewrites, parts...).
        from app.server.steering import with_the_direction

        messages = with_the_direction(messages)
        messages = _without_lone_surrogates(messages)

        # A deploy waits for this call to return (`app.models.call_gate`). A helper's call is keyed as the helper's in
        # the server's prompt cache, not as the agent's it may run beside (`app.models.session_header`, LF.2456).
        with a_model_call(self._served_by()[0]), as_a_helper_s_call(getattr(run_manager, "metadata", None)):
            return self._generate_once(messages, stop=stop, run_manager=run_manager, **kwargs)

    def _generate_once(self, messages, stop=None, run_manager=None, **kwargs):
        from app.models import image_refusal
        from app.models.cache_hints import refuses_the_cache_key, remember_the_refusal
        from app.models.tool_arguments import decode_structured_arguments

        server = self._served_by()
        # A server found to take no images is sent none: a stage's later calls carry its first call's pictures.
        messages = image_refusal.as_the_server_takes(server, messages)
        try:
            result = self._generate_fitted(messages, stop=stop, run_manager=run_manager, **kwargs)
        except Exception as error:  # noqa: BLE001 - re-raised unless this is the refusal
            if image_refusal.says_images_are_refused(error) and image_refusal.has_images(messages):
                # Refused for its pictures: once more without them, and the model kept as reading none
                # (`app.models.image_refusal`).
                image_refusal.remember(server, error)
                messages = image_refusal.without_images(messages)
                result = self._generate_fitted(messages, stop=stop, run_manager=run_manager, **kwargs)
            elif server not in _NAMED_CHOICE_BECOMES_REQUIRED and takes_only_string_tool_choices(error):
                _NAMED_CHOICE_BECOMES_REQUIRED.add(server)
                logger.warning(
                    "%s takes only string tool choices; a named choice is sent as `required` from now on",
                    server[1] or server[0],
                )
                result = self._generate_fitted(messages, stop=stop, run_manager=run_manager, **kwargs)
                from app.models.reply_salvage import salvaged

                result = salvaged(self, messages, result, stop=stop, **kwargs)
                from app.models.tool_arguments import decode_structured_arguments as _decoded

                return _decoded(result, kwargs.get("tools"))
            elif refuses_the_cache_key(error):
                # A server that refuses the prompt cache key is asked again without it, and never sent it again.
                remember_the_refusal(server)
                logger.warning("%s refuses prompt_cache_key; it is not sent from now on", server[1] or server[0])
                result = self._generate_fitted(messages, stop=stop, run_manager=run_manager, **kwargs)
            elif server in _NO_FORCED_TOOL_WHILE_THINKING or not (
                    refuses_a_forced_tool_while_thinking(error) or takes_only_auto_or_none(error)):
                raise
            else:
                _remember_the_refusal(server)
                logger.warning(
                    "%s refuses a forced tool call; its tools are offered instead of forced from now on",
                    server[1] or server[0],
                )
                result = self._generate_fitted(messages, stop=stop, run_manager=run_manager, **kwargs)
        # A reply cut off by the cap, salvaged from its own reasoning where
        # this model's server was measured to allow it (`app.models.reply_salvage`).
        from app.models.reply_salvage import salvaged

        result = salvaged(self, messages, result, stop=stop, **kwargs)
        # An object sent as a string of JSON is decoded where the tool wants
        # an object (`app.models.tool_arguments`).
        return decode_structured_arguments(result, kwargs.get("tools"))

    def _generate_fitted(self, messages, stop=None, run_manager=None, **kwargs):
        """One call whose request fits the server's context (`app.models.request_fit`, LF.1500-LF.1501).

        Past the room the slot leaves the request, its tool results are cut before it is sent; a refusal for size is
        cut harder and sent again, and is raised as a `ContextOverflowError` once nothing more can be cut, so the
        summariser's overflow fallback answers it instead of the stage failing on the same request.
        """
        from app.models import request_fit

        server = self._served_by()
        reply = self.max_tokens if isinstance(self.max_tokens, int) and self.max_tokens > 0 else None
        if not self.max_retries:
            # The cap `_generate_paced` will send, so the reserve is what the reply may really take.
            try:
                reply = fix_stage_reply_cap(reply) or plan_review_reply_cap(reply) or reply
            except Exception:  # noqa: BLE001 - the client's own ceiling
                pass
        tools = kwargs.get("tools")
        messages, chars = request_fit.before_sending(server, list(messages), tools, reply)
        attempt = 0
        while True:
            try:
                result = self._generate_paced(messages, stop=stop, run_manager=run_manager, **kwargs)
            except Exception as error:  # noqa: BLE001 - re-raised unless a smaller request can be sent
                smaller = request_fit.after_a_refusal(server, error, messages, tools, reply, attempt)
                if smaller is None:
                    overflow = request_fit.as_overflow(error)
                    if overflow is error:
                        raise
                    raise overflow from error
                messages, chars = smaller
                attempt += 1
                continue
            request_fit.after_reply(server, chars, result)
            return result

    def _generate_paced(self, messages, stop=None, run_manager=None, **kwargs):
        """One call, retried by this class when the client is told not to retry.

        The client's own retry sends the same request again, which is right for
        a dropped connection and wrong for a reply a proxy cut off for taking
        too long: the same request takes as long again. Measured on one run: a
        proxy in front of the model server allowed a reply twenty minutes, the
        technical lead's did not finish in that, and the identical request was
        sent three more times - eighty minutes for nothing. After a slow cut-off
        the next attempt asks for a shorter reply instead.

        Only when `max_retries` is 0, which is how the local model is built;
        any other client keeps the retries it has.

        Either way, a server that cannot be reached right now - a balancer with
        no healthy instance, a refused connection - is waited for, for up to
        `outage.wait_seconds()`, before the error is raised (`app.models.outage`).
        """
        from app.models.call_gate import _stop_if_this_run_was_stopped
        from app.models.outage import Outage, through_an_outage

        if self.max_retries:
            generate = super()._generate
            return through_an_outage(lambda: generate(messages, stop=stop, run_manager=run_manager, **kwargs),
                                     sleep=lambda seconds: time.sleep(seconds), clock=lambda: time.monotonic(),
                                     between=_stop_if_this_run_was_stopped)
        ceiling = self.max_tokens if isinstance(self.max_tokens, int) else None
        server = self._served_by()
        cap = fix_stage_reply_cap(ceiling) or plan_review_reply_cap(ceiling)
        cap = thinking_off_reply_cap(cap, ceiling, kwargs)
        quick_failures = 0
        outage = Outage(clock=lambda: time.monotonic())
        while True:
            started = time.monotonic()
            _REPLY_CAP.tokens = cap
            _REPLY_CAP.deadline = paced_timeout(server, expected_reply_tokens(cap, ceiling), self.request_timeout)
            try:
                result = super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)
                record_pace(server, _reply_tokens(result), time.monotonic() - started)
                outage.answered()
                return result
            except Exception as error:  # noqa: BLE001 - re-raised unless a retry can help
                elapsed = time.monotonic() - started
                pause = outage.pause_after(error, elapsed)
                if pause is not None:
                    # The server is not there right now: waited for, not failed on (`app.models.outage`).
                    time.sleep(pause)
                    _stop_if_this_run_was_stopped()
                    continue
                step = after_a_failed_call(error, elapsed, cap or ceiling, quick_failures)
                if step is None:
                    raise
                wait, cap, quick_failures = step
                if cap:
                    logger.warning(
                        "The model server's reply was cut off after %.0f s (%s); asking "
                        "again for at most %d tokens, since the same request would take "
                        "as long again.", elapsed, type(error).__name__, cap,
                    )
                time.sleep(wait)
            finally:
                _REPLY_CAP.tokens = None
                _REPLY_CAP.deadline = None

    def _create_chat_result(self, response, generation_info=None):  # type: ignore[override]
        """The result, with the reasoning the server returned kept on each message.

        `ChatOpenAI` reads `content` and `tool_calls` and drops a server's
        `reasoning_content` on the floor. See `with_the_reasoning_carried` for why
        it is needed on the next request.
        """
        result = super()._create_chat_result(response, generation_info)
        try:
            data = response if isinstance(response, dict) else response.model_dump(warnings=False)
            for generation, choice in zip(result.generations, data.get("choices") or []):
                message = (choice or {}).get("message") or {}
                reasoning = message.get("reasoning_content") or message.get("reasoning")
                from app.models.reply_salvage import remember_reasoning

                # Whole, for this thread only: what a reply cut off while
                # reasoning is salvaged from (`app.models.reply_salvage`).
                remember_reasoning(reasoning.strip() if isinstance(reasoning, str) else "")
                if isinstance(reasoning, str) and reasoning.strip():
                    generation.message.additional_kwargs[REASONING_FIELD] = (
                        reasoning.strip()[-REASONING_CARRIED_CHARS:]
                    )
                    # The whole length, before the cut above: a server that
                    # reports no reasoning tokens otherwise leaves a run's
                    # reasoning share unmeasurable (`scripts/loop/run_timing.py`).
                    # Response metadata, so it is never sent back to the model.
                    generation.message.response_metadata[REASONING_CHARS] = len(reasoning.strip())
                from app.models.tool_arguments import with_every_call_the_server_sent

                with_every_call_the_server_sent(generation.message, message.get("tool_calls"))
        except Exception:  # noqa: BLE001 - keeping reasoning is an aid, never a failure
            pass
        return result


#: Where a reply's reasoning is kept on its message.
REASONING_FIELD = "reasoning_content"

#: Where a reply's whole reasoning length, in characters, is kept on its message.
REASONING_CHARS = "reasoning_chars"

#: How much of one reply's reasoning is kept and carried forward - its end,
#: where a model states what it has decided to do next. Every tool-calling
#: reply since the last answer carries this much (see
#: `with_the_reasoning_carried`), so it is what each call adds to the prompt
#: for the rest of the stage: about 200 tokens, against the 1,000 or more of
#: reasoning the call produced.
REASONING_CARRIED_CHARS = 800


def with_the_reasoning_carried(messages: list[Any], dicts: list[dict]) -> None:
    """Put each tool-calling reply's reasoning back where the model will read it.

    A reasoning model thinks before every tool call, and in an agent loop that
    thinking is the plan: which file next, what the last result meant. OpenAI's
    guide for its open-weight reasoning models says the chain of thought must
    be preserved while the model is calling tools - "the analysis messages
    until the previous final message should be preserved on subsequent
    sampling until a final message gets issued". `ChatOpenAI` discarded it,
    and an LM Studio server ignores it in every reasoning field - measured: a
    plan placed in `reasoning_content`, `reasoning` or `thinking` was invisible
    to the model, while the same plan in the assistant message's `content` was
    read back word for word. The chat template renders a tool-calling
    message's `content` as that model's analysis channel.

    Every tool-calling reply since the last reply that was an answer carries
    it, not only the last few. The first version carried the last four, so the
    oldest of them lost its reasoning on every call: the prompt changed four
    replies back each time and the server could no longer reuse what it had
    already read. Measured on one LM Studio server running
    `openai/gpt-oss-20b`: the median request re-read 6,390 tokens of prompt
    against 1,068 before the change, 44 minutes of one run against 6 for a
    comparable one. Carried on every reply, a message never changes once it has
    been sent, which is both what the guide describes and what lets the server
    keep the prompt it has read.

    Changed in the request only - the stored conversation is untouched, so
    nothing that reads a reply's content as an answer ever sees it. A server
    that returns no reasoning is unaffected.
    """
    from langchain_core.messages import AIMessage

    since = 0
    from app.models.reasoning_kept import reasoning_kept_switch

    # LR.52, behind REASONING_KEPT_AFTER_AN_ANSWER (off until measured): found in the launch review, an answer ended the
    # stretch the reasoning belongs to, so every earlier tool-calling reply lost its carried reasoning at once and the
    # prompt changed from there on - the largest cause of uncached input, under calls the prefix check called
    # "stable". Kept, a message never changes once sent; it costs the reasoning's tokens, read from the cache.
    for index, message in enumerate(messages):
        # An answer ends the stretch the reasoning belongs to.
        if isinstance(message, AIMessage) and not message.tool_calls and not reasoning_kept_switch.enabled():
            since = index + 1
    for index in range(since, min(len(messages), len(dicts))):
        message = messages[index]
        if not (
            isinstance(message, AIMessage)
            and message.tool_calls
            and not str(message.content or "").strip()
            and message.additional_kwargs.get(REASONING_FIELD)
        ):
            continue
        outgoing = dicts[index]
        if isinstance(outgoing, dict) and outgoing.get("role") == "assistant" and not outgoing.get("content"):
            outgoing["content"] = str(message.additional_kwargs[REASONING_FIELD])[-REASONING_CARRIED_CHARS:]


def _fallback_model(env_var: str, default: str) -> str:
    """Fallback model ids come from configuration, not from source.

    They were hardcoded, and the Anthropic one had aged out - a provider
    deprecation should be a config change, not a code change.
    """
    import os

    return os.environ.get(env_var, default).strip() or default


def _runtime_settings() -> Settings:
    """Settings including admin overrides, falling back to the environment.

    Imported lazily and guarded: this module is used by the CLI and by tests
    that have no database, and a model factory must not start requiring one.
    """
    try:
        from app.server.runtime_settings import effective_settings

        return effective_settings()
    except Exception:  # noqa: BLE001 - the environment is still a valid config
        return load_settings()


def _the_pin_clients(built_base: str, built_model: str, role: str, address_only: bool) -> dict[str, Any]:
    """The http clients that let a run's model pin reroute this client's requests; none when they cannot be built."""
    if not built_base:
        return {}
    try:
        from app.models.model_pin import clients_for

        return clients_for(built_base, built_model, role=role, address_only=address_only)
    except Exception:  # noqa: BLE001 - without them the client is the one it always was
        logger.warning("Could not install the model pin's transport", exc_info=True)
        return {}


def build_default_chat_model(
    settings: Settings | None = None, environment: Mapping[str, str] | None = None,
) -> BaseChatModel:
    """Construct the chat model role agents use, from validated settings.

    Passing a real `ChatOpenAI` instance to `create_deep_agent` (instead of a
    bare "openai:<model>" string) means the client is built from our own
    validated `Settings`, so behavior does not depend on whether some other
    part of the process happened to load `.env` first.
    """
    # `effective_settings` is `load_settings` plus anything an administrator has
    # changed through the settings API. Reading the bare environment here meant a
    # corrected model URL never reached the worker that actually calls the model.
    resolved_settings = settings or _runtime_settings()

    # Thinking is measured against the same reply ceiling as everything else,
    # so the policy is resolved once here and handed to whichever client is
    # built. See `app.agents.thinking` for why on/off and effort are separate.
    from app.agents.thinking import ThinkingPolicy

    reply_ceiling = _max_output_tokens(environment)

    thinking = ThinkingPolicy.resolve(
        mode=getattr(resolved_settings, "thinking_mode", "default"),
        effort=getattr(resolved_settings, "thinking_effort", None),
        max_output_tokens=reply_ceiling,
    )
    # `local` is the llama.cpp chat-template switch, which only a self-hosted
    # server reads; a hosted API neither needs it nor reliably accepts it. It
    # was `bool(openai_base_url)` - every address a llama.cpp server - which
    # sent the switch to a hosted judgement model on every call and left it no
    # retry for a rate limit. See `app.models.endpoints`.
    from app.models.endpoints import is_self_hosted, reached_from_here

    speaks_llama_cpp = is_self_hosted(resolved_settings.openai_base_url)

    primary = None
    fallback = None

    if resolved_settings.llm_provider == "anthropic":
        primary = CachingChatAnthropic(
            api_key=resolved_settings.anthropic_api_key,
            model=resolved_settings.model_name,
            max_retries=3,
            timeout=_request_timeout(),
            max_tokens=reply_ceiling if reply_ceiling and reply_ceiling > 0 else None,
            **thinking.anthropic_arguments(resolved_settings.model_name),
            **anthropic_client_arguments(resolved_settings.openai_base_url, resolved_settings.anthropic_workspace_id),
        )
        if resolved_settings.openai_api_key:
            fallback = CompatibleChatOpenAI(
                api_key=resolved_settings.openai_api_key,
                model=_fallback_model("OPENAI_FALLBACK_MODEL", "gpt-4o-mini"),
                max_retries=3,
            timeout=_request_timeout(),
                max_tokens=reply_ceiling if reply_ceiling and reply_ceiling > 0 else None,
            )
    elif resolved_settings.llm_provider == "gemini":
        primary = ChatGoogleGenerativeAI(
            api_key=resolved_settings.google_api_key,
            model=resolved_settings.model_name,
            max_retries=3,
            timeout=_request_timeout(),
            max_output_tokens=reply_ceiling if reply_ceiling and reply_ceiling > 0 else None,
        )
        if resolved_settings.openai_api_key:
            fallback = CompatibleChatOpenAI(
                api_key=resolved_settings.openai_api_key,
                model=_fallback_model("OPENAI_FALLBACK_MODEL", "gpt-4o-mini"),
                max_retries=3,
            timeout=_request_timeout(),
                max_tokens=reply_ceiling if reply_ceiling and reply_ceiling > 0 else None,
            )
    else:
        # Defaults to OpenAI or Local
        reached, naming = reached_from_here(resolved_settings.openai_base_url)
        primary = CompatibleChatOpenAI(
            base_url=reached if resolved_settings.openai_base_url else resolved_settings.openai_base_url,
            api_key=resolved_settings.openai_api_key,
            model=resolved_settings.model_name,
            # Retried by `CompatibleChatOpenAI._generate`, which asks for less
            # after a reply a proxy cut off; the client would resend it whole.
            max_retries=0 if speaks_llama_cpp else 3,
            timeout=_request_timeout(),
            max_tokens=reply_ceiling if reply_ceiling and reply_ceiling > 0 else None,
            default_headers=naming or None,
            # Each request asks which model its run is on now and goes there when that is not the model this client
            # was built for (`app.models.model_pin`); outside a run, or on the same model, it is sent as it was.
            **_the_pin_clients(
                reached, resolved_settings.model_name,
                # The judgement model is the one built from an environment of its own (`app.models.roles`); a
                # caller that hands in the settings has chosen the provider and model itself (a run's own
                # override), and only the address it is served from is the model pin's to say.
                "judgement" if environment is not None else "default",
                settings is not None and environment is None,
            ),
            **thinking.openai_arguments(local=speaks_llama_cpp),
        )
        # If it's a local model that fails, fallback to Anthropic if available
        if resolved_settings.openai_base_url and resolved_settings.anthropic_api_key:
             fallback = CachingChatAnthropic(
                api_key=resolved_settings.anthropic_api_key,
                model=_fallback_model("ANTHROPIC_FALLBACK_MODEL", "claude-haiku-4-5-20251001"),
                **anthropic_client_arguments("", resolved_settings.anthropic_workspace_id),
                max_retries=3,
            timeout=_request_timeout(),
                max_tokens=reply_ceiling if reply_ceiling and reply_ceiling > 0 else None,
             )

    models = [{"name": "primary", "model": primary}]
    if fallback:
        models.append({"name": "fallback", "model": fallback})

    # A per-configuration router rather than one process-wide singleton that
    # every agent construction reset: two runs with different provider settings
    # in the same worker used to overwrite each other's models.
    router = ModelRouter.for_configuration(resolved_settings, models)
    chosen = router.get_healthy_model()
    if environment is not None:
        _BUILT_FROM[id(chosen)] = (chosen, environment)
    return chosen


#: The environment a model was built from, where it was not the deployment's
#: own: the judgement model's carries its window and reply ceiling. Keyed by
#: identity and holding the model, so an id is never reused while listed.
_BUILT_FROM: dict[int, tuple[Any, Mapping[str, str]]] = {}


def environment_of(model: Any) -> Mapping[str, str] | None:
    """The environment `model` was built from, or None for the deployment's own.

    A stage's context budget follows its own model's window: the judgement
    model's may be ten times the default model's, and compacting its
    conversation at the default model's size throws away what it can hold.
    """
    entry = _BUILT_FROM.get(id(model))
    return entry[1] if entry is not None and entry[0] is model else None


__all__ = ["build_default_chat_model", "environment_of"]



def _encodes(text: str) -> bool:
    try:
        text.encode("utf-8")
        return True
    except UnicodeEncodeError:
        return False


def _cleaned(value: Any) -> Any:
    if isinstance(value, str):
        return value if _encodes(value) else "".join("\ufffd" if 0xD800 <= ord(ch) <= 0xDFFF else ch for ch in value)
    if isinstance(value, list):
        return [_cleaned(item) for item in value]
    if isinstance(value, dict):
        return {key: _cleaned(item) for key, item in value.items()}
    return value


def _without_lone_surrogates(messages: Any) -> Any:
    """The messages with any lone surrogate replaced by U+FFFD; each message copied only when it holds one.

    Measured on one run: a model's reply carried `\\ud800`, it went back in the conversation, and the next request
    could not be encoded as JSON (`UnicodeEncodeError: surrogates not allowed`) - the run failed at the architect.
    """
    try:
        out = []
        for message in messages:
            fields = {name: getattr(message, name, None) for name in ("content", "additional_kwargs", "tool_calls")}
            if all(_encodes(json.dumps(value, ensure_ascii=False, default=str)) for value in fields.values() if value):
                out.append(message)
                continue
            out.append(message.model_copy(update={name: _cleaned(value) for name, value in fields.items() if value}))
        return out
    except Exception:  # noqa: BLE001 - the messages go as they were
        return messages


declare_switch("FIX_STAGE_REPLY_CAP", "PREMIUM_MODEL_TUNING", reader="fix_stage_reply_cap_switch",
               review_by="2027-01-15")
declare_switch("PLAN_REVIEW_REPLY_CAP", "PREMIUM_MODEL_TUNING", reader="plan_review_reply_cap_switch",
               review_by="2027-01-15")
declare_switch("THINKING_OFF_REPLY_CAP", "PREMIUM_MODEL_TUNING", reader="thinking_off_reply_cap_switch",
               review_by="2027-01-15")
