"""Gradio WebUI — see-through-style panel harness (not chat).

Tabs: Endpoints · Layer plan · Run · Monitor · Results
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

from nano_through.api.probe import probe_image_api
from nano_through.api.providers import ProviderConfig, dry_run_edit_fn, make_edit_fn
from nano_through.api.vision import VisionConfig, critique_plan, probe_vision
from nano_through.core.budget import CallBudget
from nano_through.core.job import JobRunner
from nano_through.core.parts import PRESETS, PartSpec, parts_from_json, parts_to_json, validate_parts
from nano_through.core.psd_export import export_psd
from nano_through.core.reconstruct import report_from_job_dir
from nano_through.i18n import available_locales, t

ROOT = Path(__file__).resolve().parents[2]
JOBS = ROOT / "jobs"
JOBS.mkdir(exist_ok=True)

COLUMNS = ["name", "prompt", "z", "group", "major", "complete"]

_state: dict[str, Any] = {
    "runner": None,
    "thread": None,
    "locale": "zh",
    "job_id": "",
}


def _L(key: str, **kw) -> str:
    return t(key, _state.get("locale", "zh"), **kw)


def _df_from_parts(parts: list[PartSpec]) -> list[list]:
    return [
        [p.name, p.prompt, p.z, p.group, bool(p.major), bool(p.wants_completion)]
        for p in sorted(parts, key=lambda x: x.z)
    ]


def _parts_from_df(df) -> list[PartSpec]:
    if df is None:
        return []
    # gradio may give pandas or list
    try:
        rows = df.values.tolist() if hasattr(df, "values") else list(df)
    except Exception:  # noqa: BLE001
        rows = list(df)
    parts: list[PartSpec] = []
    for row in rows:
        if not row or row[0] is None or str(row[0]).strip() == "":
            continue
        name = str(row[0]).strip()
        prompt = str(row[1] if len(row) > 1 else name)
        z = int(float(row[2])) if len(row) > 2 and row[2] not in (None, "") else len(parts) + 1
        group = str(row[3] if len(row) > 3 and row[3] not in (None, "") else "misc")
        major = bool(row[4]) if len(row) > 4 else False
        complete = bool(row[5]) if len(row) > 5 else True
        parts.append(
            PartSpec(name=name, prompt=prompt, z=z, group=group, major=major, use_completion=complete)
        )
    return validate_parts(parts)


def load_preset(name: str):
    parts = validate_parts(PRESETS.get(name, list)() or [])
    return _df_from_parts(parts), parts_to_json(parts)


def export_plan(df) -> str:
    return parts_to_json(_parts_from_df(df))


def import_plan_file(f) -> tuple:
    if f is None:
        return gr.update(), "[]"
    text = Path(f.name if hasattr(f, "name") else f).read_text(encoding="utf-8")
    parts = validate_parts(parts_from_json(text))
    return _df_from_parts(parts), text


def estimate_from_df(df, price: float, currency: str, do_mask: bool, do_complete: bool) -> str:
    try:
        parts = _parts_from_df(df)
    except Exception as exc:  # noqa: BLE001
        return f"plan error: {exc}"
    completable = sum(1 for p in parts if p.wants_completion)
    calls = (len(parts) if do_mask else 0) + (completable if do_complete else 0)
    calls *= 1.15
    cost = calls * float(price or 0)
    warn = "\n⚠ " + _L("warning_high_layers") if len(parts) > 200 else ""
    return (
        f"{_L('estimate_calls', calls=f'{calls:.1f}')}\n"
        f"{_L('estimate_cost', cost=f'{cost:.2f}', currency=currency or 'CNY')}\n"
        f"layers={len(parts)} completable={completable} overlays={sum(1 for p in parts if p.clip_to)}"
        f"{warn}\n{_L('disclaimer')}"
    )


def do_probe_image(base_url: str, api_key: str, task_type: str) -> str:
    cfg = ProviderConfig(base_url=base_url, api_key=api_key, task_type=task_type)
    return json.dumps(probe_image_api(cfg), ensure_ascii=False, indent=2)


def do_probe_vision(endpoint: str, key: str, model: str) -> str:
    cfg = VisionConfig(endpoint=endpoint, api_key=key, model=model or "gpt-4o-mini")
    return json.dumps(probe_vision(cfg), ensure_ascii=False, indent=2)


def do_critique(df, image: Image.Image | None, endpoint: str, key: str, model: str) -> str:
    if not endpoint or not key:
        return "vision endpoint/key required"
    try:
        plan = parts_to_json(_parts_from_df(df))
    except Exception as exc:  # noqa: BLE001
        return f"plan error: {exc}"
    cfg = VisionConfig(endpoint=endpoint, api_key=key, model=model or "gpt-4o-mini")
    try:
        return critique_plan(cfg, plan, image=image)
    except Exception as exc:  # noqa: BLE001
        return f"vision error: {exc}"


def start_job(
    image: Image.Image | None,
    df,
    budget_limit: int,
    price: float,
    currency: str,
    provider_name: str,
    base_url: str,
    api_key: str,
    task_type: str,
    vision_endpoint: str,
    vision_key: str,
    vision_model: str,
    create_attempts: int,
    dry_run: bool,
    do_mask: bool,
    do_complete: bool,
    chroma: str,
    max_parts: int,
    vision_qc: bool,
) -> tuple[str, str]:
    if image is None:
        return "no source image", ""
    try:
        parts = _parts_from_df(df)
    except Exception as exc:  # noqa: BLE001
        return f"plan error: {exc}", ""
    if max_parts and int(max_parts) > 0:
        parts = sorted(parts, key=lambda p: p.z)[: int(max_parts)]
        for i, p in enumerate(parts, 1):
            p.z = i
        parts = validate_parts(parts)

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
        "name": cfg.name, "base_url": cfg.base_url, "task_type": cfg.task_type,
        "price_per_call": cfg.price_per_call, "currency": cfg.currency,
        "create_attempts": cfg.create_attempts, "vision_endpoint": cfg.vision_endpoint,
        "dry_run": bool(dry_run),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    (work / "plan.json").write_text(parts_to_json(parts), encoding="utf-8")

    if dry_run:
        edit = dry_run_edit_fn()
    else:
        if not cfg.api_key:
            return "API key required when dry-run is off", ""
        edit = make_edit_fn(cfg, budget=None)

    vqc = None
    if vision_qc and vision_endpoint and vision_key:
        from nano_through.api.vision import qc_caption

        vcfg = VisionConfig(endpoint=vision_endpoint, api_key=vision_key, model=vision_model or "gpt-4o-mini")

        def vqc(im, name, contract):
            return qc_caption(vcfg, im, name, contract)

    runner = JobRunner(
        work_dir=work, parts=parts, edit_fn=edit, budget=budget,
        source=image, bg_key=chroma or "green", vision_qc=vqc,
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
    return (
        f"started {job_id} dry_run={dry_run} layers={len(parts)} budget={budget_limit}",
        str(work),
    )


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
    parts = (r.results or {}).get("parts") or {}
    ok = sum(1 for v in parts.values() if v.get("status") == "accepted")
    rej = sum(1 for v in parts.values() if v.get("status") == "rejected")
    skip = sum(1 for v in parts.values() if v.get("status") == "skipped")
    lines = [
        f"state: {r.state.value}",
        f"{_L('current_part')}: {r.current_part or '-'}",
        f"job: {r.work_dir.name}",
        _L("budget_status", used=b["used"], limit=b["limit"], remaining=b["remaining"]),
        f"{_L('spent')}: {b['used'] * price:.2f} {currency}",
        f"{_L('accept_count')}={ok} {_L('reject_count')}={rej} skipped={skip} done={len(parts)}/{len(r.parts)}",
        f"path: {r.work_dir}",
        "--- events ---",
    ]
    for ev in r.events[-15:]:
        lines.append(f"  {ev.get('kind')}: {ev.get('message')}")
    for name, rec in list(parts.items())[-8:]:
        lines.append(f"  - {name}: {rec.get('status')}")
        if rec.get("final_contract") and not rec["final_contract"].get("ok", True):
            reasons = rec["final_contract"].get("reasons") or []
            if reasons:
                lines.append(f"      reject: {'; '.join(map(str, reasons))[:160]}")
    return "\n".join(lines)


def directive(action: str, message: str = "") -> str:
    r: JobRunner | None = _state.get("runner")
    if not r:
        return "no active job"
    r.push_directive(action, message=message or "")
    return f"directive {action} @ {r.state.value}"


def galleries():
    r: JobRunner | None = _state.get("runner")
    finals: list = []
    debugs: list = []
    if not r:
        return finals, debugs
    for fp in sorted((r.work_dir / "final").glob("*.png")):
        try:
            finals.append((Image.open(fp), fp.name))
        except Exception:  # noqa: BLE001
            pass
    for sub in ("review", "raw", "anchors"):
        d = r.work_dir / sub
        if not d.exists():
            continue
        for fp in sorted(d.glob("*.png"))[:30]:
            try:
                debugs.append((Image.open(fp), f"{sub}/{fp.name}"))
            except Exception:  # noqa: BLE001
                pass
    return finals, debugs


def export_current() -> str:
    r: JobRunner | None = _state.get("runner")
    if not r:
        return "no job"
    layers = []
    for p in sorted(r.parts, key=lambda x: x.z):
        fp = r.work_dir / "final" / f"{p.name}.png"
        if fp.exists():
            layers.append((p.name, Image.open(fp)))
    if not layers:
        return "no final layers yet"
    path = export_psd(layers, r.work_dir / "export.psd", canvas_size=r.source.size)
    try:
        recon = report_from_job_dir(r.work_dir, r.source)
        return f"{path}\nreconstruction max_diff={recon.get('max_diff')} mean={recon.get('mean_diff')} bad={recon.get('bad_pixels_gt_threshold')}"
    except Exception as exc:  # noqa: BLE001
        return f"{path}\nreconstruction error: {exc}"


def set_locale(code: str):
    _state["locale"] = code or "en"
    # return many label updates
    return (
        _L("app_subtitle"),
        "⚠ " + _L("disclaimer"),
        gr.update(label=_L("language")),
        gr.update(value=_L("probe_image")),
        gr.update(value=_L("probe_vision")),
        gr.update(value=_L("critique_plan")),
        gr.update(value=_L("load_preset")),
        gr.update(value=_L("estimate")),
        gr.update(value=_L("start")),
        gr.update(value=_L("pause")),
        gr.update(value=_L("resume")),
        gr.update(value=_L("stop")),
        gr.update(value=_L("skip_part")),
        gr.update(value=_L("refresh_monitor")),
        gr.update(value=_L("export_psd")),
        gr.update(value=_L("inject_note")),
    )


def build_app() -> gr.Blocks:
    locales = available_locales()
    with gr.Blocks(title="Nano-Through") as demo:
        gr.Markdown("# Nano-Through")
        subtitle = gr.Markdown(_L("app_subtitle"))
        disclaimer = gr.Markdown("⚠ " + _L("disclaimer"))
        locale_dd = gr.Dropdown(locales, value="zh", label=_L("language"))

        with gr.Tab(_L("tab_endpoint")):
            provider_name = gr.Textbox(value="wuyinkeji", label=_L("provider_name"))
            base_url = gr.Textbox(value="https://api.wuyinkeji.com", label=_L("provider_base"))
            api_key = gr.Textbox(type="password", label=_L("provider_key"))
            task_type = gr.Textbox(value="image_nanoBanana2", label=_L("provider_task"))
            create_attempts = gr.Number(value=1, precision=0, label=_L("create_attempts"))
            with gr.Row():
                price = gr.Number(value=0.08, label=_L("price_per_call"))
                currency = gr.Textbox(value="CNY", label=_L("currency"))
            dry_run = gr.Checkbox(value=True, label=_L("dry_run"))
            probe_img_btn = gr.Button(_L("probe_image"))
            gr.Markdown("### Vision")
            vision_endpoint = gr.Textbox(value="", label=_L("vision_endpoint"))
            vision_key = gr.Textbox(type="password", value="", label=_L("vision_key"))
            vision_model = gr.Textbox(value="gpt-4o-mini", label=_L("vision_model"))
            probe_vis_btn = gr.Button(_L("probe_vision"))
            probe_out = gr.Code(label=_L("probe_result"), language="json")
            probe_img_btn.click(do_probe_image, [base_url, api_key, task_type], [probe_out])
            probe_vis_btn.click(do_probe_vision, [vision_endpoint, vision_key, vision_model], [probe_out])

        with gr.Tab(_L("tab_plan")):
            source = gr.Image(type="pil", label=_L("upload_source"), height=320)
            preset = gr.Dropdown(list(PRESETS.keys()), value="witch semantic (30)", label=_L("preset"))
            load_btn = gr.Button(_L("load_preset"))
            layer_df = gr.Dataframe(
                headers=COLUMNS,
                datatype=["str", "str", "number", "str", "bool", "bool"],
                value=load_preset("witch semantic (30)")[0],
                label=_L("layer_table"),
                interactive=True,
                wrap=True,
            )
            plan_json = gr.Code(value=load_preset("witch semantic (30)")[1], language="json", label=_L("parts_json"), lines=12)
            with gr.Row():
                exp_btn = gr.Button(_L("export_plan"))
                imp = gr.File(label=_L("import_plan"), file_types=[".json"])
            critique_btn = gr.Button(_L("critique_plan"))
            critique_out = gr.Textbox(lines=10, label=_L("critique_plan"))
            load_btn.click(load_preset, [preset], [layer_df, plan_json])
            exp_btn.click(export_plan, [layer_df], [plan_json])
            imp.upload(import_plan_file, [imp], [layer_df, plan_json])
            critique_btn.click(
                do_critique,
                [layer_df, source, vision_endpoint, vision_key, vision_model],
                [critique_out],
            )

        with gr.Tab(_L("tab_run")):
            budget_limit = gr.Slider(1, 500, value=30, step=1, label=_L("budget_limit"))
            max_parts = gr.Number(value=0, precision=0, label=_L("max_parts"))
            chroma = gr.Dropdown(["green", "magenta", "blue"], value="green", label=_L("chroma_key"))
            with gr.Row():
                do_mask = gr.Checkbox(value=True, label=_L("do_mask"))
                do_complete = gr.Checkbox(value=True, label=_L("do_complete"))
                vision_qc = gr.Checkbox(value=False, label="vision QC on reject")
            # dry_run already on endpoint tab; re-show for safety
            dry_run_run = gr.Checkbox(value=True, label=_L("dry_run"))
            est_btn = gr.Button(_L("estimate"))
            est_out = gr.Textbox(lines=6, label=_L("estimate"))
            start_btn = gr.Button(_L("start"), variant="primary")
            job_status = gr.Textbox(label=_L("status"))
            job_dir = gr.Textbox(label=_L("job_dir"))
            est_btn.click(estimate_from_df, [layer_df, price, currency, do_mask, do_complete], [est_out])
            start_btn.click(
                start_job,
                [
                    source, layer_df, budget_limit, price, currency, provider_name, base_url, api_key,
                    task_type, vision_endpoint, vision_key, vision_model, create_attempts, dry_run_run,
                    do_mask, do_complete, chroma, max_parts, vision_qc,
                ],
                [job_status, job_dir],
            )

        with gr.Tab(_L("tab_monitor")):
            mon = gr.Textbox(lines=20, label=_L("tab_monitor"))
            refresh = gr.Button(_L("refresh_monitor"))
            with gr.Row():
                pause_btn = gr.Button(_L("pause"))
                resume_btn = gr.Button(_L("resume"))
                stop_btn = gr.Button(_L("stop"))
                skip_btn = gr.Button(_L("skip_part"))
            note = gr.Textbox(label=_L("directive_message"))
            note_btn = gr.Button(_L("inject_note"))
            # timer-based auto refresh while open
            timer = gr.Timer(2.0)
            timer.tick(monitor, outputs=[mon])
            refresh.click(monitor, outputs=[mon])
            pause_btn.click(lambda: directive("pause"), outputs=[mon]).then(monitor, outputs=[mon])
            resume_btn.click(lambda: directive("resume"), outputs=[mon]).then(monitor, outputs=[mon])
            stop_btn.click(lambda: directive("stop"), outputs=[mon]).then(monitor, outputs=[mon])
            skip_btn.click(lambda: directive("skip"), outputs=[mon]).then(monitor, outputs=[mon])
            note_btn.click(lambda m: directive("note", m), [note], [mon]).then(monitor, outputs=[mon])

        with gr.Tab(_L("tab_result")):
            g_final = gr.Gallery(label=_L("gallery_final"), columns=5, height=320)
            g_debug = gr.Gallery(label=_L("gallery_debug"), columns=5, height=280)
            refresh_g = gr.Button(_L("refresh_monitor"))
            export_btn = gr.Button(_L("export_psd"))
            export_out = gr.Textbox(label="export path")
            refresh_g.click(galleries, outputs=[g_final, g_debug])
            export_btn.click(export_current, outputs=[export_out])

        locale_dd.change(
            set_locale,
            [locale_dd],
            [
                subtitle, disclaimer, locale_dd, probe_img_btn, probe_vis_btn, critique_btn,
                load_btn, est_btn, start_btn, pause_btn, resume_btn, stop_btn, skip_btn,
                refresh, export_btn, note_btn,
            ],
        )
    return demo


def main() -> None:
    demo = build_app()
    demo.queue().launch()


if __name__ == "__main__":
    main()
