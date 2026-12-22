# Agent instructions

This repo is a LangGraph / Deep Agents harness that builds software products
from a brief. It runs under a **standing, never-stopping improvement loop**:
1. Run a benchmark.
2. Audit the run.
3. Fix the harness in general.
4. Add tests.
5. Commit, push and deploy.
6. Run the next benchmark.

**Start at [docs/STATE.md](docs/STATE.md)** - the one mandatory read (plan MF.6):
what is live, what is off, the last three runs and the next action, in at most
150 lines. Rewrite it whenever any of those changes. The document map is
[docs/README.md](docs/README.md):

- [docs/PRODUCT.md](docs/PRODUCT.md) - the whole product: vision, architecture, how it works and is built.
- [docs/improvement-plan.md](docs/improvement-plan.md) - only what is being measured and what is to be built.
- [docs/HANDOVER.md](docs/HANDOVER.md) - the rules, commands and pitfalls for running, testing and deploying.
- [docs/owner-decisions.md](docs/owner-decisions.md) - owner decisions still in force (read before acting on any subject it lists).
- [docs/ARCHIVE.md](docs/ARCHIVE.md) - where old information is; nothing in `docs/archive/` is needed to operate.
- `reports/` - every report (audits, product reviews, research) as a dated Markdown file, never a cloud document.

Rules that are never optional (details and reasons in the handover):

- **The model is the owner's.** Run `scripts/loop/loop.sh ready` before every
  run. If it does not exit 0 with `ALL READY`, start nothing. Never load a
  model or change the owner's model or settings.
- **Fixes are technology-, framework- and product-agnostic.**
  - Also inference-engine-agnostic (owner 2026-12-22): no engine is named or special-cased; capacity comes from
    what the server reports or an operator-declared setting.
  - Stack-specific guidance goes only in `src/app/plugins/seed.py` or a stack
    pack.
  - No run ids in code, comments, prompts or tests.
  - Each new prompt rule gets a test banning the whole words task, tasks,
    to-do, todo, button, click and checkbox.
- **Every fix gets a test proven to fail on the old code.** Run the full suite
  with `scripts/loop/loop.sh suite`; it must be fully green (the three
  `tests/test_codebase_seeding_api.py` tests once excused as "needing S3" were
  a test bug, fixed 2026-11-10). Do not edit `src/` while it runs.
- **Measure/Fix (MF.4, owner 2026-10-21), from the run after gate run 3:** a
  Measure run is one frozen harness SHA with no deploys into it, two runs per
  family, scored by hidden tests only; a bug found is filed for the Fix batch,
  not deployed. A Fix batch that moves no hidden score or MF.3 KPI is parked.
  A mid-run deploy is allowed only under the 40-minute rule below and marks the
  run `mixed_versions`. Until then, and for gate run 3:
- **Since 2026-11-18 (owner, deep-review plan): frozen-version measuring.** Fixes
  ship in bundles at run boundaries; a deploy into a live run only for a bug that
  changes its outcome (it marks the run `mixed_versions`). The language sweep and
  the release-candidate count are paused until review items 1.7 and 1.8 are built
  (`docs/owner-decisions.md`). The rules below applied before that:
- **Deploy a verified fix into the live run** (owner instruction 2026-10-10;
  details in `docs/HANDOVER.md`).
  - In a run's first 40 minutes, a bug means: cancel, fix, deploy, restart.
  - Later: fix it in general, prove the test fails on the old code, run the
    suite, push, then `loop.sh deploy` mid-run and `loop.sh resumed`. Orphan
    recovery resumes the same run, so it is not held on a defect already fixed.
  - Only a major bug cancels a run after its first 40 minutes.
- **Keep the owner's features:**
  - dynamic agent-instruction injection;
  - the parallel/linear toggle;
  - the sprint summary;
  - work orders, templates and the Sprint Record.
- **Commit and push after every change:** `git push main harness-hardening-session`.
  The remote is named `main`.
- **`docs/logs.md` was removed by the owner on 2026-10-19.** Its review points are
  in the archived plan (`docs/ARCHIVE.md`). Do not recreate it in git.
- **Secrets:**
  - Never print `.env` values.
  - Never use the admin account; the loop uses the operator account in
    `docs/HANDOVER.md` (the "Operator login" section).
  - Never kill the owner's GPU or model processes.
- **Keep the documents true, in the same commit as the change:**
  - anything that changes what is live, running or next updates `docs/STATE.md`;
  - anything that changes how the product works or is built updates `docs/PRODUCT.md`;
  - a finished item leaves `docs/improvement-plan.md`.
- **Reports go in `reports/`** as dated Markdown files (`reports/<kind>/<date>-<slug>.md`), committed with the work.
  Never create a report in a cloud document.
- **Leave nothing uncommitted** at the end of a piece of work: commit and push it (the only exception is a change
  the owner has said not to commit).
- **Report times to the owner in JST** (UTC+9). Containers and transcripts log
  UTC.
