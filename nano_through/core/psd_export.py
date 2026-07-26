"""Minimal PSD export for layer stacks.

blend_mode / clip_to are stored as layer names metadata for now; full blend-mode
write depends on psd-tools capabilities and is incomplete.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterable

from PIL import Image

try:
    from psd_tools import PSDImage
    from psd_tools.api.layers import PixelLayer
    HAS_PSD = True
except Exception:  # noqa: BLE001
    HAS_PSD = False


def export_psd(
    layers: Iterable[tuple[str, Image.Image]],
    out_path: str | Path,
    *,
    canvas_size: tuple[int, int] | None = None,
) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    layers = list(layers)
    if not layers:
        raise ValueError("no layers")
    if canvas_size is None:
        canvas_size = layers[0][1].size
    if not HAS_PSD:
        # fallback: write a directory of PNGs + manifest
        d = out_path.with_suffix("")
        d.mkdir(parents=True, exist_ok=True)
        for name, im in layers:
            im.convert("RGBA").save(d / f"{name}.png")
        (d / "README.txt").write_text(
            "psd-tools not installed; exported PNG stack instead of PSD.\n"
        )
        return d

    psd = PSDImage.new(mode="RGBA", size=canvas_size, color=(0, 0, 0, 0))
    # bottom to top: lower z first
    for name, im in layers:
        im = im.convert("RGBA").resize(canvas_size, Image.LANCZOS) if im.size != canvas_size else im.convert("RGBA")
        layer = PixelLayer.frompil(im, psd, name=name)
        psd.append(layer)
    psd.save(out_path)
    return out_path
