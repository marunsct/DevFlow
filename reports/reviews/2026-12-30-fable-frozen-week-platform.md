# Fable review of the frozen week: platform, operations and agnosticism

2026-12-30, angle 6 of 6. Week reviewed: 12-23 08:55 to 12-30 about 07:00 JST. All times JST unless marked UTC.
Read-only review; nothing was started, stopped, scored or changed.

## 1. The findings in short

1. **One sentence in a free-text field cost more hidden score than any language did.** 37 of 300 small runs (12%)
   missed a stack pack that exists for them, because the stack decision wrote its "no framework" answer as a sentence
   ("None — pure standard-library Python module (the brief mandates ...)") and the pack matcher reads that field word
   by word. Those runs went to the custom setup. In the families that ran both ways, the custom setup scored
   281/326 hidden tests (86%) and the pack 496/503 (99%); 7 of 37 runs lost a hidden test against 2 of 55
   (Fisher exact p = 0.03). Reproduced with the real matcher (section 5.3).
2. **No language is systematically worse on a pack.** C#, Go, Java, PHP, Ruby and Rust scored 495/495 hidden tests
   in 55 runs. Python and JavaScript/TypeScript both scored 96%, and their losses are in the no-pack runs and in
   product logic, not in the language. What differs by stack is time (the same brief: 100 active minutes in Python,
   249 in Ruby) and false alarms (Java: 4 of 16 runs).
3. **The Docker VM, not the host, was the memory limit, and the harness does not look at it.** With no run live at
   07:04 on 12-30 the VM had 1.15 GB available of 10 GB and its 4 GB swap was full. The worker's idle pool holds
   about 3 GB and other projects' 21 containers hold 1.9 GB. Every protection that worked this week (start gate at
   12 GB host / 1.5 GB VM, the guard's pauses, the samplers) is a shell script in a session scratch folder.
4. **The watchdog built for this (LF.2353) is not installed.** `systemctl --user status devflow-watchdog.timer`
   says the unit does not exist; `data/loop/alerts.log` does not exist. It would not have seen the VM anyway: it
   reads the host's memory only.
5. **Scoring runs model-written products inside the worker, unsealed, with the worker's whole environment.** The
   agents' commands were moved to sealed containers (U2); the scorer and the mutation step were not. That is the
   root of item 65 (the scorer's PATH put the harness's own `gunicorn` first), of the memory kills that came "with a
   scoring running" (item 26), and it hands every scored product the names and values of the worker's secrets.
6. **The nightly job holds the database for about 53 minutes**, not 40: a 34-minute dump of 24 GB (99% of it
   checkpoint tables), then an 18-minute full restore of the same dump into a scratch database in the same VM.
   Item 64's `ALTER TABLE` on a read path is confirmed in code, and `plugin_store.py` has the same shape.
7. **The replay's network (item 46) is one missing line.** The egress proxy logged `refused: nodejs.org:443 is not
   on the list` at 05:09 and 05:22 on 12-30, the minutes of the guestbook-app false alarm. The list already holds
   `go.dev` and `static.rust-lang.org`; the Node runtime's own host is not on it.
8. **The "frozen" week ran on six harness versions.** Only 164 of 317 scored runs (52%) started on cba9b18e; 29 are
   marked `mixed_versions`. Any on/off comparison has to be made within a version or say that it is not.
9. **The stack-token ratchet has not moved.** 1,464 lines in 113 core files name a stack's tools, against a baseline
   of 1,465 written on 12-12. Most are data tables in the wrong place; a few are real behaviour that only some
   languages get (section 6).

## 2. Method and limits

- Results: every `data/bench/run-*.json` with `started_at` on or after 2026-12-22T23:55Z (317 records: 300 small,
  17 medium), joined to `data/kpi/ledger.csv`, to the `runs` table (320 rows in the window) and to each workspace's
  `.harness/stack-pack.json` read in the worker.
- Infrastructure: `ram-samples.csv` (6,753 samples, 12-27 22:26 to 12-30 07:01), `ram-events.log`,
  `vm-containers.csv`, `vm-worker-top.log`, the operator's scripts in the scratch folder, the database's and the
  egress proxy's container logs (60 h), cgroup counters and `docker stats` read at 07:04 on 12-30, and the source.
- **Limit: the worker's log before 18:45 on 12-29 is gone.** The 18:47 deploy recreated the container and Docker's
  log went with it. Item 59's "370 timeouts in 3 h" could not be re-read; what I say about its cause is from code
  and is marked unverified.
- **Limit: no memory samples before 12-27 22:26.** The kills of 12-24 to 12-27 are taken from plan items 26 and 44.
- I ran two read-only programs from the repo: `tests/test_stack_tokens_outside_stacks_only_fall.py` without its
  write flag (it prints a count), and `app.stacks._pack_that_fits` on five strings. Neither writes anything.
- Honesty counts below are the scorer's flags (`silent_loss`, `false_acceptance`, `false_alarm`); their causes belong
  to the honesty angle.

## 3. The week as a platform

| | |
|---|---|
| Scored runs | 317: 285 completed, 32 failed |
| Hours | 994 wall, 937 active, 50 paused, 55 lost between a worker's death and the resume (31 runs) |
| Resumes | 86 resumes over 64 runs |
| Starts a day | 73 on 12-23 (ten slots), 50, 54, 36, 30, 30 (six slots from 12-27), 44 |
| Harness version at start | cba9b18e 164, c25e5891 69, 57de4b64 30, 30c00827 30, 1c95d483 18, b8430861 6 |
| Marked `mixed_versions` | 29 of 317 |

Runs the platform itself decided (small runs only; the medium lane is angle 3):

| Cause | Runs | Outcome |
|---|---|---|
| Worker lost to VM memory (items 26, 44) | notes-api-php 6e804f5b, notes-api-ruby 57abaeea, league-api 0a8b4a35, expenses-api 6c0de5c6 | three products at 9/9 recorded failed; one killed before its routes existed, scored 0/10 as a rig miss |
| No-pack setup ran in the wrong image | notes-api 652113cd | 0/9, failed (honest) |
| Sealed container gave no exit status at a time limit (item 25) | web-todo d6e96c2f | 1/10, failed (honest) |
| Image refused by the model server (item 32) | fullstack-bookmarks-py 1b5fc47f | 8/8, recorded failed |
| Pool stopped growing, then no checkpoint (items 59, 60) | tasks-api-change f32580a8 | never built |
| Replay could not reach the runtime's headers (item 46) | guestbook-app da21a6f8 | 9/9 4/4, false alarm |
| Scorer's PATH (item 65) | notes-api-falcon ef55604e | 0/9, false acceptance |

That is 10 of 300 small runs (3.3%) whose result the platform, not the product, decided. Four paused runs from
12-25 are still `paused` in the database, and one row from 12-23 is still `created` (a start that never dispatched).

## 4. Infrastructure

### 4.1 Memory: the VM is the limit

What the samples show (12-27 22:26 to 12-30 07:01, one sample every 30 s):

| | min | 1st percentile | median | 95th percentile |
|---|---|---|---|---|
| Host available | 9.8 GB | 22.7 GB | 60.4 GB | 63.3 GB |
| Docker VM available (of 10 GB) | 0.78 GB | 2.3 GB | 3.9 GB | 5.2 GB |
| Model server resident | | 22.9 GB | 32.3 GB | 81.3 GB |

- **The VM never has more than about 6 GB free, with or without runs.** At 07:04 on 12-30, no run live:
  our seven service containers 5.1 GB (the worker about 3 GB of it), one sandbox 0.6 GB, 21 containers of other
  projects 1.9 GB; `MemAvailable` 1.15 GB; swap 192 kB free of 4 GB. The worker's ten pool processes sat at 0.2 to
  0.57 GB each, 12 hours old, doing nothing. Item 26 measured the same on 12-25: the pool keeps each process's peak
  heap, and `--max-tasks-per-child=50` never recycles one at our run counts.
- **The worker was above 3 GB in 25% of the 49,933 container samples** and above 4 GB in 1.4%; its peak was 5.46 GB
  (12-28 06:08). Its cgroup limit is 8 GB, so the VM runs out first: `memory.events` showed `max 0` at each kill
  (item 44) and shows `oom_kill 0` since the 18:47 restart.
- **The 03:22 dip on 12-30 (784 MB).** The 5-second container samples show the worker flat at 3.07 GB and the
  database at 0.31 GB through it. What moved was the sandboxes: from 4 containers at 0.3 GB (03:22:04) to 5 at
  1.95 GB (03:22:32). The sampler lists only `langchain-*` and `sandbox-*` containers, so the two scorings' child
  processes are inside the worker's figure and the `pg_dump` inside the database's; neither grew. The sum of what was
  sampled was 6.4 GB of 10 GB when the VM read 784 MB: about 2.8 GB was held by things the sampler does not list
  (other projects' containers, the kernel's cache while a 12 GB dump streamed through). So the dip was five sandboxes
  bursting at once on top of a VM that was already full, not one runaway process. Unverified beyond that: nothing
  sampled the other projects' containers.
- **The host's four "critical" readings on 12-29 were single samples.** Each lasted one 30-second sample (14:43,
  15:51, 16:13, 16:21) and the next read 18 to 34 GB. They follow the model server's restart at 10:27: its resident
  size went from a median of 32 GB (12-27, 12-28) to 68 GB (12-29) and 77 GB (12-30), swinging by 20 to 30 GB inside
  a minute. The guard paused three runs on them (and tried a fourth twice). Pausing a run inside the VM frees no host
  memory; whether it lowers the model server's use is unverified. A guard that needs two samples in a row would have
  paused none of the four.
- **The cost of the fix that worked.** Going from ten runs to six (owner, 12-27) ended the kills: none since.
  It also took starts from 73 a day to 30.

What the harness itself knows of this: nothing. `loop.sh ready` and `loop.sh start` check the disk and the model.
The start API checks `MAX_CONCURRENT_RUNS`. `scripts/loop/memory_ready.py` gates the test suite only. The 12 GB /
1.5 GB start gate is in `arm-refill.sh`, the pause in `ram-guard.sh`, both in a scratch folder that a reboot clears
(the samples start 34 minutes after the 21:52 reboot of 12-27 for that reason). `ram-guard.sh` also finds the model
server with `pgrep -f citron`: an engine's name, in the operator's script, not in the harness.

### 4.2 The worker pool that stopped growing (item 59)

Confirmed from code, not from logs:

- A new pool process is given 120 s to report up (`worker_proc_alive_timeout`, `src/app/server/tasks.py:74`).
  370 timeouts in 3 h is about 123 an hour, which is what four to five missing processes each timing out every
  two minutes gives. So the processes were not slow; each hung for the whole 120 s.
- Before it reports up, each new process runs `_init_worker_process` (`tasks.py:522`): `RunStore.shared()`, then
  `WorkflowRunner`, whose `build_checkpointer` (`src/app/graph/checkpointing.py:196-256`) takes
  `pg_advisory_lock` on the schema key **with no timeout** and runs `PostgresSaver.setup()`.
- The parent process runs application threads for its whole life: the product-preview loop, the event-history
  sweep, the orphan sweep every minute and its helper `_within` (`tasks.py:357`), which abandons a pass that takes
  too long and leaves its thread running.
- The first ten processes are forked before those threads start. The first replacement was needed at 12:05 on 12-29
  (38 h into that worker's life) and every fork from then on hung. A restart cured it.

Two causes fit all of that; I could not tell them apart because the log is gone:

1. **A lock held in the parent at fork.** A thread stuck inside a locked section (a sweep pass abandoned by
   `_within` while it holds `RunStore._shared_lock` or a pool's lock) leaves that lock locked in every child forked
   afterwards. The child blocks on it in `RunStore.shared()`.
2. **The schema advisory lock held by another session.** `plugin_store._ensure_schema` takes the same key inside a
   transaction and then runs two `ALTER TABLE`s. If that `ALTER` waits behind any session idle in a transaction that
   once read the table, it holds the advisory lock while it waits, and every new pool process queues behind it
   forever. The database has no `lock_timeout`, no `idle_in_transaction_session_timeout` and `log_lock_waits` off, so
   such a wait is silent and endless.

Ruled out: the database running out of connections. `max_connections` is 300 and the database's log has no
"too many clients" line on 12-29.

One dependency matters for the fix order. Item 26 proposes recycling a pool process after its run. With forks
hanging, that turns a pool that stops growing into a pool that empties. Recycle only after item 59 is fixed or
at least detected.

### 4.3 The nightly backup (item 64)

- Confirmed: `_ensure_profiles_schema` (`src/app/server/model_profiles.py:66-69`) runs
  `ALTER TABLE model_profiles ADD COLUMN IF NOT EXISTS ...` and `CREATE INDEX IF NOT EXISTS` on every
  `list_profiles`, `remember` and `forget`. `list_profiles` is on the start path twice: `runs.py:151-153`
  (is this model address known) and `model_pin.py:541-546` (a pinned run's saved profile). The database's log holds
  the two cancelled `ALTER TABLE model_profiles` statements at 03:21 on 12-30.
- The same shape, not yet hit: `src/app/server/plugin_store.py:60-71` takes the schema lock and runs two
  `ALTER TABLE`s every time a store is built. `run_store.py:278-304` shows the right pattern already in the repo:
  check `_schema_is_current` first, and `SET LOCAL lock_timeout` when a change is needed.
- **The window is longer than item 64 says.** The nightly log: dump written 03:34 (12.4 GB compressed), restore
  check 03:35 to 03:53, checkpoint clean-up to 04:03. The restore check loads the whole 12.4 GB dump into a scratch
  database in the same container every night, to count the rows of one table. That is 18 minutes of heavy writes in
  the VM that is the memory limit, while runs are live, and the database logs "checkpoints are occurring too
  frequently" 73 times in 60 h.
- **What makes it 12 GB.** The database is 24 GB: `checkpoint_writes` 11 GB, `checkpoint_blobs` 7.4 GB,
  `checkpoints` 6.5 GB, for 43,565 threads. `runs` is 7.5 MB. Checkpoints are kept 30 days; a finished, scored run's
  graph state is needed only to rewind it.
- Still true from the 12-22 review: the off-disk copy is written plain (`backup copied (plain)`), and the products
  and transcripts (18.4 GB and 18.6 GB) are not in the backup because no `BACKUP_KEY_FILE` is declared. Owner action.

### 4.4 A run with no checkpoint cannot resume (item 60)

Confirmed in `src/app/server/runner.py:1307-1352`: `resume_run` sets the row `running` and dispatches with
`resume=True` whatever the thread's state. With no checkpoint the graph gets no input and fails
(`EmptyInputError`). The same path serves orphan recovery, so any run killed in its first minute is lost the same
way. The run had also been "paused" twice by the guard at 15:53 and 16:15 while it was still queued (the pause timed
out, exit 124); whether that changed its state is unverified.

### 4.5 The release replay's network (item 46)

- `deploy/sandbox-egress/allowed-hosts.txt` lists the package registries and the hosts three toolchains fetch from
  (`go.dev`, `golang.org`, `static.rust-lang.org`, the Playwright hosts). `nodejs.org` is not there, and `node-gyp`
  fetches the runtime's headers from it when a native module has no prebuilt binary for the replay's Node.
  The proxy's log: `refused: nodejs.org:443 is not on the list`, 05:09 and 05:22 on 12-30.
- Why the product's own install worked in the build and not in the replay (a prebuilt binary found in one image and
  not the other) is unverified.
- The same log holds about 900 refused plain-HTTP requests in 60 h to certificate revocation hosts
  (`ocsp.digicert.com` 452, `crl3.digicert.com` 444). They look like a toolchain checking package signatures
  (NuGet does this). Whether each costs a wait is unverified; C# runs made 323 model calls and 316 tool calls a run
  against 128 and 110 for Python on the same brief, so it is worth one look at a C# run's install timings.
- The list is deployment data, and the hosts a language's native build needs are stack knowledge. They belong in
  the stack pack or the language table, with the proxy's list generated from them, so the next language does not
  repeat this.

### 4.6 Tools from the PATH, and scoring inside the worker (item 65)

- `loop.sh score` copies the hidden tests and `score.py` into the worker and runs
  `docker compose exec -T worker python score.py`. `score.py`'s `_run` (line 55-59) starts the product with the
  worker's environment, minus `VIRTUAL_ENV`. `loop.sh mutate` does the same with `mutate.py`.
- The worker's PATH starts with `/opt/venv/bin`, the harness's own environment. It holds `gunicorn`, `uvicorn`,
  `fastapi`, `starlette`, `pydantic`, `httpx`, `jwt` and `bcrypt`; it does not hold `flask` or `falcon`. So a start
  line that runs a tool by bare name gets the harness's copy. For a Falcon product that is a crash (item 65: the
  scoring logs show `/opt/venv/lib/python.../gunicorn/arbiter.py` in 17 tracebacks). For a FastAPI product whose own
  requirements were broken it would be a **pass the product did not earn**. I checked the week's start lines for
  that: 14 start with bare `python3` and all 14 use the standard library only, and every pack-written start line
  uses `.venv/bin/python`. So no score this week was inflated; the risk is latent and one-sided by framework.
- The product is itself at fault in item 65 (it prefers a `gunicorn` on the PATH over its own), and a stranger with
  a global `gunicorn` would hit it. Both things are true: the release should have caught the start line, and the
  scorer should not have a harness on its PATH.
- **Secrets.** The worker's environment has, among others, `ADMIN_PASSWORD`, `JWT_SECRET_KEY`, `DB_URL`,
  `ANTHROPIC_API_KEY`, the object-store keys and `DOCKER_HOST` (names only read; no value printed). Every scored
  product, a program a model wrote, starts with all of them. The 12-22 review's first finding was fixed for agent
  commands by U2; scoring and mutation still go around it.
- **Memory and processor.** The worker is held to 2 processors (`docker-compose.yml`, `cpus: "2"`) for ten pool
  processes, every language-service check (item 44: one `node -e` of about 330 MB per checked write, unbounded) and
  each scoring's builds (`rustc`, Playwright). Since 18:47 on 12-29 the cgroup was throttled in 22,501 of 201,923
  periods (11%), 46 minutes in all. Item 26's first three kills all came with a scoring running.

### 4.7 Smaller things

- **The worker's log dies with the container** (Docker's `local` driver, no copy kept). Every deploy erases the
  evidence of what the previous worker did. Item 59 is the example.
- `MCP server dev_pydantic_logfire could not be reached` was logged 99 times in 12 h: a configured server nothing
  answers for. Whether each attempt costs a wait is unverified.
- The run-state leftovers the week added: 4 runs `paused` since 12-25, 1 `created` since 12-23. Across all time the
  table holds 16 paused and 4 created rows. Nothing ages them out or lists them.

## 5. Results by language and stack

### 5.1 By language (300 small runs)

"Delivered" is the harness's status `completed`. Active minutes are from the KPI ledger.

| Language | Runs | All hidden tests | Hidden tests | Quality tests | Delivered | Silent loss | False acceptance | False alarm | Median active min | 90th |
|---|---|---|---|---|---|---|---|---|---|---|
| Python | 156 | 146 | 1444/1503 (96%) | 893/932 | 149 | 8 | 5 | 6 | 125 | 256 |
| JavaScript / TypeScript | 82 | 75 | 734/763 (96%) | 464/481 | 76 | 9 | 5 | 4 | 148 | 282 |
| Java | 16 | 16 | 144/144 | 135/136 | 16 | 1 | 0 | 4 | 202 | 263 |
| C# | 8 | 8 | 72/72 | 64/64 | 8 | 0 | 0 | 0 | 160 | 204 |
| Go | 8 | 8 | 72/72 | 64/64 | 8 | 0 | 0 | 0 | 111 | 217 |
| Rust | 8 | 8 | 72/72 | 64/64 | 8 | 0 | 0 | 0 | 202 | 265 |
| PHP | 8 | 8 | 72/72 | 64/64 | 7 | 0 | 0 | 0 | 130 | 291 |
| Ruby | 7 | 7 | 63/63 | 56/56 | 6 | 0 | 0 | 0 | 249 | 262 |
| Python service + JS page | 7 | 7 | 56/56 | 49/49 | 5 | 0 | 0 | 0 | 154 | 260 |

Read with care: the six languages at 100% each ran one brief (notes-api, 9 hidden tests), a brief on which Python
with a pack also scored 63/63. They show the packs work; they do not show those languages are safer than Python.
Python and JavaScript carry all the harder briefs.

By kind of product: browser app 214/232 (92%, 24 runs), library 264/280 (94%, 32), service 1510/1547 (98%, 160),
page with its service 249/255 (98%, 29), command line 492/503 (98%, 55).

### 5.2 One brief, eleven stacks (notes-api, 9 hidden tests, 7 or 8 runs each)

| Stack | Hidden | False alarm | Active min | First pass | Second pass | Model calls | Defects raised | Fix stages | Test rounds | Input tokens |
|---|---|---|---|---|---|---|---|---|---|---|
| Python (pack) | 63/72 * | 0 | 100 | 54 | 40 | 128 | 4 | 6 | 6.5 | 4.8 M |
| JavaScript | 63/63 | 1 | 102 | 58 | 37 | 177 | 3 | 4 | 6 | 8.9 M |
| Go | 72/72 | 0 | 111 | 50 | 63 | 190 | 4.5 | 6.5 | 5.5 | 7.0 M |
| PHP | 72/72 | 0 | 130 | 61 | 63 | 231 | 3 | 4 | 6 | 11.6 M |
| TypeScript, Hono | 63/63 | 0 | 144 | 59 | 44 | 179 | 2 | 3 | 4 | 6.7 M |
| C# | 72/72 | 0 | 160 | 56 | 72 | 323 | 6.5 | 7 | 7.5 | 17.0 M |
| Java | 72/72 | 4 | 185 | 87 | 79 | 272 | 2.5 | 3 | 6 | 12.6 M |
| Rust | 72/72 | 0 | 202 | 67 | 99 | 246 | 4 | 5 | 9.5 | 12.8 M |
| Python, Falcon (no pack) | 63/72 ** | 2 | 214 | 68 | 109 | 262 | 9.5 | 8 | 12.5 | 13.5 M |
| Java, newer framework line | 72/72 | 0 | 223 | 88 | 75 | 287 | 2 | 3.5 | 4.5 | 13.5 M |
| Ruby | 63/63 | 0 | 249 | 90 | 158 | 343 | 9 | 14 | 11 | 16.2 M |

Medians per run. \* one run of eight went to the custom setup and scored 0/9 (section 5.3); the seven on a pack
scored 63/63. \*\* one run scored 0/9 on the scorer's PATH (item 65).

- **Hidden score does not depend on the stack. Time does, by 2.5 times.** The first pass varies little (50 to 90
  minutes). The second pass (fixing) is 37 to 44 minutes for Python, JavaScript and Hono, and 99 to 158 for Rust,
  Falcon and Ruby.
- **Ruby** raises 9 defects a run against 3 to 4, and spends 34 minutes a run on fixes from test rounds and 32 on
  fixes from the acceptance suite; Python spends 6 and under 2. 23 minutes a run end "left open".
- **Falcon**, the one true no-pack stack, behaves like Ruby (9.5 defects, 12.5 test rounds) and has 2 false alarms
  and 1 false acceptance in 8 runs.
- **Java's false alarms are the pack's own pin.** Two of the four (and the 12-22 run before them) are the scaffold's
  `tomcat-embed-core` 11.0.27 with a critical advisory whose fix is one property (item 27). Every Java run starts
  with it. The other two are items 51 and 56.
- **C#** makes the most calls (323 model, 316 tool) and reads the most (17 M input tokens) for an ordinary result.

### 5.3 The pack that was there and was not chosen

The route each run took, from `.harness/stack-pack.json`:

| Route | Runs | All hidden tests | Hidden tests | Silent loss | False acceptance | False alarm |
|---|---|---|---|---|---|---|
| A stack pack | 241 | 232 | 2182/2216 (98%) | 14 | 6 | 11 |
| Custom setup (`proven-setup`) | 45 | 37 | 344/398 (86%) | 4 | 4 | 3 |
| Brownfield (starts from a product) | 14 | 14 | 203/203 | 0 | 0 | 0 |

Only 8 of the 45 custom-setup runs asked for a framework no pack covers (Falcon). The other 37 are families that
have a pack and reached it in other runs of the same week:

| Family | On a pack | Custom setup |
|---|---|---|
| textkit-lib | 1 run, 8/8 | 7 runs, 56/56 |
| isbn-lib | 2, 18/18 | 6, 54/54 |
| numerals-lib | 2, 16/16 | 6, 39/48 (one 0/8, one 7/8 false acceptance) |
| openhours-lib | 5, 50/50 | 3, 23/30 (one 3/10 false acceptance) |
| tipsplit-page | 4, 36/36 | 4, 27/36 (one rig miss, over budget) |
| league-api | 4, 34/36 | 3, 25/27 |
| roombook-api | 5, 50/50 | 3, 30/30 (one false alarm; median 286 active minutes against 118) |
| notes-api | 7, 63/63 | 1, 0/9 |
| web-todo | 7, 70/70 | 1, 1/10 |
| hours-cli, guestbook-app, fullstack-bookmarks | 17 | 3, all full marks |

Same families, both routes: custom setup 281/326 (86%), 7 of 37 runs short of full marks; pack 496/503 (99%), 2 of
55. Fisher exact p = 0.03. Python libraries are the worst hit: 22 of 32 library runs missed the `python-library`
pack.

**Why.** The stack decision each of those runs recorded (transcript, `"point": "stack"`):

- `Python / None — pure standard-library Python module (the brief mandates standard library only, so no framework is chosen or possible)`
- `Python 3 / None - Python 3 standard library only; the four helpers are built from str methods and re`
- `JavaScript (ES2020, no build step) / None — a single self-contained HTML file with an inline <script>; no framework, no bundler, no manifest`
- `Python 3 / Python standard library http.server (ThreadingHTTPServer) with a small hand-rolled JSON router - no third-party web framework`
- `JavaScript / Node.js built-in node:http (no HTTP framework; thin hand-rolled router, ESM modules)`

`_framework_fits` (`src/app/stacks/__init__.py:875-907`) splits the framework field into words and accepts "no
framework" only when every word is on a list of languages, runtimes and filler. Words such as "helpers",
"mandates", "importable" and "router" are not on it, so no pack fits. I ran the real function on a library stack:
the three week phrasings return no pack; `None` and `None (standard library)` return `python-library`.
`_without_the_standard_library_s_parts` was an earlier patch for one phrasing of the same fault.

Not every custom-setup loss is caused by the route (the openhours 3/10 is a product logic error, item 38). Two
are caused by it outright: notes-api 0/9 (the setup's first commands ran in an image chosen by the executable
alone, `sandbox.py:1636-1643`, which knows Node, Python, Rust and Go only) and the web-todo 1/10. And the custom
setup gives the product no scaffold, no packaged start line and no CI file, which is where item 65's bare
`gunicorn` came from.

## 6. Agnosticism: what the source names

The repo's own counter (`tests/test_stack_tokens_outside_stacks_only_fall.py`): **1,464 lines in 113 files** outside
`stacks/` and `plugins/` name a package manager, manifest, test runner or language. The baseline was 1,465 on 12-12
and has not been lowered since. The largest: `tools/sandbox.py` 249, `analysis/integration_checks.py` 154,
`acceptance/suite.py` 74, `analysis/manifests.py` 57, `analysis/resolved_packages.py` 56.

I read the hits in `tools/sandbox.py`, `graph/`, `acceptance/` (start, smoke, round-trip), `agents/` and `models/`,
about 300 lines. Judged by what each does:

| Where | What it does | Judgement |
|---|---|---|
| `stacks/__init__.py:875` `_framework_fits` | Decides "no framework" from a word list | **Fault** (section 5.3). Not a named stack, but the one place this week where the stack layer's own reading cost score. |
| `tools/sandbox.py:1636-1643` `_CONFIGURED_IMAGES` | With no pack record yet, picks the container image from the executable; rows for Node, Python, Rust, Go | **Violation in effect.** Java, C#, PHP and Ruby have no row; the no-pack path is shaped for two languages. Caused the notes-api 0/9. Belongs in the language table. |
| `tools/sandbox.py:381` `_the_ecosystem_of` | `"python"` for a pip command, else `"node"` | **Violation.** A two-language world in core; any other manager's refusal is explained in Node's words. |
| `tools/sandbox.py:497-568` role allowlists | Which executables each role may run; lists name Python, Node, Go and Rust tools | **Violation in effect** for a no-pack stack in another language (a role is refused its own toolchain). With a pack the pack's commands are allowed. Move to the language table. |
| `tools/sandbox.py:84-125, 200-211, 607-680, 745-760, 1941-2043` | Install grammars, eval flags, timeout factors, language and framework aliases | Legitimate data, wrong place. Twelve or more managers covered evenly. Move behind the stack layer when touched; no behaviour to fix. |
| `graph/unit_test_skip_marks.py:62-67` | Sets one failing unit test aside at release; rows for Java, Python, JavaScript/TypeScript only | **Uneven.** Go, Rust, C#, PHP and Ruby get no row, so a red unit test in a mixed file cannot be set aside there. It is part of LF.2338, on in every run this week. No loss traced to it this week. The marker belongs in the pack (`skip_marker`). |
| `acceptance/foundation_smoke.py:524`, `round_trip_probe.py:465` `RUNNERS = {"playwright", "pytest"}` | The harness's own probes exist for two acceptance runners | Legitimate today: every pack's acceptance suite uses one of the two. A pack with a third runner would silently get no probes; make that a pack-conformance check. |
| `acceptance/start_output.py:45-56` | Guesses a start command from a file name: five Python rows, one Rust, one Node | **Uneven**, low use (a pack writes the start line). The table belongs in the language table. |
| `graph/workflow.py:5757, 5872` `pack.language == "python"` | Names the Python package for the scaffold | Mild violation: a pack field (`package_name_rule`) would remove the branch. |
| `graph/workflow.py:2945-2962`, `:4503` | A Python import pattern; reads `package.json` directly | Mild violations of the same kind. |
| `agents/brief_constraints.py:240-515` | The "no dependencies" constraint is checked through `package.json` and `node_modules`, and a Python package name | **Uneven.** A brief that forbids dependencies is enforced by manifest for Node and Python only. |
| `analysis/language_service.py` | Checks a written file with the TypeScript service or Python; no bound on how many run | Per-language by nature; the missing worker-wide bound is item 44's second catch. |
| `models/session_header.py:39` | Sends `X-Olla-Session-ID` to every self-hosted server unless set empty | **Violation of the 12-22 engine rule.** One balancer's header is the default. The default should be none, or what the server reports. |
| `models/balancer.py:46-61` | A list of readers of a balancer's endpoint report; one reader, named for one product | Acceptable form (a reader table), named for an engine. Keep, rename when touched. |
| `models/server_profile.py:176-200, 575` | Reads `/props`, then another server's model list, then the standard model list | Acceptable: a chain of "what does this server report". The message "did not answer its /props check" names one engine's route for every server; reword. |
| `models/speed_profile.py:128-137`, `window_probe.py:61` | Reads timing and window fields one engine reports; absent means unknown | Legitimate, data-driven. |
| `models/registry.py:49-61` | Tool-call and sampling profiles for two model families | Legitimate table; the diagnosis (`loop.sh diagnose`) is the general route and should win where both exist. |
| `observability/cost_tracker.py:114`, `models/fitness.py:89` | Provider labels; advice text naming two engines' flags | Harmless. |

So: the model layer mostly asks the server and falls back, as the owner's rule wants, with one engine-named default
to remove. The stack side is agnostic **where a pack exists** and Python-and-Node-shaped **where none does**, and
this week 12% of runs took that second path for no reason.

## 7. Operations: what is fragile, and what the harness should own

Fragile in `scripts/loop/` and the scripts around it:

1. **A start that is killed keeps its queue line.** `bench` calls `arms.py take` (the line is claimed), then
   `start`. There is no `trap`. The refill script wraps it in `timeout 600`; the signal kills the shell and
   `arms.py release` never runs (item 64: two lines, freed by hand). The claim carries no time and no process id, so
   nothing can tell a stale one from a live one. The retry loop then takes a *different* line, which unbalances the
   queue silently.
2. **A killed start can leave a run behind.** `start` makes the run (`POST /api/runs`), then starts it. Killed
   between the two, the row stays `created` (one from 12-23 is still there). Killed after the server answered 202
   but before `arms.py started`, the run lives and the queue never learns its id.
3. **No `curl` in `loop.sh` has a time limit.** `start`, `resume`, `cancel` and the token call wait for ever on an
   API that is waiting on a lock. The only limit is the caller's `timeout`, which causes 1 and 2.
4. **`ready` says ALL READY when the run cannot be taken.** It checks the disk and the model. It does not check
   that the worker has a free pool process (item 59), that the VM or the host has memory, or that the database
   answers a write. The worker's health check (`celery inspect ping`) passes on a pool that cannot grow.
5. **`start` runs the readiness check twice when it fails**, once for the verdict and once for the text.
6. **Scoring an old run overwrites its records** (the operator's own note); `score` has no guard.
7. **Everything that kept the week alive is in a session's scratch folder**: `ram-guard.sh`, `vm-sampler.sh`,
   `arm-refill.sh`, `free-slot-watch.sh`, `after-backup.sh`. A reboot clears the folder; a session loss stops them.
   The guard's thresholds, its engine name and its "pause the newest ARM run" rule are in no document and no test.
8. **The nightly job runs at a fixed hour whatever is live**, and its restore check is the heaviest thing the
   database does all day.

What the harness should own, in order of what it would have saved this week:

| The harness should | Instead of | Saved this week |
|---|---|---|
| Admit a run only when there is a free pool process and memory in the place its work runs, and say why not | `arm-refill.sh`'s gate; `ready` blind to both | the queued run of item 59; the 12-24/25 kill series |
| Pause or hold new work itself when memory is short, on two readings, and resume it | `ram-guard.sh` | 4 needless pauses; the gap after the reboot |
| Run the watchdog it already has, reading the VM as well as the host | not installed | alerts for every event in `ram-events.log` |
| Score and mutate in a sealed container with a clean PATH and no secrets | `docker compose exec worker python score.py` | item 65; kills during scoring; the secrets exposure |
| Hand out queue lines with a lease that expires, and give a started run its line in one call | `arms.py take` + `started` around a shell | the two stuck lines; the silent re-take |
| Keep its own worker log across a deploy | Docker's log | the evidence for item 59 |
| Take its backup without holding live work (and check it elsewhere) | a 53-minute window on the live database | item 64 |

## 8. What earlier reviews asked for, and what became of it

| Recommended | State on 12-30 | Did it help |
|---|---|---|
| 12-22: run agent commands in a container of their own | Built (U2), on in every run | Yes for agents. Scoring and mutation still run products in the worker (4.6). |
| 12-22: a host service outside any session (watchdog) | Built (LF.2353), **not installed** | No. Scratch scripts did the work. |
| 12-22: encrypted backup that includes the evidence | Built; no key declared, so the copy is plain and 37 GB of products and transcripts are not in it | No. Owner action still open. |
| 12-12: move stack knowledge behind the stack layer; ratchet | Ratchet built; count 1,465 to 1,464 in 18 days | No movement. |
| 12-12: a conformance kit per pack; add a new language and count the lines changed | Kit built (`pack_conformance.py`); the new-language count not done | Not measured. |
| 12-22: engine-agnostic capacity (LF.2332-2334) | Built and deployed | Yes: capacity is read from the server. One engine-named default remains (section 6). |

## 9. Recommendations, ranked

Ranked by expected effect on hidden score first, then verdict honesty, then time.

| # | Recommendation | Effect | Decision |
|---|---|---|---|
| 1 | Read "no framework" from how the field starts, not from a word list | Hidden score: 12% of runs back on their pack; 86% to about 99% on those runs | Build now |
| 2 | Score and mutate in a sealed container, clean PATH, no secrets | Honesty of the measure itself; removes a false-pass path; frees the worker | Build now |
| 3 | Admission by free pool process and by memory where the work runs; install the watchdog and make it read the VM | 3 to 4 runs a week not lost; no blind queueing | Build now |
| 4 | Schema changes off read paths; database lock and idle timeouts; lease on queue lines; time limits on `curl` | No start blocked by the backup; no stuck lines | Build now |
| 5 | A resume with no checkpoint starts from the brief | Every run killed in its first minute recovers | Build now |
| 6 | The hosts a language's native build fetches from, declared by the pack, generate the egress list | One false alarm this week; any native module | Build now |
| 7 | Find and fix the hanging fork (stack dump on a child that does not report up; no application threads in the pool's parent); only then recycle pool processes after a run | Pool keeps its size; about 3 GB of VM back | Diagnose now, recycle after |
| 8 | Backup: restore check off the live database; checkpoints of scored runs dropped sooner | 53-minute window to a few minutes; smaller VM spikes | Build now; retention is the owner's call |
| 9 | The no-pack path from the language table: image, allowed tools, start guess, skip marker, dependency check | Falcon-like stacks: fewer defects, fewer false verdicts | Measure behind a switch on the Falcon family |
| 10 | Pack pins checked against advisories nightly; a same-major fix applied at scaffold time | Java: 2 of 4 false alarms | Build now (item 27) |
| 11 | Ruby and Rust second pass: read why they raise 9 defects for 3 | Time: up to 100 minutes a run on those stacks | Hand to the time angle; measure first |
| 12 | Default session header: none unless declared or reported | Rule kept; no behaviour change on this server if declared | Build now, declare it in `.env` in the same change |
| 13 | A second reading before the memory guard pauses | 4 needless pauses | Part of 3 |
| 14 | Lower the stack-token baseline by moving `sandbox.py`'s tables | None on score | Drop as a goal of its own; do it inside 9 |

## What to build first

**1. "No framework" is read from the field's opening, in any language.**
- Evidence: 37 of 300 runs missed an existing pack; same families 86% hidden on the custom setup against 99% on the
  pack (7 of 37 short of full marks against 2 of 55, p = 0.03); 22 of 32 library runs. Decision texts and the
  reproduction are in section 5.3.
- General fix: in `_framework_fits`, a framework field that opens with a no-framework word ("none", "no
  framework", "n/a", "not applicable") followed by a separator or the end is no framework; what follows is
  explanation and is not read for names, except a framework the packs know by name. The same for a field that names
  only the language's standard library or the runtime's built-in server. Better still, the stack decision's schema
  gets a separate note field, so the framework field holds a name or nothing.
- Test that fails on the old code: `_pack_that_fits` on a library stack whose framework is each of the five
  recorded sentences returns the language's library, service or page pack; a field "None beyond Hono 4" still does
  not fit a no-framework pack.
- Expected effect: about 37 runs in 300 return to a pack; on this week's figures about 40 more hidden tests of 326
  on those runs, two fewer false acceptances, and roombook-like runs back from 286 to about 120 active minutes.

**2. Scoring and mutation run in a sealed container.**
- Evidence: item 65 (0/9, false acceptance, the harness's `gunicorn`); the worker's environment provides a web
  framework stack to any bare-named tool; secrets in the product's environment; item 26's kills with a scoring
  running; 11% of the worker's processor periods throttled.
- General fix: `score.py` and `mutate.py` start the product and the tests through the same sealed command container
  the agents use (the pack's image, or the language table's), with an environment built from nothing: PATH of the
  image, `PORT`, `DATA_DIR`, the rig's own variables. The hidden tests are mounted read-only for that container and
  never copied into the worker.
- Test that fails on the old code: a fixture product whose start line runs a tool by bare name that exists only in
  the scorer's own environment is scored as not starting; and a fixture product that prints its environment shows
  none of a list of secret names.
- Expected effect: the hidden score measures the product alone; one class of false acceptance and one of false
  pass closed; scoring no longer shares the worker's 8 GB and 2 processors with live runs.

**3. Admission and memory are the harness's, and the watchdog runs.**
- Evidence: about eight workers lost to VM memory on 12-24 to 12-27 (4 small runs' results, 2 to 3 medium); VM at
  1.15 GB with no run live; item 59's run queued unseen for hours; the watchdog not installed and host-only.
- General fix: one admission check used by the start API, by resume and by the boot sweep: a free pool process
  that answers, and memory available where commands run (read from the place itself, not configured), each with a
  floor an operator may declare. A refused start says which. The same reading, twice in a row under the floor, holds
  new stages and pauses the newest run. Install the watchdog units; add the VM's reading to them.
- Test that fails on the old code: with a pool whose free processes do not answer, a start is refused with the
  reason and no row is left `running`; with memory under the floor on two readings, the boot sweep resumes no run
  whose error says it was killed for memory.
- Expected effect: no run lost to memory at any slot count the machine can hold; no run queued unseen; the scratch
  guard retired.

**4. Nothing on a read path changes the schema; every wait has a limit; a queue line is a lease.**
- Evidence: item 64 (two cancelled `ALTER TABLE model_profiles` at 03:21; two stuck lines); the same shape in
  `plugin_store.py`; no `lock_timeout` or idle-transaction timeout in the database; no time limit on any `curl`.
- General fix: `model_profiles` and `plugin_store` check the catalogue first and change the schema only when it is
  behind, as `run_store` does, with a lock timeout. The harness's database role gets `lock_timeout` and
  `idle_in_transaction_session_timeout`. `arms.py take` writes a claim with a time and expires it; `bench` traps
  its exit and releases; every `curl` has `--max-time`.
- Test that fails on the old code: with another session holding a share lock on `model_profiles`, `list_profiles`
  returns within a second; a claim older than its lease is offered again by `take`.
- Expected effect: starts work through the backup; no hand-released lines; a lock wait is named, not hung on.

**5. A resume with no checkpoint starts the run from its brief.**
- Evidence: item 60; `runner.py:1307-1352` dispatches `resume=True` unconditionally; 86 resumes this week.
- General fix: before dispatch, read the thread's state; with none, dispatch as a start with the run's original
  input and say so in the transcript.
- Test that fails on the old code: a run row marked failed with no checkpoint resumes into its first stage rather
  than raising `EmptyInputError`.
- Expected effect: every run killed in its first minute recovers by itself.

**6. The hosts a language's native build needs come from the stack layer.**
- Evidence: the proxy's `refused: nodejs.org:443` at the minute of the guestbook-app false alarm; item 46 twice.
- General fix: each pack (or the language table) declares the hosts its toolchain fetches from when it builds from
  source; the egress list is generated from those plus the registries, with a test that keeps the two together (one
  exists for the registries). A refused host during a replay install is reported as the replay's fault, not the
  product's.
- Test that fails on the old code: the generated list holds the runtime host of every language whose pack declares
  a native build; a replay whose install failed on a refused host yields "replay could not install", not "not
  deliverable".
- Expected effect: this class of false alarm gone for every language at once.

**7. Name the hanging fork, then recycle.**
- Evidence: item 59; section 4.2. Cause unverified because the log is gone.
- General fix, in two steps. First: a new pool process arms a stack dump at half its start limit, so a hang prints
  the line it is on; the worker's log is also written to the data volume. The advisory lock in `build_checkpointer`
  gets a timeout. The sweeps and the preview loop move out of the pool's parent into a process of their own, so the
  parent holds no application lock at fork. Second, once forks are proven: recycle a pool process when its run ends.
- Test that fails on the old code: with the schema advisory lock held by another session, a new pool process
  reports up (or fails with the lock named) inside its limit.
- Expected effect: the pool keeps its size for the worker's whole life; then about 3 GB of the VM back when idle.

**8. The backup stops holding the live database.**
- Evidence: 03:00 to 03:53 nightly; 12.4 GB dump of a 24 GB database that is 99% checkpoints; the full restore check
  in the same VM; the 03:22 dip.
- General fix: the restore check runs against a scratch database outside the live one (a throwaway container on the
  host's disk), or restores the schema and the small tables and verifies the archive's table of contents for the
  rest. The nightly job waits for the memory floor of item 3. The retention of finished, scored runs' checkpoints is
  an operator setting; the owner decides its value.
- Test that fails on the old code: the check's restore names a database server other than the live one; the job
  skips with a reason when admission says no.
- Expected effect: the nightly window on the live database falls from 53 minutes to the dump alone, and to a few
  minutes if retention is shortened.
