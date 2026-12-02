"""Whether the running worker is set up as production needs, and whether anyone is told of a waiting gate (L5, L10).

    scripts/loop/loop.sh ready            (printed above its verdict; runs in the worker)

Measured at the launch review: the live worker ran with `ENV=development` (development relaxes the secret rules), an
empty `SETTINGS_ENCRYPTION_KEY` (stored provider keys fall back to a derived key), a `.env` naming one sandbox mode
while the worker ran another, and no notification channel - so a run waited 9.5 hours at a gate with nobody told.
Each is a WARN line here, never a block: `ready`'s last line stays the model's verdict alone, and this exits 0.
No value is ever printed: each setting is reported as set, empty, match or mismatch.

The host passes `env_sandbox_mode=<name>`, the sandbox mode `.env` names, so the two can be compared.
"""
from __future__ import annotations

import os
import sys
from typing import Mapping

#: The sandbox mode names that run commands in the worker itself (`app.tools.sandbox.execution_mode`).
_IN_CONTAINER_NAMES = {"in-container", "local", "direct"}


def _mode(name: str) -> str:
    """The mode a sandbox mode name means: "in-container" or "container" (the default)."""
    return "in-container" if name.strip().lower() in _IN_CONTAINER_NAMES else "container"


def warnings(environ: Mapping[str, str], env_file_mode: str | None) -> list[str]:
    """One line per production or notification setting: WARN lines for what is not ready; no value in any."""
    lines = []
    if (environ.get("ENV") or "").strip().lower() != "production":
        lines.append("WARN production: the worker does not run with ENV=production - development relaxes the secret "
                     "rules; set ENV=production before any outside user")
    else:
        lines.append("PRODUCTION ENV: production")
    if not (environ.get("SETTINGS_ENCRYPTION_KEY") or "").strip():
        lines.append("WARN production: SETTINGS_ENCRYPTION_KEY is empty in the worker - stored provider keys fall back "
                     "to a derived key; set one and keep a copy off this host")
    else:
        lines.append("PRODUCTION SETTINGS_ENCRYPTION_KEY: set")
    running = _mode(environ.get("SANDBOX_EXECUTION_MODE") or "container")
    if env_file_mode is None or not env_file_mode.strip():
        lines.append("WARN production: .env names no sandbox mode - the worker's mode comes from the compose files alone")
    elif _mode(env_file_mode) != running:
        lines.append("WARN production: sandbox mode mismatch - .env names one mode and the worker runs another; name "
                     "the same overlay at every docker compose call")
    else:
        lines.append("PRODUCTION sandbox mode: .env and the worker match")
    if running != "container":
        lines.append("WARN production: the worker runs product commands in its own container, not each in a container "
                     "of its own")
    webhook, email = bool(environ.get("NOTIFY_WEBHOOK_URL")), bool(environ.get("NOTIFY_EMAIL"))
    smtp = bool(environ.get("SMTP_HOST"))
    if not webhook and not (email and smtp):
        lines.append("WARN notify: no notification channel is set (NOTIFY_WEBHOOK_URL, or NOTIFY_EMAIL with "
                     "SMTP_HOST) - a run waiting at a gate is told to nobody")
    else:
        lines.append(f"NOTIFY channels: {', '.join(n for n, on in (('webhook', webhook), ('email', email and smtp)) if on)}")
    if email and not smtp:
        lines.append("WARN notify: NOTIFY_EMAIL is set but SMTP_HOST is empty - no email is sent")
    return lines


def main(argv: list[str]) -> int:
    given = dict(arg.split("=", 1) for arg in argv if "=" in arg)
    for line in warnings(os.environ, given.get("env_sandbox_mode")):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
