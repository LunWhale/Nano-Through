"""Supervised job runner.

Design constraints from failed E009 experiments:
- Hard CallBudget; create_attempts default 1.
- Save raw provider bytes before any clip.
- Source pixels win on visible anchors.
- Contract rejection is terminal for that logical task under current budget.
- Mid-run directives can pause / skip / force-stop without auto-retry storms.
"""
from __future__ import annotations

import io
import json
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable

from PIL import Image

from .budget import CallBudget
from .chroma import remove_chroma
from .contract import GenerationManifest, build_hidden_corridor, evaluate_candidate, protect_and_clip
from .parts import PartSpec, validate_parts
from .prompts import complete_prompt, mask_prompt


class JobState(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    STOPPED = "stopped"


@dataclass
class Directive:
    """Operator mid-run intervention."""
    action: str  # pause | resume | skip | stop | note
    part: str = ""
    message: str = ""
    ts: float = field(default_factory=time.time)


@dataclass
class JobRunner:
    work_dir: Path
    parts: list[PartSpec]
    edit_fn: Callable[..., bytes]
    budget: CallBudget
    source: Image.Image
    bg_key: str = "green"
    size_label: str = ""
    directives: list[Directive] = field(default_factory=list)
    state: JobState = JobState.IDLE
    results: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.work_dir = Path(self.work_dir)
        for sub in ("raw", "anchors", "final", "review", "debug"):
            (self.work_dir / sub).mkdir(parents=True, exist_ok=True)
        self.parts = validate_parts(self.parts)
        self.source = self.source.convert("RGB")
        if not self.size_label:
            w, h = self.source.size
            self.size_label = f"{w}x{h}"
        self.source.save(self.work_dir / "source.png")

    def push_directive(self, action: str, part: str = "", message: str = "") -> None:
        self.directives.append(Directive(action=action, part=part, message=message))
        (self.work_dir / "directives.jsonl").open("a").write(
            json.dumps({"action": action, "part": part, "message": message, "ts": time.time()})
            + "\n"
        )
        if action == "pause":
            self.state = JobState.PAUSED
        elif action == "stop":
            self.state = JobState.STOPPED
        elif action == "resume" and self.state == JobState.PAUSED:
            self.state = JobState.RUNNING

    def _consume_skip(self, name: str) -> bool:
        for d in list(self.directives):
            if d.action == "skip" and (not d.part or d.part == name):
                self.directives.remove(d)
                return True
        return False

    def _wait_if_paused(self) -> None:
        while self.state == JobState.PAUSED:
            time.sleep(0.2)
        if self.state == JobState.STOPPED:
            raise RuntimeError("job stopped by operator")

    def run(self, *, do_mask: bool = True, do_complete: bool = True) -> dict[str, Any]:
        self.state = JobState.RUNNING
        summary: dict[str, Any] = {"parts": {}, "budget": self.budget.summary()}
        try:
            for part in sorted(self.parts, key=lambda p: p.z):
                self._wait_if_paused()
                if self._consume_skip(part.name):
                    summary["parts"][part.name] = {"status": "skipped"}
                    continue
                summary["parts"][part.name] = self._run_one(part, do_mask=do_mask, do_complete=do_complete)
            self.state = JobState.COMPLETED
        except Exception as exc:  # noqa: BLE001
            self.state = JobState.FAILED
            summary["error"] = str(exc)
        summary["budget"] = self.budget.summary()
        summary["state"] = self.state.value
        (self.work_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))
        self.results = summary
        return summary

    def _run_one(self, part: PartSpec, *, do_mask: bool, do_complete: bool) -> dict[str, Any]:
        rec: dict[str, Any] = {"name": part.name}
        w, h = self.source.size
        src_bytes = _png(self.source)

        # Pass A — visible isolation
        if do_mask:
            prompt_a = mask_prompt(part, self.bg_key)
            self.budget.reserve(1, part=part.name, phase="mask")
            raw_a = self.edit_fn(
                "image_nanoBanana2", src_bytes, prompt_a, size=self.size_label, quality="high"
            )
            (self.work_dir / "raw" / f"{part.name}_a.png").write_bytes(raw_a)
            anchor = remove_chroma(Image.open(io.BytesIO(raw_a)), self.bg_key)
            if anchor.size != (w, h):
                anchor = anchor.resize((w, h), Image.LANCZOS)
            anchor.save(self.work_dir / "anchors" / f"{part.name}.png")
            rec["mask_ok"] = True
        else:
            ap = self.work_dir / "anchors" / f"{part.name}.png"
            if not ap.exists():
                raise FileNotFoundError(f"missing anchor for {part.name}")
            anchor = Image.open(ap).convert("RGBA")
            rec["mask_ok"] = True

        if not part.wants_completion or not do_complete:
            final = anchor
            final.save(self.work_dir / "final" / f"{part.name}.png")
            rec["status"] = "anchor_only"
            rec["final"] = str(self.work_dir / "final" / f"{part.name}.png")
            return rec

        # Pass B — hidden completion with dual reference
        prompt_b = complete_prompt(part, self.bg_key)
        self.budget.reserve(1, part=part.name, phase="complete")
        raw_b = self.edit_fn(
            "image_nanoBanana2",
            src_bytes,
            prompt_b,
            size=self.size_label,
            quality="high",
            extra_images=[_png(anchor)],
        )
        (self.work_dir / "raw" / f"{part.name}_b.png").write_bytes(raw_b)
        cand = remove_chroma(Image.open(io.BytesIO(raw_b)), self.bg_key)
        if cand.size != (w, h):
            cand = cand.resize((w, h), Image.LANCZOS)

        import numpy as np

        vis = (np.asarray(anchor)[..., 3] > 8)
        allowed = build_hidden_corridor(vis, part.completion_radius)
        # Derive expected components from anchor if not set
        exp = part.expected_components
        if exp is None:
            import cv2

            n, _, stats, _ = cv2.connectedComponentsWithStats(vis.astype("uint8"), 8)
            exp = max(1, sum(int(stats[i, cv2.CC_STAT_AREA]) >= 8 for i in range(1, n)))

        manifest = GenerationManifest(
            name=part.name,
            semantic_class=part.prompt,
            expected_components=exp,
            min_visible_coverage=0.90,
            max_outside_allowed=0.0,
            allowed_material=part.material,
            hidden_allowed=allowed,
            visible_anchor=vis,
        )
        raw_eval = evaluate_candidate(cand, anchor, manifest)
        # temporary loosen for raw outside check
        raw_manifest = GenerationManifest(
            name=part.name,
            expected_components=exp,
            min_visible_coverage=0.50,
            max_outside_allowed=0.05,
            allowed_material=part.material,
            hidden_allowed=allowed,
            visible_anchor=vis,
        )
        raw_eval = evaluate_candidate(cand, anchor, raw_manifest)
        rec["raw_contract"] = raw_eval
        controlled = protect_and_clip(cand, anchor, manifest)
        final_eval = evaluate_candidate(controlled, anchor, manifest)
        rec["final_contract"] = final_eval
        controlled.save(self.work_dir / "final" / f"{part.name}.png")
        rec["final"] = str(self.work_dir / "final" / f"{part.name}.png")
        rec["status"] = "accepted" if final_eval["ok"] else "rejected"
        (self.work_dir / "debug" / f"{part.name}_contract.json").write_text(
            json.dumps({"raw": raw_eval, "final": final_eval}, ensure_ascii=False, indent=2)
        )
        return rec


def _png(im: Image.Image) -> bytes:
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()
