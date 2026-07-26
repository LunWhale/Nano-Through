"""Public image hosting for APIs that only accept reference-image URLs.

Providers tried in order until one succeeds. Cache by content hash.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import requests

_PROVIDERS = ("picui", "0x0.st", "catbox", "litterbox")


def _upload_picui(data: bytes, name: str) -> str:
    r = requests.post(
        "https://picui.cn/api/v1/upload",
        files={"file": (name, data, "image/png")},
        timeout=60,
    )
    r.raise_for_status()
    body = r.json()
    url = (
        (body.get("data") or {}).get("links", {}).get("url")
        or (body.get("data") or {}).get("url")
        or body.get("url")
    )
    if not url:
        raise RuntimeError(f"picui: no url in {body!r}")
    return str(url)


def _upload_0x0(data: bytes, name: str) -> str:
    r = requests.post("https://0x0.st", files={"file": (name, data)}, timeout=60)
    r.raise_for_status()
    url = r.text.strip()
    if not url.startswith("http"):
        raise RuntimeError(f"0x0.st: {url[:120]}")
    return url


def _upload_catbox(data: bytes, name: str) -> str:
    r = requests.post(
        "https://catbox.moe/user/api.php",
        data={"reqtype": "fileupload"},
        files={"fileToUpload": (name, data)},
        timeout=90,
    )
    r.raise_for_status()
    url = r.text.strip()
    if not url.startswith("http"):
        raise RuntimeError(f"catbox: {url[:120]}")
    return url


def _upload_litterbox(data: bytes, name: str) -> str:
    r = requests.post(
        "https://litterbox.catbox.moe/resources/internals/api.php",
        data={"reqtype": "fileupload", "time": "72h"},
        files={"fileToUpload": (name, data)},
        timeout=90,
    )
    r.raise_for_status()
    url = r.text.strip()
    if not url.startswith("http"):
        raise RuntimeError(f"litterbox: {url[:120]}")
    return url


_UPLOADERS = {
    "picui": _upload_picui,
    "0x0.st": _upload_0x0,
    "catbox": _upload_catbox,
    "litterbox": _upload_litterbox,
}


def upload_image(
    data: bytes,
    *,
    cache_path: Path | None = None,
    filename: str = "image.png",
) -> str:
    """Upload PNG bytes; return public URL. Cache by sha256 when cache_path set."""
    h = hashlib.sha256(data).hexdigest()
    cache: dict = {}
    if cache_path and cache_path.exists():
        try:
            cache = json.loads(cache_path.read_text())
        except Exception:  # noqa: BLE001
            cache = {}
        if h in cache and str(cache[h]).startswith("http"):
            return str(cache[h])

    errors: list[str] = []
    for name in _PROVIDERS:
        try:
            url = _UPLOADERS[name](data, filename)
            if cache_path:
                cache[h] = url
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                cache_path.write_text(json.dumps(cache, indent=2))
            return url
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{name}: {exc}")
            time.sleep(0.3)
    raise RuntimeError("all hosters failed: " + " | ".join(errors[:4]))
