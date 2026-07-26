# Architecture

## Goals

Supervised, budget-capped extraction of Live2D-oriented layers from a single illustration using Nano Banana-class image edit APIs.

## Non-goals

- Guaranteed first-call success on multi-panel assets
- Full Cubism rig export
- Perfect unattended 250-layer production

## Data flow

```
User/Agent
  │
  ├─ WebUI / supervise_job.py / Comfy nodes
  │
  ▼
JobRunner (directives, events, budget)
  │
  ├─ Pass A: mask_prompt → provider.edit → chroma → anchor
  ├─ Pass B: complete_prompt + dual refs → provider.edit
  │     → raw save → chroma → align_b_to_a → corridor
  │     → protect_and_clip → evaluate_candidate
  │     → optional vision_qc on reject
  ▼
final/*.png + debug/*_contract.json + review/*_three_bg.png
  │
  └─ export_psd / reconstruction_report
```

## Modules

| Module | Responsibility |
|--------|----------------|
| `parts` | PartSpec, presets 30/80/150/250, JSON |
| `budget` | Hard call ledger |
| `prompts` | mask / complete / hidden panel |
| `contract` | corridor, evaluate, protect_and_clip |
| `align` | register candidate onto anchor |
| `job` | multi-part supervised runner |
| `reconstruct` | composite vs source QC |
| `api.providers` | wuyinkeji-style async + dry_run |
| `api.hosting` | public URL upload for URL-only APIs |
| `api.vision` | OpenAI-compatible critique/QC |
| `api.probe` | image API structural probe |
| `webui` | Gradio harness |
| `comfy` | ComfyUI nodes |
| `i18n` | 6 locales |

## Budget rules

- Exactly one `reserve(1)` per provider create (mask or complete)
- JobRunner owns reservation when used under WebUI/supervise
- Vision spend is separate and not counted in CallBudget unless wrapped

## Failure policy

Contract reject ⇒ status rejected ⇒ no automatic re-create of that logical part.
