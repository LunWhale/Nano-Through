"""Green-screen / chroma key utilities."""
from __future__ import annotations

import numpy as np
from PIL import Image


def remove_chroma(image: Image.Image, key: str = "green", tol: int = 55) -> Image.Image:
    """Return RGBA with keyed background made transparent.

    key: 'green' | 'magenta' | 'blue'
    """
    rgba = image.convert("RGBA")
    arr = np.asarray(rgba).copy()
    r, g, b, a = arr[..., 0], arr[..., 1], arr[..., 2], arr[..., 3]
    if key == "green":
        mask = (g.astype(np.int16) - np.maximum(r, b).astype(np.int16)) > tol
        # also pure neon greens
        mask |= (g > 200) & (r < 80) & (b < 80)
    elif key == "magenta":
        mask = (np.maximum(r, b).astype(np.int16) - g.astype(np.int16)) > tol
    else:  # blue
        mask = (b.astype(np.int16) - np.maximum(r, g).astype(np.int16)) > tol
    arr[mask, 3] = 0
    arr[arr[..., 3] == 0, :3] = 0
    return Image.fromarray(arr, "RGBA")
