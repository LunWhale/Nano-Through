# Lessons from E009 / E009-v2 (See-Through-Pro experiments)

Source context: paid Nano Banana (`wuyinkeji/image_nanoBanana2`) experiments on a witch character coat lining, plus offline contract design.

## E009 — multi-panel `coat_lining`, budget 1

| Field | Value |
|-------|--------|
| Inputs | `canonical_raw.png` context + multi-panel visible anchor |
| Calls | 1 create, 0 auto-retries |
| Provider HTTP/task | succeeded |
| Registration IoU | ~0.40 |
| Raw visible coverage | ~0.68 (need ≥0.98) |
| Components | **1** vs required **3** |
| Final | contract **rejected** after protect_and_clip |

### Interpretation

1. **Gate success ≠ product success.** Rejecting a bad layer is correct software behavior; the user still did not get a usable first-call layer.
2. **Soft dual-reference prompts** did not enforce topology. The model painted a whole blue lining garment.
3. **`expected_components=3` was evidence-wrong** for the same-canvas anchor, which had **2** large connected components — the contract punished the model for a human/preset lie.
4. **Post-process can only protect and clip.** Source pixels restored to 100% coverage; illegal outside zeros out; **cannot** split merged panels or invent missing geometry.

## E009-v2 direction (protocol, not production proof)

- Target **one** viewer-left lining panel (largest component).
- Final layer = **source anchor ∪ legal hidden increment only**.
- Model output never authoritative on visible pixels.
- Offline replay of old candidates under the new rule can pass growth/connectivity metrics — that validates the **contract**, not a new paid success claim.

## Permanent product rules

```
prefer: one independently movable panel per paid logical task
derive: expected_components from visible anchor mask
budget: CallBudget.reserve before every create; create_attempts=1
save: raw provider bytes before any clip
report: accepted only if final contract ok (or anchor_only if complete disabled)
never: auto-retry same logical part after reject under the same budget story
never: claim success from provider task success alone
```

## What the agent skill must tell the user

- Conceptual stage; first-call stack success not guaranteed.
- Cost estimates are upper bounds with contingency, not invoices.
- Vision models (if configured) help critique plans / caption rejects — **they are not the accept gate**.
