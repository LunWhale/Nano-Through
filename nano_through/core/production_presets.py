"""Production Live2D presets with exact 80/150/250-layer contracts.

The tiers grow along three meaningful axes: semantic articulation, independent
hair/cloth physics units, and clipped rendering overlays (shadow/highlight/
line art). Overlay layers never request hidden-region completion.
"""
from __future__ import annotations

from .parts import PartSpec

Def = tuple[str, str, str, bool]


def _defs(names: list[str], group: str, template: str, major: bool = False) -> list[Def]:
    return [(name, template.format(part=name.replace("_", " ")), group, major) for name in names]


def _semantic_defs(tier: int) -> list[Def]:
    result: list[Def] = []
    result += _defs(["effect_back"], "misc", "the complete rear atmospheric effect")
    result += _defs(
        ["hair_back", "hair_nape", "hair_side_L", "hair_side_R", "hair_bang_outer_L",
         "hair_bang_inner_L", "hair_bang_center", "hair_bang_inner_R",
         "hair_bang_outer_R", "hair_ahoge"],
        "hair", "the complete {part} hair bundle with hidden roots restored", True,
    )
    result += _defs(
        ["neck", "chest", "waist", "pelvis", "shoulder_L", "shoulder_R",
         "upper_arm_L", "forearm_L", "hand_L", "upper_arm_R", "forearm_R", "hand_R",
         "thigh_L", "calf_L", "foot_L", "thigh_R", "calf_R", "foot_R"],
        "body", "the complete anatomical {part} skin segment through its joint overlaps", True,
    )
    result += _defs(
        ["sock_L", "sock_R", "shoe_L", "shoe_R", "bottom_back", "bottom_front",
         "bottom_waistband", "top_back", "top_front", "collar_back", "collar_front",
         "sleeve_L", "sleeve_R", "top_hem"],
        "cloth", "the complete {part} garment component including joint underdraw", True,
    )
    result += _defs(
        ["belt_band", "belt_buckle", "neck_accessory", "body_accessory",
         "held_accessory", "ear_accessory_L", "ear_accessory_R"],
        "accessory", "the complete {part} accessory without neighboring objects",
    )
    result += _defs(
        ["face_base", "ear_L", "ear_R"], "face",
        "the complete blank {part} skin without hair or facial features", True,
    )
    result += _defs(["nose", "blush_L", "blush_R"], "face", "only the {part} facial feature")
    for side in ("L", "R"):
        result += _defs(
            [f"eye_white_{side}", f"eye_iris_{side}", f"eye_pupil_{side}",
             f"eye_highlight_{side}", f"eye_lash_upper_{side}",
             f"eye_lash_lower_{side}", f"eye_lid_{side}"],
            "face", "only the complete {part} eye component",
        )
        result += _defs([f"brow_{side}"], "face", "only the complete {part}")
    result += _defs(
        ["mouth_inner", "mouth_tongue", "mouth_teeth_upper", "mouth_teeth_lower",
         "mouth_lip_upper", "mouth_lip_lower", "mouth_mask_upper", "mouth_mask_lower"],
        "face", "only the complete {part} mouth component",
    )

    if tier >= 2:
        result += _defs(
            ["hair_back_lock_L", "hair_back_lock_R", "hair_back_tip_L", "hair_back_tip_R",
             "hair_side_lower_L", "hair_side_lower_R", "hair_side_tip_L", "hair_side_tip_R"],
            "hair", "the independent {part} hair physics bundle", True,
        )
        result += _defs(["palm_L", "fingers_L", "palm_R", "fingers_R"], "body",
                        "the complete {part} hand subcomponent", True)
        result += _defs(
            ["shoe_shaft_L", "shoe_sole_L", "shoe_laces_L", "shoe_shaft_R",
             "shoe_sole_R", "shoe_laces_R"],
            "cloth", "the complete {part} footwear component",
        )
        result += _defs(
            ["iris_detail_L", "iris_detail_R", "eye_crease_L", "eye_crease_R",
             "eye_corner_L", "eye_corner_R"],
            "face", "only the {part} eye detail",
        )
        result += _defs(["chest_ribbon"], "accessory", "the complete {part} accessory")

    if tier >= 3:
        result += _defs(
            ["hair_bang_tip_outer_L", "hair_bang_tip_inner_L", "hair_bang_tip_center",
             "hair_bang_tip_inner_R", "hair_bang_tip_outer_R", "hair_flyaway_L",
             "hair_flyaway_R", "hair_root_cap"],
            "hair", "the independent {part} hair physics component", True,
        )
        result += _defs(
            ["thumb_L", "index_group_L", "middle_group_L", "thumb_R",
             "index_group_R", "middle_group_R"],
            "body", "the complete anatomical {part} finger component", True,
        )
        result += _defs(
            ["coat_body_back", "coat_body_front_L", "coat_body_front_R", "coat_lining_L",
             "coat_lining_R", "coat_tail_L", "coat_tail_R", "boot_cuff_L", "boot_cuff_R"],
            "cloth", "the complete {part} garment panel with hidden continuation", True,
        )
        result += _defs(["thigh_strap_L", "thigh_strap_R"], "accessory",
                        "the complete {part} accessory component")

    expected = {1: 80, 2: 105, 3: 130}[tier]
    if len(result) != expected:
        raise AssertionError(f"tier {tier} semantic count: expected {expected}, got {len(result)}")
    return result


_FINE_SHADOWS = [
    "hair_back", "hair_nape", "hair_side_L", "hair_side_R", "hair_bang_outer_L",
    "hair_bang_inner_L", "hair_bang_center", "hair_bang_inner_R", "hair_bang_outer_R",
    "neck", "chest", "waist", "pelvis", "shoulder_L", "shoulder_R", "upper_arm_L",
    "forearm_L", "hand_L", "upper_arm_R", "forearm_R", "hand_R", "thigh_L", "calf_L",
    "thigh_R", "calf_R", "bottom_back", "bottom_front", "top_back", "top_front",
    "sleeve_L", "sleeve_R", "shoe_L", "shoe_R", "face_base", "chest_ribbon",
]
_FINE_HIGHLIGHTS = [
    "hair_back", "hair_side_L", "hair_side_R", "hair_bang_center", "eye_iris_L",
    "eye_iris_R", "top_front", "bottom_front", "shoe_L", "shoe_R",
]
_DETAIL_SHADOWS = [
    "hair_back_lock_L", "hair_back_lock_R", "hair_side_lower_L", "hair_side_lower_R",
    "palm_L", "fingers_L", "palm_R", "fingers_R", "shoe_shaft_L", "shoe_sole_L",
    "shoe_shaft_R", "shoe_sole_R", "iris_detail_L", "iris_detail_R", "eye_crease_L",
    "eye_crease_R", "coat_body_back", "coat_body_front_L", "coat_body_front_R",
    "coat_lining_L", "coat_lining_R", "coat_tail_L", "coat_tail_R", "boot_cuff_L",
    "boot_cuff_R",
]
_DETAIL_HIGHLIGHTS = [
    "hair_back_lock_L", "hair_back_lock_R", "hair_side_lower_L", "hair_side_lower_R",
    "coat_body_front_L", "coat_body_front_R", "coat_lining_L", "coat_lining_R",
    "iris_detail_L", "iris_detail_R",
]
_DETAIL_LINES = [
    "hair_back", "hair_nape", "hair_side_L", "hair_side_R", "hair_bang_outer_L",
    "hair_bang_inner_L", "hair_bang_center", "hair_bang_inner_R", "hair_bang_outer_R",
    "face_base", "ear_L", "ear_R", "neck", "chest", "waist", "upper_arm_L",
    "forearm_L", "hand_L", "upper_arm_R", "forearm_R", "hand_R", "thigh_L", "calf_L",
    "thigh_R", "calf_R", "bottom_back", "bottom_front", "top_back", "top_front",
    "collar_front", "sleeve_L", "sleeve_R", "shoe_L", "shoe_R", "coat_body_front_L",
    "coat_body_front_R", "coat_tail_L", "coat_tail_R", "boot_cuff_L", "boot_cuff_R",
]


def _build(tier: int) -> list[PartSpec]:
    shadows = set(_FINE_SHADOWS if tier >= 2 else ())
    highlights = set(_FINE_HIGHLIGHTS if tier >= 2 else ())
    if tier >= 3:
        shadows.update(_DETAIL_SHADOWS)
        highlights.update(_DETAIL_HIGHLIGHTS)
    lines = set(_DETAIL_LINES if tier >= 3 else ())
    parts: list[PartSpec] = []
    for name, prompt, group, major in _semantic_defs(tier):
        base = PartSpec(name=name, prompt=prompt, z=len(parts) + 1, group=group, major=major)
        base.material = {"hair": "hair", "face": "facial art", "body": "skin",
                         "cloth": "garment fabric", "accessory": "accessory material"}.get(group, "effect")
        base.topology = "one complete semantic component with natural hidden underdraw"
        base.expected_components = 1
        parts.append(base)
        for suffix, label, mode, selected in (
            ("shadow_MUL", "shadow", "multiply", shadows),
            ("highlight_ADD", "highlight", "add", highlights),
            ("line_LINE", "line art", "normal", lines),
        ):
            if name not in selected:
                continue
            overlay = PartSpec(
                name=f"{name}_{suffix}",
                prompt=f"only the {label} rendering of the {name.replace('_', ' ')}",
                z=len(parts) + 1,
                group=group,
                major=False,
                use_completion=False,
                material="rendering overlay",
                topology=f"one overlay clipped exactly to {name}",
                expected_components=1,
                blend_mode=mode,
                clip_to=name,
            )
            parts.append(overlay)
    expected = {1: 80, 2: 150, 3: 250}[tier]
    if len(parts) != expected:
        raise AssertionError(f"tier {tier} layer count: expected {expected}, got {len(parts)}")
    return parts


def standard_preset() -> list[PartSpec]:
    """80 semantic layers with bilateral controls and joint segmentation."""
    return _build(1)


def fine_preset() -> list[PartSpec]:
    """150 layers with hair physics and clipped light/shadow overlays."""
    return _build(2)


def detail_preset() -> list[PartSpec]:
    """250 production layers with articulated clothing and independent line art."""
    return _build(3)
