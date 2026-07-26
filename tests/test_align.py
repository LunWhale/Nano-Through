from __future__ import annotations

import numpy as np
from PIL import Image

from nano_through.core.align import align_b_to_a


def test_align_identity_high_iou():
    a = np.zeros((64, 64), dtype=np.uint8)
    a[20:40, 20:40] = 1
    b = np.zeros((64, 64, 4), dtype=np.uint8)
    b[20:40, 20:40] = (40, 80, 180, 255)
    out, iou = align_b_to_a(a, b, iou_min=0.05)
    assert out is not None
    assert iou > 0.5


def test_align_shifted_recovers():
    a = np.zeros((80, 80), dtype=np.uint8)
    a[30:50, 30:50] = 1
    b = np.zeros((80, 80, 4), dtype=np.uint8)
    b[25:45, 35:55] = (40, 80, 180, 255)  # shifted
    out, iou = align_b_to_a(a, b, iou_min=0.05)
    assert out is not None
    assert iou > 0.2
