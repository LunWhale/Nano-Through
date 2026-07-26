# Provider setup

## Image generation (required)

Default integration target: **wuyinkeji-compatible async image edit** with task type `image_nanoBanana2`.

Environment variables (preferred):

```bash
export NANO_THROUGH_API_KEY="..."      # or WUYINKEJI_API_KEY
export NANO_THROUGH_BASE_URL="https://api.wuyinkeji.com"
export NANO_THROUGH_TASK_TYPE="image_nanoBanana2"
export NANO_THROUGH_PRICE_PER_CALL="0.08"
export NANO_THROUGH_CURRENCY="CNY"
```

`ProviderConfig` fields:

| Field | Meaning |
|-------|---------|
| base_url | API root |
| api_key | secret; never commit |
| task_type | model route id |
| create_path / query_path | override if vendor paths differ |
| create_attempts | **keep 1** unless user explicitly allows paid retries |
| price_per_call / currency | estimate only, not billing |

## Vision model (optional)

Used only for:

- critiquing a layer plan
- captioning reject reasons for humans

Never use vision alone as a pass/fail substitute for `evaluate_candidate`.

```bash
export NANO_THROUGH_VISION_ENDPOINT="https://..."
export NANO_THROUGH_VISION_API_KEY="..."
```

## Dual-image calls

Pass B must send:

1. full source context image
2. visible anchor (or framed single-panel reference)

Same canvas size required. Mismatched sizes caused historical registration failures.

## Budget

```python
from nano_through.core.budget import CallBudget
budget = CallBudget(path, limit=N)
# make_edit_fn(..., budget=budget) reserves 1 call per create
```

If the vendor needs create+poll, **only create** consumes budget (one logical generation).
