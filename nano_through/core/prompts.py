"""Structured Nano Banana prompts for isolation and hidden completion.

Lessons:
- Soft natural-language constraints are not hard topology guarantees.
- Always state canvas size, green background, exclusions, and single-object focus.
- For completion, state that visible anchor geometry is immutable.
- Prefer single-component tasks over multi-panel assets.
"""
from __future__ import annotations

from .parts import PartSpec


def mask_prompt(part: PartSpec, bg: str = "green") -> str:
    bg_hex = {"green": "#00FF00", "magenta": "#FF00FF", "blue": "#0000FF"}.get(bg, "#00FF00")
    excl = ", ".join(part.exclude) if part.exclude else "all unrelated character parts"
    material = f" Material: {part.material}." if part.material else ""
    topo = f" Topology: {part.topology}." if part.topology else ""
    comps = (
        f" Expected connected components: {part.expected_components}."
        if part.expected_components is not None else ""
    )
    return (
        f"Isolate only this Live2D layer: {part.name} — {part.prompt}.{material}{topo}{comps} "
        f"Output the isolated part on a perfectly flat {bg_hex} background, same canvas size and "
        f"position as the source. Do not crop, recenter, mirror or add text. "
        f"Exclude: {excl}."
    )


def complete_prompt(part: PartSpec, bg: str = "green") -> str:
    bg_hex = {"green": "#00FF00", "magenta": "#FF00FF", "blue": "#0000FF"}.get(bg, "#00FF00")
    excl = ", ".join(part.exclude) if part.exclude else "all unrelated character parts"
    material = f" Material: {part.material}." if part.material else ""
    topo = f" Topology: {part.topology}." if part.topology else ""
    comps = (
        f" Keep exactly {part.expected_components} connected component(s)."
        if part.expected_components is not None else
        " Keep one independently movable component unless the second reference shows otherwise."
    )
    return (
        f"Complete the hidden continuation of Live2D layer: {part.name} — {part.prompt}.{material}{topo} "
        f"The second reference is the immutable visible anchor. Preserve its geometry, color and canvas "
        f"position exactly. Only reconstruct occluded regions of THIS part.{comps} "
        f"Output on perfectly flat {bg_hex} background, same size/position. "
        f"Do not include: {excl}. No text, guides, boxes or extra objects."
    )


def hidden_panel_prompt(part_name: str, description: str, *, bg: str = "green") -> str:
    """Single-panel hidden completion prompt (preferred over multi-component assets)."""
    bg_hex = {"green": "#00FF00", "magenta": "#FF00FF", "blue": "#0000FF"}.get(bg, "#00FF00")
    return (
        f"Edit the attached character image to produce one production Live2D source layer.\n\n"
        f"TARGET: only {description}. Treat the visible panel in the second reference as immutable "
        f"geometry and color reference.\n\n"
        f"COMPLETE ONLY ITS HIDDEN CONTINUATION behind occluders. Keep one continuous panel with the "
        f"same fold direction, palette, outline weight and perspective.\n\n"
        f"DO NOT INCLUDE neighboring panels or any unrelated character parts.\n\n"
        f"OUTPUT: exactly one completed panel on perfectly flat {bg_hex} green background, same canvas, "
        f"same position and scale. No cropping, recentering, mirroring, text, guides or extra objects. "
        f"Layer name: {part_name}."
    )
