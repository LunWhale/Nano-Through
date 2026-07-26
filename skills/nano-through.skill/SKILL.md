---
name: nano-through
description: >
  Supervised Live2D-oriented layer extraction with Nano Banana-class image models.
  Configures image/vision endpoints, hard call budgets, dual-pass isolation+completion,
  generation contracts, and operator mid-run directives. Use when the user asks to
  split anime illustrations into Live2D PSD layers, run Nano-Through, extract parts
  with Nano Banana / image_nanoBanana2, or supervise automated 拆图 / layer separation.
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

Full failure analysis: `references/lessons-from-e009.md`.
Contract rules: `references/generation-contract.md`.
API setup: `references/provider-setup.md`.
Install into an agent: `references/install.md`.
Layer planning: `references/layer-planning.md`.

## When to load references

| Situation | Read |
|-----------|------|
| First use / configure API | `references/provider-setup.md` |
| Design part list / presets | `references/layer-planning.md` |
| Write prompts / dual refs | `references/prompting.md` |
| Accept/reject candidates | `references/generation-contract.md` |
| User asks why quality fails | `references/lessons-from-e009.md` |
| Mid-run supervision | `references/operator-directives.md` |
| Full runbook | `references/supervision-runbook.md` |

## Preconditions

1. Working directory preferably the Nano-Through repo or an installed `nano_through` package.
2. Image API key available as env `WUYINKEJI_API_KEY` / `NANO_THROUGH_API_KEY` or user-provided config (never commit secrets).
3. Optional vision endpoint for planning/QC only — not a substitute for generation contracts.
4. Pillow, numpy, opencv-python-headless, requests, gradio, psd-tools installed (`pip install -e .`).

## Agent workflow (mandatory order)

### 0. Preferred agent command

```bash
python skills/nano-through.skill/scripts/supervise_job.py \
  --image /path/to/source.png \
  --preset "witch semantic (30)" \
  --budget 20
# add --live --api-key ... only after estimate + user approval
```

Use WebUI (`nano-through`) when the human wants buttons, galleries, and mid-run pause/skip.



### 1. Configure endpoints

```text
Image provider: base_url + api_key + task_type (default image_nanoBanana2)
Vision (optional): endpoint + key for plan critique / QC captions only
create_attempts: 1
price_per_call + currency: for cost estimate UI / user warning
```

Use `scripts/check_provider.py` for a non-billable config sanity check (no create call).

### 2. Plan layers before any paid call

- Start from a preset (`witch semantic (30)` for character smoke tests; production 80/150/250 only when user insists).
- **Derive `expected_components` from the visible anchor mask**, never from guesswork.
- Split multi-panel clothing (e.g. coat lining L/R) into **independent PartSpecs**.
- Overlay layers (`*_shadow_MUL`, `*_highlight_ADD`, `*_line_LINE`) set `use_completion=False`, `clip_to=parent`.
- Cap ambition: warn if plan > 200 layers (cost + review explosion).

Write `plan.json` via `parts_to_json` and show the user the **cost estimate** before running.

### 3. Hard budget

```python
from nano_through.core.budget import CallBudget, estimate_job_cost
# limit = exact max creates allowed this job
budget = CallBudget(work_dir / "budget.json", limit=N)
```

Every provider `create` must call `budget.reserve(1, part=..., phase=...)` first.
If `BudgetExceeded`, stop — do not catch and retry.

### 4. Dual-pass extraction (per part)

**Pass A — mask / visible isolation** (optional if anchor already exists)

- Prompt: `mask_prompt(part)`
- Input: source RGB only
- Output: chroma-keyed RGBA anchor, same canvas size
- Save: `raw/{name}_a.png`, `anchors/{name}.png`

**Pass B — hidden completion** (only if `part.wants_completion`)

- Prompt: `complete_prompt(part)` or `hidden_panel_prompt` for single panels
- Inputs: source first, **visible anchor second**
- Output: raw provider PNG → chroma key → register if needed
- Save raw **before** any clip: `raw/{name}_b.png`

### 5. Contract gate (never skip)

```python
allowed = build_hidden_corridor(visible_mask, part.completion_radius)
manifest = GenerationManifest(..., expected_components=from_anchor, hidden_allowed=allowed)
raw_eval = evaluate_candidate(candidate, anchor, raw_manifest)  # outside <= 0.05
controlled = protect_and_clip(candidate, anchor, manifest)     # source wins on visible
final_eval = evaluate_candidate(controlled, anchor, manifest)
```

Accept only if `final_eval["ok"]`. On reject: record reasons, **do not auto-retry**.

### 6. Operator supervision

Support mid-run directives without turning the session into a chat product:

| Directive | Effect |
|-----------|--------|
| pause | freeze before next part |
| resume | continue |
| skip | skip named/current part |
| stop | terminal stop |
| note | append to directives log |

### 7. Export

Prefer PNG stack always; PSD via `export_psd` when psd-tools works.
Name layers with PartSpec names; preserve z-order.

## Scripts in this skill

| Script | Purpose |
|--------|---------|
| `scripts/check_provider.py` | Validate config fields; no paid call |
| `scripts/estimate_cost.py` | Print call/cost estimate from plan JSON |
| `scripts/run_dry_job.py` | Offline dry-run through JobRunner |
| `scripts/supervise_job.py` | **Primary agent entry**: estimate, probe, dry/live run, snapshots, gate report |
| `scripts/validate_plan.py` | validate_parts + component sanity |

Run with the Nano-Through package on `PYTHONPATH` or after `pip install -e .`.

## Anti-patterns (forbidden)

- Padding presets with dummy layers to hit a number
- Retrying the same logical part after contract reject under the same budget story
- Letting the model redraw visible pixels as authoritative color
- Setting `expected_components=3` when the anchor has 2 components
- Multi-create silent retries (`create_attempts>1`) without user approval and budget headroom
- Claiming “success” because post-clip coverage is 100% while topology is wrong

## WebUI

```bash
cd Nano-Through && pip install -e . && nano-through
# or: python -m nano_through.webui.app
```

Panel UI (not chat): Endpoints, Presets, Job, Monitor, Review.

## ComfyUI (optional)

See `../../docs/comfyui.md` and package `nano_through/comfy/`.
