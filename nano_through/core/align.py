"""Register completion candidates onto visible anchors (from See-Through lessons)."""
from __future__ import annotations

import numpy as np
from PIL import Image


def align_b_to_a(
    a_bin: np.ndarray,
    b_rgba: np.ndarray,
    scales: tuple[float, ...] | None = None,
    iou_min: float = 0.10,
) -> tuple[np.ndarray | None, float]:
    """Find scale+translation maximizing IoU of B alpha onto A; apply to B RGBA."""
    if scales is None:
        scales = tuple(float(x) for x in np.linspace(0.4, 1.6, 25))
    b_bin = (b_rgba[..., 3] > 8).astype(np.uint8)
    if a_bin.sum() == 0 or b_bin.sum() == 0:
        return (b_rgba if a_bin.sum() == 0 else None), 1.0

    m = 384.0 / max(a_bin.shape)
    shp = (max(8, int(a_bin.shape[1] * m)), max(8, int(a_bin.shape[0] * m)))
    a_s = np.array(Image.fromarray((a_bin.astype(np.uint8) * 255)).resize(shp, Image.NEAREST)) > 127
    a_s = a_s.astype(np.uint8)
    a_area = float(a_s.sum())
    best: tuple[tuple[float, int, int], float] = ((1.0, 0, 0), -1.0)

    for s in scales:
        nh = max(1, int(a_s.shape[0] * s))
        nw = max(1, int(a_s.shape[1] * s))
        b_ss = np.array(
            Image.fromarray((b_bin * 255).astype(np.uint8)).resize((nw, nh), Image.NEAREST)
        ) > 127
        b_ss = b_ss.astype(np.uint8)
        # pad/crop to a_s shape and FFT shift
        canvas = np.zeros_like(a_s)
        h = min(a_s.shape[0], b_ss.shape[0])
        w = min(a_s.shape[1], b_ss.shape[1])
        canvas[:h, :w] = b_ss[:h, :w]
        dy, dx = _fft_best_shift(a_s, canvas)
        shifted = np.roll(np.roll(canvas, dy, axis=0), dx, axis=1)
        inter = float((a_s & shifted).sum())
        union = a_area + float(shifted.sum()) - inter
        iou = inter / max(1.0, union)
        if iou > best[1]:
            best = ((s, dy, dx), iou)

    (s, dy, dx), iou = best
    if iou < iou_min:
        return None, float(iou)

    H, W = b_rgba.shape[:2]
    b_img = Image.fromarray(b_rgba, "RGBA")
    b_scaled = b_img.resize((max(1, int(W * s)), max(1, int(H * s))), Image.LANCZOS)
    canvas_im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # invert downscale factor for full-res shift
    canvas_im.paste(b_scaled, (int(round(dx / m)), int(round(dy / m))), b_scaled)
    return np.asarray(canvas_im), float(iou)


def _fft_best_shift(a: np.ndarray, b: np.ndarray) -> tuple[int, int]:
    """Integer shift maximizing correlation of binary masks."""
    a = a.astype(np.float32)
    b = b.astype(np.float32)
    fa = np.fft.fftn(a)
    fb = np.fft.fftn(b)
    corr = np.fft.ifftn(fa * np.conj(fb)).real
    peak = np.unravel_index(int(np.argmax(corr)), corr.shape)
    dy = int(peak[0] if peak[0] < a.shape[0] // 2 else peak[0] - a.shape[0])
    dx = int(peak[1] if peak[1] < a.shape[1] // 2 else peak[1] - a.shape[1])
    return dy, dx
