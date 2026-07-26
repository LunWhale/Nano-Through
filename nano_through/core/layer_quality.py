"""Extra layer quality metrics for review dashboards."""
from __future__ import annotations

import numpy as np
from PIL import Image


def alpha_stats(im: Image.Image) -> dict:
    a = np.asarray(im.convert("RGBA"))[..., 3]
    mask = a > 8
    return {
        "alpha_pixels": int(mask.sum()),
        "alpha_fraction": float(mask.mean()),
        "bbox": list(Image.fromarray(a).getbbox() or (0, 0, 0, 0)),
        "mean_alpha": float(a[mask].mean()) if mask.any() else 0.0,
    }


def edge_touch(im: Image.Image) -> int:
    a = np.asarray(im.convert("RGBA"))[..., 3] > 8
    if a.size == 0:
        return 0
    return int(a[0].sum() + a[-1].sum() + a[:, 0].sum() + a[:, -1].sum())
