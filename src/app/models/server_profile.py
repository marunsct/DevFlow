"""What the build model's server says of itself: slots, per-slot context, quantisation (Initiative M.1).

Measured across runs: forty-odd calls refused with "Context size has been
exceeded" at 20,000-48,000 input tokens, while the harness budgeted for a
100,000-token window. They came in parallel waves - six stages at once on a
server that splits its context across its slots, so each request had a slot's
share, not the whole. The settings name the window the owner meant; the
server's `/props` names the one each request actually gets, and how many
requests it serves at once.

Read once per run segment in the worker (`record`), with one GET and never a
model call, and consulted by the context budget and the parallel cap without
touching the network (`current`). A server without `/props` - any hosted API -
records nothing and changes nothing.

Behind a load balancer the profile is the pool's (LF.1579): its slots are the sum of the slots of every endpoint that
takes requests and serves the model, and its per-slot context the smallest among them (`app.models.balancer`).

No engine is named or special-cased by what reads these facts. Two answers are read where a server publishes one: a
`/props` body and the model lists of `/api/v0/models` and `/api/v1/models`. Where neither names the tokens a request
gets, the window the server publishes in its standard model list or a documented self-description is read
(`_WINDOW_PLACES`, LF.2333). A fact still unsaid takes the operator's declaration for the default endpoint
(`MODEL_SERVER_SLOTS`, `MODEL_SERVER_SLOT_CONTEXT`, LF.2332): a fact the server reports always wins, and a hosted API
is never given one nor read for a published window.
"""

from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, replace
from typing import Any

logger = logging.getLogger(__name__)

PROPS_TIMEOUT_SECONDS = 5

#: A quantisation tag in a GGUF file name, and its bits per weight.
_QUANT = re.compile(r"(?<![A-Za-z0-9])(I?Q[1-8](?:_[A-Z0-9]+)*|F16|BF16|F32)(?![A-Za-z0-9])", re.I)


@dataclass(frozen=True)
class ServerProfile:
    slots: int | None = None
    slot_context: int | None = None
    quantisation: str = ""
    #: The model file the server holds, by its name.
    model: str = ""
    #: Whether the server holds a vision part for it (`modalities.vision`); None when it does not say.
    reads_images: bool | None = None
    #: Other names the server answers to for its model (llama.cpp's `model_alias`).
    aliases: tuple[str, ...] = ()
    #: How many servers behind a balancer serve the model, `slots` being their sum; None for a single server.
    endpoints: int | None = None
    #: The reasoning effort levels the chat template takes, as the server lists them (`chat_template_caps`).
    reasoning_effort_levels: tuple[str, ...] = ()
    #: The effort the chat template reasons at when a request sends none, as the template writes it; "" unread.
    template_default_effort: str = ""
    #: A short hash of the chat template the server applies, and the server's build (`build_info`); "" unread. Part
    #: of what a diagnosis was measured on (`diagnosis_fingerprint`, DX.5): one name, another template, other habits.
    template_hash: str = ""
    build: str = ""
    #: The facts taken from the operator's declaration rather than the server (`slots`, `slot_context`); () when none.
    declared: tuple[str, ...] = ()

    @property
    def bits(self) -> int | None:
        """Bits per weight the quantisation names, or None."""
        q = self.quantisation.upper()
        if q in ("F16", "BF16"):
            return 16
        if q == "F32":
            return 32
        found = re.match(r"I?Q(\d)", q)
        return int(found.group(1)) if found else None

    def advisory(self) -> str:
        """A warning for a tool-calling model at four bits or fewer; else ""."""
        if self.bits is not None and self.bits <= 4:
            return (f"served as {self.quantisation} ({self.bits}-bit): low-bit builds call tools "
                    "that do not exist and break long tool arguments more often; a higher-bit "
                    "build of the same model is recommended")
        return ""


def from_props(props: dict[str, Any]) -> ServerProfile:
    """The profile from a llama.cpp-style `/props` body."""
    slots = props.get("total_slots")
    context = (props.get("default_generation_settings") or {}).get("n_ctx")
    path = str(props.get("model_path") or "")
    name = path.replace("\\", "/").rsplit("/", 1)[-1]
    found = _QUANT.findall(name)
    vision = (props.get("modalities") or {}).get("vision") if isinstance(props.get("modalities"), dict) else None
    alias = str(props.get("model_alias") or "").strip()
    caps = props.get("chat_template_caps") if isinstance(props.get("chat_template_caps"), dict) else {}
    levels = caps.get("reasoning_effort_levels") if isinstance(caps.get("reasoning_effort_levels"), list) else []
    return ServerProfile(
        slots=slots if isinstance(slots, int) and slots > 0 else None,
        slot_context=context if isinstance(context, int) and context > 0 else None,
        quantisation=found[-1].upper() if found else "",
        model=name,
        reads_images=vision if isinstance(vision, bool) else None,
        aliases=(alias,) if alias else (),
        reasoning_effort_levels=tuple(str(level).strip().lower() for level in levels if str(level).strip()),
        template_default_effort=template_default_effort(str(props.get("chat_template") or "")),
        template_hash=_short_hash(str(props.get("chat_template") or "")),
        build=str(props.get("build_info") or "").strip(),
    )


def _short_hash(text: str) -> str:
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12] if text else ""


#: A chat template's default effort, in the two ways Jinja templates write one: `reasoning_effort if reasoning_effort
#: is defined ... else 0.9`, and `{% if reasoning_effort is not defined %}{% set reasoning_effort = "medium" %}`.
_DEFAULT_EFFORT = (
    re.compile(r"reasoning_effort\s+if\s+reasoning_effort\s+is\s+defined[^%}]*?\belse\s+([\w.]+|\"[^\"]*\"|'[^']*')"),
    re.compile(r"(?:not\s+reasoning_effort\s+is\s+defined|reasoning_effort\s+is\s+not\s+defined)\s*-?%\}\s*"
               r"\{%-?\s*set\s+reasoning_effort\s*=\s*([\w.]+|\"[^\"]*\"|'[^']*')"),
)


def template_default_effort(template: str) -> str:
    """The effort a chat template uses when a request sends none, as written there; "" when it names none."""
    for pattern in _DEFAULT_EFFORT:
        found = pattern.search(template or "")
        if found:
            return found.group(1).strip("\"'")
    return ""


def read(base_url: str, api_key: str = "", model: str = "", *, settings: Any = None) -> ServerProfile | None:
    """GET `/props` beside the OpenAI-compatible `base_url`; None when the server has none. Never raises.

    When `base_url` is a load balancer, the profile is its pool's: the slots of every endpoint it routes to that serves
    `model` (any model when "") summed, and the smallest per-slot context among them (LF.1579).

    A server that answers but leaves its slots or per-slot context unsaid has them from the operator's declaration
    when `base_url` is the default endpoint (`declared_facts`, LF.2332); `settings` are the ones to tell the default
    endpoint by, the runtime ones when None.
    """
    if not base_url:
        return None
    try:
        from app.models.endpoints import reached_from_here

        reached, naming = reached_from_here(base_url.rstrip("/"))
        root = reached[:-3] if reached.endswith("/v1") else reached
        auth = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        headers = {**auth, **naming}
    except Exception:  # noqa: BLE001
        return None
    generic = not _hosted_default(base_url, settings)
    single, answered = _read_one_said(root, headers, base=reached if generic else "", model=model)
    if single is not None:
        try:
            single = _pooled(single, base_url.rstrip("/"), auth, model)
        except Exception:  # noqa: BLE001 - a balancer that cannot be read leaves the one server's profile
            logger.debug("Could not read the balancer's endpoints", exc_info=True)
    if not answered:
        return single
    return _with_declared(single, base_url, settings)


def _read_one(root: str, headers: dict[str, str], base: str = "", model: str = "") -> ServerProfile | None:
    """The profile of the one server at `root`: its `/props`, else LM Studio's model lists, else what its standard
    model list or self-description says of the window (`_published_window`, read when `base` is given); None when
    none of them says anything."""
    return _read_one_said(root, headers, base, model)[0]


def _read_one_said(root: str, headers: dict[str, str], base: str = "",
                   model: str = "") -> tuple[ServerProfile | None, bool]:
    """(the profile of the one server at `root`, or None; whether the server answered at all, even with an error).

    `base` is the server's OpenAI-compatible base (its model list is `<base>/models`); "" reads no published window.
    """
    answered = False
    profile: ServerProfile | None = None
    if root not in _WITHOUT_PROPS:
        props = _get_json(root + "/props", headers)
        if isinstance(props, dict) and any(key in props for key in _PROPS_KEYS):
            profile, answered = from_props(props), True
        # An answer without one (LM Studio says 200 with an error body, and logs an ERROR each time). A server that
        # did not answer at all is asked again: one down when first read was never read again once it was back.
        elif props is not None:
            _WITHOUT_PROPS.add(root)
            answered = True
    if profile is None:
        models, instances = _get_json(root + "/api/v0/models", headers), _get_json(root + "/api/v1/models", headers)
        profile = _from_lm_studio(models, instances)
        answered = answered or models is not None or instances is not None
    if base and (profile is None or not profile.slot_context):
        window, name, said = _published_window(root, base, headers, model)
        answered = answered or said
        if window:
            profile = replace(profile, slot_context=window) if profile is not None else ServerProfile(
                slot_context=window, model=name)
    return profile, answered


#: Where a server publishes how many tokens one request may hold, read when neither `/props` nor the model lists
#: above say it, in this order: (the path, beside the OpenAI-compatible base or the server's root; the list the
#: entries are under, "" for the body itself; the field names, first found wins). Every field is a documented one
#: (docs/PRODUCT.md, "Engines") and names a per-request window: the tokens one sequence may hold, prompt and reply
#: together. A figure shared by the requests served at once, a window the model was trained for and an admission
#: limit are not read: none is the tokens one request gets.
_WINDOW_PLACES: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ("base", "/models", "data", ("max_model_len", "context_length", "context_window", "max_context_length")),
    ("root", "/api/ps", "models", ("context_length",)),
    ("root", "/info", "", ("max_total_tokens",)),
)
#: The fields a listed entry names its model by.
_ENTRY_NAMES = ("id", "name", "model")


def _published_window(root: str, base: str, headers: dict[str, str], model: str) -> tuple[int | None, str, bool]:
    """(the tokens one request of `model` may hold, as the server publishes it in `_WINDOW_PLACES`, or None; the name
    the server gives the model there, or ""; whether any place answered). Never raises; asks each place once, and
    stops at the first that names a window."""
    said = False
    for where, path, listed, fields in _WINDOW_PLACES:
        try:
            body = _get_json((base if where == "base" else root).rstrip("/") + path, headers)
            said = said or body is not None
            entry = _the_entry(body.get(listed) if listed and isinstance(body, dict) else None, model) if listed \
                else body
            if not isinstance(entry, dict):
                continue
            for field in fields:
                window = _whole(entry.get(field))
                if window:
                    names = [str(entry.get(key) or "").strip() for key in _ENTRY_NAMES if listed]
                    return window, next((n for n in names if n), ""), True
        except Exception:  # noqa: BLE001 - an odd answer is no answer
            logger.debug("Could not read a published window at %s", path, exc_info=True)
    return None, "", said


def _the_entry(entries: Any, model: str) -> dict[str, Any] | None:
    """The entry of `entries` (a model list) that serves `model` by any of its names; the only entry when the list
    holds one, whatever its name; None otherwise."""
    entries = [e for e in entries if isinstance(e, dict)] if isinstance(entries, list) else []
    for entry in entries:
        names = tuple(str(entry.get(key) or "") for key in _ENTRY_NAMES)
        if model and serves(ServerProfile(model=names[0], aliases=names[1:]), model):
            return entry
    return entries[0] if len(entries) == 1 else None


def _whole(value: Any) -> int | None:
    """`value` when it is a positive whole number (not a yes or no); else None."""
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None


#: Providers that are hosted APIs: no server of the owner's to read, and nothing of one to declare.
HOSTED_PROVIDERS = frozenset({"anthropic", "gemini"})
#: The operator's declaration of the default endpoint's capacity, by fact: for a server that does not publish it.
DECLARATIONS = {"slots": "MODEL_SERVER_SLOTS", "slot_context": "MODEL_SERVER_SLOT_CONTEXT"}


def declared_facts(environment: Any = None) -> dict[str, int]:
    """The capacity facts the operator declared (`DECLARATIONS`), each a positive whole number; others left out."""
    import os

    values = os.environ if environment is None else environment
    out: dict[str, int] = {}
    for fact, name in DECLARATIONS.items():
        raw = str(values.get(name) or "").strip()
        try:
            number = int(raw) if raw else 0
        except ValueError:
            number = 0
        if number > 0:
            out[fact] = number
    return out


def _the_settings(settings: Any = None) -> Any:
    if settings is None:
        from app.models import _runtime_settings

        settings = _runtime_settings()
    return settings


def _hosted_default(base_url: str, settings: Any = None) -> bool:
    """Whether `base_url` is the default endpoint while the provider is a hosted API (`HOSTED_PROVIDERS`): no server
    of the owner's, so nothing is read of it beyond what was read before. False when it cannot be told."""
    try:
        settings = _the_settings(settings)
        provider = str(getattr(settings, "llm_provider", "") or "").strip().lower()
        default = str(getattr(settings, "openai_base_url", "") or "").strip().rstrip("/").lower()
        return provider in HOSTED_PROVIDERS and bool(default) and default == base_url.strip().rstrip("/").lower()
    except Exception:  # noqa: BLE001
        return False


def _with_declared(profile: ServerProfile | None, base_url: str, settings: Any = None) -> ServerProfile | None:
    """`profile` with the facts it lacks from the operator's declaration, where `base_url` is the default endpoint of
    a self-hosted provider; `profile` itself otherwise, or when nothing usable is declared. Never raises."""
    try:
        facts = declared_facts()
        if not facts:
            return profile
        settings = _the_settings(settings)
        provider = str(getattr(settings, "llm_provider", "") or "").strip().lower()
        default = str(getattr(settings, "openai_base_url", "") or "").strip().rstrip("/").lower()
        if provider in HOSTED_PROVIDERS or not default or default != base_url.strip().rstrip("/").lower():
            return profile
        base = profile if profile is not None else ServerProfile()
        filled = {fact: number for fact, number in facts.items() if not getattr(base, fact)}
        if not filled:
            return profile
        return replace(base, **filled, declared=tuple(filled))
    except Exception:  # noqa: BLE001 - what the server said stands
        logger.debug("Could not apply the declared server capacity", exc_info=True)
        return profile


def _pooled(single: ServerProfile, base_url: str, auth: dict[str, str], model: str) -> ServerProfile:
    """`single` as the pool behind the balancer at `base_url`; `single` itself when it is no balancer, or when none of
    its endpoints can be read as serving `model` (a naming this cannot match keeps the old reading)."""
    from app.models import balancer
    from app.models.endpoints import reached_from_here

    origin = balancer.origin_of(base_url)
    reached_origin, naming = reached_from_here(origin)
    listed = balancer.endpoints(reached_origin, {**auth, **naming})
    if not listed:
        return single
    serving: list[ServerProfile] = []
    for endpoint in listed:
        if not endpoint.routable:
            continue
        address, same_host = balancer.beside(base_url, endpoint.url)
        reached, naming = reached_from_here(address.rstrip("/"))
        root = reached[:-3] if reached.endswith("/v1") else reached
        # The balancer's key goes only to its own machine.
        # A balancer names its endpoints by their roots; their model lists are where OpenAI-compatible ones keep them.
        profile = _read_one(root, {**(auth if same_host else {}), **naming}, root.rstrip("/") + "/v1", model)
        if profile is not None and serves(profile, model):
            serving.append(profile)
    if not serving:
        return single
    contexts = [p.slot_context for p in serving if p.slot_context]
    return replace(
        single,
        slots=sum(p.slots or 1 for p in serving),
        slot_context=min(contexts) if contexts else single.slot_context,
        endpoints=len(serving),
    )


def serves(profile: ServerProfile, model: str) -> bool:
    """Whether the server `profile` describes serves `model` by name, path or alias; any model when `model` is ""."""
    wanted = str(model or "").strip().lower()
    if not wanted:
        return True
    wanted_names = {wanted, wanted.replace("\\", "/").rsplit("/", 1)[-1]}
    names = {str(n).strip().lower() for n in (profile.model, *profile.aliases) if n}
    every = wanted_names | {n[:-5] for n in wanted_names if n.endswith(".gguf")}
    return bool((names | {n[:-5] for n in names if n.endswith(".gguf")}) & every)


#: Fields a llama.cpp `/props` body has; an answer with none of them is not one.
_PROPS_KEYS = ("total_slots", "default_generation_settings", "model_path")
#: Servers that answered without a `/props`, by root: not asked for it again in this process.
_WITHOUT_PROPS: set[str] = set()


def _get_json(url: str, headers: dict[str, str]) -> Any:
    """The JSON at `url`; {} when the server answered with an error or no JSON, None when it did not answer."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=PROPS_TIMEOUT_SECONDS) as reply:
            return json.load(reply)
    except (urllib.error.HTTPError, ValueError):
        return {}
    except Exception:  # noqa: BLE001 - a server that does not answer says nothing
        return None


def _from_lm_studio(models: Any, instances: Any = None) -> ServerProfile | None:
    """The profile from LM Studio's `/api/v0/models`, with its slots from `/api/v1/models`; else None.

    `/api/v0/models` names the one loaded model's context and quantisation. `/api/v1/models` names how many requests
    the loaded instance serves at once (`parallel`), and those requests share the one loaded context: measured on one
    run, seven fixers sent at once to a model loaded with 182,528 tokens and `parallel: 4` were refused "Context size
    has been exceeded" in waves for half an hour, while the harness took the whole window for each and its slots for
    unknown. With `parallel` read, the fan-out is held to the slots and each request to its share of the window.

    Whether it reads images is the server's own word (LF.1569): `/api/v0/models` gives each model's `type` - `vlm`
    for a model it holds a vision part for, `llm` for one it does not - and `/api/v1/models` its `capabilities`'
    `vision`. Read as None before, so the model card's word stood; on a llama.cpp server the same gap sent pictures
    to a model with no vision part, and every fix call was refused.
    """
    entries = models.get("data") if isinstance(models, dict) else None
    loaded = [m for m in entries or [] if isinstance(m, dict) and m.get("state") == "loaded"]
    if len(loaded) != 1:
        return None
    model = loaded[0]
    context = model.get("loaded_context_length")
    context = context if isinstance(context, int) and context > 0 else None
    quantisation = str(model.get("quantization") or "")
    slots = _lm_studio_parallel(instances, str(model.get("id") or ""))
    return ServerProfile(
        slots=slots,
        slot_context=(context // slots if context and slots else context),
        quantisation=quantisation.upper() if _QUANT.fullmatch(quantisation) else "",
        model=str(model.get("id") or ""),
        reads_images=_lm_studio_vision(model, instances),
    )


#: LM Studio's model types (`/api/v0/models`): one with a vision part, and one without.
_LM_STUDIO_TYPES = {"vlm": True, "llm": False}


def _lm_studio_vision(model: dict[str, Any], instances: Any) -> bool | None:
    """Whether LM Studio says the loaded `model` reads images: its `type` in `/api/v0/models`, else the `vision` of
    its `capabilities` in `/api/v1/models`; None when neither says (LF.1569)."""
    said = _LM_STUDIO_TYPES.get(str(model.get("type") or "").strip().lower())
    if said is not None:
        return said
    model_id = str(model.get("id") or "")
    for entry in (instances.get("models") if isinstance(instances, dict) else None) or []:
        if not isinstance(entry, dict):
            continue
        ids = {str(entry.get("key") or "")} | {str(i.get("id") or "") for i in entry.get("loaded_instances") or []
                                               if isinstance(i, dict)}
        vision = (entry.get("capabilities") or {}).get("vision") if isinstance(entry.get("capabilities"), dict) else None
        if model_id in ids and isinstance(vision, bool):
            return vision
    return None


def _lm_studio_parallel(instances: Any, model_id: str) -> int | None:
    """How many requests LM Studio's loaded instance of `model_id` serves at once, from `/api/v1/models`; else None."""
    for entry in (instances.get("models") if isinstance(instances, dict) else None) or []:
        for instance in (entry.get("loaded_instances") if isinstance(entry, dict) else None) or []:
            if isinstance(instance, dict) and instance.get("id") == model_id:
                parallel = (instance.get("config") or {}).get("parallel")
                return parallel if isinstance(parallel, int) and parallel > 0 else None
    return None


_RECORDED: ServerProfile | None = None
#: When this process last read the server (`record`), on the monotonic clock.
_READ_AT = 0.0
#: Whether a read of the server was attempted in this process. Before it, "no facts" means
#: "not asked yet", which is not what a server that has none is.
_TRIED = False


def record() -> ServerProfile | None:
    """Read the build model's server profile and keep it for this process. Never raises."""
    global _RECORDED, _TRIED, _READ_AT, _DESTINATION
    import time

    _TRIED = True
    _READ_AT = time.monotonic()
    try:
        from app.models import _runtime_settings

        settings = _runtime_settings()
        _DESTINATION = (settings.openai_base_url or "", settings.model_name or "")
        if (settings.llm_provider or "") in HOSTED_PROVIDERS:
            _RECORDED = None
            return None
        _RECORDED = read(settings.openai_base_url or "", settings.openai_api_key or "", settings.model_name or "")
    except Exception:  # noqa: BLE001
        logger.debug("Could not read the model server's profile", exc_info=True)
        _RECORDED = None
    if _RECORDED is not None:
        logger.info(
            "Model server: %s slot(s)%s, %s tokens per slot%s%s",
            _RECORDED.slots or "?",
            f" across {_RECORDED.endpoints} endpoint(s)" if _RECORDED.endpoints else "",
            _RECORDED.slot_context or "?",
            f", {_RECORDED.quantisation}" if _RECORDED.quantisation else "",
            f" ({', '.join(_RECORDED.declared)} declared by the operator)" if _RECORDED.declared else "",
        )
    return _RECORDED


#: How often, at most, a running worker asks the server about itself again.
HEALTH_CHECK_SECONDS = 300
_LAST_CHECK = 0.0
_UNREACHABLE = False


def what_changed(before: ServerProfile, after: ServerProfile) -> list[str]:
    """The server facts that differ between two profiles, in words; [] when none do."""
    changes = []
    if before.slots != after.slots:
        changes.append(f"slots {before.slots or '?'} -> {after.slots or '?'}")
    if before.endpoints != after.endpoints:
        changes.append(f"endpoints behind the balancer {before.endpoints or '-'} -> {after.endpoints or '-'}")
    if before.slot_context != after.slot_context:
        changes.append(f"tokens per slot {before.slot_context or '?'} -> {after.slot_context or '?'}")
    if before.quantisation != after.quantisation:
        changes.append(f"quantisation {before.quantisation or '?'} -> {after.quantisation or '?'}")
    # The model itself: a server restarted with another model at the same slots
    # and context was no change at all, and what was measured of the old one
    # (reply salvage, `app.models.reply_salvage`) went on being used for it.
    if before.model != after.model:
        changes.append(f"model {before.model or '?'} -> {after.model or '?'}")
    return changes


#: (address, model) the profile in `_RECORDED` was read for; None before the first read.
_DESTINATION: tuple[str, str] | None = None


def _the_run_moved(run_id: str) -> bool:
    """Whether the run now talks to a different (address, model) than the profile was read for. Never raises."""
    global _DESTINATION
    if not run_id or _RECORDED is None:
        return False
    try:
        from app.models.model_pin import destination

        found = destination("default", run_id)
    except Exception:  # noqa: BLE001
        return False
    if found is None:
        return False
    here = (found.base_url, found.model)
    moved = _DESTINATION is not None and here != _DESTINATION
    _DESTINATION = here
    return moved


def check_again(run_id: str = "", *, clock: Any = None, reader: Any = None) -> str:
    """Ask the server about itself again during a run, at most every `HEALTH_CHECK_SECONDS`; never raises.

    Read once per segment, the profile went stale whenever the owner restarted
    the server: measured on one day, the server went from one slot to two
    between runs, and a run would have kept budgeting for the old slot's
    context until a deploy re-read it. A change, or a server that stopped
    answering after it had answered, is logged and recorded in the run's
    transcript (`server_changed` / `server_unreachable`), and the new facts are
    used from the next call on (Initiative S). Returns what it noticed, or "".
    """
    global _RECORDED, _LAST_CHECK, _UNREACHABLE
    import time

    now = (clock or time.monotonic)()
    # A run moved to another model server (its model pin was toggled, or the settings changed under it) is not
    # waited for: the facts recorded are the old server's, so it asks the new one now.
    moved = _the_run_moved(run_id)
    if not _TRIED or _RECORDED is None or (now - _LAST_CHECK < HEALTH_CHECK_SECONDS and not moved):
        return ""
    _LAST_CHECK = now
    try:
        if reader is not None:
            fresh = reader()
        else:
            from app.models import _runtime_settings

            settings = _runtime_settings()
            fresh = read(settings.openai_base_url or "", settings.openai_api_key or "", settings.model_name or "")
    except Exception:  # noqa: BLE001 - telemetry never stops a call
        return ""
    noticed, kind, details = "", "", {}
    if fresh is None:
        if not _UNREACHABLE:
            _UNREACHABLE = True
            noticed, kind = "The model server did not answer its /props check", "server_unreachable"
    else:
        if _UNREACHABLE:
            _UNREACHABLE = False
            noticed, kind = "The model server answers again", "server_reachable"
        changes = what_changed(_RECORDED, fresh)
        if changes:
            noticed = "The model server changed during the run: " + ", ".join(changes)
            kind, details = "server_changed", {"changes": changes}
            _RECORDED = fresh
    if noticed:
        logger.warning(noticed)
        if run_id:
            try:
                from app.observability.transcript import record as write

                write(run_id, "-", kind, text=noticed, **details)
            except Exception:  # noqa: BLE001
                pass
    return noticed


def current() -> ServerProfile | None:
    """The profile recorded for this process, or None. No network."""
    return _RECORDED


def read_for() -> tuple[str, str] | None:
    """(address, model) the recorded profile was read for, or None before the first read. No network."""
    return _DESTINATION


#: How old, at most, the profile the settings page names a model by may be.
PAGE_MAX_AGE_SECONDS = 30


def recent(max_age: float = PAGE_MAX_AGE_SECONDS, *, clock: Any = None) -> ServerProfile | None:
    """The profile, read again when this process's read is older than `max_age` or there was none. Never raises.

    For a process no run reads the server in - the API the settings page asks:
    it never read the server, so it named the model by its configured name
    while the diagnosis kept what it measured under the server's own, and the
    page showed nothing of it. A model swapped since is named afresh too.
    """
    import time

    if not _TRIED or (clock or time.monotonic)() - _READ_AT > max_age:
        return record()
    return _RECORDED


def asked() -> bool:
    """Whether the server's profile has been read in this process (it may have said nothing)."""
    return _TRIED


def forget() -> None:
    global _RECORDED, _TRIED, _LAST_CHECK, _UNREACHABLE, _READ_AT, _DESTINATION
    _DESTINATION = None
    _RECORDED = None
    _READ_AT = 0.0
    _TRIED = False
    _LAST_CHECK = 0.0
    _UNREACHABLE = False


__all__ = ["DECLARATIONS", "HOSTED_PROVIDERS", "PAGE_MAX_AGE_SECONDS", "ServerProfile", "asked", "check_again", "current", "declared_facts", "forget", "from_props", "read", "recent", "record", "serves", "what_changed"]
