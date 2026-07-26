#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST="${1:-$HOME/.agents/skills/nano-through}"
mkdir -p "$(dirname "$DEST")"
rm -rf "$DEST"
ln -sfn "$ROOT/skills/nano-through.skill" "$DEST"
echo "Linked skill -> $DEST"
echo "Also: pip install -e $ROOT"
