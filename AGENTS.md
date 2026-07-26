# Agent notes for Nano-Through

This repository is a **conceptual, low-completion** Live2D-oriented layer extraction harness.

## Do

- Use `skills/nano-through.skill/` as the skill package.
- Prefer `scripts/supervise_job.py` for headless supervision.
- Keep `create_attempts=1` and honor `CallBudget`.
- Tell users honestly when contracts reject candidates.

## Don't

- Present this as production-ready auto-拆图.
- Burn budget with silent retries.
- Skip generation contracts.

## Package entry points

- CLI WebUI: `nano-through` or `python -m nano_through.webui.app`
- Library: `nano_through.core`, `nano_through.api`
- Comfy: `comfy_web_install` → ComfyUI `custom_nodes`
