"""Supervised job runner with operator directives and optional vision QC.

Design constraints from failed E009 experiments:
- Hard CallBudget; create_attempts default 1 at provider layer.
- Save raw provider bytes before any clip.
- Source pixels win on visible anchors.
- Contract rejection is terminal for that logical task under current budget.
- Mid-run directives: pause / skip / stop / note without auto-retry storms.
- Vision model is assistive only (plan critique / reject captions), never a pass gate.
"""
from __future__ import annotations

import io
import json
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable

import cv2
import numpy as np
from PIL import Image

from .budget import CallBudget
from .chroma import remove_chroma
from .align import align_b_to_a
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
    vision_qc: Callable[[Image.Image, str, dict], str] | None = None
    directives: list[Directive] = field(default_factory=list)
    state: JobState = JobState.IDLE
    results: dict[str, Any] = field(default_factory=dict)
    events: list[dict[str, Any]] = field(default_factory=list)
    current_part: str = ""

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
        self._emit("init", f"parts={len(self.parts)} size={self.size_label}")

    def _emit(self, kind: str, message: str, **extra: Any) -> None:
        ev = {"ts": time.time(), "kind": kind, "message": message, **extra}
        self.events.append(ev)
        with (self.work_dir / "events.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")

    def push_directive(self, action: str, part: str = "", message: str = "") -> None:
        self.directives.append(Directive(action=action, part=part, message=message))
        self._emit("directive", action, part=part, detail=message)
        (self.work_dir / "directives.jsonl").open("a", encoding="utf-8").write(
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
            time.sleep(0.15)
        if self.state == JobState.STOPPED:
            raise RuntimeError("job stopped by operator")

    def snapshot(self) -> dict[str, Any]:
        return {
            "state": self.state.value,
            "current_part": self.current_part,
            "budget": self.budget.summary(),
            "events_tail": self.events[-20:],
            "results": self.results,
            "work_dir": str(self.work_dir),
        }

    def run(self, *, do_mask: bool = True, do_complete: bool = True) -> dict[str, Any]:
        self.state = JobState.RUNNING
        summary: dict[str, Any] = {"parts": {}, "budget": self.budget.summary()}
        try:
            for part in sorted(self.parts, key=lambda p: p.z):
                self._wait_if_paused()
                self.current_part = part.name
                if self._consume_skip(part.name):
                    summary["parts"][part.name] = {"status": "skipped"}
                    self._emit("skip", part.name)
                    self._persist_partial(summary)
                    continue
                self._emit("part_start", part.name)
                summary["parts"][part.name] = self._run_one(
                    part, do_mask=do_mask, do_complete=do_complete
                )
                self._emit("part_end", part.name, status=summary["parts"][part.name].get("status"))
                self._persist_partial(summary)
            self.state = JobState.COMPLETED
            self._emit("done", "completed")
        except Exception as exc:  # noqa: BLE001
            if self.state != JobState.STOPPED:
                self.state = JobState.FAILED
            summary["error"] = str(exc)
            self._emit("error", str(exc))
        self.current_part = ""
        summary["budget"] = self.budget.summary()
        summary["state"] = self.state.value
        summary["events"] = self.events[-50:]
        (self.work_dir / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        self.results = summary
        return summary

    def _persist_partial(self, summary: dict[str, Any]) -> None:
        summary["budget"] = self.budget.summary()
        summary["state"] = self.state.value
        summary["current_part"] = self.current_part
        (self.work_dir / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        self.results = dict(summary)

    def _run_one(self, part: PartSpec, *, do_mask: bool, do_complete: bool) -> dict[str, Any]:
        rec: dict[str, Any] = {"name": part.name}
        w, h = self.source.size
        src_bytes = _png(self.source)

        if do_mask:
            prompt_a = mask_prompt(part, self.bg_key)
            self.budget.reserve(1, part=part.name, phase="mask")
            self._emit("api_call", f"mask:{part.name}")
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

        prompt_b = complete_prompt(part, self.bg_key)
        self.budget.reserve(1, part=part.name, phase="complete")
        self._emit("api_call", f"complete:{part.name}")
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

        vis = np.asarray(anchor)[..., 3] > 8
        aligned, iou = align_b_to_a(vis.astype(np.uint8), np.asarray(cand))
        rec["registration_iou"] = round(float(iou), 4)
        if aligned is not None:
            cand = Image.fromarray(aligned, "RGBA")
            self._emit("register", part.name, iou=rec["registration_iou"])
        else:
            self._emit("register_fail", part.name, iou=rec["registration_iou"])
        allowed = build_hidden_corridor(vis, part.completion_radius)
        exp = part.expected_components
        if exp is None:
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
        # three-bg review sheet
        try:
            _three_bg(controlled).save(self.work_dir / "review" / f"{part.name}_three_bg.png")
        except Exception:  # noqa: BLE001
            pass
        rec["final"] = str(self.work_dir / "final" / f"{part.name}.png")
        rec["status"] = "accepted" if final_eval["ok"] else "rejected"
        if not final_eval["ok"] and self.vision_qc is not None:
            try:
                rec["vision_qc"] = self.vision_qc(controlled, part.name, final_eval)
                self._emit("vision_qc", part.name, detail=str(rec["vision_qc"])[:240])
            except Exception as exc:  # noqa: BLE001
                rec["vision_qc_error"] = str(exc)
        (self.work_dir / "debug" / f"{part.name}_contract.json").write_text(
            json.dumps({"raw": raw_eval, "final": final_eval}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return rec


def _png(im: Image.Image) -> bytes:
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def _three_bg(image: Image.Image) -> Image.Image:
    rgba = image.convert("RGBA")
    scale = min(1.0, 480 / max(rgba.size))
    thumb = rgba.resize((round(rgba.width * scale), round(rgba.height * scale)), Image.LANCZOS)
    tw, th = thumb.size
    from PIL import ImageDraw

    sheet = Image.new("RGB", (tw * 3, th), "white")
    checker = Image.new("RGB", (tw, th), "white")
    draw = ImageDraw.Draw(checker)
    for yy in range(0, th, 24):
        for xx in range(0, tw, 24):
            if (xx // 24 + yy // 24) % 2:
                draw.rectangle((xx, yy, xx + 23, yy + 23), fill=(190, 190, 190))
    for i, bg in enumerate(
        (Image.new("RGB", (tw, th), "white"), Image.new("RGB", (tw, th), "black"), checker)
    ):
        bg.paste(thumb, (0, 0), thumb)
        sheet.paste(bg, (i * tw, 0))
    return sheet
