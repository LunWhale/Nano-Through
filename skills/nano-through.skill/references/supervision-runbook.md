# Supervision runbook (all hard lessons)

## Before any paid create()

1. `check_provider.py` — structural config
2. `validate_plan.py` — names, clip_to, uniqueness
3. `estimate_cost.py` — show user calls × price
4. Confirm hard `--budget` ≥ estimate or shrink plan (`--max-parts`, overlays without complete)
5. Prefer dry-run `supervise_job.py` without `--live`

## Per-part pipeline

```
source → Pass A mask (optional) → anchor RGBA
      → Pass B complete with dual refs (if wants_completion)
      → raw save → chroma → corridor evaluate
      → protect_and_clip (source wins on visible)
      → final contract → accepted | rejected
      → optional vision caption on reject only
```

## E009 rules of thumb

- Multi-panel blue lining as one part → model merges components → reject
- `expected_components` must match anchor connected components
- Soft prompts ≠ topology guarantees
- Contract reject means gate worked; product goal for that part still failed
- Visible pixels never trusted from model redraw

## Budget accounting

- Each mask create = 1
- Each complete create = 1
- Upload hosters for URL-only APIs are side effects (privacy), not budget units
- Vision critique/QC is separate vendor spend (not CallBudget unless you wrap it)

## Success criteria for agents reporting to users

Only call a part successful if `status=accepted` (or `anchor_only` when completion disabled).  
Never report success from raw provider HTTP 200 alone.
