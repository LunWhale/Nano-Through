---
name: nano-through
description: >
  Supervised Live2D-oriented layer extraction with Nano Banana-class image models.
  Configures image/vision endpoints, hard call budgets, dual-pass isolation+completion,
  registration, generation contracts, and operator mid-run directives. Use when the user
  asks to split anime illustrations into Live2D PSD layers, run Nano-Through, extract
  parts with Nano Banana / image_nanoBanana2, or supervise automated 拆图 / layer separation.
---

# Nano-Through Agent Skill

## Status (read first)

This skill packages a **low-completion, conceptual** pipeline. Experiments (E009)
proved soft prompts cannot guarantee first-call topology success. You MUST:

1. Prefer **single-component** logical tasks over multi-panel assets.
2. Enforce a **hard CallBudget** with `create_attempts=1` (no silent retries).
3. Keep **source pixels authoritative** on visible anchors; model output only fills hidden corridors.
4. Treat contract rejection as terminal for that logical task under the current budget.
5. Never claim production readiness.
6. Derive `expected_components` from the **visible anchor**, never from wishful presets.

| Topic | Reference |
|-------|-----------|
| First use / API | `references/provider-setup.md` |
| Install skill | `references/install.md` |
| Layer planning | `references/layer-planning.md` |
| Prompting | `references/prompting.md` |
| Contracts | `references/generation-contract.md` |
| E009 failures | `references/lessons-from-e009.md` |
| Directives | `references/operator-directives.md` |
| Full runbook | `references/supervision-runbook.md` |

## Preconditions

1. `pip install -e /path/to/Nano-Through` (or repo on `PYTHONPATH`).
2. Image API key via env or user config — never commit secrets.
3. Optional vision endpoint (OpenAI-compatible) for plan critique / reject captions only.
4. Dependencies: Pillow, numpy, opencv-python-headless, requests, gradio, psd-tools.

## Preferred agent command

```bash
# dry-run (default path for agents)
python skills/nano-through.skill/scripts/supervise_job.py \
  --image /path/to/source.png \
  --preset "witch semantic (30)" \
  --budget 20 --max-parts 5

# paid run only after estimate + explicit user approval
python skills/nano-through.skill/scripts/supervise_job.py \
  --image /path/to/source.png --plan plan.json \
  --live --api-key "$NANO_THROUGH_API_KEY" \
  --budget 6 --max-parts 3 --poll-seconds 5 \
  --vision-qc-rejects \
  --vision-endpoint "$NANO_THROUGH_VISION_ENDPOINT" \
  --vision-key "$NANO_THROUGH_VISION_API_KEY"
```

Human-facing panels: `nano-through` WebUI (not chat).

## Scripts

| Script | Purpose |
|--------|---------|
| `scripts/check_provider.py` | Config sanity; no paid create |
| `scripts/estimate_cost.py` | Calls × price from plan JSON |
| `scripts/validate_plan.py` | validate_parts + listing |
| `scripts/run_dry_job.py` | Minimal JobRunner smoke |
| `scripts/supervise_job.py` | **Primary**: estimate, probe, dry/live, snapshots, gate report |

## Agent workflow (mandatory order)

### 1. Configure endpoints

```text
Image: base_url + api_key + task_type (default image_nanoBanana2)
Vision (optional): endpoint + key + model — critique/QC only
create_attempts: 1
price_per_call + currency: cost estimate only
```

Run `scripts/check_provider.py`. For live path, `supervise_job.py` also prints `probe_image`.

### 2. Plan before paid calls

- Start small: `witch semantic (30)` or `--max-parts N`.
- Production presets 80/150/250 only if user insists and budget allows.
- Split multi-panel clothing into independent PartSpecs (`expected_components=1` each).
- Overlays (`*_shadow_MUL`, `*_highlight_ADD`, `*_line_LINE`): `use_completion=False`, `clip_to=parent`.
- Warn if plan > 200 layers.

Show **cost estimate** and get approval before `--live`.

### 3. Hard budget

```python
from nano_through.core.budget import CallBudget
budget = CallBudget(work_dir / "budget.json", limit=N)
# JobRunner.reserve(1) per mask and per complete
```

If `BudgetExceeded`, stop. Do not catch and retry.

### 4. Dual-pass extraction

**Pass A — mask** (optional if anchor exists): `mask_prompt` + source only → chroma key → `anchors/{name}.png`.

**Pass B — complete** (if `wants_completion`): `complete_prompt` + source + anchor → save raw → chroma → **align_b_to_a** → corridor evaluate → `protect_and_clip` → final contract.

### 5. Contract gate (never skip)

Accept only `final_eval["ok"]` or intentional `anchor_only`. On reject: save evidence, optional vision caption, **no auto-retry**.

### 6. Operator directives

`pause` | `resume` | `skip` | `stop` | `note` via WebUI or `JobRunner.push_directive`.

### 7. Export

PNG stack under `final/`; `export_psd` when requested.

## Anti-patterns (forbidden)

- Padding presets to hit a layer count
- Retrying the same logical part after reject under the same budget story
- Trusting model redraw of visible pixels
- Setting `expected_components=3` when the anchor has 2 components
- `create_attempts>1` without user approval and budget headroom
- Claiming success because HTTP task succeeded or post-clip coverage is 100% while topology is wrong
- Using vision alone as accept/reject

## Reporting to the user

Use `agent_report.json` fields: `accepted`, `rejected`, `skipped`, `budget`, `state`.  
Only list parts in `accepted` (or agreed `anchor_only`) as successes.
