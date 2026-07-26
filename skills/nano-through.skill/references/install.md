# Install the skill into an agent

## As a folder skill

Copy or symlink:

```bash
ln -s /path/to/Nano-Through/skills/nano-through.skill ~/.agents/skills/nano-through
# or for pi/claude skills directories your product uses
```

Ensure the Nano-Through package is importable:

```bash
pip install -e /path/to/Nano-Through
```

## Agent bootstrap checklist

1. Read `SKILL.md`
2. Run `scripts/check_provider.py`
3. Load or build a plan (`examples/*.json` or presets)
4. Run `scripts/estimate_cost.py` and show the user
5. Prefer dry-run `scripts/run_dry_job.py` before paid calls
6. Only then configure API key and start JobRunner / WebUI

## Environment

```bash
export NANO_THROUGH_API_KEY=...
export NANO_THROUGH_BASE_URL=https://api.wuyinkeji.com
export NANO_THROUGH_TASK_TYPE=image_nanoBanana2
export NANO_THROUGH_PRICE_PER_CALL=0.08
export NANO_THROUGH_CURRENCY=CNY
# optional vision
export NANO_THROUGH_VISION_ENDPOINT=...
export NANO_THROUGH_VISION_API_KEY=...
```
