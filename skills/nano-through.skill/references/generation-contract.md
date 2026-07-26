# Generation contract

## Philosophy

| Stage | Role |
|-------|------|
| Prompt + dual refs | Soft guidance |
| Legal corridor | Geometric allowance for hidden pixels |
| protect_and_clip | Source-pixel authority + illegal zeroing |
| evaluate_candidate | **Gate** — may only reject, never invent OK topology |

## Recommended thresholds

| Metric | Raw candidate | Final after protect/clip |
|--------|---------------|---------------------------|
| outside_allowed_fraction | ≤ 0.05 | = 0 |
| visible_coverage | ≥ 0.50 (raw) | ≥ 0.90–0.98 |
| components | = expected | = expected |
| material_contamination | ≤ 0.12 | ≤ 0.12 |
| border_pixels | 0 | 0 |

## Single-panel hidden growth (E009-v2 style)

When completing one panel:

- `generated_hidden_pixels` ≥ threshold (e.g. 4000)
- `hidden_growth_ratio` in [0.20, 2.50]
- `hidden_touch_pixels` ≥ 100 (connectivity to anchor)

## protect_and_clip guarantees

- Visible anchor RGB/A from source/anchor image
- Generated pixels outside corridor removed
- **Does not** split merged components or restore missing panels

## On reject

1. Save raw, keyed, aligned, controlled, metrics JSON
2. Do not retry same logical task automatically
3. Next experiment must change task decomposition or inputs — not luck
