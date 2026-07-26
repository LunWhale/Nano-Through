from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

_DIR = Path(__file__).resolve().parent


@lru_cache(maxsize=16)
def load_locale(code: str) -> dict:
    path = _DIR / f"{code}.json"
    if not path.exists():
        path = _DIR / "en.json"
    return json.loads(path.read_text(encoding="utf-8"))


def available_locales() -> list[str]:
    return sorted(p.stem for p in _DIR.glob("*.json"))


def t(key: str, locale: str = "en", **kwargs) -> str:
    data = load_locale(locale)
    # fallback chain: locale -> en -> key
    text = data.get(key)
    if text is None:
        text = load_locale("en").get(key, key)
    if kwargs:
        try:
            return text.format(**kwargs)
        except Exception:
            return text
    return text
