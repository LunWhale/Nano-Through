"""Composite final layers and compare to source (reconstruction QC)."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

import numpy as np
from PIL import Image


def composite_layers(
    layers: Iterable[tuple[str, Image.Image]],
    canvas_size: tuple[int, int],
) -> Image.Image:
    canvas = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
    for _name, im in layers:
        im = im.convert("RGBA")
        if im.size != canvas_size:
            im = im.resize(canvas_size, Image.LANCZOS)
        canvas = Image.alpha_composite(canvas, im)
    return canvas


def reconstruction_report(
    source: Image.Image,
    composite: Image.Image,
    *,
    threshold: int = 16,
) -> dict:
    src = np.asarray(source.convert("RGB"), dtype=np.int16)
    cmp = np.asarray(composite.convert("RGBA"))
    # composite on green then to RGB for fair compare if needed — use RGB over black
    rgb = cmp[..., :3].astype(np.int16)
    alpha = cmp[..., 3:4].astype(np.float32) / 255.0
    # where transparent, treat as green screen bg for compare optional; use source underlay
    blended = (rgb * alpha + src * (1.0 - alpha)).astype(np.int16)
    diff = np.abs(blended - src).max(axis=2)
    return {
        "max_diff": int(diff.max()) if diff.size else 0,
        "mean_diff": float(diff.mean()) if diff.size else 0.0,
        "bad_pixels_gt_threshold": int((diff > threshold).sum()),
        "threshold": threshold,
        "canvas": list(source.size),
    }


def report_from_job_dir(job_dir: Path, source: Image.Image | None = None) -> dict:
    job_dir = Path(job_dir)
    if source is None:
        source = Image.open(job_dir / "source.png").convert("RGB")
    final = job_dir / "final"
    layers = []
    for fp in sorted(final.glob("*.png")):
        layers.append((fp.stem, Image.open(fp)))
    if not layers:
        return {"ok": False, "error": "no final layers"}
    comp = composite_layers(layers, source.size)
    comp.save(job_dir / "reconstruction_composite.png")
    rep = reconstruction_report(source, comp)
    rep["ok"] = rep["max_diff"] <= 16
    (job_dir / "reconstruction_report.json").write_text(
        __import__("json").dumps(rep, indent=2), encoding="utf-8"
    )
    return rep
