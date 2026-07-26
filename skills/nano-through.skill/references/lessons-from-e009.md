# Lessons from E009 / E009-v2

## E009 (multi-panel coat_lining, 1 call)

- Provider succeeded; **contract rejected**
- visible coverage ~68%; components 1 vs required 3
- Root causes:
  1. Soft prompt dual-ref cannot enforce topology
  2. `expected_components=3` did not match 2-component anchor evidence
  3. Model synthesized a whole lining garment

## What “contract reject” means

- Gate worked (did not write a bad PSD layer as success)
- Product goal **failed** (first-call usable layer not achieved)

## Design corrections

1. Source-visible pixels never trusted from model redraw
2. API only supplies hidden corridor pixels
3. One independently movable panel per logical paid task
4. Derive component counts from masks
5. Offline replay contracts before new spend when possible

## E009-v2 direction

- Largest single lining panel only
- Framed target reference
- Final = anchor ∪ legal hidden increment
- Still **not** production-proven; treat as experimental protocol
