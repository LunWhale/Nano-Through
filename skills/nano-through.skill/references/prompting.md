# Prompting Nano Banana-class editors

## Hard truths

- Natural language is a **soft** constraint.
- Models will merge similar materials (all blue fabric → one blob).
- Models will redraw “complete garments” even when asked for one panel.
- Post-processing cannot invent missing topology.

## Pass A (isolation)

Must include:

- exact part identity + material
- flat chroma background (#00FF00 default)
- same canvas size/position; no crop/recenter/mirror
- explicit exclusions

Use `mask_prompt(part)`.

## Pass B (completion)

Must include:

- immutable visible anchor language
- single-component / expected count
- hidden continuation only
- exclusions of sibling panels
- chroma background + canvas fidelity

Use `complete_prompt(part)` or `hidden_panel_prompt` for single panels.
Second reference image: isolated target pixels; optional red frame **outside** target with prompt forbidding copying guides.

## What not to do

- “Extract everything blue”
- Multi-object laundry lists in one call under tight budget
- Asking for full character recolor
