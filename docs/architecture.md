# Architecture

```
source image
    │
    ├─ Pass A: mask_prompt → provider → chroma key → visible anchor
    │
    └─ Pass B: complete_prompt + dual refs → provider → chroma key
                │
                ├─ evaluate raw (outside corridor, coverage, components)
                ├─ protect_and_clip (source wins on visible)
                └─ evaluate final → accept | reject (no auto-retry)
```

## Modules

| Module | Role |
|--------|------|
| `parts` | PartSpec, presets, JSON, validation |
| `budget` | hard call ledger |
| `prompts` | mask / complete / hidden panel strings |
| `contract` | corridor, evaluate, protect_and_clip |
| `job` | supervised multi-part runner + directives |
| `api.providers` | HTTP adapter + dry_run |
| `psd_export` | PSD or PNG stack fallback |
| `webui.app` | Gradio harness |
| `comfy.nodes` | ComfyUI wrappers |
| `i18n` | UI strings |

## Non-goals (current)

- Guaranteed first-call success
- Full Live2D Cubism rig export
- Perfect PSD blend mode graph
- Unattended 250-layer production jobs
