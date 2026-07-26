#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# allow running from skill dir
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from nano_through.core.parts import parts_from_json


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("plan", type=Path)
    ap.add_argument("--price", type=float, default=float(__import__("os").environ.get("NANO_THROUGH_PRICE_PER_CALL", "0.08")))
    ap.add_argument("--currency", default=__import__("os").environ.get("NANO_THROUGH_CURRENCY", "CNY"))
    ap.add_argument("--no-mask", action="store_true")
    ap.add_argument("--no-complete", action="store_true")
    args = ap.parse_args()
    parts = parts_from_json(args.plan.read_text())
    calls = 0.0
    if not args.no_mask:
        calls += len(parts)
    if not args.no_complete:
        calls += sum(1 for p in parts if p.wants_completion)
    calls *= 1.15
    cost = calls * args.price
    print(json.dumps({
        "layers": len(parts),
        "completable": sum(1 for p in parts if p.wants_completion),
        "estimated_calls": round(calls, 2),
        "estimated_cost": round(cost, 4),
        "currency": args.currency,
        "warning_gt_200": len(parts) > 200,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
