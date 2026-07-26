"""Provider adapters for Nano Banana-class image edit APIs.

Default route: wuyinkeji async image_nanoBanana2
  POST /api/async/{task_type}  {prompt, urls: [public urls]}
  poll GET /api/async/detail?key=KEY&id=ID
  status 0/1 pending, 2 success (result urls), 3 failed

Never hardcode secrets. JobRunner owns CallBudget.reserve(); pass budget=None here
when used under JobRunner to avoid double counting.
"""
from __future__ import annotations

import io
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import requests
from PIL import Image

from nano_through.api.hosting import upload_image
from nano_through.core.budget import CallBudget


@dataclass
class ProviderConfig:
    name: str = "wuyinkeji"
    base_url: str = "https://api.wuyinkeji.com"
    api_key: str = ""
    task_type: str = "image_nanoBanana2"
    create_path_template: str = "/api/async/{task_type}"
    query_path: str = "/api/async/detail"
    price_per_call: float = 0.08
    currency: str = "CNY"
    timeout: int = 300
    poll_interval: float = 2.0
    create_attempts: int = 1
    host_cache: str = "jobs/host_cache.json"
    extra_headers: dict[str, str] = field(default_factory=dict)
    vision_endpoint: str = ""
    vision_api_key: str = ""


def estimate_cost_per_call(cfg: ProviderConfig) -> float:
    return float(cfg.price_per_call)


EditFn = Callable[..., bytes]


def make_edit_fn(
    cfg: ProviderConfig,
    *,
    budget: CallBudget | None = None,
    part: str = "",
    phase: str = "",
) -> EditFn:
    session = requests.Session()

    def edit(
        task_type: str,
        image_bytes: bytes,
        prompt: str,
        *,
        size: str = "1024x1024",
        quality: str = "high",
        extra_images: list[bytes] | None = None,
    ) -> bytes:
        if budget is not None:
            budget.reserve(1, part=part, phase=phase)

        tt = task_type or cfg.task_type
        cache = Path(cfg.host_cache)
        urls: list[str] = [upload_image(image_bytes, cache_path=cache, filename="context.png")]
        if extra_images:
            for i, blob in enumerate(extra_images):
                urls.append(upload_image(blob, cache_path=cache, filename=f"ref{i+2}.png"))

        create_path = cfg.create_path_template.format(task_type=tt)
        create_url = cfg.base_url.rstrip("/") + create_path
        # wuyinkeji commonly accepts key as query or form field
        payload = {
            "prompt": prompt,
            "urls": urls,
            "size": size,
            "quality": quality,
        }
        headers = {"Authorization": cfg.api_key, **cfg.extra_headers}
        params = {"key": cfg.api_key}

        last_err: Exception | None = None
        task_id = None
        for attempt in range(max(1, int(cfg.create_attempts))):
            try:
                # JSON body with urls list (see-through-pro style)
                resp = session.post(
                    create_url,
                    headers={**headers, "Content-Type": "application/json"},
                    params=params,
                    json=payload,
                    timeout=60,
                )
                if resp.status_code >= 400:
                    # fallback form-encoded urls as comma list
                    form = {
                        "prompt": prompt,
                        "urls": ",".join(urls),
                        "size": size,
                        "quality": quality,
                        "key": cfg.api_key,
                    }
                    resp = session.post(create_url, headers=headers, data=form, timeout=60)
                resp.raise_for_status()
                body = resp.json()
                data = body.get("data") or body
                task_id = data.get("id") or data.get("task_id") or body.get("id")
                if not task_id:
                    # immediate url
                    img_url = data.get("url") or data.get("image_url")
                    if img_url:
                        return _download(session, str(img_url))
                    raise RuntimeError(f"create: no task id in {body!r}")
                break
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                if attempt + 1 >= max(1, int(cfg.create_attempts)):
                    raise
                time.sleep(1.5 * (attempt + 1))
        if task_id is None:
            raise RuntimeError(f"create failed: {last_err}")

        detail = cfg.base_url.rstrip("/") + cfg.query_path
        deadline = time.time() + cfg.timeout
        while time.time() < deadline:
            r = session.get(
                detail,
                headers=headers,
                params={"key": cfg.api_key, "id": task_id},
                timeout=30,
            )
            r.raise_for_status()
            body = r.json()
            data = body.get("data") or body
            st = data.get("status", data.get("state"))
            # numeric or string
            if st in (2, "2", "succeeded", "success", "completed", "done", "finish"):
                result = data.get("result") or data.get("images") or data.get("url")
                if isinstance(result, list) and result:
                    img_url = result[0]
                elif isinstance(result, str):
                    img_url = result
                else:
                    img_url = data.get("url") or data.get("image_url")
                if not img_url:
                    raise RuntimeError(f"success without url: {body!r}")
                return _download(session, str(img_url))
            if st in (3, "3", "failed", "error", "fail"):
                raise RuntimeError(f"task failed: {body!r}")
            time.sleep(cfg.poll_interval)
        raise TimeoutError(f"task {task_id} timed out after {cfg.timeout}s")

    return edit


def _download(session: requests.Session, url: str) -> bytes:
    r = session.get(url, timeout=120)
    r.raise_for_status()
    Image.open(io.BytesIO(r.content)).verify()
    # re-open after verify
    im = Image.open(io.BytesIO(r.content)).convert("RGBA")
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


def dry_run_edit_fn(color: tuple[int, int, int] = (40, 80, 180)) -> EditFn:
    """Offline stub: translucent rectangle on green screen."""

    def edit(task_type: str, image_bytes: bytes, prompt: str, **kw: Any) -> bytes:
        base = Image.open(io.BytesIO(image_bytes)).convert("RGBA")
        w, h = base.size
        out = Image.new("RGBA", (w, h), (0, 255, 0, 255))
        blob = Image.new("RGBA", (max(8, w // 4), max(8, h // 3)), (*color, 220))
        out.paste(blob, (w // 2 - blob.width // 2, h // 2 - blob.height // 2), blob)
        buf = io.BytesIO()
        out.save(buf, "PNG")
        return buf.getvalue()

    return edit
