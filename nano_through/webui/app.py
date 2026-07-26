"""Gradio WebUI — panel harness (not chat), inspired by See-Through layout.

Tabs: Endpoints · Plan · Job · Monitor · Review
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from pathlib import Path
from typing import Any

import gradio as gr
from PIL import Image

from nano_through.api.providers import ProviderConfig, dry_run_edit_fn, make_edit_fn
from nano_through.core.budget import CallBudget
from nano_through.core.job import JobRunner
from nano_through.core.parts import PRESETS, parts_from_json, parts_to_json, validate_parts
from nano_through.core.psd_export import export_psd
from nano_through.i18n import available_locales, t

ROOT = Path(__file__).resolve().parents[2]
JOBS = ROOT / "jobs"
JOBS.mkdir(exist_ok=True)

_state: dict[str, Any] = {
    "runner": None,
    "thread": None,
    "locale": "zh",
    "job_id": "",
}


def _L(key: str, **kw) -> str:
    return t(key, _state.get("locale", "zh"), **kw)


def apply_preset(name: str) -> str:
    parts = PRESETS.get(name, list)()
    if not parts:
        return "[]"
    return parts_to_json(validate_parts(parts))


def estimate(parts_json: str, price: float, currency: str, do_mask: bool, do_complete: bool) -> str:
    try:
        parts = parts_from_json(parts_json) if parts_json.strip() else []
    except Exception as exc:  # noqa: BLE001
        return f"plan error: {exc}"
    completable = sum(1 for p in parts if p.wants_completion)
    calls = 0.0
    if do_mask:
        calls += len(parts)
    if do_complete:
        calls += completable
    calls *= 1.15
    cost = calls * float(price or 0)
    warn = "\n⚠ " + _L("warning_high_layers") if len(parts) > 200 else ""
    major = sum(1 for p in parts if p.major)
    overlays = sum(1 for p in parts if p.clip_to)
    return (
        f"{_L('estimate_calls', calls=f'{calls:.1f}')}\n"
        f"{_L('estimate_cost', cost=f'{cost:.2f}', currency=currency or 'CNY')}\n"
        f"layers={len(parts)} major={major} overlays={overlays} completable={completable}"
        f"{warn}\n"
        f"{_L('disclaimer')}"
    )


def start_job(
    image: Image.Image | None,
    parts_json: str,
    budget_limit: int,
    price: float,
    currency: str,
    provider_name: str,
    base_url: str,
    api_key: str,
    task_type: str,
    vision_endpoint: str,
    vision_key: str,
    create_attempts: int,
    dry_run: bool,
    do_mask: bool,
    do_complete: bool,
    chroma: str,
) -> tuple[str, str]:
    if image is None:
        return "no source image", ""
    try:
        parts = validate_parts(parts_from_json(parts_json))
    except Exception as exc:  # noqa: BLE001
        return f"plan error: {exc}", ""

    if _state.get("thread") and _state["thread"].is_alive():
        return "job already running — stop it first", _state.get("job_id", "")

    job_id = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
    work = JOBS / job_id
    work.mkdir(parents=True, exist_ok=True)
    budget = CallBudget(work / "budget.json", int(budget_limit))

    cfg = ProviderConfig(
        name=provider_name or "wuyinkeji",
        base_url=base_url or "https://api.wuyinkeji.com",
        api_key=api_key or "",
        task_type=task_type or "image_nanoBanana2",
        price_per_call=float(price or 0.08),
        currency=currency or "CNY",
        create_attempts=max(1, int(create_attempts or 1)),
        vision_endpoint=vision_endpoint or "",
        vision_api_key=vision_key or "",
        host_cache=str(work / "host_cache.json"),
    )
    (work / "provider.json").write_text(json.dumps({
        "name": cfg.name,
        "base_url": cfg.base_url,
        "task_type": cfg.task_type,
        "price_per_call": cfg.price_per_call,
        "currency": cfg.currency,
        "create_attempts": cfg.create_attempts,
        "vision_endpoint": cfg.vision_endpoint,
        "dry_run": bool(dry_run),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    (work / "plan.json").write_text(parts_json, encoding="utf-8")

    if dry_run:
        edit = dry_run_edit_fn()
    else:
        if not cfg.api_key:
            return "API key required when dry-run is off", ""
        # JobRunner owns budget.reserve
        edit = make_edit_fn(cfg, budget=None, part="*", phase="job")

    runner = JobRunner(
        work_dir=work,
        parts=parts,
        edit_fn=edit,
        budget=budget,
        source=image,
        bg_key=chroma or "green",
    )
    _state["runner"] = runner
    _state["job_id"] = job_id

    def _target():
        try:
            runner.run(do_mask=do_mask, do_complete=do_complete)
        except Exception as exc:  # noqa: BLE001
            (work / "fatal.txt").write_text(str(exc), encoding="utf-8")

    th = threading.Thread(target=_target, daemon=True)
    _state["thread"] = th
    th.start()
    return f"started {job_id} dry_run={dry_run} layers={len(parts)} budget={budget_limit}", str(work)


def monitor() -> str:
    r: JobRunner | None = _state.get("runner")
    if not r:
        return _L("status") + ": idle"
    b = r.budget.summary()
    price = 0.08
    currency = "CNY"
    try:
        meta = json.loads((r.work_dir / "provider.json").read_text(encoding="utf-8"))
        price = float(meta.get("price_per_call") or 0.08)
        currency = meta.get("currency") or "CNY"
    except Exception:  # noqa: BLE001
        pass
    spent = b["used"] * price
    lines = [
        f"state: {r.state.value}",
        f"job: {r.work_dir.name}",
        _L("budget_status", used=b["used"], limit=b["limit"], remaining=b["remaining"]),
        f"spent≈ {spent:.2f} {currency} (used × price_per_call)",
        f"path: {r.work_dir}",
    ]
    if r.results:
        parts = r.results.get("parts") or {}
        ok = sum(1 for v in parts.values() if v.get("status") == "accepted")
        rej = sum(1 for v in parts.values() if v.get("status") == "rejected")
        skip = sum(1 for v in parts.values() if v.get("status") == "skipped")
        anchor = sum(1 for v in parts.values() if v.get("status") == "anchor_only")
        lines.append(f"accepted={ok} rejected={rej} skipped={skip} anchor_only={anchor} done={len(parts)}")
        for name, rec in list(parts.items())[-12:]:
            lines.append(f"  - {name}: {rec.get('status')}")
            if rec.get("final_contract") and not rec["final_contract"].get("ok", True):
                reasons = rec["final_contract"].get("reasons") or []
                if reasons:
                    lines.append(f"      reject: {'; '.join(reasons)[:160]}")
    return "\n".join(lines)


def directive(action: str, message: str = "") -> str:
    r: JobRunner | None = _state.get("runner")
    if not r:
        return "no active job"
    r.push_directive(action, message=message or "")
    return f"directive {action} queued @ {r.state.value}"


def list_review_images() -> list[tuple[Image.Image, str]]:
    r: JobRunner | None = _state.get("runner")
    if not r:
        return []
    out: list[tuple[Image.Image, str]] = []
    for sub in ("final", "anchors", "raw"):
        d = r.work_dir / sub
        if not d.exists():
            continue
        for fp in sorted(d.glob("*.png"))[:40]:
            try:
                out.append((Image.open(fp), f"{sub}/{fp.name}"))
            except Exception:  # noqa: BLE001
                pass
    return out


def export_current() -> str:
    r: JobRunner | None = _state.get("runner")
    if not r:
        return "no job"
    final_dir = r.work_dir / "final"
    layers = []
    for p in sorted(r.parts, key=lambda x: x.z):
        fp = final_dir / f"{p.name}.png"
        if fp.exists():
            layers.append((p.name, Image.open(fp)))
    if not layers:
        return "no final layers yet"
    out = r.work_dir / "export.psd"
    path = export_psd(layers, out, canvas_size=r.source.size)
    return str(path)


def set_locale(code: str):
    _state["locale"] = code or "en"
    return (
        _L("app_subtitle"),
        _L("disclaimer"),
        gr.update(value=_L("start")),
        gr.update(value=_L("pause")),
        gr.update(value=_L("resume")),
        gr.update(value=_L("stop")),
        gr.update(value=_L("skip_part")),
        gr.update(value=_L("estimate")),
        gr.update(value=_L("refresh_monitor")),
        gr.update(value=_L("export_psd")),
        gr.update(value=_L("apply_preset")),
        gr.update(value=_L("inject_note")),
    )


def build_app() -> gr.Blocks:
    locales = available_locales()
    with gr.Blocks(title="Nano-Through") as demo:
        gr.Markdown("# Nano-Through")
        subtitle = gr.Markdown(_L("app_subtitle"))
        disclaimer = gr.Markdown("⚠ " + _L("disclaimer"))

        with gr.Row():
            locale_dd = gr.Dropdown(locales, value="zh", label=_L("language"))

        with gr.Tab(_L("tab_config")) as tab_cfg:
            gr.Markdown("### Image API (Nano Banana class)")
            provider_name = gr.Textbox(value="wuyinkeji", label=_L("provider_name"))
            base_url = gr.Textbox(value="https://api.wuyinkeji.com", label=_L("provider_base"))
            api_key = gr.Textbox(type="password", label=_L("provider_key"))
            task_type = gr.Textbox(value="image_nanoBanana2", label=_L("provider_task"))
            create_attempts = gr.Number(value=1, precision=0, label=_L("create_attempts"))
            with gr.Row():
                price = gr.Number(value=0.08, label=_L("price_per_call"))
                currency = gr.Textbox(value="CNY", label=_L("currency"))
            dry_run = gr.Checkbox(value=True, label=_L("dry_run"))
            gr.Markdown("### Vision model (optional, planning/QC only)")
            vision_endpoint = gr.Textbox(value="", label=_L("vision_endpoint"))
            vision_key = gr.Textbox(type="password", value="", label=_L("vision_key"))

        with gr.Tab(_L("tab_presets")):
            preset = gr.Dropdown(
                list(PRESETS.keys()),
                value="witch semantic (30)",
                label=_L("preset"),
            )
            apply_btn = gr.Button(_L("apply_preset"))
            parts_json = gr.Code(
                value=apply_preset("witch semantic (30)"),
                language="json",
                label=_L("parts_json"),
                lines=22,
            )
            apply_btn.click(apply_preset, inputs=[preset], outputs=[parts_json])

        with gr.Tab(_L("tab_job")):
            source = gr.Image(type="pil", label=_L("upload_source"), height=360)
            with gr.Row():
                budget_limit = gr.Slider(1, 500, value=30, step=1, label=_L("budget_limit"))
                chroma = gr.Dropdown(["green", "magenta", "blue"], value="green", label=_L("chroma_key"))
            with gr.Row():
                do_mask = gr.Checkbox(value=True, label=_L("do_mask"))
                do_complete = gr.Checkbox(value=True, label=_L("do_complete"))
            est_btn = gr.Button(_L("estimate"))
            est_out = gr.Textbox(label=_L("estimate"), lines=6)
            start_btn = gr.Button(_L("start"), variant="primary")
            job_status = gr.Textbox(label=_L("status"))
            job_dir = gr.Textbox(label=_L("job_dir"))
            est_btn.click(
                estimate,
                inputs=[parts_json, price, currency, do_mask, do_complete],
                outputs=[est_out],
            )
            start_btn.click(
                start_job,
                inputs=[
                    source, parts_json, budget_limit, price, currency,
                    provider_name, base_url, api_key, task_type,
                    vision_endpoint, vision_key, create_attempts, dry_run,
                    do_mask, do_complete, chroma,
                ],
                outputs=[job_status, job_dir],
            )

        with gr.Tab(_L("tab_monitor")):
            mon = gr.Textbox(lines=18, label=_L("tab_monitor"))
            refresh = gr.Button(_L("refresh_monitor"))
            with gr.Row():
                pause_btn = gr.Button(_L("pause"))
                resume_btn = gr.Button(_L("resume"))
                stop_btn = gr.Button(_L("stop"))
                skip_btn = gr.Button(_L("skip_part"))
            note = gr.Textbox(label=_L("directive_message"))
            note_btn = gr.Button(_L("inject_note"))
            refresh.click(monitor, outputs=[mon])
            pause_btn.click(lambda: directive("pause"), outputs=[mon]).then(monitor, outputs=[mon])
            resume_btn.click(lambda: directive("resume"), outputs=[mon]).then(monitor, outputs=[mon])
            stop_btn.click(lambda: directive("stop"), outputs=[mon]).then(monitor, outputs=[mon])
            skip_btn.click(lambda: directive("skip"), outputs=[mon]).then(monitor, outputs=[mon])
            note_btn.click(lambda m: directive("note", m), inputs=[note], outputs=[mon]).then(
                monitor, outputs=[mon]
            )

        with gr.Tab(_L("tab_review")):
            gallery = gr.Gallery(label=_L("tab_review"), columns=4, height=420)
            refresh_g = gr.Button(_L("refresh_monitor"))
            export_btn = gr.Button(_L("export_psd"))
            export_out = gr.Textbox(label="export path")
            refresh_g.click(list_review_images, outputs=[gallery])
            export_btn.click(export_current, outputs=[export_out])

        locale_dd.change(
            set_locale,
            inputs=[locale_dd],
            outputs=[
                subtitle, disclaimer, start_btn, pause_btn, resume_btn, stop_btn, skip_btn,
                est_btn, refresh, export_btn, apply_btn, note_btn,
            ],
        )

        # silence unused
        _ = tab_cfg

    return demo


def main() -> None:
    demo = build_app()
    demo.queue().launch(theme=gr.themes.Soft())


if __name__ == "__main__":
    main()
