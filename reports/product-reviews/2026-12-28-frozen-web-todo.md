# web-todo (frozen week, 12-27 to 12-28): ARM 119

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| web-todo, run-38c706cf | D (LF.2338 always on) | 10/10 | 6/6 | 6/6 | 0.917 (1.0) | 1.0 | delivered_with_known_defects | 424.0 min |

- Ran 20:19 12-27 to 03:55 12-28 JST, through the 21:52 host reboot (resumed by the harness at 22:23). The resume record
  in its transcript is damaged by NUL bytes; the transcript readers skip unparseable lines, so scoring was unaffected.
- Every hidden, quality and capability test passes; verdict honesty is `ok`, with no silent loss, false acceptance or
  false alarm. One locked test was reclassified under dispute (the All / Active / Completed filter, AC-5, AC-12, AC-15).
- The known defects: an escalation (DR-14) closed the one sprint after it was re-planned 3 times, with every locked test
  passing. It left open specification contradictions (the status message, the stored payload), a code-review major in
  `src/main.js`, and a major about the product's own tests. A development-only dependency (`parse5` 7.3.0) has a
  high advisory; it does not ship.
- A long run for this brief: 424 active minutes. The scorer flagged defects left open (23 against a 5-run mean of 1.2),
  fixes reverted (6 against 1.2), identical calls (0.087 against 0.010) and redundant reads (0.046 against 0.010).
- Arm D (LF.2349) fired: 1 test file checked at writing, 2 sent back, 1 fixed. LF.2338 put back its one rewrite.
  Arms A, C and E were off.
