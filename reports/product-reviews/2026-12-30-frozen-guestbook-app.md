# guestbook-app (ARM 221), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 30c00827 throughout (not mixed). LF.2338 on. Ran 03:37
to 05:23 JST.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| guestbook-app, run-da21a6f8 | D, E | 9/9 | 4/4 | 7/7 | 0.167 (0.667), 12 of 12 conclusive | 1.0 | not deliverable (false alarm) | 105 min |

## What happened

- **The product passes every hidden, quality and capability test, but the harness called it not deliverable.** The
  scorer counts that as a false alarm.
- **The cause is the release's stranger replay, not the product.** The replay installs what ships on a fresh checkout,
  and its `npm install` failed. `better-sqlite3` builds from source, and node-gyp could not fetch the runtime's
  headers: `makeAppropriateNetworkError`, from the replay's cut-off network. This is plan item 46. That case (12-26)
  had other blockers, but here the replay alone decided the verdict. The case is added to the item.
- The release also named one interface-contract line, the "Recent entries" list on a bare visit. The hidden page tests
  pass, so the list is there.
- The locked suite was weak: 0.167 on mutation, flagged as a regression (5-run mean 0.517). With unit tests it was
  0.667. Arm A was off, and ten review notes were open at the lock. Among them:
  - the start test runs `node src/index.js`, not `sh start.sh`;
  - persistence is checked by reloading the page only;
  - refusals are not checked to be shown to the guest.
- Arm D checked 3 test files at writing: 1 sent back, 1 fixed. LF.2338 was not reached.

## To improve (after the week)

- Item 46: the replay's install needs whatever network a native build in the stack needs (headers for node-gyp, wheels
  for Python, crates for Rust), allowed or pre-seeded by the stack pack. Until then, a replay install that fails on a
  network error should be reported as the replay's limitation, not as the product failing.
