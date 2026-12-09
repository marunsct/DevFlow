# RC notes-api-js 5 (run-45286dfe, harness 9711c68), 2026-12-10

**Result:** 9/9 hidden, 8/8 edges, locked suite 20/0, mutation 0.5 (0.833 with the unit tests), delivered. Counts on 9711c68.

**What a user would get:** the notes service with every brief edge held, including blank-title refusal and a README that starts the service.

**Notes:** the unit tests, not the locked suite, hold most of the behaviour (one `||`/`&&` change in `src/app.js` slipped past the locked suite). The earlier run of this family (notes-api-js 4) failed at release on its own unit tests; LF.2135 is what let this one through that step, though no unit test failed at release this time, so the fix was not exercised here.
