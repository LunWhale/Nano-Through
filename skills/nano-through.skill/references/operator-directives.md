# Operator directives (non-chat harness)

The WebUI and `supervise_job.py` share the same JobRunner state machine.

## Actions

| Action | Effect | When to use |
|--------|--------|-------------|
| pause | Freeze before the next part; in-flight API call still finishes | User wants to inspect cost or change plan |
| resume | Leave PAUSED → RUNNING | Continue after pause |
| skip | Skip current or named part (no API spend for that part) | Known-bad part or out-of-scope accessory |
| stop | Terminal STOPPED; no further parts | Budget panic / wrong image |
| note | Append human message to `directives.jsonl` + events | Audit trail only |

## Persistence

- `directives.jsonl` — one JSON object per directive
- `events.jsonl` — part_start/api_call/part_end/vision_qc/error
- `summary.json` — partial after each part; final on completion
- `budget.json` — hard ledger (`used`/`limit`/`log`)

## Agent supervision loop (headless)

```bash
# 1) estimate + dry-run smoke
python skills/nano-through.skill/scripts/supervise_job.py \
  --image hero.png --preset "witch semantic (30)" --budget 20 --max-parts 3

# 2) optional vision plan critique (separate spend on vision provider)
python skills/nano-through.skill/scripts/supervise_job.py \
  --image hero.png --plan plan.json --critique-plan \
  --vision-endpoint "$NANO_THROUGH_VISION_ENDPOINT" \
  --vision-key "$NANO_THROUGH_VISION_API_KEY" --budget 1 --max-parts 0
# (use critique only; set max-parts 0 not supported — omit run by dry estimate path)

# 3) live with hard budget and poll snapshots
python skills/nano-through.skill/scripts/supervise_job.py \
  --image hero.png --plan plan.json --live --budget 6 --max-parts 3 \
  --poll-seconds 5 --vision-qc-rejects \
  --api-key "$NANO_THROUGH_API_KEY"
```

On `rejected`: read `debug/<part>_contract.json` and `review/<part>_three_bg.png`.  
**Do not** re-call the same logical part automatically. Split panels or fix anchors first.

## WebUI buttons

Monitor tab maps 1:1 to `JobRunner.push_directive`. Prefer buttons over free-form chat.
