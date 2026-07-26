#!/usr/bin/env python3
"""Validate provider config without spending a generation call."""
from __future__ import annotations

import argparse
import os
import sys


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--base-url", default=os.environ.get("NANO_THROUGH_BASE_URL", "https://api.wuyinkeji.com"))
    p.add_argument("--api-key", default=os.environ.get("NANO_THROUGH_API_KEY") or os.environ.get("WUYINKEJI_API_KEY", ""))
    p.add_argument("--task-type", default=os.environ.get("NANO_THROUGH_TASK_TYPE", "image_nanoBanana2"))
    args = p.parse_args()
    ok = True
    if not args.base_url.startswith("http"):
        print("FAIL: base-url must start with http"); ok = False
    else:
        print(f"OK base-url={args.base_url}")
    if not args.api_key:
        print("WARN: api-key empty (dry-run only)")
    else:
        print(f"OK api-key set (len={len(args.api_key)})")
    print(f"OK task-type={args.task_type}")
    print("No network create() performed.")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
