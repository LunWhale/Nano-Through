#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from nano_through.core.parts import parts_from_json, validate_parts


def main() -> int:
    plan = Path(sys.argv[1]).read_text() if len(sys.argv) > 1 else sys.stdin.read()
    parts = validate_parts(parts_from_json(plan))
    print(f"OK {len(parts)} parts")
    for p in parts:
        print(f"  z={p.z:3d} {p.name:28s} group={p.group:10s} complete={p.wants_completion} clip_to={p.clip_to or '-'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
