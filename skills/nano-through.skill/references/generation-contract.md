# Generation contract

## Philosophy

| Stage | Role |
|-------|------|
| Prompt + dual refs | Soft guidance only |
| Legal corridor `build_hidden_corridor` | Geometric allowance for hidden pixels |
| `protect_and_clip` | Source-pixel authority + illegal zeroing |
| `evaluate_candidate` | **Gate** — may only reject |

## Metrics (`evaluate_candidate`)

| Metric | Typical raw | Typical final |
|--------|-------------|----------------|
| outside_allowed_fraction | ≤ 0.05 | = 0.0 |
| visible_coverage | ≥ 0.50 | ≥ 0.90–0.98 |
| components | = expected | = expected |
| material_contamination | ≤ 0.12 | ≤ 0.12 |
| border_pixels | 0 | 0 |

`expected_components` should be computed from the visible anchor when the plan leaves it `null`.

## Single-panel growth (optional stricter gate)

Used in E009-v2 style experiments:

- generated_hidden_pixels ≥ threshold
- hidden_growth_ratio ∈ [0.20, 2.50]
- hidden_touch_pixels ≥ 100 (dilation connectivity to anchor)

## On reject

1. Keep `raw/`, `final/`, `debug/*_contract.json`, `review/*_three_bg.png`
2. No automatic re-create
3. Next step = change decomposition/inputs, not luck

## Implementation

See `nano_through/core/contract.py` and `nano_through/core/job.py`.
