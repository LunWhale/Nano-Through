"""Optional vision / LLM endpoint for plan critique and QC captions.

OpenAI-compatible POST {endpoint}/chat/completions (or full URL if endpoint
already ends with /chat/completions). Used for supervision assistance only —
never as a substitute for generation contracts.
"""
from __future__ import annotations

import base64
import io
import json
from dataclasses import dataclass
from typing import Any

import requests
from PIL import Image


@dataclass
class VisionConfig:
    endpoint: str = ""
    api_key: str = ""
    model: str = "gpt-4o-mini"
    timeout: int = 120


def _b64_image(im: Image.Image, max_side: int = 1024) -> str:
    im = im.convert("RGB")
    w, h = im.size
    scale = min(1.0, max_side / max(w, h))
    if scale < 1.0:
        im = im.resize((round(w * scale), round(h * scale)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _url(endpoint: str) -> str:
    e = endpoint.rstrip("/")
    if e.endswith("/chat/completions"):
        return e
    return e + "/chat/completions"


def vision_chat(
    cfg: VisionConfig,
    *,
    system: str,
    user: str,
    image: Image.Image | None = None,
) -> str:
    if not cfg.endpoint or not cfg.api_key:
        raise RuntimeError("vision endpoint and api_key required")
    content: list[dict[str, Any]] = [{"type": "text", "text": user}]
    if image is not None:
        b64 = _b64_image(image)
        content.append({
            "type": "image_url",
            "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
        })
    payload = {
        "model": cfg.model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": content},
        ],
        "temperature": 0.2,
    }
    headers = {
        "Authorization": f"Bearer {cfg.api_key}",
        "Content-Type": "application/json",
    }
    r = requests.post(_url(cfg.endpoint), headers=headers, json=payload, timeout=cfg.timeout)
    r.raise_for_status()
    body = r.json()
    try:
        return body["choices"][0]["message"]["content"]
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"vision bad response: {body!r}") from exc


def critique_plan(cfg: VisionConfig, plan_json: str, image: Image.Image | None = None) -> str:
    system = (
        "You are a Live2D layer-planning reviewer. Be concrete and skeptical. "
        "Prefer single-component parts. Flag multi-panel completion risks, missing L/R splits, "
        "and expected_components that may not match visible anchors."
    )
    user = (
        "Review this extraction plan JSON. List risks, required splits, and budget impact. "
        "Plan:\n" + plan_json[:12000]
    )
    return vision_chat(cfg, system=system, user=user, image=image)


def qc_caption(cfg: VisionConfig, image: Image.Image, part_name: str, contract: dict) -> str:
    system = "You describe why a layer candidate may fail Live2D extraction QC. Short bullets."
    user = (
        f"Part={part_name}. Contract metrics={json.dumps(contract, ensure_ascii=False)[:2000]}. "
        "Describe visible defects if any."
    )
    return vision_chat(cfg, system=system, user=user, image=image)


def probe_vision(cfg: VisionConfig) -> dict[str, Any]:
    """Cheap text-only probe (may still cost a small vision/LLM call)."""
    if not cfg.endpoint:
        return {"ok": False, "error": "empty endpoint"}
    if not cfg.api_key:
        return {"ok": False, "error": "empty api_key"}
    try:
        text = vision_chat(
            cfg,
            system="Reply with exactly: PONG",
            user="ping",
            image=None,
        )
        return {"ok": True, "reply": text[:200], "endpoint": cfg.endpoint, "model": cfg.model}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}
