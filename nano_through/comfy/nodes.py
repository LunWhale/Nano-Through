"""ComfyUI nodes wrapping Nano-Through planning, cost estimate, and dry/live extract.

Install: copy or symlink this folder into ComfyUI/custom_nodes/nano_through_comfy
or install the package and add an __init__ that imports NODE_CLASS_MAPPINGS.

These nodes are intentionally conservative: default dry-run, explicit budget.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image


def _tensor_to_pil(image) -> Image.Image:
    # Comfy image: BHWC float 0-1
    arr = image[0].detach().cpu().numpy() if hasattr(image, "detach") else np.asarray(image)[0]
    arr = (np.clip(arr, 0, 1) * 255).astype(np.uint8)
    if arr.shape[-1] == 4:
        return Image.fromarray(arr, "RGBA").convert("RGB")
    return Image.fromarray(arr, "RGB")


def _pil_to_tensor(im: Image.Image):
    import torch

    arr = np.asarray(im.convert("RGBA")).astype(np.float32) / 255.0
    t = torch.from_numpy(arr)[None, ...]
    return t


class NanoThroughLoadPreset:
    @classmethod
    def INPUT_TYPES(cls):
        from nano_through.core.parts import PRESETS

        return {
            "required": {
                "preset": (list(PRESETS.keys()),),
            }
        }

    RETURN_TYPES = ("STRING", "INT")
    RETURN_NAMES = ("plan_json", "layer_count")
    FUNCTION = "run"
    CATEGORY = "nano-through"

    def run(self, preset: str):
        from nano_through.core.parts import PRESETS, parts_to_json, validate_parts

        parts = validate_parts(PRESETS[preset]())
        return parts_to_json(parts), len(parts)


class NanoThroughEstimateCost:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "plan_json": ("STRING", {"multiline": True}),
                "price_per_call": ("FLOAT", {"default": 0.08, "min": 0.0, "max": 100.0}),
                "do_mask": ("BOOLEAN", {"default": True}),
                "do_complete": ("BOOLEAN", {"default": True}),
            }
        }

    RETURN_TYPES = ("STRING", "FLOAT", "FLOAT")
    RETURN_NAMES = ("summary", "estimated_calls", "estimated_cost")
    FUNCTION = "run"
    CATEGORY = "nano-through"

    def run(self, plan_json: str, price_per_call: float, do_mask: bool, do_complete: bool):
        from nano_through.core.parts import parts_from_json

        parts = parts_from_json(plan_json)
        calls = 0.0
        if do_mask:
            calls += len(parts)
        if do_complete:
            calls += sum(1 for p in parts if p.wants_completion)
        calls *= 1.15
        cost = calls * float(price_per_call)
        summary = json.dumps({
            "layers": len(parts),
            "estimated_calls": round(calls, 2),
            "estimated_cost": round(cost, 4),
            "warning_gt_200": len(parts) > 200,
        }, ensure_ascii=False)
        return summary, float(calls), float(cost)


class NanoThroughExtractLayers:
    """Run JobRunner. Default dry_run=True to avoid accidental spend in graphs."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "plan_json": ("STRING", {"multiline": True}),
                "budget_limit": ("INT", {"default": 10, "min": 1, "max": 5000}),
                "work_dir": ("STRING", {"default": "output/nano-through-job"}),
                "dry_run": ("BOOLEAN", {"default": True}),
                "do_mask": ("BOOLEAN", {"default": True}),
                "do_complete": ("BOOLEAN", {"default": True}),
                "api_key": ("STRING", {"default": ""}),
                "base_url": ("STRING", {"default": "https://api.wuyinkeji.com"}),
                "task_type": ("STRING", {"default": "image_nanoBanana2"}),
            }
        }

    RETURN_TYPES = ("STRING", "STRING")
    RETURN_NAMES = ("summary_json", "work_dir")
    FUNCTION = "run"
    CATEGORY = "nano-through"

    def run(
        self,
        image,
        plan_json: str,
        budget_limit: int,
        work_dir: str,
        dry_run: bool,
        do_mask: bool,
        do_complete: bool,
        api_key: str,
        base_url: str,
        task_type: str,
    ):
        from nano_through.api.providers import ProviderConfig, dry_run_edit_fn, make_edit_fn
        from nano_through.core.budget import CallBudget
        from nano_through.core.job import JobRunner
        from nano_through.core.parts import parts_from_json, validate_parts

        pil = _tensor_to_pil(image)
        parts = validate_parts(parts_from_json(plan_json))
        wd = Path(work_dir)
        wd.mkdir(parents=True, exist_ok=True)
        budget = CallBudget(wd / "budget.json", int(budget_limit))
        if dry_run:
            edit = dry_run_edit_fn()
        else:
            key = api_key or os.environ.get("NANO_THROUGH_API_KEY") or os.environ.get("WUYINKEJI_API_KEY", "")
            cfg = ProviderConfig(
                base_url=base_url,
                api_key=key,
                task_type=task_type,
                create_attempts=1,
            )
            edit = make_edit_fn(cfg, budget=budget, part="comfy", phase="extract")
        runner = JobRunner(wd, parts, edit, budget, pil)
        summary = runner.run(do_mask=do_mask, do_complete=do_complete)
        return json.dumps(summary, ensure_ascii=False, indent=2), str(wd)


class NanoThroughExportPsd:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "work_dir": ("STRING", {"default": "output/nano-through-job"}),
                "plan_json": ("STRING", {"multiline": True}),
            }
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("export_path",)
    FUNCTION = "run"
    CATEGORY = "nano-through"

    def run(self, work_dir: str, plan_json: str):
        from nano_through.core.parts import parts_from_json
        from nano_through.core.psd_export import export_psd

        parts = parts_from_json(plan_json)
        final = Path(work_dir) / "final"
        layers = []
        canvas = None
        for p in sorted(parts, key=lambda x: x.z):
            fp = final / f"{p.name}.png"
            if fp.exists():
                im = Image.open(fp)
                layers.append((p.name, im))
                canvas = im.size
        if not layers:
            return ("",)
        out = export_psd(layers, Path(work_dir) / "export.psd", canvas_size=canvas)
        return (str(out),)




class NanoThroughProbeImage:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "base_url": ("STRING", {"default": "https://api.wuyinkeji.com"}),
            "api_key": ("STRING", {"default": ""}),
            "task_type": ("STRING", {"default": "image_nanoBanana2"}),
        }}

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("probe_json",)
    FUNCTION = "run"
    CATEGORY = "nano-through"

    def run(self, base_url: str, api_key: str, task_type: str):
        from nano_through.api.probe import probe_image_api
        from nano_through.api.providers import ProviderConfig
        import json
        r = probe_image_api(ProviderConfig(base_url=base_url, api_key=api_key, task_type=task_type))
        return (json.dumps(r, ensure_ascii=False, indent=2),)


class NanoThroughVisionCritique:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "image": ("IMAGE",),
            "plan_json": ("STRING", {"multiline": True}),
            "vision_endpoint": ("STRING", {"default": ""}),
            "vision_api_key": ("STRING", {"default": ""}),
            "model": ("STRING", {"default": "gpt-4o-mini"}),
        }}

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("critique",)
    FUNCTION = "run"
    CATEGORY = "nano-through"

    def run(self, image, plan_json: str, vision_endpoint: str, vision_api_key: str, model: str):
        from nano_through.api.vision import VisionConfig, critique_plan
        pil = _tensor_to_pil(image)
        cfg = VisionConfig(endpoint=vision_endpoint, api_key=vision_api_key, model=model)
        return (critique_plan(cfg, plan_json, image=pil),)

NODE_CLASS_MAPPINGS = {
    "NanoThroughLoadPreset": NanoThroughLoadPreset,
    "NanoThroughEstimateCost": NanoThroughEstimateCost,
    "NanoThroughExtractLayers": NanoThroughExtractLayers,
    "NanoThroughExportPsd": NanoThroughExportPsd,
    "NanoThroughProbeImage": NanoThroughProbeImage,
    "NanoThroughVisionCritique": NanoThroughVisionCritique,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "NanoThroughLoadPreset": "Nano-Through Load Preset",
    "NanoThroughEstimateCost": "Nano-Through Estimate Cost",
    "NanoThroughExtractLayers": "Nano-Through Extract Layers",
    "NanoThroughExportPsd": "Nano-Through Export PSD",
    "NanoThroughProbeImage": "Nano-Through Probe Image API",
    "NanoThroughVisionCritique": "Nano-Through Vision Critique",
}
