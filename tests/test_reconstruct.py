from pathlib import Path

from PIL import Image

from nano_through.core.reconstruct import composite_layers, reconstruction_report, report_from_job_dir


def test_perfect_composite():
    src = Image.new("RGB", (32, 32), (10, 20, 30))
    layer = Image.new("RGBA", (32, 32), (10, 20, 30, 255))
    comp = composite_layers([("a", layer)], (32, 32))
    rep = reconstruction_report(src, comp)
    assert rep["max_diff"] == 0


def test_report_from_job(tmp_path: Path):
    src = Image.new("RGB", (16, 16), (1, 2, 3))
    (tmp_path / "final").mkdir()
    src.save(tmp_path / "source.png")
    Image.new("RGBA", (16, 16), (1, 2, 3, 255)).save(tmp_path / "final" / "a.png")
    rep = report_from_job_dir(tmp_path)
    assert rep["ok"] is True
    assert (tmp_path / "reconstruction_report.json").exists()
