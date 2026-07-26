from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from nano_through.api.probe import probe_image_api
from nano_through.api.providers import ProviderConfig, dry_run_edit_fn
from nano_through.api.vision import VisionConfig, critique_plan, qc_caption, vision_chat
from nano_through.core.budget import CallBudget
from nano_through.core.job import JobRunner
from nano_through.core.parts import PRESETS, validate_parts


def test_probe_image_structural():
    r = probe_image_api(ProviderConfig(base_url="https://example.com", api_key="x", task_type="image_nanoBanana2"))
    assert r["ok"] is True
    assert r["has_key"] is True
    assert "create_path" in r


def test_probe_image_bad_url():
    r = probe_image_api(ProviderConfig(base_url="not-a-url", api_key="", task_type="t"))
    assert r["ok"] is False


def test_job_events_and_directives(tmp_path: Path):
    parts = validate_parts(PRESETS["witch semantic (30)"]()[:2])
    img = Image.new("RGB", (64, 128), (10, 10, 20))
    budget = CallBudget(tmp_path / "budget.json", 10)
    runner = JobRunner(tmp_path, parts, dry_run_edit_fn(), budget, img)
    runner.push_directive("note", message="hello")
    summary = runner.run(do_mask=True, do_complete=True)
    assert summary["state"] == "completed"
    assert (tmp_path / "events.jsonl").exists()
    assert any(e.get("kind") == "directive" for e in runner.events)
    assert budget.used >= 2
    snap = runner.snapshot()
    assert "budget" in snap


def test_job_skip_directive(tmp_path: Path):
    parts = validate_parts(PRESETS["witch semantic (30)"]()[:3])
    img = Image.new("RGB", (64, 128), (10, 10, 20))
    budget = CallBudget(tmp_path / "budget.json", 20)
    runner = JobRunner(tmp_path, parts, dry_run_edit_fn(), budget, img)
    # skip first part name before run
    runner.push_directive("skip", part=parts[0].name)
    summary = runner.run(do_mask=True, do_complete=False)
    assert summary["parts"][parts[0].name]["status"] == "skipped"


def test_vision_helpers_mock(monkeypatch):
    import nano_through.api.vision as v

    def fake_post(url, headers=None, json=None, timeout=None):
        class R:
            def raise_for_status(self):
                return None

            def json(self):
                return {"choices": [{"message": {"content": "PONG-CRITIQUE"}}]}

        return R()

    monkeypatch.setattr(v.requests, "post", fake_post)
    cfg = VisionConfig(endpoint="https://api.example.com/v1", api_key="k", model="m")
    assert "PONG" in v.probe_vision(cfg)["reply"]
    text = critique_plan(cfg, "[]", image=Image.new("RGB", (32, 32), (1, 2, 3)))
    assert "CRITIQUE" in text
    cap = qc_caption(cfg, Image.new("RGB", (32, 32)), "part", {"ok": False})
    assert "CRITIQUE" in cap


def test_supervise_script_dry(tmp_path: Path, monkeypatch):
    # generate tiny image and invoke module main path via subprocess-like
    img = tmp_path / "s.png"
    Image.new("RGB", (40, 80), (5, 5, 5)).save(img)
    import subprocess, sys
    cmd = [
        sys.executable,
        "skills/nano-through.skill/scripts/supervise_job.py",
        "--image", str(img),
        "--preset", "witch semantic (30)",
        "--budget", "10",
        "--max-parts", "2",
        "--work-dir", str(tmp_path / "job"),
    ]
    p = subprocess.run(cmd, cwd=str(Path('.').resolve()), capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    assert "final" in p.stdout
    assert (tmp_path / "job" / "agent_report.json").exists()


def test_webui_build():
    from nano_through.webui.app import build_app, _df_from_parts, _parts_from_df, load_preset
    demo = build_app()
    assert demo is not None
    df, js = load_preset("witch semantic (30)")
    parts = _parts_from_df(df)
    assert len(parts) == 30
