#!/usr/bin/env bash
# Install the harness watchdog as a systemd user timer (deploy/watchdog/devflow-watchdog.{service,timer}): one check
# every 5 minutes, outside any chat session. Run by the operator, never by a build:
#
#   scripts/loop/loop.sh watchdog-install           install and start the timer, then one check's summary
#   scripts/loop/loop.sh watchdog-install --print   say each step and change nothing
#
# Measured at the frozen-week review: the watchdog was built and never installed (`systemctl --user status
# devflow-watchdog.timer`: no such unit; no alerts log), and every guard that worked that week was a script in a chat
# session's scratch folder, which a reboot cleared. Idempotent: the units are links into the checkout, so a deploy that
# changes them needs only `systemctl --user daemon-reload`. Keeping it checking with nobody logged in
# (`loginctl enable-linger`) and letting it start a stopped model server (WATCHDOG_MODEL_START_COMMAND) stay the
# owner's calls and are not done here.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
UNITS="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
PRINT=0
[ "${1:-}" = "--print" ] && PRINT=1

step() {
  echo "+ $*"
  [ "$PRINT" = 1 ] || "$@"
}

cd "$ROOT"
if [ ! -s data/loop/watchdog.env ]; then
  # The operator login for its resumes, never printed: without it the watchdog alerts only.
  echo "+ write data/loop/watchdog.env (mode 600) from scripts/loop/operator_login.sh"
  if [ "$PRINT" = 0 ]; then
    mkdir -p data/loop
    umask 077
    scripts/loop/operator_login.sh | sed -E 's/^export //; s/ *# operator-login$//' | tr ' ' '\n' > data/loop/watchdog.env
    chmod 600 data/loop/watchdog.env
  fi
fi
step mkdir -p "$UNITS"
step ln -sf "$ROOT/deploy/watchdog/devflow-watchdog.service" "$ROOT/deploy/watchdog/devflow-watchdog.timer" "$UNITS/"
step systemctl --user daemon-reload
step systemctl --user enable --now devflow-watchdog.timer
step systemctl --user list-timers devflow-watchdog.timer
step "$ROOT/scripts/loop/loop.sh" watchdog --dry-run
[ "$PRINT" = 1 ] && { echo "(printed only: nothing changed)"; exit 0; }
echo "installed. Alerts: $ROOT/data/loop/alerts.log; last check: $ROOT/data/loop/watchdog-last.json"
