"""Core package. Heavy deps (cv2) imported by submodules on demand."""

from .parts import PartSpec, PRESETS, validate_parts, parts_to_json, parts_from_json
from .budget import CallBudget, CostEstimate, estimate_job_cost
from .prompts import mask_prompt, complete_prompt, hidden_panel_prompt

__all__ = [
    "PartSpec", "PRESETS", "validate_parts", "parts_to_json", "parts_from_json",
    "CallBudget", "CostEstimate", "estimate_job_cost",
    "mask_prompt", "complete_prompt", "hidden_panel_prompt",
]
