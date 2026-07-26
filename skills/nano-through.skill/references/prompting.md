# Prompting Nano Banana-class editors

## Hard truths (from paid experiments)

- Natural language is a **soft** constraint.
- Models merge similar materials (all blue fabric → one blob).
- Models redraw “complete garments” even when asked for one panel.
- Models may rescale/recenter; always **register** onto the visible anchor.
- Post-processing cannot invent missing topology.

## Pass A — isolation (`mask_prompt`)

Must include:

- exact part identity + material keywords
- flat chroma background (`#00FF00` default)
- same canvas size/position; no crop/recenter/mirror/text
- explicit exclusions of neighboring parts

## Pass B — completion (`complete_prompt` / `hidden_panel_prompt`)

Must include:

- immutable visible anchor language
- single-component / expected count
- hidden continuation only (behind occluders)
- exclusions of sibling panels
- chroma background + canvas fidelity

**Inputs order:** (1) full source context (2) visible anchor or framed single-panel reference.

Optional second-reference framing: red box **outside** target with prompt forbidding copying guides (E009-v2 protocol).

## What not to do

- “Extract everything blue”
- Multi-object laundry lists under tight budget
- Full character recolor
- Asking for three disconnected panels in one call without anchor evidence

## Code entry points

- `nano_through.core.prompts.mask_prompt`
- `nano_through.core.prompts.complete_prompt`
- `nano_through.core.prompts.hidden_panel_prompt`
