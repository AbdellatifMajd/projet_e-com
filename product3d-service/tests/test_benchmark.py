import json

import numpy as np
import pytest

from benchmark.cli import HERE, load_models
from benchmark.dataset import load_capture, load_manifest
from benchmark.report import case_checks, load_thresholds, summarize
from benchmark.runner import run_case
from benchmark.selection import select_views
from benchmark.synthetic import capture_rig, make_vase, render_capture, write_dataset


def test_selection_follows_merchant_protocol(rig):
    inputs, held = select_views(rig, 5, np.array([0, 0, 0.15]))
    roles = {v.role: round(v.azimuth) for v in inputs}
    assert roles == {"front": 0, "right": 90, "back": 180, "left": 270, "top": 45}
    assert len(held) == len(rig) - 5
    assert all(h.nearest_input_deg > 0 for h in held)


def test_selection_rejects_unsupported_count(rig):
    with pytest.raises(ValueError):
        select_views(rig, 6, np.array([0, 0, 0.15]))


def test_models_config_is_valid():
    models = load_models()
    assert models["visual_hull"].privileged
    for name, cfg in models.items():
        assert cfg.builtin or cfg.command, name
        scripts = [part.replace("{adapters}/", "") for part in cfg.command or [] if part.startswith("{adapters}/")]
        assert all((HERE / "adapters" / script).exists() for script in scripts), name


def test_failed_generation_counts_as_failure():
    thresholds = load_thresholds(HERE / "thresholds.yaml")
    record = {"model": "m", "photos": 3, "status": "generation_failed",
              "generation": {"seconds": 12.0, "peak_vram_mb": None}}
    assert case_checks(record, thresholds["hard"]) == {"generated": False}
    row = summarize([record], thresholds, 1.0)[0]
    assert row["success_rate"] == 0.0 and row["gate"].startswith("REFUSÉ")


def test_end_to_end_with_visual_hull_reference(tmp_path):
    vase = make_vase()
    rig = capture_rig(size=160)
    images, masks = render_capture(vase, rig)
    write_dataset(tmp_path / "vase", vase, rig, images, masks)
    (tmp_path / "manifest.yaml").write_text(json.dumps({
        "objects": [{"id": "vase", "path": "vase", "dimensions_cm": {"height": 30, "width": 26.3, "depth": 20.5}}]}))
    manifest = load_manifest(tmp_path / "manifest.yaml")
    capture = load_capture(manifest.objects[0], manifest)
    record = run_case(capture, load_models()["visual_hull"], 5, tmp_path / "out", eval_size=128)
    assert record["status"] == "evaluated"
    assert min(v["iou"] for v in record["views"] if v["kind"] == "input") > 0.9
    assert 0.5 < record["projected"]["observed_area_ratio"] <= 1.0
    assert (tmp_path / "out" / "asset.glb").exists() and any((tmp_path / "out" / "panel").iterdir())
    assert "fscore" in record["geometry"]
