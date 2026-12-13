# expenses-api 5 (held-out; qwen4, run-6003659f; ec5bffca at the end, mixed) - 2026-12-12

- Score: 10/10 hidden, 6/6 edges, no hidden test lost; the release said not deliverable and the scoring marks it a false alarm.
- Started 16:29 JST, finished about 19:08 JST (about 157 active minutes). Mixed: the LF.2200/2201 deploy landed at 17:15.
- The one gap: at release a harness probe sent the error reply's `error` field (a list holding its example value) to `PATCH /expenses/{id}` as if it were a writable field; the product accepted it with 200 and the probe called that an unhandled edge. The field is the product's own error reply, not an input; the brief names no such field to refuse. Filed for the fix batch (the edge probe must not replay a response-only field as an input); it is not fixed during frozen batch 1.
- Not a first-contact held-out result.
