# The medium run on a copy: three one-line repairs and the 73 tests (2026-12-09)

The cheapest no-model experiment from the medium-run review
(`reports/reviews/2026-12-09-fable-medium-run-review.md`, last section; plan row "the cheapest no-model experiment").
It used a copy of the failed medium run's workspace (run-9e390449, fullstack-react-fastapi, 73 locked acceptance
tests). The run, its workspace and its database rows were not touched. No model was called and no harness run was
started. Total time was about 40 minutes, of which the suite runs took about 10.

## Verdict

- **The review's recipe (`RATE_LIMIT_BYPASS=1`, one `.parent` removed, the page returned as a file) gives 54 of 73**,
  against 36 of 73 in the run. That is short of the review's bar of 60.
- **With the harness's new contract in force, the count is the same: 54 of 73.** The contract is the limit read from
  `CLIENT_RATE_LIMIT` (LF.2109) plus a fresh store and process for each test file (LF.2125). LF.2110 orders the files
  and adds the ratchet; neither changes this count once each file has its own process.
- **A fourth one-line repair is needed and was found by the experiment.** Once the page is served, the catch-all page
  middleware also takes `/docs` and `/openapi.json`, and two AC-12 tests that passed before now fail. With that line
  excluded, the count is **56 of 73**.
- **The 17 that remain are mostly faults in the locked suite, not the product:**
  - 6 are suite faults: two users who are really one, a password left out, an unauthenticated request expected to give
    404, and a cookie read the wrong way.
  - 1 is the 429 test, which the contract declines.
  - 10 are one real product fault: the Tasks page has no region named "Task list".
- **With the 5 test-side faults that are clear-cut repaired as well, the count is 60 of 73.** The other 13 are the 10
  page tests, the 2 AC-13 tests that expect 404 without authentication, and the declined 429 test.
- **The limit is what sank the run, as the review said.** The limit and the shared store alone account for 18 to 19
  tests (36 to 54 or 55). The page fault accounts for only 2 tests (AC-8), because the 10 page tests on the Tasks page
  never got as far as loading it: their helper's sign-in was refused with 422.
- **The fix loop never saw the real page fault.** That fault (a list labelled "Task list" where the contract asks for
  a region, and no region at all when the list is empty) sat behind the suite's own 422. So review items 1 to 3 are
  most of the story, but not all of it. The suite's own faults went undisputed for a whole sprint, so the suite
  repair/dispute path at this size is the next subject, ahead of the fix loop as such.

## Setup

- **The copy.** The workspace (`workspace-run-9e390449-1273-40a0-b11d-28761b6ceb16`) is visible only inside
  `langchain-app-1`. It was streamed out read-only, leaving out `.git`, `.agent-home`, `test-results` and `.ruff_cache`.
  `node_modules` and `.venv` were kept (236 MB):
  ```
  docker exec langchain-app-1 tar -C /app/data/workspaces/default/workspace-run-9e390449-... \
    --exclude=./.git --exclude=./.agent-home --exclude=./task-management-dashboard/test-results \
    --exclude=./task-management-dashboard/.ruff_cache -cf - . | tar -xf -     # into scratchpad/medium-copy/
  ```
- **The runner.** The tests ran in a scratch container of the run's own sandbox image. That image has Python 3.12.3,
  Node 24 and the Playwright 1.64 browsers, and the copy's `.venv` was built for it at `/workspace`. Docker Desktop
  does not share `/tmp`, so the copy was put into the container with `docker cp`:
  ```
  docker run -d --name scratch-medium-copy-exp --network none --memory 6g --cpus 4 -e HOME=/tmp \
    -w /workspace/task-management-dashboard --entrypoint sleep harness-sandbox-python:pw1.64.0 7200
  docker cp medium-copy/. scratch-medium-copy-exp:/workspace
  ```
  The container was removed at the end. Memory was checked first: 53 GB available.
- **The suite command.** This is the pack's own command (`.harness/stack-pack.json`: `npm run test:acceptance` =
  `playwright test`). Its `webServer` builds the page with Vite and starts uvicorn on a fresh
  `DATA_DIR=test-results/acceptance-data-<port>-<run>`. Each arrangement ran:
  - **shared:** `npx playwright test --reporter=list,junit`, with one server and one store for all 73, as in the run;
  - **per file:** `npx playwright test acceptance/<file>.spec.js` once per file. Each file got its own server process
    and its own fresh `DATA_DIR`, which is what LF.2125's kept suite server does for each `x-suite-file`.
  The results were read from the JUnit files.
- **Emulating the limit contract.** The product never reads `CLIENT_RATE_LIMIT`. It reads `RATE_LIMIT_LOGIN`
  (default 20 per 900 s), `RATE_LIMIT_REGISTER` (default 100) and `RATE_LIMIT_BYPASS`. Setting `CLIENT_RATE_LIMIT`
  alone is therefore a no-op on this product, and arrangement A2 shows it. "Limit high" below means
  `RATE_LIMIT_LOGIN=RATE_LIMIT_REGISTER=CLIENT_RATE_LIMIT=100000`. That is what a product built under LF.2109, which
  reads its count from `CLIENT_RATE_LIMIT`, would do with the harness's count of at least 1,000.

## The repairs

**Product repairs** (`task_management_dashboard/main.py`):

1. **The review's two code lines.**
   - `dist_dir = Path(__file__).resolve().parent.parent / "dist"` (one `.parent` removed).
   - `FileResponse(index_file, media_type="text/html")` in place of `JSONResponse(content=bytes)`, and the same for
     `/assets/`. One import was added.
2. **The review's third line** is the environment setting `RATE_LIMIT_BYPASS=1`. The contract form of it is the
   "limit high" setting above.
3. **Found here: the docs routes.**
   `if not request.url.path.startswith(("/api", "/docs", "/openapi.json", "/redoc")):`. Without it, a served page
   swallows FastAPI's docs and schema routes.

**Test-side repairs** (arrangement C2 only). Each is a fault in the locked suite:

- **`tasks-ui.spec.js`, missing password.** `navigateToTasks(..., { email })` is called without a password, so sign-in
  is sent with no password and is answered 422. Fixed with a default `password = 'TestPass123!'`.
- **`tasks-ui.spec.js`, missing version header.** The "filter by status" test's PATCH omits the `X-Task-Version`
  header, which the API requires and `tasks.spec.js` AC-2 tests pass with. That gives 422.
- **`tasks-sprint3.spec.js`, one user twice.** `getUserB()` reads `_usersA[(_idx + 1) % 2]` after `getUserA()` has
  already advanced `_idx`, so B is the same user as A. All three AC-10 isolation tests then "see another user's task".
- **`auth.spec.js`, the cookie check.** Playwright's `headers()` gives `set-cookie` as one string joined by newlines,
  not as an array. Starlette also writes `SameSite=strict`, and attribute case does not matter, but the test compares
  it case-sensitively.
- **Not repaired: `api-docs.spec.js` AC-13 GET/DELETE `/tasks/<nil-uuid>`.** These expect 404 without
  authentication. The same file asserts that unauthenticated `/tasks` calls give 401, so the suite contradicts itself.
  It is a suite fault, but the 401-before-404 order is a ruling, so it was left alone.

## Numbers

| # | Arrangement | Passed | Failed |
|---|---|---|---|
| A1 | copy as shipped, shared server (reproduces the run's last measurement exactly) | 36 | 37 |
| A2 | as A1 + `CLIENT_RATE_LIMIT=100000` (product ignores it) | 36 | 37 |
| A3 | as shipped, per file, fresh `DATA_DIR` | 55 | 18 |
| B1 | page repairs (1), shared, defaults | 36 | 37 |
| B2 | page repairs + `RATE_LIMIT_BYPASS=1`, shared: **the review's exact recipe** | **54** | 19 |
| B3 | page repairs + limit high, shared | 54 | 19 |
| B4 | page repairs, per file, defaults | 55 | 18 |
| B5 | page repairs + limit high + per file: **contract LF.2109 + LF.2125** | **54** | 19 |
| C1 | B5 + docs-route repair (3) | **56** | 17 |
| C2 | C1 + the five test-side repairs | **60** | 13 |

**Per file.** "UI" below is `tasks-ui.spec.js` and "rate-limit" is `zzz_rate-limit.spec.js`.

| Arrangement | api-docs (11) | auth (10) | sprint3 (22) | UI (10) | tasks (19) | rate-limit (1) |
|---|---|---|---|---|---|---|
| A1 | 9 | 7 | 19 | 0 | 0 | 1 |
| B5 | 7 | 9 | 19 | 0 | 19 | 0 |
| C1 | 9 | 9 | 19 | 0 | 19 | 0 |
| C2 | 9 | 10 | 22 | 0 | 19 | 0 |

**Run time.** A shared run of the 73 tests took 35 s. A per-file run took 6 to 15 s per file plus one Vite build each.
That is about 7 builds, roughly 1 minute for the whole suite.

## What each failure is

**Limit or shared-store effects (fixed by the contract).**
- `tasks.spec.js` (19) runs after `tasks-sprint3.spec.js` and `tasks-ui.spec.js` have spent the 20 sign-ins. Its one
  cached sign-in is refused 429, so the whole file fails. It is 19 of 19 in every arrangement where the limit is high
  or the file has its own process.
- Some of the UI file's failures are also 429 in A1 and B1. In B4, even alone on its own process, 2 of its tests still
  meet 429: that file signs in more than 20 times by itself. So per-file isolation (LF.2125) is not enough without
  LF.2109.

**Order effect.**
- The original alphabetical order put sprint 3's file before sprint 2's, exactly as the review describes. No failure
  remains that depends on order once each file has its own process.

**Page served (the dist path fault).**
- Before the repair, `/` gives 404 `{"detail":"Not Found"}`. `dist/` is looked up at the workspace root, not the
  project, and the bytes were going through `JSONResponse`.
- After the repair, the page is served and both AC-8 page tests (login and register pages) pass.
- The repair exposes the docs-route fault: 2 AC-12 tests fall until repair (3) is in.

**Real product fault.**
- The 10 UI tests on the Tasks page. The sprint plan's interface contract names `region 'Task list'`. `Tasks.tsx`
  renders `role="list" aria-label="Task list"`, and renders no such element when the list is empty.
- In the run these 10 never got as far as this. Their helper's sign-in was answered 422 (suite fault) or 429 (limit).
  So the defect the fix loop saw was never the product's.
- The review's note that `TasksCreate.tsx` has no route is consistent with this but was not tested separately.

**Suite faults.**
- 3 AC-10 tests in sprint 3 (one user twice).
- 1 AC-17 test (cookie read as an array, compared case-sensitively).
- 2 AC-13 tests expecting 404 without authentication.
- The UI file's missing password and missing version header, which hide the real fault above.

**Contract casualty.**
- `zzz_rate-limit.spec.js` (AC-13, 21 sign-ins expect 429). It passes only while the shared limiter is live and set
  at 20. Under LF.2109 the count comes from `CLIENT_RATE_LIMIT` and a locked test may not expect a refusal from the
  shared client. The reconciliation would decline or rule this test; it cannot pass under the contract.

## How many of the 73 pass under the new contract

| Count | Under |
|---|---|
| 54 | LF.2109 + LF.2110 + LF.2125, with the review's two page lines |
| 56 | the same, plus the docs-route line |
| 60 | the same, with the suite's own clear faults repaired as a suite repair or dispute ruling would |

What remains after that:

- the 10 Tasks-page tests, which need a real UI repair: a region named "Task list", present when the list is empty;
- the 2 AC-13 tests that expect 404 without authentication, which need a ruling;
- the declined 429 test.

## What was not done

- **The Tasks-page region was not repaired or re-measured**, so how many of the 10 UI tests a one-line role change
  would recover is unknown. It is probably not all of them, given the missing route for the create page.
- **The two AC-13 404-without-authentication tests were not repaired.**
- **No replay of LF.2110's ratchet or the `s02_` naming was run.** Per-file isolation already makes order irrelevant
  for this suite.
- **LF.2125's kept suite server (the `x-suite-file` routing) was not used itself.** It was emulated by one Playwright
  invocation per file, each with its own server and `DATA_DIR`.
- **The copy and the scratch files are left in place, uncommitted.** They are under
  `/tmp/claude-1000/s/287417583506/scratchpad/`: `medium-copy/`, `out/` (JUnit and logs per arrangement),
  `repairs-all.diff` and `test-repairs.diff`.
