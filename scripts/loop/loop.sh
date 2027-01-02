#!/usr/bin/env bash
# One entry point for the harness improvement loop. See docs/HANDOVER.md for the loop
# itself; this script is only the mechanics.
#
#   scripts/loop/loop.sh status [run]        state of the run (default: current) + anything else running
#   scripts/loop/loop.sh start [brief]       create and start a run (default tests/brief_low.md)
#   scripts/loop/loop.sh cancel [run-id]     cancel a run (default: the current one); needs LOOP_USER/LOOP_PASSWORD
#   scripts/loop/loop.sh lookups               whether each outside lookup source answers (also shown by ready)
#   scripts/loop/loop.sh measuring             one row per switch in docs/measuring.md, from the ledger and scores
#   scripts/loop/loop.sh pin on|off [run-id] keep a run on its model / let it follow the settings (PIN_URL, PIN_MODEL_NAME pin it to an endpoint); PIN_MODEL=1 on start/bench pins at the start; RUN_NAME="..." on start/bench names the run
#                                            SWITCHES_OFF="A B" / SWITCHES_ON="C" on start/bench set this run's own switches (an arm on one SHA, HR2.E.1);
#                                            a name that is no switch, a built-in fix, or set both ways is refused (arms.py check)
#                                            ARM_QUEUE=1 on bench [family] takes the next line of reports/arms/arm-queue.json: its family and every arm switch
#   scripts/loop/loop.sh arms queue|status|analyse ...  the frozen week's balanced arm queue, and each arm switch on against off
#                                            within family with 95% intervals and the must-hold check (arms.py)
#                                            CONFIRM_LARGE=1 on start/bench confirms a brief the fit check calls too large (red): the start refuses one without it (HTTP 428)
#   scripts/loop/loop.sh wait [minutes] [run] block until the run (default: current) ends or N minutes pass (default 18),
#                                            then print status, key log lines and the audit
#   scripts/loop/loop.sh audit [run-id]      failure / redundancy audit of a run (audit_live.py), after each blocking
#                                            gap kind's precision over the scored runs (gap_precision.py --blocking)
#   scripts/loop/loop.sh stage <stage> [HH:MM]  trace one stage (stage_trace.py; HH:MM is UTC)
#   scripts/loop/loop.sh reads [run-id]      redundant reads by stage and file (redundant_reads.py)
#   scripts/loop/loop.sh deploy [commit]     rebuild app and worker from a commit (default HEAD), at a stage boundary
#   scripts/loop/loop.sh deploy-app          rebuild and restart the app container only (API, UI); the worker and live runs untouched
#   scripts/loop/loop.sh effects [run]          what each fix and switch did in a run (fired, saved, cost)
#   scripts/loop/loop.sh effects gate [N]       each switch on: runs on, runs fired, KPI movement against its off arm, candidates to park after N runs (default 3); report only
#   scripts/loop/loop.sh lessons [distil <run>] the lessons awaiting the owner, or propose a run's (LESSON_DISTILLER)
#   scripts/loop/loop.sh patterns [since]     across every run: where replies run out, fix outcome by bundle size, failures that recur
#   scripts/loop/loop.sh escape-check        what a command could reach: secrets, database, Docker, another run (U4)
#   scripts/loop/loop.sh ship-live           deploy into the live runs in one checked step: login, pause all, deploy, resume, churn check (ship_live.sh)
#   scripts/loop/loop.sh impact [N]          whether the runs after each of the last N changes got worse, each against its own family (impact.py)
#   scripts/loop/loop.sh suite-checks       per suite check: findings settled or raised again (harness review Q1)
#   scripts/loop/loop.sh stack-misses       runs that went to the custom setup: fixed misses and open ones (SF.0c)
#   scripts/loop/loop.sh timing [run-id..]   where the wall-clock time went: model vs tools, phases, reasoning share, idle time by harness step (run_timing.py)
#   scripts/loop/loop.sh kpi [run-id]        the run's KPIs as JSON (data/kpi/<run>.json), a row of data/kpi/ledger.csv,
#                                            and any KPI past 1.5x its 5-run mean (kpi.py, kpi_ledger.py); score runs it too
#   scripts/loop/loop.sh product [run-id]    audit the generated product: files, code lines, the
#                                            harness's claims, and the product's own tests (product_audit.py)
#   scripts/loop/loop.sh quality [run-id] [--json]  the product's quality score - interface, data, service - with
#                                            the lines behind each check; no model call (app.analysis.product_quality,
#                                            plan PQ.10); score records it in data/quality/<run>.json
#   scripts/loop/loop.sh deploy              rebuild + restart app and worker, verify the image
#                                            matches the working tree, list runs orphan recovery revived
#   scripts/loop/loop.sh suite               the full test suite, logged to data/loop/suite.log
#   scripts/loop/loop.sh fitness [--edits]   five scripted tool calls to the build model: FIT/USABLE/UNFIT;
#                                            --edits also measures well-formed whole-file writes vs edits (BH)
#                                            (model_fitness.py); before a run, never beside a live one
#   scripts/loop/loop.sh bench <name>        start a run from benchmarks/<name>/brief.md (needs LOOP_USER/LOOP_PASSWORD);
#                                            a brownfield bench's bench.json "base" seeds the workspace (SEED=<dir> for start)
#                                            SEED_RUN=<run-id> on start seeds the workspace from that completed run's product
#                                            (a run seeded from a run, as the next part of a brief built in parts is)
#   scripts/loop/loop.sh score [run] [name]  score a run's product against the benchmark's hidden tests
#                                            (scripts/bench/score.py); the result lands in data/bench/<run>.json; a run
#                                            that ended failed or cancelled with no product gets a start record there
#                                            (outcome, stage, reason; scripts/bench/start_record.py). A run scored
#                                            already is refused; RIG_FIX=<fix> scores it again beside its record
#                                            (data/bench/rig-fixed/<run>.json, scripts/bench/rig_fixed.py)
#   scripts/loop/loop.sh scorecard [--write] the weekly scorecard from data/bench and the KPI ledger: per week, per family,
#                                            per harness version and each blocking check's precision; delivered by starts
#                                            (failed starts counted) with 95% Wilson intervals and pass^2; --write keeps it
#                                            in reports/scorecard/<date>.md (scorecard.py, on the host, no model)
#   scripts/loop/loop.sh qualify <batch.md> [--first-contact FAMILY,..]  the launch criteria Q1-Q9 (Fable review
#                                            2026-12-16, 3.1) over a batch file's table and data/bench: pass, FAIL, open
#                                            or by hand, each rate with its 95% Wilson interval (qualify.py, read-only)
#   scripts/loop/loop.sh taxonomy [--since YYYY-MM-DD | --batch <batch.md>]  every finished start in one failure
#                                            class (failed start, rig disputed, silent loss, loss said, false hold, not
#                                            scored, over time), ranked by runs x severity (taxonomy.py, read-only)
#   scripts/loop/loop.sh checks [labels] [--write]  how often each cross-file check fires over the stored
#                                            workspaces, and its precision against labels (check_precision.py)
#   scripts/loop/loop.sh gate-replay [--without KIND].. [--by gap|blocking] [--top N] [--from-dir DIR]
#                                            today's verdict replayed on every scored run's recorded gaps: per gap
#                                            kind fired/right/wrong, and what demoting a kind changes (gate_replay.py)
#   scripts/loop/loop.sh replay-check MODULE:FUNCTION [--old COMMIT] [--new SRC] [--runs FILE | --last N] [--adapter FILE]
#                                            one check over stored products, old code against new: the findings only in
#                                            each, products read and not read; throwaway read-only containers (replay_check.py)
#   scripts/loop/loop.sh defects [run-id]    each round's defect queue: the check that raised each
#                                            defect and what became of it (defects.py)
#   scripts/loop/loop.sh asked [run-id] <stage> [visit] [--full] [--system]
#                                            what a stage was told, the calls it made, and its answer (asked.py)
#   scripts/loop/loop.sh failures [run-id] [--full]
#                                            each failing acceptance test: criterion, error, the page (failures.py)
#   scripts/loop/loop.sh deep-audit [run...] every invariant a run must hold, worst first (deep_audit.py); no ids: the last day
#   scripts/loop/loop.sh ready               is the model the settings name served where they name it?
#                                            last line ALL READY, or start nothing (model_ready.py); above it WARN
#                                            lines for production settings and notification channels (production_ready.py);
#                                            a database session waiting on a lock 30 s or more (READY_LOCK_WAIT_SECONDS)
#                                            is named and makes it NOT ALL READY (db_waits.py)
#   scripts/loop/loop.sh backup [--check]    the nightly database backup, then the products and transcripts encrypted
#                                            with BACKUP_KEY_FILE (refused, never plain, without one; evidence_backup.py);
#                                            --check restores the dump and one product, and says what is covered (backup_coverage.py)
#   scripts/loop/loop.sh resumed             after a deploy while a run was live: wait up to 10 minutes
#                                            for orphan recovery to resume it (await_resume.sh)
#   scripts/loop/loop.sh watchdog [--dry-run]  one watchdog check (watchdog.py; a host timer runs it every 5 minutes):
#                                            model, disks, memory (the host's and where commands run), each run's
#                                            activity; alerts to data/loop/alerts.log, resumes only what is safe;
#                                            --dry-run decides and writes nothing
#   scripts/loop/loop.sh watchdog-install [--print]  install that timer as a systemd user unit (operator, once)
#   scripts/loop/loop.sh freshness           pins in the stack packs a major version behind their registry
#                                            (pack_freshness.py, on the host)
#   scripts/loop/loop.sh diagnose [--again] [--deep]  the served model's tools, reasoning, reply salvage and (--deep) guidance, kept with it
#   scripts/loop/loop.sh reasoning-probe [run]  does the server shorten replies when asked to think less? prints a plan
#                                            unless given `run` (uses the model: only when no run waits)
#   scripts/loop/loop.sh lessons [min-runs]  failed-call shapes recurring across runs, by language: candidates
#                                            for guidance in src/app/plugins/seed.py (lessons.py, in the worker)
#   scripts/loop/loop.sh nightly             verify every pack in the worker, then the freshness report, into
#                                            data/loop/nightly-<date>.log - skipped while a run is live
#   scripts/loop/loop.sh rc plan [--per-family N] [--slots S] [--experimental] [--exclude a,b]
#                                            the release-candidate batch: families, run names, order, hours; starts nothing
#   scripts/loop/loop.sh rc status [--floor 0.9] [--per-family N] [--any-commit]
#                                            the scored `RC ` runs per family against the release rule: RC PASS / RC FAIL
#   scripts/loop/loop.sh rc tag <name>       annotated tag rc-<name> at HEAD when clean, pushed, both suites green on
#                                            HEAD and ready; writes data/loop/rc.json (rc.py)
#   scripts/loop/loop.sh canary [--floor 0.9]  textkit-lib, wordstats-cli, notes-api one at a time through the gated
#                                            start, each scored: pass/fail; never beside a live run (CANARY_FAMILIES)
#
# LOOP_SHADOW_SCORE=1 makes `wait` also score the product against the benchmark's
# hidden tests at every check - for the operator only, off by default: a score in
# view mid-run invites tuning the harness to the benchmark instead of fixing its
# faults in general. The hidden tests are deleted from the worker right after.
#
# Credentials: `bench`, `start` and `cancel` log in with LOOP_USER / LOOP_PASSWORD from the
# environment. The loop's operator account and its password are written in
# docs/HANDOVER.md, "Accounts, access and the operator login" (at the owner's request; it exists only in the
# local database). A fresh database lacks it; create it with
#   docker exec langchain-app-1 python -m app.server.manage create-user <name> --password <pw> --role operator
# Do not use the admin account for the loop.
#
# The current run id is kept in data/loop/current_run.txt (data/ is git-ignored), so a
# new session, or a different account, picks up where the last one stopped.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
HERE="$ROOT/scripts/loop"
STATE="$ROOT/data/loop"
# This machine's operating settings (BACKUP_DIR, RETENTION_DAYS), not in git; a value set in the environment wins.
if [ -f "$STATE/ops.env" ]; then
  while IFS='=' read -r key value; do
    case "$key" in ''|\#*) continue ;; esac
    [ -z "${!key:-}" ] && export "$key=$value"
  done < "$STATE/ops.env"
fi
API="${LOOP_API:-http://localhost:8000}"
PY="$ROOT/.venv/bin/python"
[ -x "$PY" ] || PY=python3
mkdir -p "$STATE"
cd "$ROOT"
# By compose service: a recreate cut short by a restart leaves `<id>_langchain-worker-1` behind.
WORKER_C=$(docker compose ps -q worker 2>/dev/null | head -1 || true); WORKER_C=${WORKER_C:-langchain-worker-1}
DB_C=$(docker compose ps -q db 2>/dev/null | head -1 || true); DB_C=${DB_C:-langchain-db-1}
DB=(docker exec "$DB_C" psql -U postgres -d langchain -tAc)

# Every request the loop makes has a time limit (LOOP_HTTP_SECONDS, default 180; a call's own -m wins, being later):
# none had one, and a start waiting on an API that waited on a database lock waited until the caller's own time limit
# killed it, leaving its queue line claimed and, between its two requests, a run row behind.
curl() { command curl --connect-timeout 10 --max-time "${LOOP_HTTP_SECONDS:-180}" "$@"; }
current() { cat "$STATE/current_run.txt" 2>/dev/null || { echo "no current run: use 'start'" >&2; exit 1; }; }
in_worker() { local script=$1; shift; docker compose exec -T worker python - "$@" < "$HERE/$script"; }
jst() { TZ=Asia/Tokyo date "$@"; }
# The process ceiling the suites' sandboxed commands start under. The sandbox caps the user's processes and threads
# (RLIMIT_NPROC, `SANDBOX_MOST_PROCESSES`, 4096 for the product) and that count is the whole user's: on a host busy with
# other work the user alone had 4,159 threads, and tests failed with "can't start new thread". So the suites run with
# eight times what the user holds now, at least 32768 and at most the hard limit; a value set in the environment wins.
test_process_ceiling() {
  if [ -n "${SANDBOX_MOST_PROCESSES:-}" ]; then echo "$SANDBOX_MOST_PROCESSES"; return; fi
  local held hard want
  held=$(ps -L -u "$(id -u)" -o lwp= 2>/dev/null | wc -l || echo 0)
  want=$(( held * 8 )); [ "$want" -lt 32768 ] && want=32768
  hard=$(ulimit -Hu 2>/dev/null || echo unlimited)
  if [ "$hard" != "unlimited" ] && [ "$want" -gt "$hard" ]; then want=$hard; fi
  echo "$want"
}
# The commit both service images were built from (their HARNESS_COMMIT), or "" when they differ or are missing.
built_from() { local w a; w=$(docker image inspect langchain-worker --format '{{range .Config.Env}}{{println .}}{{end}}' 2>/dev/null | sed -n 's/^HARNESS_COMMIT=//p'); a=$(docker image inspect langchain-app --format '{{range .Config.Env}}{{println .}}{{end}}' 2>/dev/null | sed -n 's/^HARNESS_COMMIT=//p'); [ -n "$w" ] && [ "$w" = "$a" ] && echo "$w" || true; }

# One group, parsed whole before it runs, that exits inside itself: bash reads a script as it
# goes, so an edit to this file while a long command runs - a deploy, the suite - would otherwise be
# read from the old byte offset when the command ends - a syntax error at a random line.
{
case "${1:-status}" in
status)
  run="${2:-$(current)}"
  echo "current run: $run"
  "${DB[@]}" "select status, left(coalesce(error,''),300), updated_at from runs where run_id='$run'"
  echo "live runs:"
  "${DB[@]}" "select run_id, status, updated_at from runs where status in ('running','queued','pending')"
  # The prompt-cache share and where the prefix broke, so a stage that re-prefills its context shows at every check.
  in_worker cache_status.py "$run" 2>/dev/null || true
  ;;

start)
  brief="${2:-tests/brief_low.md}"
  # A run's own switch settings name switches a run may set (combined plan 2026-12-22, item 1): an unknown name or a
  # built-in fix was silently ignored before, and an off arm ran on.
  if [ -n "${SWITCHES_ON:-}${SWITCHES_OFF:-}" ] && ! "$PY" "$HERE/arms.py" check; then
    echo "not starting: SWITCHES_ON / SWITCHES_OFF name a switch no run can set" >&2; exit 2
  fi
  # Never a run on a model that does not answer: the readiness check is part
  # of starting, so a pipeline around `ready` cannot swallow its verdict.
  # A run given a server or a model is pinned to it, and it is that server that must answer, with its own key.
  if [ -n "${PIN_URL:-}${PIN_MODEL_NAME:-}" ]; then PIN_MODEL="${PIN_MODEL:-1}"; fi
  target=()
  [ -z "${PIN_URL:-}" ] || target+=("pin_url=$PIN_URL")
  [ -z "${PIN_MODEL_NAME:-}" ] || target+=("pin_model=$PIN_MODEL_NAME")
  if ! "$PY" "$HERE/disk_ready.py" >&2; then echo "not starting: the disk is nearly full" >&2; exit 1; fi
  if ! in_worker model_ready.py "${target[@]+"${target[@]}"}" | grep -qx "ALL READY"; then
    in_worker model_ready.py "${target[@]+"${target[@]}"}" | grep -v "^READY" >&2 || true
    echo "not starting: the models are not all ready" >&2
    exit 1
  fi
  : "${LOOP_USER:?set LOOP_USER to the loop operator account}"
  : "${LOOP_PASSWORD:?set LOOP_PASSWORD for that account}"
  token=$(curl -s -X POST "$API/api/auth/token" --data-urlencode "username=$LOOP_USER" \
            --data-urlencode "password=$LOOP_PASSWORD" |
          "$PY" -c "import sys,json; print(json.load(sys.stdin)['access_token'])")
  run=$(curl -s -X POST "$API/api/runs" -H "Authorization: Bearer $token" -F "files=@$brief" |
        "$PY" -c "import sys,json; d=json.load(sys.stdin); print(d.get('run_id') or d.get('id'))")
  # A brownfield run (plan BW.3): SEED names a directory, the previous product,
  # uploaded as an archive and extracted into the workspace before the first agent reads it.
  source=""
  if [ -n "${SEED:-}" ]; then
    [ -d "$SEED" ] || { echo "SEED is not a directory: $SEED" >&2; exit 2; }
    archive="$STATE/seed-$run.tar.gz"
    tar -czf "$archive" -C "$SEED" .
    upload=$(curl -s -X POST "$API/api/runs/$run/codebase" -H "Authorization: Bearer $token" -F "file=@$archive" |
             "$PY" -c "import sys,json; print(json.load(sys.stdin).get('upload_id') or '')")
    rm -f "$archive"
    [ -n "$upload" ] || { echo "the base was not uploaded" >&2; curl -s -X DELETE "$API/api/runs/$run" -H "Authorization: Bearer $token" >/dev/null; exit 1; }
    source=", \"source\": {\"type\": \"archive\", \"upload_id\": \"$upload\"}"
  elif [ -n "${SEED_RUN:-}" ]; then
    # Seeded from a completed run's product (CHANGE_REQUEST_RUNS): a hand-cut part B starts from part A's run, as the
    # chain itself starts its next part (MEDIUM_BRIEF_AS_CHAINED_PARTS).
    source=", \"source\": {\"type\": \"run\", \"run_id\": \"$SEED_RUN\"}"
  fi
  # A refused start (a frontier model asked for and not answering, a run
  # already started) said "started" before; it names the refusal now, and the
  # run it created is not left behind as the current one.
  # The run's own switch settings (HR2.E.1): SWITCHES_OFF="A B" SWITCHES_ON="C" make this run one arm of a
  # measurement on the harness as deployed, with no deploy between the arms.
  switches=""
  for name in ${SWITCHES_OFF:-}; do switches="$switches${switches:+, }\"$name\": false"; done
  for name in ${SWITCHES_ON:-}; do switches="$switches${switches:+, }\"$name\": true"; done
  [ -z "$switches" ] || switches=", \"switches\": {$switches}"
  answer=$(curl -s -w '\n%{http_code}' -X POST "$API/api/runs/$run/start" -H "Authorization: Bearer $token" \
       -H "Content-Type: application/json" -d "{\"auto_approve\": true${DELIVERY:+, \"delivery_mode\": \"$DELIVERY\"}, \"use_frontier_model\": ${FRONTIER:-false}${RUN_NAME:+, \"name\": \"$RUN_NAME\"}${PIN_MODEL:+, \"pin_model\": true}${PIN_MODEL:+${PIN_URL:+, \"pin_base_url\": \"$PIN_URL\"}}${PIN_MODEL:+${PIN_MODEL_NAME:+, \"pin_model_name\": \"$PIN_MODEL_NAME\"}}${CONFIRM_LARGE:+, \"confirm_large_brief\": true}${CONFIRM_PAID:+, \"confirm_paid_model\": true}$switches$source}")
  code=$(echo "$answer" | tail -n 1)
  echo "$answer" | sed '$d'
  if [ "$code" != "202" ]; then
    why=$(echo "$answer" | sed '$d' | "$PY" -c 'import json,sys;print(json.load(sys.stdin).get("detail") or "")' 2>/dev/null || true)
    echo "not started: the server answered HTTP $code${why:+: $why}" >&2
    # 428: a confirmation is missing - a red brief (CONFIRM_LARGE=1) or, with FRONTIER=true, a paid model (CONFIRM_PAID=1).
    [ "$code" != "428" ] || echo "a confirmation is missing (said above): CONFIRM_LARGE=1 for a red brief, CONFIRM_PAID=1 for a paid model" >&2
    curl -s -X DELETE "$API/api/runs/$run" -H "Authorization: Bearer $token" >/dev/null
    exit 1
  fi
  echo "$run" > "$STATE/current_run.txt"
  echo "$brief" > "$STATE/current_brief.txt"
  echo "started $run from $brief at $(jst +%H:%M) JST"
  ;;

bench)
  arm_line=""
  if [ "${ARM_QUEUE:-0}" = 1 ]; then
    # The frozen week (combined plan 2026-12-22, section 4): the next line of the committed arm queue names the family
    # (or the next line of the family named) and sets every arm switch for this run. Arm runs are Measure runs.
    # The claim is a lease held for this shell: a claim whose shell has ended, or past its lease, is offered again,
    # and a claimed line a run is already named for ("ARM <line> <family>") is recorded as that run's.
    named="$STATE/arm-runs.$$"
    docker exec "$DB_C" psql -U postgres -d langchain -tA -c "select run_name || '|' || run_id || '|' || extract(epoch from created_at)::bigint from runs where run_name like 'ARM %'" > "$named" 2>/dev/null || : > "$named"
    taken=$("$PY" "$HERE/arms.py" take --holder $$ --named-runs "$named" ${2:+"$2"}) || { rm -f "$named"; exit 1; }
    rm -f "$named"
    eval "$taken"
    # A start killed on its way (a caller's time limit, a signal) gives its line back: before, the line stayed claimed
    # with no run, and the retry took a different line. A line whose run began is kept (release leaves it).
    trap '"$PY" "$HERE/arms.py" release "$arm_line" >/dev/null 2>&1 || true' EXIT
    trap 'exit 129' HUP; trap 'exit 130' INT; trap 'exit 143' TERM
    name="$arm_family"
    # ARMS_KEPT_ON: switches the operator keeps on in every run beside the arms (owner 12-22: LF.2338 on every run).
    # One that is also an arm would have no off half to compare against: refused, and the line goes back.
    for kept in ${ARMS_KEPT_ON:-}; do
      case " $arm_on $arm_off " in *" $kept "*)
        "$PY" "$HERE/arms.py" release "$arm_line"
        echo "not starting: $kept is kept on in every run and is also an arm of the queue" >&2; exit 2;;
      esac
    done
    arm_on="$arm_on${ARMS_KEPT_ON:+ $ARMS_KEPT_ON}"
    export SWITCHES_ON="$arm_on" SWITCHES_OFF="$arm_off" MEASURE=1 RUN_NAME="${RUN_NAME:-ARM $arm_line $arm_family}"
    echo "arm queue line $arm_line: $name, on: ${arm_on:-none}; off: ${arm_off:-none}"
  else
    name="${2:?name a benchmark under benchmarks/}"
  fi
  [ -f "benchmarks/$name/brief.md" ] || { [ -z "$arm_line" ] || "$PY" "$HERE/arms.py" release "$arm_line"; echo "no benchmark named $name" >&2; exit 2; }
  # A held-out family (bench.json "held_out_since") is for Measure runs only (HR2.E.4): a static set is tuned to,
  # and a learning run's fixes would be written after its hidden failures. MEASURE=1 runs it; the first fix that
  # cites one of its hidden tests retires it to the learning set (remove the key and write the next held-out brief).
  held=$("$PY" -c "import json,sys; print(json.load(open(sys.argv[1])).get('held_out_since') or '')" "benchmarks/$name/bench.json")
  if [ -n "$held" ] && [ "${MEASURE:-0}" != 1 ]; then
    echo "$name is held out since $held: Measure runs only (MEASURE=1 loop.sh bench $name)" >&2; exit 2
  fi
  # A brownfield bench names its previous product in bench.json's "base"; the run starts from it.
  base=$("$PY" -c "import json,sys; print(json.load(open(sys.argv[1])).get('base') or '')" "benchmarks/$name/bench.json")
  [ -z "$base" ] || export SEED="benchmarks/$name/$base"
  if [ -z "$arm_line" ]; then
    "$0" start "benchmarks/$name/brief.md"
  elif said=$("$0" start "benchmarks/$name/brief.md"); then
    echo "$said"
    "$PY" "$HERE/arms.py" started "$arm_line" "$(echo "$said" | sed -n 's/^started \(run-[^ ]*\) from.*/\1/p' | tail -1)"
  else
    # Refused before a run existed (not ready, a bad setting): the line goes back for the next start.
    echo "$said"
    "$PY" "$HERE/arms.py" release "$arm_line"
    exit 1
  fi
  ;;

arms)
  # The frozen week's balanced arm queue and the paired analysis per switch (arms.py; combined plan 2026-12-22).
  shift; "$PY" "$HERE/arms.py" "$@" ;;

score)
  run="${2:-$(current)}"
  # A score is never written over (frozen-week review, item 11): scoring a past run again overwrote its bench, mutation,
  # quality and KPI records. After a rig fix, RIG_FIX=<the fix> scores it beside its record instead, as a side record
  # (scripts/bench/rig_fixed.py) the counts read over it. RESCORE=1 is for a record that is no score of the product:
  # the start record of a run resumed since.
  if [ -n "${RIG_FIX:-}" ]; then
    [ -f "data/bench/$run.json" ] || { echo "$run has no record for a rig fix to score again beside" >&2; exit 2; }
  elif [ -f "data/bench/$run.json" ] && [ "${RESCORE:-0}" != 1 ]; then
    echo "$run is scored already (data/bench/$run.json): a score is never written over; after a rig fix," \
      "RIG_FIX=<the fix> loop.sh score $run writes a side record beside it" >&2
    exit 2
  fi
  # The benchmark is the one whose brief this run was started from, by content: the brief last started on the host
  # belongs to whichever port started last (measured: a web-todo run scored against the full-stack hidden tests).
  name="${3:-}"
  # A part of a brief built in parts is scored against the whole brief's benchmark: the brief its first run was started from.
  from_run=$(docker compose exec -T worker cat "/app/data/workspaces/default/workspace-$run/.harness/chained-parts.json" 2>/dev/null \
    | "$PY" "$ROOT/scripts/bench/brief_match.py" --first-run "$run" 2>/dev/null) || true
  from_run="${from_run:-$run}"
  if [ -z "$name" ]; then
    first=$("${DB[@]}" "select document_paths from runs where run_id='$from_run'" 2>/dev/null \
      | "$PY" -c 'import json,sys;p=json.loads(sys.stdin.read() or "[]");print(p[0] if len(p)==1 else "")' 2>/dev/null)
    [ -n "$first" ] && name=$(docker compose exec -T worker cat "$first" 2>/dev/null \
      | "$PY" "$ROOT/scripts/bench/brief_match.py" --benchmark-of "$ROOT/benchmarks" 2>/dev/null)
  fi
  brief=$(cat "$STATE/current_brief.txt" 2>/dev/null || true)
  name="${name:-$(echo "$brief" | sed -n 's#^benchmarks/\([^/]*\)/brief.md$#\1#p')}"
  echo "scoring $run against benchmarks/$name"
  [ -n "$name" ] && [ -d "benchmarks/$name/hidden" ] || { echo "say which benchmark: score <run> <name>" >&2; exit 2; }
  ws="/app/data/workspaces/default/workspace-$run"
  project=$(docker compose exec -T worker cat "$ws/.project-directory" 2>/dev/null | tr -d '\r\n')
  if [ -z "$project" ]; then
    # A run that ended failed or cancelled before it wrote a project is still a start (Fable review C2): its record
    # says so, with the stage and the reason, so no rate over data/bench leaves it out.
    status=$("${DB[@]}" "select status from runs where run_id='$run'" | tr -d '[:space:]')
    [ -z "${RIG_FIX:-}" ] || { echo "$run has no product for a rig fix to score again" >&2; exit 2; }
    case "$status" in
      failed|cancelled)
        stage=$("${DB[@]}" "select current_stage from runs where run_id='$run'" 2>/dev/null | head -1)
        reason=$("${DB[@]}" "select coalesce(error, stop_reason, '') from runs where run_id='$run'" 2>/dev/null | tr '\n' ' ')
        started_at=$("${DB[@]}" "select created_at from runs where run_id='$run'" 2>/dev/null | head -1)
        model_last=$("${DB[@]}" "select coalesce(model_last,'') from runs where run_id='$run'" 2>/dev/null | head -1)
        log=$(mktemp); docker compose exec -T worker cat "/app/data/transcripts/$run.jsonl" > "$log" 2>/dev/null || true
        mkdir -p data/bench
        "$PY" "$ROOT/scripts/bench/start_record.py" "data/bench/$run.json" "$name" "$status" "$stage" "$reason" \
          "$started_at" "$log" "$model_last" && echo "result: data/bench/$run.json"
        rm -f "$log"; exit 0 ;;
    esac
    echo "$run has no project directory yet" >&2; exit 1
  fi
  # A source folder for this score alone: another score may be running in the same worker at once.
  src="/tmp/bench-src/$run"
  docker compose exec -T -u root worker sh -c "rm -rf $src && mkdir -p $src"
  docker cp "benchmarks/$name" "$WORKER_C:$src/$name" >/dev/null
  docker cp scripts/bench/score.py $WORKER_C:$src/score.py >/dev/null
  docker compose exec -T -u root worker chown -R appuser:appuser /tmp/bench-src
  status=$("${DB[@]}" "select status from runs where run_id='$run'" | tr -d '[:space:]')
  # What the release knew it did not prove rides the export (Initiative J.4).
  # An old database without the column answers empty, which scores as no gaps.
  gaps=$("${DB[@]}" "select completion_gaps from runs where run_id='$run'" 2>/dev/null | head -1)
  # Whether the run was started from this benchmark's own brief, by content:
  # every benchmark's brief is named brief.md (Initiative W.1, score.py).
  own=""
  doc=$("${DB[@]}" "select document_paths from runs where run_id='$from_run'" 2>/dev/null \
    | "$PY" -c 'import json,sys;p=json.loads(sys.stdin.read() or "[]");print(p[0] if len(p)==1 else "")' 2>/dev/null)
  if [ -n "$doc" ] && docker compose exec -T worker test -f "$doc"; then
    # Normalised text and a similarity, not a byte comparison (Initiative AN).
    own=$(docker compose exec -T worker cat "$doc" | "$PY" "$ROOT/scripts/bench/brief_match.py" - "benchmarks/$name/brief.md" 2>/dev/null | tr ' ' ':')
  fi
  # The model the run ran on, from its record (non-secret settings only), so a score names its model.
  model_last=$("${DB[@]}" "select coalesce(model_last,'') from runs where run_id='$run'" 2>/dev/null | head -1)
  # When the run started and the harness commit it started on (its transcript's provenance), so the weekly
  # scorecard needs no file dates: a rescore moves a record's file time, never these.
  started_at=$("${DB[@]}" "select created_at from runs where run_id='$run'" 2>/dev/null | head -1)
  docker compose exec -T worker python "$src/score.py" "$ws/$project" "$src/$name" "/tmp/bench-$run.json" "$status" "$gaps" "$own" "$model_last" \
    "$started_at" "/app/data/transcripts/$run.jsonl"
  mkdir -p data/bench
  if [ -n "${RIG_FIX:-}" ]; then
    # Beside the record, never over it: no mutation, quality or KPI record is made again either.
    fresh=$(mktemp)
    said=0
    docker cp "$WORKER_C:/tmp/bench-$run.json" "$fresh" >/dev/null \
      && "$PY" "$ROOT/scripts/bench/rig_fixed.py" data/bench "$run" "$fresh" "$RIG_FIX" || said=1
    rm -f "$fresh"
    docker compose exec -T -u root worker rm -rf "$src" "/tmp/bench-$run.json" || true
    exit $said
  fi
  docker cp "$WORKER_C:/tmp/bench-$run.json" "data/bench/$run.json" >/dev/null && echo "result: data/bench/$run.json"
  # What each of this run's gap kinds has meant before (HR2.G.3).
  "$PY" "$HERE/gap_precision.py" data/bench "data/bench/$run.json" 2>/dev/null || true
  # STATE.md's generated block names the newest scores (HR2.O.2).
  "$PY" "$HERE/state_blocks.py" >/dev/null 2>&1 || true
  # The score alone - no test names - for the outcome dashboard (app.server.outcomes).
  "$PY" -c 'import json,sys;d=json.load(open(sys.argv[1]));print(json.dumps({k:d.get(k) for k in ("benchmark","passed","total","score","quality_passed","quality_total","completion_gaps","brief_mismatch","model","endpoint","silent_loss","hidden_lost","edges_lost","rig_miss","hidden_outcome","part","whole_brief_score")}))' "data/bench/$run.json" \
    | docker compose exec -T worker sh -c "mkdir -p /app/data/outcomes && cat > /app/data/outcomes/$run.json" || true
  # The hidden tests and the copy they ran against leave the worker at once:
  # it is the container the harness's agents work in. Only this score's: score.py removes its own work folder, and
  # removing all of /tmp/bench-work here once took a concurrent score's folder away mid-test.
  docker compose exec -T -u root worker rm -rf "$src" "/tmp/bench-$run.json" || true
  # How strong the run's own locked suite is, as a quality measure beside the
  # hidden score (owner, 2026-10-22); MUTATE=0 skips it. A few minutes.
  [ "${MUTATE:-12}" = "0" ] || "$0" mutate "$run" "${MUTATE:-12}" | tail -1 || true
  # The product's quality score beside its hidden score (plan PQ.10): no model call, a few seconds.
  mkdir -p data/quality
  if "$0" quality "$run" --json > "data/quality/$run.json.tmp" 2>/dev/null; then
    mv "data/quality/$run.json.tmp" "data/quality/$run.json" && echo "quality: data/quality/$run.json"
  else
    rm -f "data/quality/$run.json.tmp"
  fi
  # Every scored run's KPIs, beside the runs before it (Initiative W.4).
  "$0" kpi "$run" || true
  ;;

mutate)
  # How strong is the run's own locked suite? See scripts/bench/mutate.py.
  run="${2:-$(current)}"; count="${3:-12}"
  docker cp scripts/bench/mutate.py $WORKER_C:/tmp/mutate.py >/dev/null
  docker compose exec -T worker python /tmp/mutate.py "/app/data/workspaces/default/workspace-$run" "/tmp/mutate-$run.json" "$count"
  mkdir -p data/bench/mutation
  docker cp "$WORKER_C:/tmp/mutate-$run.json" "data/bench/mutation/$run.json" >/dev/null && echo "result: data/bench/mutation/$run.json"
  ;;

bench-report)
  "$PY" scripts/bench/report.py data/bench
  ;;

cancel)
  run="${2:-$(current)}"
  : "${LOOP_USER:?set LOOP_USER to the loop operator account}"
  : "${LOOP_PASSWORD:?set LOOP_PASSWORD for that account}"
  token=$(curl -s -X POST "$API/api/auth/token" --data-urlencode "username=$LOOP_USER" \
            --data-urlencode "password=$LOOP_PASSWORD" |
          "$PY" -c "import sys,json; print(json.load(sys.stdin)['access_token'])")
  curl -s -X POST "$API/api/runs/$run/cancel" -H "Authorization: Bearer $token"
  echo
  echo "cancel requested for $run at $(jst +%H:%M) JST: $("${DB[@]}" "select status from runs where run_id='$run'")"
  ;;

pin)
  # Keep a run on the model it last ran on (on), or let it follow the model settings again (off); mid-run too.
  #   loop.sh pin on|off [run-id]
  #   PIN_URL=http://host.docker.internal:1234/v1 PIN_MODEL_NAME=qwen3.6-35b-a3b-mtp loop.sh pin on [run-id]
  # pins the run to that endpoint instead, without touching the global settings. No key is sent: the
  # endpoint's key is resolved server-side. PIN_MODEL=1 does the same at `start` / `bench`.
  case "${2:-}" in
    on) pinned=true ;;
    off) pinned=false ;;
    *) echo "usage: loop.sh pin on|off [run-id]" >&2; exit 2 ;;
  esac
  run="${3:-$(current)}"
  : "${LOOP_USER:?set LOOP_USER to the loop operator account}"
  : "${LOOP_PASSWORD:?set LOOP_PASSWORD for that account}"
  token=$(curl -s -X POST "$API/api/auth/token" --data-urlencode "username=$LOOP_USER" \
            --data-urlencode "password=$LOOP_PASSWORD" |
          "$PY" -c "import sys,json; print(json.load(sys.stdin)['access_token'])")
  curl -s -X POST "$API/api/runs/$run/model-pin" -H "Authorization: Bearer $token" \
       -H "Content-Type: application/json" \
       -d "{\"pinned\": $pinned${PIN_URL:+, \"base_url\": \"$PIN_URL\"}${PIN_MODEL_NAME:+, \"model\": \"$PIN_MODEL_NAME\"}}"
  echo
  echo "model pin $2 for $run at $(jst +%H:%M) JST"
  ;;

rewind)
  # Rewind a run to the start of a stage, its files as they were then, and run
  # it on from there (owner, 2026-10-20): after a fix, instead of a new run that
  # redoes the work the fix did not touch. A live run is paused first; a paused,
  # failed or cancelled one is rewound as it is. Deploy between the pause and
  # the rewind, and the rewound stage runs on the new code:
  #   loop.sh rewind --pause-only; BOUNDARY_WAIT=0 loop.sh deploy; loop.sh rewind <stage>
  #   loop.sh rewind <graph stage> [run-id] [at or before, e.g. 2026-10-19T22:20]
  #   loop.sh rewind --list [run-id]   the run's points; touches no run (--help and -h too)
  # Nothing is touched until the stage is known to be a point of the run: an
  # unknown stage or flag used to pause the run before it was refused.
  usage="usage: loop.sh rewind <graph stage>|--pause-only|--list [run-id] [at-or-before]"
  stage="${2:-}"
  case "$stage" in
    "") echo "$usage" >&2; exit 2 ;;
    --help|-h)
      echo "$usage"
      if [ -z "${LOOP_USER:-}" ] || [ -z "${LOOP_PASSWORD:-}" ]; then
        echo "set LOOP_USER and LOOP_PASSWORD to list the run's points"; exit 0
      fi
      stage=--list ;;
    --list|--pause-only) ;;
    -*) echo "unknown flag $stage: no run was touched. $usage" >&2; exit 2 ;;
  esac
  : "${LOOP_USER:?set LOOP_USER to the loop operator account}"
  : "${LOOP_PASSWORD:?set LOOP_PASSWORD for that account}"
  run="${3:-$(current)}"
  token=$(curl -s -X POST "$API/api/auth/token" --data-urlencode "username=$LOOP_USER" \
            --data-urlencode "password=$LOOP_PASSWORD" |
          "$PY" -c "import sys,json; print(json.load(sys.stdin)['access_token'])")
  status() { "${DB[@]}" "select status from runs where run_id='$run'" | tr -d '[:space:]'; }
  # Timeouts on both calls (plan OP.4): listing the points of a long run took
  # minutes, and a call with none waited on a server that had stopped answering.
  points() { curl -s -m "${REWIND_TIMEOUT:-600}" "$API/api/runs/$run/rewind-points" -H "Authorization: Bearer $token"; }
  if [ "$stage" = "--list" ]; then
    points | "$PY" "$HERE/rewind_point.py" --list
    exit 0
  fi
  if [ "$stage" != "--pause-only" ]; then
    points | "$PY" "$HERE/rewind_point.py" --check "$stage" "${4:-}" || {
      echo "not rewound and not paused: $stage is not a point of $run, as listed above" >&2; exit 1; }
  fi
  if [ "$(status)" = "running" ] || [ "$(status)" = "queued" ]; then
    # PAUSE_AT=boundary waits for the running stage to end, up to PAUSE_CEILING seconds (HR2.R.2; ship-live sets it).
    curl -s -X POST "$API/api/runs/$run/pause${PAUSE_AT:+?at=$PAUSE_AT&ceiling=${PAUSE_CEILING:-600}}" -H "Authorization: Bearer $token" >/dev/null
    waited=0
    most=$(( ${PAUSE_AT:+${PAUSE_CEILING:-600} + }600 ))
    # The ceiling is kept by the app process that took the pause, and is lost with it: measured, two app workers
    # killed under load took it with them and a deploy waited 25 minutes on a stage that never ended. So past the
    # ceiling the pause is asked again without `at`, which stops the stage now.
    asked_again=""
    while [ "$(status)" != "paused" ] && [ "$waited" -lt "$most" ]; do
      sleep 5; waited=$((waited + 5))
      if [ -n "${PAUSE_AT:-}" ] && [ -z "$asked_again" ] && [ "$waited" -ge $(( ${PAUSE_CEILING:-600} + 30 )) ] \
         && [ "$(status)" = "running" ]; then
        curl -s -X POST "$API/api/runs/$run/pause" -H "Authorization: Bearer $token" >/dev/null; asked_again=1
      fi
    done
    echo "paused $run after ${waited}s ($(jst +%H:%M) JST): $(status)"
  fi
  [ "$stage" = "--pause-only" ] && exit 0
  # Read again: the run may have entered the stage once more on its way to the pause.
  checkpoint=$(points | "$PY" "$HERE/rewind_point.py" "$stage" "${4:-}") || exit 1
  answer=$(curl -s -m "${REWIND_TIMEOUT:-600}" -w '\n%{http_code}' -X POST "$API/api/runs/$run/rewind" -H "Authorization: Bearer $token" \
       -H "Content-Type: application/json" -d "{\"checkpoint_id\": \"$checkpoint\"}")
  code=$(echo "$answer" | tail -n 1)
  echo "$answer" | sed '$d'; echo
  [ "$code" = "202" ] || { echo "not rewound: the server answered HTTP $code" >&2; exit 1; }
  echo "rewound $run to $stage at $(jst +%H:%M) JST: $(status)"
  ;;
wait)
  minutes="${2:-18}"
  run="${3:-$(current)}"
  echo "waiting on $run; next report by $(jst -d "+$minutes minutes" +%H:%M) JST"
  end=$(( $(date +%s) + minutes * 60 ))
  status=""
  while [ "$(date +%s)" -lt "$end" ]; do
    status=$("${DB[@]}" "select status from runs where run_id='$run'" 2>/dev/null || true)
    if [ "$status" = failed ]; then
      # A deploy mid-run marks it failed ("the worker ... stopped without
      # finishing") and orphan recovery resumes it within about two minutes.
      sleep 150
      status=$("${DB[@]}" "select status from runs where run_id='$run'" 2>/dev/null || true)
    fi
    case "$status" in completed|failed|cancelled) break ;; esac
    sleep 30
  done
  status=$("${DB[@]}" "select status from runs where run_id='$run'" 2>/dev/null || true)
  echo "=== $(jst +%H:%M) JST  $run: $status ==="
  "${DB[@]}" "select left(coalesce(error,''),600) from runs where run_id='$run'"
  docker compose logs worker --since "${minutes}m" 2>&1 |
    grep -iE "Traceback|thinking switched off|output budget|after this reply's earlier edits|Framework instructions" |
    tail -8 || true
  in_worker audit_live.py "$run"
  if [ "${LOOP_SHADOW_SCORE:-0}" = 1 ]; then
    echo "--- shadow score (operator only; never shown to the harness) ---"
    "$0" score "$run" 2>&1 | grep -E "hidden tests pass|FALSE ACCEPTANCE|^  FAIL" | head -6 || true
  fi
  ;;

audit)
  "$PY" "$HERE/disk_ready.py" || true
  # A standing figure, read on the host where the scored results are: how often each kind of blocking gap blocked a
  # run that really lost something (LF.2042).
  "$PY" "$HERE/gap_precision.py" --blocking data/bench 2>/dev/null || true
  in_worker audit_live.py "${2:-$(current)}"
  ;;
deep-audit) shift; in_worker deep_audit.py "$@" ;;
defects) in_worker defects.py "${2:-$(current)}" ;;
asked)
  shift
  case "${1:-}" in run-*) ;; *) set -- "$(current)" "$@" ;; esac
  in_worker asked.py "$@"
  ;;
failures)
  shift
  case "${1:-}" in run-*) ;; *) set -- "$(current)" "$@" ;; esac
  in_worker failures.py "$@"
  ;;
reads)  in_worker redundant_reads.py "${2:-$(current)}" ;;
patterns) shift; in_worker patterns.py "$@" ;;
ceiling) shift; in_worker set_ceiling.py "$@" ;;
scan)
  # The improvement scan (WB.8): where the run spends far more than the recent runs; read at every audit.
  run="${2:-$(cat "$STATE/current_run.txt" 2>/dev/null)}"
  in_worker scan.py "$run"
  ;;
documents)
  # A finished run's unit-test and acceptance-test documents (plans DT.1, DT.6), from a copy of its
  # workspace without what installs made, written on the host into data/documents/<run>/.
  run="${2:?name a run}"; copy=$(mktemp -d)
  docker compose exec -T worker sh -c "cd /app/data/workspaces/default/workspace-$run && tar --exclude=.venv --exclude=node_modules --exclude=__pycache__ -cf - ." | tar -xf - -C "$copy"
  gaps=$("${DB[@]}" "select completion_gaps from runs where run_id='$run'" 2>/dev/null | head -1)
  PYTHONPATH="$ROOT/src" "$PY" "$HERE/documents.py" "$copy" "$run" "data/documents/$run" "$gaps"
  rm -rf "$copy"
  ;;
lessons) shift; in_worker lessons.py "${@:-list}" ;;
ship-live) "$HERE/ship_live.sh" ;;
impact) shift; "$PY" "$HERE/impact.py" data/kpi/ledger.csv "${1:-12}" ;;
suite-checks) shift; docker exec -i "$WORKER_C" python3 - /app/data/workspaces/default < "$HERE/suite_check_settling.py" ;;
state) shift; "$PY" "$HERE/state_blocks.py" ;;
measuring) shift; "$PY" "$HERE/switch_register.py" ;;
gap-precision) shift; "$PY" "$HERE/gap_precision.py" data/bench ;;
scorecard) shift; "$PY" "$HERE/scorecard.py" "$@" ;;
qualify) shift; "$PY" "$HERE/qualify.py" "$@" ;;
taxonomy) shift; "$PY" "$HERE/taxonomy.py" "$@" ;;
gate-replay) shift; "$PY" "$HERE/gate_replay.py" "$@" ;;
replay-check)
  shift
  # The runs and their briefs' paths, newest first: one read of the run database; the rest is throwaway containers.
  { "${DB[@]}" "select run_id, document_paths from runs order by created_at desc" 2>/dev/null || true; } \
    | "$PY" "$HERE/replay_check.py" --worker "$WORKER_C" "$@"
  ;;
blind-spots) shift; "$PY" "$HERE/blind_spots.py" "$@" ;;
disputes) shift; docker exec -i "$WORKER_C" python3 - /app/data/workspaces/default < "$HERE/disputes.py" | "$PY" "$HERE/disputes.py" --join "$ROOT/data/kpi/ledger.csv" ;;
stack-misses) shift; docker cp "$HERE/stack_misses.py" "$WORKER_C:/tmp/stack_misses.py" >/dev/null && docker exec -w /app "$WORKER_C" python3 /tmp/stack_misses.py ;;
timing) shift; in_worker run_timing.py "${@:-$(current)}" ;;
kpi)
  run="${2:-$(current)}"
  mkdir -p data/kpi
  # Written beside the file and moved over it only when the worker succeeded: a
  # failed run of the script used to leave an empty or half JSON in its place.
  if in_worker kpi.py "$run" > "data/kpi/$run.json.tmp"; then
    mv "data/kpi/$run.json.tmp" "data/kpi/$run.json"
    bench=$(echo "$(cat "$STATE/current_brief.txt" 2>/dev/null)" | sed -n 's#^benchmarks/\([^/]*\)/brief.md$#\1#p')
    "$PY" "$HERE/kpi_ledger.py" "data/kpi/$run.json" data/kpi/ledger.csv "$bench"
    # And the run's reader inputs into the corpus the suite replays (plan RC.1).
    "$0" corpus harvest "$run" >/dev/null 2>&1 || echo "kpi: the corpus harvest did not run" >&2
    # And the lessons its recorded signals argue for, when LESSON_DISTILLER is on (plan RL.1).
    "$0" lessons distil "$run" >/dev/null 2>&1 || true
  else
    rm -f "data/kpi/$run.json.tmp"; echo "kpi: the worker could not read $run's transcript; nothing was changed" >&2; exit 1
  fi
  ;;
effects)
  if [ "${2:-}" = gate ]; then
    # Reads the ledger and the plan on the host; reports only, and never changes a switch.
    "$PY" "$HERE/switch_gate.py" data/kpi/ledger.csv "${3:-3}" docs/archive/plans/fix-log.md
  else
    in_worker effects.py "${2:-$(current)}"
  fi
  ;;
product) in_worker product_audit.py "${2:-$(current)}" ;;
quality)
  # The stored product's quality score (plan PQ.10), read in the worker where the workspace is; measurement only.
  docker compose exec -T worker python -m app.analysis.product_quality "${2:-$(current)}" ${3:+"$3"}
  ;;
corpus)
  # The reader corpus (plan RC): `corpus harvest [run]` keeps a run's reader inputs
  # with today's results and copies the corpus to the host's data/corpus, where the
  # suite replays it; `corpus` lists it; `corpus accept` keeps today's results after
  # a reader change made on purpose.
  case "${2:-list}" in
  harvest)
    in_worker corpus.py "${3:-$(current)}"
    mkdir -p data/corpus && docker cp $WORKER_C:/app/data/corpus/. data/corpus/ >/dev/null 2>&1 || true
    ;;
  # Accepted here and copied into the worker: `harvest` copies the worker's corpus over this one after every
  # scored run, and an acceptance made only here was undone by the next score, failing the suite again.
  accept) DATA_DIR=data PYTHONPATH="$ROOT/src" "$PY" -c 'from app.observability.reader_corpus import replay; print(replay(accept=True))'
          # `docker cp` keeps the host's owner, and the worker's own user then cannot write a sample again: measured
          # on the next scored run, the harvest failed with "Permission denied" on every file the accept had copied.
          { docker cp data/corpus/. $WORKER_C:/app/data/corpus/ >/dev/null 2>&1 \
            && docker compose exec -T -u root worker sh -c 'chown -R "$(stat -c %u:%g /app/data)" /app/data/corpus' >/dev/null 2>&1; } \
            || echo "corpus: the accepted results were not copied into the worker; the next harvest will undo them" >&2 ;;
  *) DATA_DIR=data PYTHONPATH="$ROOT/src" "$PY" -c 'from app.observability.reader_corpus import sizes, replay; print(sizes()); print("changed:", replay())' ;;
  esac
  ;;
checks)
  shift
  # The scored runs are the host's (data/bench); the measurement runs in the worker.
  case " $* " in *" --write "*) (cd "$ROOT" && docker compose cp data/bench worker:/app/data/ >/dev/null) ;; esac
  in_worker check_precision.py "$@"
  ;;
ready)
  shift
  # The disk first (LR.3): a full disk stops the database and every run with it. Its verdict line stays above the
  # model's, and a disk under the floor makes the last line NOT ALL READY, so nothing gated on `ready` starts.
  if ! "$PY" "$HERE/disk_ready.py"; then in_worker model_ready.py "$@" | sed '$d'; echo "NOT ALL READY"; exit 1; fi
  # The outside lookup sources, asked live (WL.7): above the verdict, never in place of it - the gated start reads the
  # last line alone, and a source that does not answer only means a stuck fixer's lookups find less.
  out=$(in_worker model_ready.py "$@"); status=$?
  printf '%s\n' "$out" | sed '$d'
  in_worker lookup_ready.py 2>/dev/null || true
  # Production settings and notification channels (L5, L10): WARN lines, never the verdict. The sandbox mode `.env`
  # names is handed over to be compared with the worker's; no value is printed, only set/empty/match/mismatch.
  env_mode=$(sed -n 's/^[[:space:]]*SANDBOX_EXECUTION_MODE[[:space:]]*=//p' .env 2>/dev/null | tail -1 | tr -d "\"' \r" || true)
  in_worker production_ready.py "env_sandbox_mode=$env_mode" 2>/dev/null || true
  # A session waiting on a database lock, named (db_waits.py): a start waits behind it, so it is not ready. A database
  # that cannot be asked is said and left to the start, which needs it anyway.
  if waits=$(docker exec "$DB_C" psql -U postgres -d langchain -tA -F $'\x1f' -c "$("$PY" "$HERE/db_waits.py" --query)" 2>/dev/null); then
    if ! printf '%s\n' "$waits" | "$PY" "$HERE/db_waits.py"; then echo "NOT ALL READY"; exit 1; fi
  else
    echo "WARN database: the lock waits could not be read"
  fi
  printf '%s\n' "$out" | tail -1
  exit "$status" ;;
lookups) in_worker lookup_ready.py ;;
fitness) shift; in_worker model_fitness.py "$@" ;;
reasoning-probe) shift; in_worker reasoning_probe.py "${@:-plan}" ;;
diagnose) shift; in_worker model_diagnose.py "$@" ;;
resumed) sh "$HERE/await_resume.sh" ;;
# One check of the watchdog (watchdog.py; a host timer runs it every 5 minutes): health, alerts, safe resumes.
watchdog) shift; "$PY" "$HERE/watchdog.py" "$@" ;;
# The operator installs the watchdog's timer once (watchdog_install.sh); --print says each step and changes nothing.
watchdog-install) shift; "$HERE/watchdog_install.sh" "$@" ;;
resume)
  # Resume a failed, paused or cancelled run in place from its last checkpoint (refused while the model is unreachable).
  run="${2:-$(current)}"
  : "${LOOP_USER:?set LOOP_USER to the loop operator account}"
  : "${LOOP_PASSWORD:?set LOOP_PASSWORD for that account}"
  token=$(curl -s -X POST "$API/api/auth/token" --data-urlencode "username=$LOOP_USER" \
            --data-urlencode "password=$LOOP_PASSWORD" |
          "$PY" -c "import sys,json; print(json.load(sys.stdin)['access_token'])")
  curl -s -X POST "$API/api/runs/$run/resume" -H "Authorization: Bearer $token"
  echo
  ;;
ship) shift; "$HERE/ship.sh" "$@" ;;
escape-check) in_worker escape_check.py ;;
resume-when-ready) shift; "$PY" "$HERE/resume_when_ready.py" "$@" ;;
stage)
  [ -n "${2:-}" ] || { echo "usage: loop.sh stage <stage> [HH:MM UTC]" >&2; exit 2; }
  in_worker stage_trace.py "$(current)" "$2" "${3:-}"
  ;;

deploy-app)
  # The app container alone - the API and the UI - for a change that touches
  # nothing the worker runs (a screen, a route). A full deploy restarts the
  # worker, and with it the live run's stage, for a change the run never sees.
  # Built from a clean checkout of HEAD, under the deploy lock, like `deploy`.
  exec 9>"$STATE/deploy.lock"
  flock -n 9 || { echo "another deploy is running (lock $STATE/deploy.lock); not starting a second" >&2; exit 1; }
  head_tree=$(mktemp -d)/head
  built=$(git -C "$ROOT" rev-parse HEAD)
  git -C "$ROOT" worktree add -q --detach "$head_tree" "$built"
  docker compose -p langchain --env-file "$ROOT/.env" -f "$head_tree/docker-compose.yml" \
    build --progress=plain --build-arg HARNESS_COMMIT="$built" app >/dev/null 2>&1
  git -C "$ROOT" worktree remove --force "$head_tree"
  docker compose up -d --no-deps app
  echo "app rebuilt from $(git -C "$ROOT" rev-parse --short "$built") at $(jst +%H:%M) JST; the worker and its runs were not touched"
  ;;
deploy)
  # One deploy at a time (plan OP.4): two sessions deploying at once left
  # containers stuck at `Created`.
  exec 9>"$STATE/deploy.lock"
  flock -n 9 || { echo "another deploy is running (lock $STATE/deploy.lock); not starting a second" >&2; exit 1; }
  echo "live runs before deploy (they will be resumed by orphan recovery):"
  "${DB[@]}" "select run_id, status from runs where status in ('running','queued','pending')"
  # A named commit, else HEAD: a Measure pair runs on exactly its Fix batch while
  # later work goes on above it (plan MF.4).
  built=$(git -C "$ROOT" rev-parse "${2:-HEAD}^{commit}")
  # Built already (`loop.sh build`, which `ship-live` runs before it pauses anything - HR2.R.3), or built here.
  if [ "$(built_from)" = "$built" ]; then
    echo "images already built from ${built:0:7}"
  elif docker image inspect "langchain-worker:${built:0:12}" >/dev/null 2>&1 \
       && docker image inspect "langchain-app:${built:0:12}" >/dev/null 2>&1; then
    # Kept from an earlier build (LR.63): a rollback is a retag, not a rebuild - the step that hangs when Docker does.
    docker tag "langchain-worker:${built:0:12}" langchain-worker:latest
    docker tag "langchain-app:${built:0:12}" langchain-app:latest
    echo "images of ${built:0:7} put back from their tags; nothing was built"
  else
    "$0" build "$built" || { echo "the build failed; nothing was deployed" >&2; exit 1; }
  fi
  # At a stage boundary: a resume restarts the running stage's conversation,
  # and one fix stage was restarted five times in an hour by deploys landing
  # mid-stage. Wait (up to BOUNDARY_WAIT seconds, default 1800; 0 skips) for
  # the live run's transcript to name a new stage.
  live=$("${DB[@]}" "select run_id from runs where status='running' limit 1" | tr -d '[:space:]')
  if [ -n "$live" ] && [ "${BOUNDARY_WAIT:-1800}" -gt 0 ]; then
    last_stage() { docker compose exec -T worker sh -c "tail -n 1 \$(ls /app/data/transcripts/$live*.jsonl | head -1)" \
      | python3 -c 'import sys,json; print(json.loads(sys.stdin.read() or "{}").get("stage",""))' 2>/dev/null; }
    was=$(last_stage); waited=0
    echo "waiting for $live to leave stage '$was' ($(jst '+%H:%M JST'))"
    while [ "$(last_stage)" = "$was" ] && [ "$waited" -lt "${BOUNDARY_WAIT:-1800}" ]; do sleep 20; waited=$((waited + 20)); done
    echo "stage now '$(last_stage)' after ${waited}s"
  fi
  # Between model calls (owner, 2026-10-15): hold new calls, wait for the ones
  # in flight to return, then restart (app.models.call_gate). GATE_WAIT caps the
  # wait in seconds; a call still running then is restarted with its stage.
  gate=/app/data/loop/gate
  # Lifted however this deploy ends: under `set -e` a failed `compose up`, or
  # an interrupted wait, left the hold set, and every model call then waited
  # its full 20 minutes (`call_gate.MOST_SECONDS_HELD`) on a deploy that was
  # gone. A worker that is not up to lift it lifts it as it starts
  # (`tasks._lift_a_hold_a_previous_deploy_left`).
  trap 'docker compose exec -T worker sh -c "rm -f $gate/hold" >/dev/null 2>&1 || true' EXIT
  docker compose exec -T worker sh -c "mkdir -p $gate/inflight && touch $gate/hold"
  waited=0
  while :; do
    # Only markers younger than the longest a model call may run: one left by a
    # process that died mid-call (a power loss, 2026-10-20) is never removed,
    # and the deploy waited its whole GATE_WAIT on it.
    # And only markers whose process still runs: a pause or cancel stops its
    # task with SIGTERM mid-call, the marker stays, and the worker that would
    # forget it at its start is not restarted (2026-10-20: 13 minutes held).
    # And only a live run's (LF.1801): a paused stage's call keeps its marker in a pool process that stays alive, and
    # ship-live's deploy waited on it while both runs sat paused. A run store that cannot be read waits for them all.
    live_runs=$("${DB[@]}" "select run_id from runs where status in ('running','queued','pending')" 2>/dev/null) || live_runs="--all"
    say=""; [ "$waited" = 0 ] && say="--say"
    # shellcheck disable=SC2086 # one run id per word
    n=$(in_worker gate_waits.py "$gate" $say $live_runs | tail -1 | tr -d '[:space:]' || true)
    [ "${n:-0}" = 0 ] && break
    [ "$waited" -ge "${GATE_WAIT:-1800}" ] && { echo "still $n model call(s) in flight after ${waited}s; deploying anyway"; break; }
    [ "$waited" = 0 ] && echo "waiting for $n model call(s) in flight to finish ($(jst '+%H:%M JST'))"
    sleep 5; waited=$((waited + 5))
  done
  [ "$waited" -gt 0 ] && echo "model calls finished after ${waited}s; deploying ($(jst '+%H:%M JST'))"
  # Never left hanging on a container at Created, and a service not on its new image is brought up again.
  "$ROOT/scripts/loop/compose_up.sh" app worker 9>&-
  # The old processes are gone: their markers mean nothing now. Lift the hold.
  docker compose exec -T worker sh -c "rm -f $gate/inflight/* $gate/hold"
  sleep 10
  # The image bakes src/ in; a restart without a build deploys nothing. Prove it.
  pkg=$(docker compose exec -T worker python -c "import app,os;print(os.path.dirname(app.__file__))")
  stale=0
  # Against the commit that was built: HEAD may have moved while the deploy
  # waited for a stage boundary.
  for f in $(git diff --name-only "$built~1" "$built" -- src/app | sed 's#^src/app/##'); do
    git -C "$ROOT" cat-file -e "$built:src/app/$f" 2>/dev/null || continue
    here=$(git -C "$ROOT" show "$built:src/app/$f" | sha1sum | cut -c1-12)
    there=$(docker compose exec -T worker sha1sum "$pkg/$f" | cut -c1-12)
    [ "$here" = "$there" ] || { echo "STALE in image: $f"; stale=1; }
  done
  [ "$stale" = 0 ] && echo "image matches ${built:0:7} (the commit built) for its files"
  # The standing escape check (plan U4): what a command an agent writes could reach, run the way it runs. It reports
  # and never blocks: a failure to run it is said, and the deploy stands.
  timeout 300 docker compose exec -T worker python - < "$HERE/escape_check.py" 2>&1 \
    || echo "escape check: could not run (the deploy stands)"
  echo "live runs after deploy:"
  "${DB[@]}" "select run_id, status from runs where status in ('running','queued','pending')"
  ;;

build)
  # The images, built from a clean checkout of one commit (HEAD by default), with no run touched (harness review
  # HR2.R.3): `ship-live` builds first and pauses only after, so a build's minutes and a build that fails (Docker
  # Desktop hung on a create, 11-07) cost no run anything. Prints its seconds; exits 1 on a failed build.
  exec 8>"$STATE/build.lock"
  flock -n 8 || { echo "another build is running (lock $STATE/build.lock)" >&2; exit 1; }
  timeout 20 docker info >/dev/null 2>&1 || { echo "Docker does not answer (docker info, 20 s); nothing was built" >&2; exit 1; }
  built=$(git -C "$ROOT" rev-parse "${2:-HEAD}^{commit}")
  # Built already: nothing to do, and no registry asked (a retry's build hung on Docker's credential helper for an
  # image that was already there). REBUILD=1 builds anyway.
  if [ "$(built_from)" = "$built" ] && [ "${REBUILD:-0}" != 1 ]; then echo "images already built from ${built:0:7}"; exit 0; fi
  # Built from a clean checkout, never the working tree: another session's uncommitted, unverified edits sat in the
  # same tree, and a build of it shipped them into the live run.
  head_tree=$(mktemp -d)/head
  git -C "$ROOT" worktree add -q --detach "$head_tree" "$built"
  started=$(date +%s)
  ok=1
  # The lock is not handed down (8>&-): Docker's credential helper, hung on a locked key store, kept it and every
  # later build refused to start.
  # Asked of the registry anonymously first (the images are public): with the owner's credential store locked,
  # Docker's credential helper hung every build for an hour. The owner's own configuration is the fall-back.
  anon="$STATE/docker-anonymous"; home_config="${DOCKER_CONFIG:-$HOME/.docker}"
  mkdir -p "$anon"; for part in contexts cli-plugins buildx; do [ -e "$home_config/$part" ] && ln -sfn "$home_config/$part" "$anon/$part"; done
  context=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("currentContext") or "")' "$home_config/config.json" 2>/dev/null || true)
  printf '{"currentContext": "%s"}\n' "${context:-default}" > "$anon/config.json"
  DOCKER_CONFIG="$anon" docker compose -p langchain --env-file "$ROOT/.env" -f "$head_tree/docker-compose.yml" \
    build --progress=plain --build-arg HARNESS_COMMIT="$built" app worker > "$STATE/build.log" 2>&1 8>&- || ok=0
  if [ "$ok" = 0 ]; then
    ok=1
    docker compose -p langchain --env-file "$ROOT/.env" -f "$head_tree/docker-compose.yml" \
      build --progress=plain --build-arg HARNESS_COMMIT="$built" app worker >> "$STATE/build.log" 2>&1 8>&- || ok=0
  fi
  git -C "$ROOT" worktree remove --force "$head_tree"
  if [ "$ok" = 0 ] || [ "$(built_from)" != "$built" ]; then
    echo "build of ${built:0:7} FAILED after $(( $(date +%s) - started ))s; see $STATE/build.log" >&2; exit 1
  fi
  echo "built ${built:0:7} in $(( $(date +%s) - started ))s"
  # Each build kept under its commit (LR.63), the newest KEEP_IMAGES (default 5) of each, so `loop.sh rollback <commit>`
  # puts one back without building it again.
  for image in langchain-app langchain-worker; do
    # Never fails the build it follows: a tag that cannot be made only leaves no rollback to this one.
    docker tag "$image:latest" "$image:${built:0:12}" 2>/dev/null || continue
    { docker images "$image" --format '{{.CreatedAt}} {{.Tag}}' 2>/dev/null || true; } | grep -vE ' latest$' | sort -r \
      | awk 'NR>'"${KEEP_IMAGES:-5}"' {print $NF}' | while read -r old_tag; do docker rmi "$image:$old_tag" >/dev/null 2>&1 || true; done || true
  done
  true
  ;;
rollback)
  # Back to an earlier commit's images (LR.63): `deploy <commit>`, which retags a kept build instead of building.
  "$0" deploy "${2:?usage: loop.sh rollback <commit>}"
  ;;
suite-production)
  "$PY" "$HERE/memory_ready.py" || exit 1
  # The suite as the product ships (LR.24): every built-in fix on together, which `suite` never runs (its tests turn
  # each fix on alone). Fails on a failure not in tests/production_defaults_expected.txt, the triage baseline.
  log="$STATE/suite-production.log"
  # The commit and tree it tests, so `rc tag` cuts only a commit both suites were green on (rc.py mark).
  rc_started=$("$PY" "$HERE/rc.py" snapshot --allow-dirty docker-compose.yml 2>/dev/null || true)
  workers=""; "$PY" -c "import xdist" 2>/dev/null && workers="-n ${SUITE_WORKERS:=$("$PY" "$HERE/memory_ready.py" --workers)}"
  PATH="$ROOT/.venv/bin:$PATH" ENV=development SANDBOX_MOST_PROCESSES="$(test_process_ceiling)" HARNESS_TEST_PRODUCTION_DEFAULTS=1 timeout 900 "$PY" -m pytest tests/ -q \
      --no-cov -p no:cacheprovider $workers > "$log" 2>&1 || true
  "$PY" "$HERE/rc.py" mark suite-production "$rc_started" "$log" --expected "$ROOT/tests/production_defaults_expected.txt" \
      --allow-dirty docker-compose.yml 2>/dev/null || true
  tail -1 "$log"
  new=$(grep -E "^(FAILED|ERROR) tests/" "$log" | sed -E 's/^(FAILED|ERROR) //; s/ - .*//' | sort -u \
        | grep -vxF -f <(grep -v '^#' "$ROOT/tests/production_defaults_expected.txt") || true)
  if [ -n "$new" ]; then echo "$new" | sed 's/^/NEW with production defaults: /'; exit 1; fi
  echo "production defaults: no failure beyond the $(grep -vc '^#' "$ROOT/tests/production_defaults_expected.txt") known"
  ;;
rc)
  # The release-candidate batch (launch plan L10): rc.py holds every rule; here only what needs the run store or `ready`.
  # The host imports the fit check from src/ (ENV=development: no secret is needed to measure a brief).
  case "${2:-}" in
    plan) shift; PYTHONPATH="$ROOT/src" ENV=development "$PY" "$HERE/rc.py" "$@" ;;
    status)
      shift; names=$(mktemp); st=0
      # The runs' names are in the run store, not in the scores.
      "${DB[@]}" "select run_id, run_name from runs where run_name like 'RC %'" > "$names" 2>/dev/null || true
      PYTHONPATH="$ROOT/src" ENV=development "$PY" "$HERE/rc.py" "$@" --names "$names" || st=$?
      rm -f "$names"; exit "$st" ;;
    tag)
      [ -n "${3:-}" ] || { echo "usage: loop.sh rc tag <name>" >&2; exit 2; }
      ready_line=$("$0" ready 2>/dev/null | tail -1 || true)
      # docker-compose.yml: the owner's uncommitted local database port (AGENTS.md); builds use a clean checkout.
      "$PY" "$HERE/rc.py" tag "$3" --ready "$ready_line" --allow-dirty docker-compose.yml ;;
    *) echo "usage: loop.sh rc plan|status|tag <name>" >&2; exit 2 ;;
  esac
  ;;
canary)
  # A cheap smoke after a deploy, not the release candidate: the fastest families one at a time through the gated
  # start (PIN_URL, PIN_MODEL_NAME, FRONTIER as for `bench`). Hours: run it in the background and read its output.
  shift; RC_DB_CONTAINER="$DB_C" "$PY" "$HERE/rc.py" canary "$@" ;;
freshness) "$PY" "$HERE/pack_freshness.py" ;;
lessons) shift; in_worker lessons.py "${@:-3}" ;;
backup)
  # The run database and the lessons, kept under data/backups/<date> (plan OP.3).
  # `backup --check` restores the newest into a scratch database and counts its runs:
  # a backup nobody has restored is a hope, not a backup.
  # What it keeps, for the coverage check (L10): the products and transcripts only when a key is declared and an
  # encrypted archive is held (evidence_backup.py, combined plan item 9); never written unencrypted.
  # Readable by this user alone: the dump holds password hashes and briefs.
  umask 077
  BACKUP_SET="database,lessons$("$PY" "$HERE/evidence_backup.py" covered 2>/dev/null || true)"
  if [ "${2:-}" = "--check" ]; then
    # Whether the delivered products and the transcripts are covered, with their size; WARN lines, never a failure.
    in_worker backup_coverage.py "backed_up=$BACKUP_SET" 2>/dev/null || echo "WARN backup: coverage not checked (the worker did not answer)"
    # One product (and its transcript) decrypted and unpacked into a scratch folder: a declared backup that does not
    # restore fails the check; with no key declared it says so and the coverage lines above warn.
    evidence_ok=1; "$PY" "$HERE/evidence_backup.py" check || evidence_ok=0
    dump=$(ls -1d data/backups/*/ 2>/dev/null | sort | tail -1)
    [ -n "$dump" ] && [ -f "$dump/langchain.dump" ] || { echo "no backup to check" >&2; exit 1; }
    scratch="restore_check_$(date +%s)"
    docker exec "$DB_C" psql -U postgres -qc "create database $scratch" >/dev/null
    docker exec -i "$DB_C" pg_restore -U postgres --no-owner -d "$scratch" < "$dump/langchain.dump" >/dev/null 2>&1
    restored=$(docker exec "$DB_C" psql -U postgres -d "$scratch" -tAc "select count(*) from runs" 2>/dev/null | tr -d '[:space:]')
    live=$("${DB[@]}" "select count(*) from runs" | tr -d '[:space:]')
    docker exec "$DB_C" psql -U postgres -qc "drop database $scratch" >/dev/null
    echo "restore check of $dump: ${restored:-0} run(s) restored, ${live:-?} in the live database"
    [ "${restored:-0}" -gt 0 ] && [ "$evidence_ok" = 1 ] || exit 1
    exit 0
  fi
  dir="data/backups/$(date +%F)"
  mkdir -p "$dir"
  # Custom format, compressed: the checkpoint tables dumped as plain SQL came to 15 GB.
  docker exec "$DB_C" pg_dump -U postgres -d langchain --no-owner -Fc > "$dir/langchain.dump.tmp" && mv "$dir/langchain.dump.tmp" "$dir/langchain.dump"
  docker cp $WORKER_C:/app/data/lessons.json "$dir/lessons.json" >/dev/null 2>&1 || true
  # Three days kept.
  ls -1d data/backups/*/ 2>/dev/null | sort | head -n -3 | xargs -r rm -rf
  echo "backup -> $dir ($(du -sh "$dir" | cut -f1))"
  # A copy off the disk the database lives on (LR.61): one disk lost both the database and its backups. Seven daily
  # copies and four weekly ones (Sundays) kept there.
  # With a key declared (BACKUP_KEY_FILE) that copy is encrypted (`langchain.dump.gpg`; `restore` reads it).
  if [ -n "${BACKUP_DIR:-}" ]; then
    copied=""
    if mkdir -p "$BACKUP_DIR/daily" "$BACKUP_DIR/weekly" 2>/dev/null; then
      if "$PY" "$HERE/evidence_backup.py" has-key; then
        "$PY" "$HERE/evidence_backup.py" seal "$dir" "$BACKUP_DIR/daily/$(basename "$dir")" >/dev/null && copied=encrypted
      else
        cp -r "$dir" "$BACKUP_DIR/daily/" && copied=plain
      fi
    fi
    if [ -n "$copied" ]; then
      [ "$(date +%u)" = 7 ] && cp -r "$BACKUP_DIR/daily/$(basename "$dir")" "$BACKUP_DIR/weekly/"
      # `|| true`: an empty folder (the first week) makes `ls` fail, and under pipefail that ended the backup there.
      { ls -1d "$BACKUP_DIR"/daily/*/ 2>/dev/null || true; } | sort | head -n -7 | xargs -r rm -rf
      { ls -1d "$BACKUP_DIR"/weekly/*/ 2>/dev/null || true; } | sort | head -n -4 | xargs -r rm -rf
      echo "backup copied ($copied) -> $BACKUP_DIR/daily/$(basename "$dir")"
    else
      echo "BACKUP COPY FAILED: $BACKUP_DIR is not writable; the backup stays only on the data disk" >&2
    fi
  fi
  # The delivered products and the transcripts, encrypted, or refused and said (evidence_backup.py). A failure here
  # is said and leaves the database's backup standing.
  "$PY" "$HERE/evidence_backup.py" backup || echo "EVIDENCE BACKUP INCOMPLETE: see the lines above; the next night tries again" >&2
  ;;
restore)
  # Into a database of its own, never over the live one (plan OP.3):
  #   loop.sh restore data/backups/<date> <new-database>
  # then point DATABASE_URL at it, or rename it over the live one by hand.
  src="${2:?usage: loop.sh restore <backup-dir> <new-database>}"; target="${3:?name a new database to restore into}"
  [ "$target" != "langchain" ] || { echo "not over the live database; name a new one" >&2; exit 1; }
  # An encrypted copy (from BACKUP_DIR, when a key is declared) is decrypted on the way in, never to a file.
  if [ ! -f "$src/langchain.dump" ] && [ -f "$src/langchain.dump.gpg" ]; then
    docker exec "$DB_C" psql -U postgres -qc "create database $target" && \
      "$PY" "$HERE/evidence_backup.py" decrypt "$src/langchain.dump.gpg" | docker exec -i "$DB_C" pg_restore -U postgres --no-owner -d "$target" >/dev/null && \
      echo "restored $src (decrypted) into database $target"
    exit $?
  fi
  docker exec "$DB_C" psql -U postgres -qc "create database $target" && \
    docker exec -i "$DB_C" pg_restore -U postgres --no-owner -d "$target" < "$src/langchain.dump" >/dev/null && \
    echo "restored $src into database $target"
  ;;
nightly)
  # The model server's logs first (LR.3, owner 2026-11-14: clear them myself): LM Studio's server logs grew to 89 GB in
  # two days and filled the disk the database lives on. Logs only - never its models or settings - older than
  # LMSTUDIO_LOG_DAYS (default 2) days, and any single log over 2 GB.
  logs="${LMSTUDIO_SERVER_LOGS:-$HOME/.lmstudio/server-logs}"
  if [ -d "$logs" ]; then
    freed=$(find "$logs" -type f -name '*.log' \( -mtime +"${LMSTUDIO_LOG_DAYS:-2}" -o -size +2G \) -print -delete | wc -l)
    echo "$(jst '+%F %H:%M JST') nightly: removed $freed model-server log file(s) from $logs" | tee -a "$STATE/nightly.log"
  fi
  # Docker's build cache not used for a week (LF.1803): Docker Desktop's own disk reached 99% and Redis could not
  # write; 129 GB of it was build cache. Only cache unused for BUILD_CACHE_KEEP_HOURS (default 168; 0 = never) goes:
  # recent layers keep the next build fast, and nothing else - images, containers, volumes - is touched.
  if [ "${BUILD_CACHE_KEEP_HOURS:-168}" != 0 ]; then
    pruned=$(timeout 600 docker builder prune -f --filter "until=${BUILD_CACHE_KEEP_HOURS:-168}h" 2>&1 | tail -1 || true)
    echo "$(jst '+%F %H:%M JST') nightly: build cache unused for ${BUILD_CACHE_KEEP_HOURS:-168} h removed (${pruned:-nothing said})" | tee -a "$STATE/nightly.log"
  fi
  "$PY" "$HERE/disk_ready.py" | tee -a "$STATE/nightly.log" || true
  # The backup next, live run or not: it reads the database and touches nothing else; then the restore check, which
  # nothing ran (LR.61: a backup never restored is a hope).
  "$0" backup | tee -a "$STATE/nightly.log"
  "$0" backup --check 2>&1 | grep -E "restore check|no backup|BACKUP SET|backup: " | sed "s/^/$(jst '+%F %H:%M JST') nightly restore check: /" | tee -a "$STATE/nightly.log" || true
  # Old runs' checkpoints and workspaces (LR.60): reported every night; removed only when RETENTION_DAYS is set, since
  # a workspace is the evidence a run's review reads and a removal cannot be undone.
  if [ -n "${RETENTION_DAYS:-}" ]; then keep="--delete"; else keep=""; fi
  for what in checkpoints workspaces; do
    docker compose exec -T worker python -m app.server.manage "$what" --older-than-days "${RETENTION_DAYS:-30}" $keep 2>&1 \
      | tail -2 | sed "s/^/$(jst '+%F %H:%M JST') nightly $what: /" | tee -a "$STATE/nightly.log" || true
  done
  # Not beside two live runs: scaffolding the packs competes for their memory and CPU. Beside one it runs - it uses a
  # scratch workspace and no model - since skipping whenever any run was live skipped 15 of 18 nights (HR2.O.3).
  live=$("${DB[@]}" "select count(*) from runs where status in ('running','queued','pending')")
  if [ "${live:-2}" -ge "${NIGHTLY_SKIP_AT:-2}" ]; then echo "$(jst '+%F %H:%M JST') nightly skipped: $live runs are live" | tee -a "$STATE/nightly.log"; exit 0; fi
  log="$STATE/nightly-$(date +%F).log"
  # In a throwaway container of the worker image (HR2.SS.5): exec'd into the live worker, a deploy that recreated it
  # killed the check mid-way with no summary (11-08 09:4x).
  { echo "== $(jst)"; docker compose run --rm -T --no-deps worker python - < "$HERE/verify_packs.py"; "$PY" "$HERE/pack_freshness.py"; } > "$log" 2>&1 || true
  echo "$(jst '+%F %H:%M JST') nightly: $(grep -E 'packs scaffolded' "$log" | tail -1); $(tail -1 "$log") -> $log" | tee -a "$STATE/nightly.log"
  ;;
suite)
  "$PY" "$HERE/memory_ready.py" || exit 1
  log="$STATE/suite.log"
  # Across workers when pytest-xdist is installed (owner, 2026-10-20: testing
  # efficient): measured, the whole suite in 64 s on 12 workers against 290 s
  # on one, with the same result - every fix waited on it before its deploy.
  workers=""
  "$PY" -c "import xdist" 2>/dev/null && workers="-n ${SUITE_WORKERS:=$("$PY" "$HERE/memory_ready.py" --workers)}"
  echo "suite -> $log (${workers:+about 1 minute on ${SUITE_WORKERS:-12} workers}${workers:-about 5 minutes})"
  # The commit and tree it tests, so `rc tag` cuts only a commit both suites were green on (rc.py mark).
  rc_started=$("$PY" "$HERE/rc.py" snapshot --allow-dirty docker-compose.yml 2>/dev/null || true)
  ui_failed=""
  # The venv on PATH: tests marked for a bare `python` (the in-container
  # sandbox resolves it with shutil.which) were skipped without it, and one
  # went stale unseen.
  PATH="$ROOT/.venv/bin:$PATH" ENV=development SANDBOX_MOST_PROCESSES="$(test_process_ceiling)" timeout 900 "$PY" -m pytest tests/ -q --no-cov -p no:cacheprovider \
      $workers -o console_output_style=count > "$log" 2>&1 || true
  grep -E "^(FAILED|ERROR) tests/" "$log" | head -20 || true
  tail -1 "$log"
  # The UI's type check as well (LR.24): the image build runs `tsc -b` and fails on a type error a fixture left behind,
  # which no test of the server sees - a deploy failed on one after a green suite.
  if command -v npx >/dev/null 2>&1 && [ -d "$ROOT/langchain-ui/node_modules" ]; then
    if (cd "$ROOT/langchain-ui" && timeout 300 npx tsc -b > "$STATE/ui-types.log" 2>&1); then echo "UI types: ok"
    else ui_failed=1; echo "FAILED UI types: $(grep -c 'error TS' "$STATE/ui-types.log") error(s), see $STATE/ui-types.log"; fi
  fi
  # Every other failure once more, alone and in order (plan CH.3): the known
  # flaky tests fail only beside others in the parallel run. Reported apart, so
  # a flaky test is never mistaken for a fix's breakage, nor the other way round.
  # `|| true`: a green suite has nothing to collect, and under pipefail the empty grep would end the script with 1.
  again=$(grep -E "^(FAILED|ERROR) tests/" "$log" | sed -E 's/^(FAILED|ERROR) //; s/ - .*//' | sort -u || true)
  if [ -n "$again" ]; then
    PATH="$ROOT/.venv/bin:$PATH" ENV=development SANDBOX_MOST_PROCESSES="$(test_process_ceiling)" timeout 600 "$PY" -m pytest -q --no-cov -p no:cacheprovider $again > "$STATE/suite-again.log" 2>&1 || true
    still=$(grep -E "^(FAILED|ERROR) tests/" "$STATE/suite-again.log" | sed -E 's/^(FAILED|ERROR) //; s/ - .*//' | sort -u || true)
    for t in $again; do
      if echo "$still" | grep -qxF "$t"; then echo "FAILED alone too: $t"; else echo "flaky (passed alone): $t"; fi
    done
  fi
  "$PY" "$HERE/rc.py" mark suite "$rc_started" "$log" --again "$STATE/suite-again.log" ${ui_failed:+--ui-failed} \
      --allow-dirty docker-compose.yml 2>/dev/null || true
  ;;

*) sed -n '2,/^set -euo/p' "$0" | sed '$d'; exit 2 ;;
esac
exit $?
}
