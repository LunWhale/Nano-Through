"""PartSpec, validation, presets and JSON round-trip.

Hard-won rules from See-Through experiments:
- Layer names must be unique ascii snake_case.
- expected_components must come from the actual visible anchor when available.
- Overlay layers (shadow/highlight/line) never request hidden-region completion.
- Presets grow by articulation axes, never by padding empty layers.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Iterable


@dataclass
class PartSpec:
    name: str
    prompt: str
    z: int
    group: str = "misc"
    major: bool = False
    exclude: list[str] = field(default_factory=list)
    use_completion: bool = True
    material: str = ""
    topology: str = ""
    expected_components: int | None = None
    completion_radius: int = 96
    blend_mode: str = "normal"  # normal / multiply / add
    clip_to: str = ""

    @property
    def wants_completion(self) -> bool:
        return bool(self.use_completion) and not bool(self.clip_to)


class PlanError(ValueError):
    pass


_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,63}$")


def validate_parts(parts: Iterable[PartSpec]) -> list[PartSpec]:
    out = list(parts)
    if not out:
        raise PlanError("empty part list")
    names: set[str] = set()
    for p in out:
        if not _NAME_RE.fullmatch(p.name):
            raise PlanError(f"invalid layer name {p.name!r}: ascii snake_case required")
        if p.name in names:
            raise PlanError(f"duplicate layer name {p.name!r}")
        names.add(p.name)
        if p.z < 0:
            raise PlanError(f"{p.name}: z must be >= 0")
        if p.completion_radius < 0:
            raise PlanError(f"{p.name}: completion_radius must be >= 0")
        if p.blend_mode not in {"normal", "multiply", "add", "screen"}:
            raise PlanError(f"{p.name}: unsupported blend_mode {p.blend_mode!r}")
    for p in out:
        if p.clip_to and p.clip_to not in names:
            raise PlanError(f"{p.name}: clip_to parent {p.clip_to!r} missing")
        if p.clip_to and p.use_completion:
            # overlays are rendering layers, never hidden completion targets
            p.use_completion = False
    return out


def parts_to_json(parts: list[PartSpec]) -> str:
    return json.dumps([asdict(p) for p in parts], ensure_ascii=False, indent=2)


def parts_from_json(blob: str | list[dict[str, Any]]) -> list[PartSpec]:
    data = json.loads(blob) if isinstance(blob, str) else blob
    parts: list[PartSpec] = []
    for d in data:
        parts.append(
            PartSpec(
                name=str(d["name"]),
                prompt=str(d["prompt"]),
                z=int(d.get("z", 0)),
                group=str(d.get("group", "misc")),
                major=bool(d.get("major", False)),
                exclude=list(d.get("exclude") or []),
                use_completion=bool(d.get("use_completion", True)),
                material=str(d.get("material", "")),
                topology=str(d.get("topology", "")),
                expected_components=(
                    int(d["expected_components"])
                    if d.get("expected_components") is not None
                    else None
                ),
                completion_radius=int(d.get("completion_radius", 96)),
                blend_mode=str(d.get("blend_mode", "normal")),
                clip_to=str(d.get("clip_to", "")),
            )
        )
    return validate_parts(parts)


def _p(name: str, prompt: str, z: int, group: str, major: bool = False, **kw: Any) -> PartSpec:
    return PartSpec(name=name, prompt=prompt, z=z, group=group, major=major, **kw)


def witch30_preset() -> list[PartSpec]:
    """Character-specific minimum semantic set (~30). Not a production Live2D plan."""
    z = 0

    def n(name, prompt, group, major=False, **kw):
        nonlocal z
        z += 1
        return _p(name, prompt, z, group, major, **kw)

    return [
        n("hair_back", "back hair behind the head/neck", "hair", True, material="hair"),
        n("body_base", "all body skin below the head", "body", True, material="skin"),
        n("face_base", "blank face skin without features", "face", True, material="skin"),
        n("eye_L", "left eye complete unit", "face", material="facial art"),
        n("eye_R", "right eye complete unit", "face", material="facial art"),
        n("brow_L", "left eyebrow", "face"),
        n("brow_R", "right eyebrow", "face"),
        n("nose", "nose line and shadow", "face"),
        n("mouth", "closed mouth unit", "face"),
        n("hair_side_L", "left side hair lock", "hair"),
        n("hair_side_R", "right side hair lock", "hair"),
        n("hair_bangs", "front bangs", "hair", True),
        n("coat_lining", "blue inner coat lining panels only", "cloth", True,
          material="blue", expected_components=None, completion_radius=96),
        n("coat_outer", "black outer coat body", "cloth", True, material="black fabric"),
        n("top", "crop top / turtleneck", "cloth", True),
        n("shorts", "shorts", "cloth", True),
        n("belt", "belt and buckle", "accessory"),
        n("harness", "chest harness straps and pendant", "accessory"),
        n("thigh_strap_L", "left thigh strap", "accessory"),
        n("thigh_strap_R", "right thigh strap", "accessory"),
        n("boot_L", "left boot complete", "cloth", True),
        n("boot_R", "right boot complete", "cloth", True),
        n("sleeve_L", "left coat sleeve", "cloth"),
        n("sleeve_R", "right coat sleeve", "cloth"),
        n("hat", "witch hat complete", "accessory", True),
        n("hand_L", "left hand", "body"),
        n("hand_R", "right hand", "body"),
        n("neck", "neck skin only", "body"),
        n("midriff", "exposed midriff", "body"),
        n("effect_front", "front FX only if present", "misc", use_completion=False),
    ]


def production_standard_preset() -> list[PartSpec]:
    """~80 semantic layers: bilateral + joints + full eyes/mouth. Exact count enforced."""
    from .production_presets import standard_preset
    return standard_preset()


def production_fine_preset() -> list[PartSpec]:
    from .production_presets import fine_preset
    return fine_preset()


def production_detail_preset() -> list[PartSpec]:
    from .production_presets import detail_preset
    return detail_preset()


PRESETS = {
    "production standard (80)": production_standard_preset,
    "production fine (150)": production_fine_preset,
    "production detail (250)": production_detail_preset,
    "witch semantic (30)": witch30_preset,
    "empty": list,
}
