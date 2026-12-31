"""What a model server is told so it can serve a request's unchanged opening from its prompt cache.

Measured on a hosted run (Anthropic): 8-9% of 29M input tokens were read from the cache and most of the spend was
large prompts sent again turn after turn. Until this module a request named its conversation only to a self-hosted
balancer (`app.models.session_header`); a hosted server was told nothing. Three hints, each its own part:

- **anthropic** - an Anthropic request marks its stable opening for caching (`cache_control: {"type": "ephemeral"}`):
  the end of the system prompt, the last tool definition, and the last block of the last message, so each turn of an
  agent's loop reads the turn before it from the cache. Anthropic takes at most four marks; one already present (the
  agent library's own caching middleware marks the system prompt and tools and asks for automatic caching of the
  tail) is kept and not doubled, and none is added past four. A prompt too short to cache is sent as it is: the mark
  is ignored, never refused.
- **hosted** - a hosted OpenAI-compatible request carries `prompt_cache_key`, the conversation it belongs to
  (`<run>:<stage>`, as `session_header.session_value` names it), so the host keeps one conversation's requests where
  its cache is; a helper's call carries `<run>[:<stage>]:<helper>:<place>`, the same from one call of the helper to
  the next (LF.2456). A call with neither carries the run alone, never a fresh value: a key no other request shares
  would spread the run's calls away from their cache.
- **local** - a self-hosted request carries the same value as `prompt_cache_key` besides the session header, for a
  server that keys its cache on it; llama.cpp and olla ignore a field they do not know.

A server found to refuse `prompt_cache_key` is asked again without it and never sent it again (`refuses_the_cache_key`).

`MODEL_CACHE_HINTS`, read on every call: on (the default) sends all three; `off` sends none; a comma list of parts
(`anthropic,local`) sends only those. Documented in docs/PRODUCT.md beside `MODEL_SESSION_HEADER`.
The share served from the cache is measured as before (`prompt cache:` in the audit); nothing here changes it.
"""
from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Any

from langchain_anthropic import ChatAnthropic

#: The parts `MODEL_CACHE_HINTS` turns on or off.
PARTS = ("anthropic", "hosted", "local")

_ON = ("", "on", "true", "1", "yes", "all")
_OFF = ("off", "false", "0", "no", "none")

#: Anthropic's limit on cache marks in one request, the automatic one included.
MOST_BREAKPOINTS = 4

#: The mark this module adds: Anthropic's default five-minute cache.
EPHEMERAL = {"type": "ephemeral"}

#: Blocks Anthropic takes a cache mark on; a reasoning block or an empty text block is refused one.
_MARKABLE = ("text", "image", "document", "tool_result", "tool_use", "search_result")

#: Servers (address, model) found to refuse `prompt_cache_key`; never sent it again.
_REFUSES_THE_KEY: set[tuple[str, str]] = set()


def cache_hint_parts(environment: Mapping[str, str] | None = None) -> frozenset[str]:
    """The parts `MODEL_CACHE_HINTS` turns on: all by default, none for `off`, or the ones a comma list names."""
    values = os.environ if environment is None else environment
    raw = str(values.get("MODEL_CACHE_HINTS") or "").strip().lower()
    if raw in _ON:
        return frozenset(PARTS)
    if raw in _OFF:
        return frozenset()
    named = {part.strip() for part in raw.split(",")} & set(PARTS)
    return frozenset(named) if named else frozenset(PARTS)


# --- OpenAI-compatible servers: `prompt_cache_key` -------------------------------------------------------------------


def with_the_cache_key(
    payload: dict, value: str, part: str, server: tuple[str, str] | None = None,
    environment: Mapping[str, str] | None = None,
) -> None:
    """Add `prompt_cache_key` = `value` to a request, when `part` is on and the server has not refused it.

    A key the caller set itself stays."""
    if not value or part not in cache_hint_parts(environment):
        return
    if server is not None and tuple(server) in _REFUSES_THE_KEY:
        return
    if payload.get("prompt_cache_key"):
        return
    extra = payload.get("extra_body")
    if isinstance(extra, dict) and extra.get("prompt_cache_key"):
        return
    payload["prompt_cache_key"] = value


def refuses_the_cache_key(error: Exception) -> bool:
    """Whether `error` is a server refusing the `prompt_cache_key` field."""
    status = getattr(error, "status_code", None)
    return status in (400, 422) and "prompt_cache_key" in str(error)


def remember_the_refusal(server: tuple[str, str]) -> None:
    """Send `server` no `prompt_cache_key` from now on."""
    _REFUSES_THE_KEY.add(tuple(server))


# --- Anthropic: `cache_control` marks --------------------------------------------------------------------------------


def _marks_in(value: Any) -> list[dict]:
    """Every cache mark inside a request part (blocks, tool definitions, nested tool results)."""
    found: list[dict] = []
    if isinstance(value, dict):
        if isinstance(value.get("cache_control"), dict):
            found.append(value["cache_control"])
        for key in ("content", "system", "tools", "messages"):
            if isinstance(value.get(key), list):
                found.extend(_marks_in(value[key]))
    elif isinstance(value, list):
        for item in value:
            found.extend(_marks_in(item))
    return found


def _markable(block: Any) -> bool:
    if not isinstance(block, dict) or block.get("type") not in _MARKABLE:
        return False
    if block.get("type") == "text" and not str(block.get("text") or "").strip():
        return False
    # A block run by the server's code execution takes no mark.
    return not isinstance(block.get("caller"), dict)


def _marked_blocks(content: Any) -> list | None:
    """`content` (a string or a list of blocks) with its last markable block marked; None when none can be."""
    if isinstance(content, str):
        return [{"type": "text", "text": content, "cache_control": dict(EPHEMERAL)}] if content.strip() else None
    if not isinstance(content, list):
        return None
    for index in range(len(content) - 1, -1, -1):
        if _markable(content[index]):
            return [*content[:index], {**content[index], "cache_control": dict(EPHEMERAL)}, *content[index + 1:]]
    return None


def with_cache_breakpoints(payload: dict, environment: Mapping[str, str] | None = None) -> dict:
    """Mark an Anthropic request's system prompt, tools and last message for caching (see the module's notes).

    Copies what it marks, so a tool list bound once to a model is never changed for its later calls."""
    if "anthropic" not in cache_hint_parts(environment):
        return payload
    marks = _marks_in({k: payload.get(k) for k in ("system", "tools", "messages")})
    automatic = isinstance(payload.get("cache_control"), dict)
    # A longer-lived mark must come before a shorter one: where the caller chose an hour, its own marks stay alone.
    if any(str(mark.get("ttl") or "") == "1h" for mark in [*marks, payload.get("cache_control") or {}]):
        return payload
    used = len(marks) + (1 if automatic else 0)

    tools = payload.get("tools")
    if used < MOST_BREAKPOINTS and isinstance(tools, list) and tools and not _marks_in(tools):
        if isinstance(tools[-1], dict):
            payload["tools"] = [*tools[:-1], {**tools[-1], "cache_control": dict(EPHEMERAL)}]
            used += 1

    system = payload.get("system")
    if used < MOST_BREAKPOINTS and system and not _marks_in(system):
        marked = _marked_blocks(system)
        if marked is not None:
            payload["system"] = marked
            used += 1

    # The conversation's tail: automatic caching, where asked for, already moves its mark there each turn.
    messages = payload.get("messages")
    if used < MOST_BREAKPOINTS and not automatic and isinstance(messages, list):
        for index in range(len(messages) - 1, -1, -1):
            message = messages[index]
            if not isinstance(message, dict) or message.get("role") not in ("user", "assistant"):
                continue
            if not _marks_in(message.get("content")):
                marked = _marked_blocks(message.get("content"))
                if marked is not None:
                    messages = list(messages)
                    messages[index] = {**message, "content": marked}
                    payload["messages"] = messages
            break
    return payload


class CachingChatAnthropic(ChatAnthropic):
    """`ChatAnthropic` whose every request marks its stable opening for Anthropic's prompt cache."""

    def _get_request_payload(self, input_: Any, *, stop: list[str] | None = None, **kwargs: Any) -> dict:
        payload = super()._get_request_payload(input_, stop=stop, **kwargs)
        try:
            return with_cache_breakpoints(payload)
        except Exception:  # noqa: BLE001 - the request as it was, uncached
            return payload


__all__ = [
    "CachingChatAnthropic", "EPHEMERAL", "MOST_BREAKPOINTS", "PARTS", "cache_hint_parts", "refuses_the_cache_key",
    "remember_the_refusal", "with_cache_breakpoints", "with_the_cache_key",
]
