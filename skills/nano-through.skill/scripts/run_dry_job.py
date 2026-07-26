#!/usr/bin/env python3
"""Offline JobRunner smoke test with dry_run_edit_fn."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from PIL import Image

from nano_through.api.providers import dry_run_edit_fn
from nano_through.core.budget import CallBudget
from nano_through.core.job import JobRunner
from nano_through.core.parts import witch30_preset


def main() -> int:
    out = Path("jobs/dry-smoke")
    out.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (256, 512), (30, 30, 40))
    # tiny plan: first 3 parts
    parts = witch30_preset()[:3]
    budget = CallBudget(out / "budget.json", limit=20)
    runner = JobRunner(out, parts, dry_run_edit_fn(), budget, img)
    summary = runner.run(do_mask=True, do_complete=True)
    print(summary["state"], summary["budget"])
    return 0 if summary.get("state") == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
