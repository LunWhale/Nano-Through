"""Generation contracts: detect bad candidates; never invent success.

Post-processing can protect source pixels and clip illegal regions, but it
cannot fix wrong topology. Contracts must reject incomplete / merged results.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import cv2
import numpy as np
from PIL import Image


@dataclass
class GenerationManifest:
    name: str
    semantic_class: str = ""
    exclusions: tuple[str, ...] = ()
    expected_components: int | None = 1
    min_visible_coverage: float = 0.98
    max_outside_allowed: float = 0.0
    min_anchor_connected: float = 0.15
    min_largest_component: float = 0.25
    max_border_pixels: int = 0
    max_material_contamination: float = 0.12
    allowed_material: str = ""
    hidden_allowed: np.ndarray | None = None
    visible_anchor: np.ndarray | None = None
    raw_max_outside_allowed: float = 0.05


def build_hidden_corridor(anchor_mask: np.ndarray, radius: int = 96) -> np.ndarray:
    """Dilate visible anchor into a legal hidden-completion corridor."""
    mask = (anchor_mask.astype(np.uint8) > 0).astype(np.uint8)
    if radius <= 0:
        return mask.astype(bool)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (radius * 2 + 1, radius * 2 + 1))
    dil = cv2.dilate(mask, k, iterations=1)
    return dil.astype(bool)


def _components(mask: np.ndarray, min_area: int = 8) -> int:
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    return sum(int(stats[i, cv2.CC_STAT_AREA]) >= min_area for i in range(1, n))


def _material_ok(rgb: np.ndarray, alpha: np.ndarray, material: str) -> float:
    if not material or not alpha.any():
        return 0.0
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    m = material.lower()
    if m in {"blue", "bluish"}:
        good = (h >= 90) & (h <= 150) & (s >= 35)
    elif m in {"black", "dark"}:
        good = v < 80
    elif m in {"skin"}:
        good = (h >= 5) & (h <= 35) & (s >= 20) & (v > 60)
    elif m in {"hair", "white hair", "silver"}:
        good = (s < 60) & (v > 90)
    else:
        return 0.0
    bad = alpha & ~good
    return float(bad.sum() / max(1, alpha.sum()))


def evaluate_candidate(
    candidate: Image.Image,
    anchor: Image.Image,
    manifest: GenerationManifest,
) -> dict[str, Any]:
    cand = np.asarray(candidate.convert("RGBA"))
    anc = np.asarray(anchor.convert("RGBA"))
    alpha = cand[..., 3] > 8
    vis = anc[..., 3] > 8
    if manifest.visible_anchor is not None:
        vis = manifest.visible_anchor.astype(bool)
    allowed = manifest.hidden_allowed
    if allowed is None:
        allowed = build_hidden_corridor(vis, 96)
    legal = allowed | vis

    outside = float((alpha & ~legal).sum() / max(1, alpha.sum()))
    coverage = float((alpha & vis).sum() / max(1, vis.sum())) if vis.any() else 1.0
    comps = _components(alpha)
    border = int(alpha[0].sum() + alpha[-1].sum() + alpha[:, 0].sum() + alpha[:, -1].sum())
    contamination = _material_ok(cand[..., :3], alpha, manifest.allowed_material)

    reasons: list[str] = []
    if coverage < manifest.min_visible_coverage:
        reasons.append(f"visible_coverage={coverage:.4f}<{manifest.min_visible_coverage:.4f}")
    if outside > manifest.max_outside_allowed:
        reasons.append(f"outside_allowed={outside:.4f}>{manifest.max_outside_allowed:.4f}")
    if manifest.expected_components is not None and comps != manifest.expected_components:
        reasons.append(f"components={comps}!={manifest.expected_components}")
    if border > manifest.max_border_pixels:
        reasons.append(f"border_pixels={border}>{manifest.max_border_pixels}")
    if contamination > manifest.max_material_contamination:
        reasons.append(
            f"material_contamination={contamination:.4f}>{manifest.max_material_contamination:.4f}"
        )

    return {
        "ok": not reasons,
        "reasons": reasons,
        "visible_coverage": round(coverage, 4),
        "outside_allowed_fraction": round(outside, 4),
        "components": comps,
        "border_pixels": border,
        "material_contamination_fraction": round(contamination, 4),
        "alpha_pixels": int(alpha.sum()),
        "anchor_pixels": int(vis.sum()),
    }


def protect_and_clip(
    candidate: Image.Image,
    anchor: Image.Image,
    manifest: GenerationManifest,
) -> Image.Image:
    """Force visible source pixels; zero illegal generated pixels.

    Cannot repair missing topology — only protect and clip.
    """
    cand = np.asarray(candidate.convert("RGBA")).copy()
    anc = np.asarray(anchor.convert("RGBA"))
    vis = anc[..., 3] > 8
    if manifest.visible_anchor is not None:
        vis = manifest.visible_anchor.astype(bool)
    allowed = manifest.hidden_allowed
    if allowed is None:
        allowed = build_hidden_corridor(vis, 96)
    legal = allowed | vis
    alpha = cand[..., 3] > 8
    cand[~legal, 3] = 0
    cand[cand[..., 3] == 0, :3] = 0
    # source pixels always win on the visible anchor
    cand[vis, :3] = anc[vis, :3]
    cand[vis, 3] = anc[vis, 3]
    return Image.fromarray(cand, "RGBA")
