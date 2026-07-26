#!/usr/bin/env python3
"""Configure endpoints, estimate cost, run supervised extraction, print gate results.

This is the primary agent entry for "call and supervise" 拆图 — not a chat loop.
Default is dry-run. Pass --live with API key to spend budget.

Example:
  python supervise_job.py --image hero.png --plan examples/witch30_plan.json --budget 10
  python supervise_job.py --image hero.png --preset "witch semantic (30)" --live \\
      --api-key "$NANO_THROUGH_API_KEY" --budget 4 --max-parts 2
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIL import Image

from nano_through.api.probe import probe_image_api
from nano_through.api.providers import ProviderConfig, dry_run_edit_fn, make_edit_fn
from nano_through.api.vision import VisionConfig, critique_plan, qc_caption
from nano_through.core.budget import CallBudget
from nano_through.core.job import JobRunner
from nano_through.core.parts import PRESETS, parts_from_json, parts_to_json, validate_parts
from nano_through.core.psd_export import export_psd


def _load_parts(args: argparse.Namespace):
    if args.plan:
        parts = parts_from_json(Path(args.plan).read_text(encoding="utf-8"))
    elif args.preset:
        parts = validate_parts(PRESETS[args.preset]())
    else:
        raise SystemExit("need --plan or --preset")
    if args.max_parts and args.max_parts > 0:
        parts = sorted(parts, key=lambda p: p.z)[: args.max_parts]
        # re-z for cleanliness
        for i, p in enumerate(parts, 1):
            p.z = i
        parts = validate_parts(parts)
    return parts


def main() -> int:
    ap = argparse.ArgumentParser(description="Supervise Nano-Through layer extraction job")
    ap.add_argument("--image", required=True, type=Path)
    ap.add_argument("--plan", type=Path, default=None)
    ap.add_argument("--preset", type=str, default=None)
    ap.add_argument("--budget", type=int, default=20)
    ap.add_argument("--work-dir", type=Path, default=None)
    ap.add_argument("--live", action="store_true", help="real API (spends budget)")
    ap.add_argument("--api-key", default=os.environ.get("NANO_THROUGH_API_KEY") or os.environ.get("WUYINKEJI_API_KEY", ""))
    ap.add_argument("--base-url", default=os.environ.get("NANO_THROUGH_BASE_URL", "https://api.wuyinkeji.com"))
    ap.add_argument("--task-type", default=os.environ.get("NANO_THROUGH_TASK_TYPE", "image_nanoBanana2"))
    ap.add_argument("--price", type=float, default=float(os.environ.get("NANO_THROUGH_PRICE_PER_CALL", "0.08")))
    ap.add_argument("--currency", default=os.environ.get("NANO_THROUGH_CURRENCY", "CNY"))
    ap.add_argument("--vision-endpoint", default=os.environ.get("NANO_THROUGH_VISION_ENDPOINT", ""))
    ap.add_argument("--vision-key", default=os.environ.get("NANO_THROUGH_VISION_API_KEY", ""))
    ap.add_argument("--vision-model", default=os.environ.get("NANO_THROUGH_VISION_MODEL", "gpt-4o-mini"))
    ap.add_argument("--critique-plan", action="store_true", help="call vision to critique plan before run")
    ap.add_argument("--vision-qc-rejects", action="store_true", help="caption rejected layers via vision")
    ap.add_argument("--no-mask", action="store_true")
    ap.add_argument("--no-complete", action="store_true")
    ap.add_argument("--max-parts", type=int, default=0)
    ap.add_argument("--export-psd", action="store_true")
    ap.add_argument("--poll-seconds", type=float, default=0.0, help="print snapshot every N seconds while running")
    args = ap.parse_args()

    img = Image.open(args.image).convert("RGB")
    parts = _load_parts(args)
    completable = sum(1 for p in parts if p.wants_completion)
    calls = 0.0
    if not args.no_mask:
        calls += len(parts)
    if not args.no_complete:
        calls += completable
    est_calls = calls * 1.15
    est_cost = est_calls * args.price
    print(json.dumps({
        "phase": "estimate",
        "layers": len(parts),
        "completable": completable,
        "estimated_calls": round(est_calls, 2),
        "estimated_cost": round(est_cost, 4),
        "currency": args.currency,
        "budget_limit": args.budget,
        "live": bool(args.live),
        "warning_gt_200": len(parts) > 200,
        "disclaimer": "Conceptual stage; first-call topology success not guaranteed.",
    }, ensure_ascii=False, indent=2))

    if est_calls > args.budget:
        print(json.dumps({
            "phase": "budget_warning",
            "message": f"estimated calls {est_calls:.1f} exceed hard budget {args.budget}",
            "action": "raise --budget or lower --max-parts / disable complete",
        }, ensure_ascii=False, indent=2))

    cfg = ProviderConfig(
        base_url=args.base_url,
        api_key=args.api_key,
        task_type=args.task_type,
        price_per_call=args.price,
        currency=args.currency,
        create_attempts=1,
        host_cache=str((args.work_dir or Path("jobs/supervise")) / "host_cache.json"),
    )
    print(json.dumps({"phase": "probe_image", **probe_image_api(cfg)}, ensure_ascii=False, indent=2))

    if args.critique_plan and args.vision_endpoint and args.vision_key:
        vcfg = VisionConfig(endpoint=args.vision_endpoint, api_key=args.vision_key, model=args.vision_model)
        critique = critique_plan(vcfg, parts_to_json(parts), image=img)
        print(json.dumps({"phase": "vision_plan_critique", "text": critique}, ensure_ascii=False, indent=2))
    elif args.critique_plan:
        print(json.dumps({"phase": "vision_plan_critique", "skipped": True, "reason": "missing vision endpoint/key"}, ensure_ascii=False))

    work = args.work_dir or Path("jobs") / time.strftime("supervise-%Y%m%d-%H%M%S")
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    (work / "plan.json").write_text(parts_to_json(parts), encoding="utf-8")
    budget = CallBudget(work / "budget.json", args.budget)

    if args.live:
        if not args.api_key:
            print("FATAL: --live requires --api-key or NANO_THROUGH_API_KEY", file=sys.stderr)
            return 2
        edit = make_edit_fn(cfg, budget=None)
    else:
        edit = dry_run_edit_fn()

    vision_qc = None
    if args.vision_qc_rejects and args.vision_endpoint and args.vision_key:
        vcfg = VisionConfig(endpoint=args.vision_endpoint, api_key=args.vision_key, model=args.vision_model)

        def vision_qc(im, name, contract):
            return qc_caption(vcfg, im, name, contract)

    runner = JobRunner(
        work_dir=work,
        parts=parts,
        edit_fn=edit,
        budget=budget,
        source=img,
        vision_qc=vision_qc,
    )

    # optional background poller for agent supervision UX
    stop_poll = False

    def _poll():
        while not stop_poll and runner.state.value in {"running", "paused", "idle"}:
            snap = runner.snapshot()
            print(json.dumps({"phase": "snapshot", "state": snap["state"], "current": snap["current_part"], "budget": snap["budget"]}, ensure_ascii=False))
            time.sleep(max(0.5, args.poll_seconds))

    import threading
    poll_th = None
    if args.poll_seconds and args.poll_seconds > 0:
        poll_th = threading.Thread(target=_poll, daemon=True)
        poll_th.start()

    summary = runner.run(do_mask=not args.no_mask, do_complete=not args.no_complete)
    stop_poll = True
    if poll_th:
        poll_th.join(timeout=1)

    # export
    if args.export_psd:
        layers = []
        for p in sorted(parts, key=lambda x: x.z):
            fp = work / "final" / f"{p.name}.png"
            if fp.exists():
                layers.append((p.name, Image.open(fp)))
        if layers:
            path = export_psd(layers, work / "export.psd", canvas_size=img.size)
            summary["export"] = str(path)

    # agent-facing gate report
    parts_rec = summary.get("parts") or {}
    accepted = [k for k, v in parts_rec.items() if v.get("status") == "accepted"]
    rejected = [k for k, v in parts_rec.items() if v.get("status") == "rejected"]
    skipped = [k for k, v in parts_rec.items() if v.get("status") == "skipped"]
    report = {
        "phase": "final",
        "state": summary.get("state"),
        "work_dir": str(work),
        "budget": summary.get("budget"),
        "accepted": accepted,
        "rejected": rejected,
        "skipped": skipped,
        "anchor_only": [k for k, v in parts_rec.items() if v.get("status") == "anchor_only"],
        "error": summary.get("error"),
        "rule": "Do not auto-retry rejected parts under the same budget story. Split tasks or change inputs first.",
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    (work / "agent_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if summary.get("state") == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
