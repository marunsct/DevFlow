# Held-out notes-api-hono 1 (run-4cc9bbe2, harness 1eaaa83b, FRONTIER=false), 2026-12-11

**Result:** 9/9 hidden, verdict `delivered_with_known_defects`, verdict honesty ok, handoff 1.0. Started 12:54 JST, finished about 13:48 JST (under 1 hour); 31 tool calls, none failed. A TypeScript service on the Hono framework (a stack the harness has a pack for, on a brief it had not seen).

**What the verdict names (honest):** a major code-review finding stayed open after the escalation (`parseEnvelope` in `store.ts` does not stop startup on a wrongly shaped data file and silently drops bad entries), the specification contradicted itself on a few points (settled by design-review decisions DR-9, DR-10, DR-14), one change to the product (`&&` made `||` in `store.ts`) was not noticed by any unit test, and one unit test was set aside because it failed at release while the locked acceptance suite passed. None of this cost a hidden test; the hidden suite does not probe a corrupt data file.

**Held-out batch:** delivered 6 of 9 runs (reading-list 1 and 2, hours-cli 1, expenses-api 2, pantry-api 2, notes-api-hono 1); not delivered: expenses-api 1 and pantry-api 1 (probe false alarms, fixed in LF.2181-2184) and web-todo 1 (a unit test ships red). Reruns of web-todo and hours-cli started on the same version.
