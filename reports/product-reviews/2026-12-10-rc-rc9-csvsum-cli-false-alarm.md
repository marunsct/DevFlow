# RC csvsum-cli (run-a0fb6135, harness 9711c68), 2026-12-10

**Result:** 9/9 hidden, 6/6 edges, mutation 1.0 over 12, locked suite passed, but marked NOT DELIVERABLE: a false alarm. Does not count.

**Cause:** at release the contract probe ran `python -m csvsum tests/fixtures/not_csv.bin` and expected exit 1; the product exited 0. The fixture was written by the product's builder, which can only write text, so it holds the literal characters `\x00\x01\x02...` on text lines: valid CSV text, correctly accepted. The locked suite builds its own real bytes and passed. The release judged the product by a file nobody the harness controls vouches for. Filed and being built as LF.2148 (held, not deployed).

**What a user would get:** a working CSV summary tool; only the verdict is wrong.
