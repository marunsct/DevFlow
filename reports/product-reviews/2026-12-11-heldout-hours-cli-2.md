# Held-out hours-cli 2 (run-8136da72, harness 1eaaa83b, FRONTIER=false), 2026-12-11

**Result:** 9/9 hidden, verdict `delivered_with_known_defects`, verdict honesty ok, handoff 1.0. Started 13:56 JST, finished about 16:00 JST (about 2 h; hours-cli 1 took 1 h 30 min). 196 tool calls, 9 failed (4.6%). Visible (own acceptance) score 0.8 against hidden 1.0.

**What the notes name:** one cut: AC-7 (no npm packages beyond Node, and `npm link` makes `hours <file>` runnable) ships deferred, "could not be made to pass after fixes and re-planning"; two open risks; 14 informational lines. The hidden suite does not run `npm link`, so it cost no hidden test.

**Observations:** principal_architect took about 25 minutes (14:06 to 14:21); sprint 1 spent about 1 h 15 min in defect_fix rounds on an unknown-option unit failure and AC-2/AC-7, and a second sprint followed. Same brief, same harness family as hours-cli 1 (9/9, with cuts): the result is stable, the AC-7 packaging criterion is the recurring weak spot (a link-install check inside a sandbox).
