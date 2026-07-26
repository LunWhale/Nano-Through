from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

from nano_through.api.providers import dry_run_edit_fn
from nano_through.core.budget import BudgetExceeded, CallBudget, estimate_job_cost
from nano_through.core.chroma import remove_chroma
from nano_through.core.contract import (
    GenerationManifest,
    build_hidden_corridor,
    evaluate_candidate,
    protect_and_clip,
)
from nano_through.core.job import JobRunner
from nano_through.core.parts import (
    PRESETS,
    PartSpec,
    parts_from_json,
    parts_to_json,
    validate_parts,
)
from nano_through.core.prompts import complete_prompt, hidden_panel_prompt, mask_prompt
from nano_through.core.psd_export import export_psd
from nano_through.i18n import available_locales, t


def test_presets_exact_counts():
    assert len(validate_parts(PRESETS["witch semantic (30)"]())) == 30
    assert len(validate_parts(PRESETS["production standard (80)"]())) == 80
    assert len(validate_parts(PRESETS["production fine (150)"]())) == 150
    assert len(validate_parts(PRESETS["production detail (250)"]())) == 250


def test_json_roundtrip_and_clip_metadata():
    parts = validate_parts(PRESETS["production fine (150)"]())
    overlays = [p for p in parts if p.clip_to]
    assert overlays
    assert all(not p.wants_completion for p in overlays)
    restored = validate_parts(parts_from_json(parts_to_json(parts)))
    assert [(p.name, p.blend_mode, p.clip_to) for p in restored] == [
        (p.name, p.blend_mode, p.clip_to) for p in parts
    ]


def test_budget_hard_limit(tmp_path: Path):
    b = CallBudget(tmp_path / "budget.json", 2)
    b.reserve(1, part="a", phase="mask")
    b.reserve(1, part="a", phase="complete")
    try:
        b.reserve(1, part="b", phase="mask")
        raise AssertionError("should exceed")
    except BudgetExceeded:
        pass
    assert b.summary()["used"] == 2
    # reload
    b2 = CallBudget(tmp_path / "budget.json", 99)
    assert b2.used == 2


def test_contract_protect_and_reject():
    w, h = 64, 64
    anchor = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    a = np.asarray(anchor).copy()
    a[20:40, 20:40] = (40, 80, 180, 255)
    anchor = Image.fromarray(a, "RGBA")
    cand = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    c = np.asarray(cand).copy()
    # incomplete coverage + illegal spill
    c[22:38, 22:38] = (40, 80, 180, 255)
    c[0:5, 0:5] = (255, 0, 0, 255)
    cand = Image.fromarray(c, "RGBA")
    vis = np.asarray(anchor)[..., 3] > 8
    allowed = build_hidden_corridor(vis, 8)
    man = GenerationManifest(
        name="panel",
        expected_components=1,
        min_visible_coverage=0.98,
        max_outside_allowed=0.0,
        allowed_material="blue",
        hidden_allowed=allowed,
        visible_anchor=vis,
    )
    raw = evaluate_candidate(cand, anchor, GenerationManifest(
        name="panel", expected_components=1, min_visible_coverage=0.5,
        max_outside_allowed=0.05, hidden_allowed=allowed, visible_anchor=vis,
        allowed_material="blue",
    ))
    controlled = protect_and_clip(cand, anchor, man)
    final = evaluate_candidate(controlled, anchor, man)
    # source restored on anchor
    ca = np.asarray(controlled)
    assert (ca[vis, 3] > 0).all()
    # illegal corner removed
    assert ca[0, 0, 3] == 0


def test_prompts_nonempty():
    p = PartSpec(name="coat_lining", prompt="blue lining", z=1, material="blue", expected_components=1)
    assert "coat_lining" in mask_prompt(p)
    assert "immutable" in complete_prompt(p).lower() or "immutable" in complete_prompt(p)
    assert "TARGET" in hidden_panel_prompt("coat_lining_L", "left blue panel")


def test_i18n_locales():
    locs = set(available_locales())
    assert {"en", "zh", "ja", "ru", "ko", "sa"} <= locs
    for loc in ("en", "zh", "ja", "ru", "ko", "sa"):
        assert t("disclaimer", loc)
        assert t("start", loc)


def test_estimate_cost():
    est = estimate_job_cost(30, price_per_call=0.08)
    assert est.expected_calls > 0
    assert est.expected_cost > 0


def test_dry_job_runner(tmp_path: Path):
    parts = validate_parts(PRESETS["witch semantic (30)"]()[:2])
    img = Image.new("RGB", (128, 256), (20, 20, 30))
    budget = CallBudget(tmp_path / "budget.json", 10)
    runner = JobRunner(tmp_path, parts, dry_run_edit_fn(), budget, img)
    summary = runner.run(do_mask=True, do_complete=True)
    assert summary["state"] == "completed"
    assert budget.used >= 2


def test_psd_or_png_export(tmp_path: Path):
    layers = [
        ("a", Image.new("RGBA", (32, 32), (255, 0, 0, 128))),
        ("b", Image.new("RGBA", (32, 32), (0, 0, 255, 128))),
    ]
    path = export_psd(layers, tmp_path / "out.psd", canvas_size=(32, 32))
    assert Path(path).exists()


def test_chroma_green():
    im = Image.new("RGBA", (10, 10), (0, 255, 0, 255))
    out = remove_chroma(im, "green")
    assert np.asarray(out)[..., 3].sum() == 0
