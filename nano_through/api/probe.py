"""Probe image API configuration without creating a generation task."""
from __future__ import annotations

from typing import Any

import requests

from nano_through.api.providers import ProviderConfig


def probe_image_api(cfg: ProviderConfig) -> dict[str, Any]:
    out: dict[str, Any] = {
        "ok": False,
        "base_url": cfg.base_url,
        "task_type": cfg.task_type,
        "has_key": bool(cfg.api_key),
        "checks": [],
    }
    if not cfg.base_url.startswith("http"):
        out["checks"].append("base_url must start with http")
        return out
    if not cfg.api_key:
        out["checks"].append("api_key empty — live jobs will fail; dry-run still OK")
    # lightweight GET root or health-ish; ignore body
    try:
        r = requests.get(cfg.base_url.rstrip("/"), timeout=15)
        out["checks"].append(f"GET base_url status={r.status_code}")
        out["http_status"] = r.status_code
    except Exception as exc:  # noqa: BLE001
        out["checks"].append(f"GET base_url failed: {exc}")
        # still structural OK if URL parses
    out["create_path"] = cfg.create_path_template.format(task_type=cfg.task_type)
    out["query_path"] = cfg.query_path
    out["ok"] = bool(cfg.base_url.startswith("http") and cfg.task_type)
    out["note"] = "Probe does not call async create(); no generation spend."
    return out
