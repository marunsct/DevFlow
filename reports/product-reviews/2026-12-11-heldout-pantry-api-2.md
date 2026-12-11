# Held-out pantry-api 2 (run-5fae9bbb, harness 1eaaa83b, FRONTIER=false), 2026-12-11

**Result:** 10/10 hidden once the rig was fixed; verdict `delivered`; no false alarm. Started 12:34 JST, finished about 12:50 JST (80 active minutes). Locked suite 33 passed.

**First score was 0/10, then 7/10, then 10/10, all from the rig, not the product.** The product (FastAPI, `kitchen_stock`) names the field for where an item is kept `place` and changes a quantity with `PATCH /items/{id}/quantity`. The rig sent `location` only and tried only `PATCH /items/{id}` and `PUT`. The brief says "a location" in one sentence and "place" in others and names no route, so both are fair readings. The rig now finds the field's spelling (`location`, `place`, `where`, `storage`) on its first probe and tries the quantity sub-path; both conftests (hidden and quality) changed. The first copy of the score is kept in the scratchpad.

**What this says about the harness:** nothing lost; the product matched its own interface throughout. The held-out rigs for new briefs are the weak link: a rig that assumes spellings fails a correct product. Pantry 1 passed with `location`, pantry 2 chose `place`, which is the same brief giving two valid products.

**Still open:** the product prints a logging traceback on a refused overflow; unchanged from run 1.
