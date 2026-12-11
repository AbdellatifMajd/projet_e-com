import numpy as np
import pytest
import trimesh

from recon3d.meshops.postprocess import Dimensions, export_glb, load_mesh, make_z_up, proportion_error, scale_to_height
from recon3d.metrics.image import color_delta_e, compare_view, iou, masked_psnr
from recon3d.metrics.mesh import chamfer_fscore, mesh_health


def test_iou_basics():
    a = np.zeros((10, 10), bool)
    a[:5] = True
    assert iou(a, a) == 1.0
    assert iou(a, ~a) == 0.0


def test_color_metric_ignores_global_exposure_but_catches_hue_shift():
    rng = np.random.default_rng(0)
    photo = np.clip(rng.uniform(0.3, 0.6, (64, 64, 3)) * [1.0, 0.6, 0.4], 0, 1)
    mask = np.ones((64, 64), bool)
    darker = photo * 0.8
    bluer = photo[..., [2, 1, 0]]
    assert color_delta_e(darker, photo, mask)["mean_color"] < 3.0
    assert color_delta_e(bluer, photo, mask)["mean_color"] > 15.0


def test_compare_view_identical_images():
    img = np.random.default_rng(1).uniform(0, 1, (32, 32, 3))
    mask = np.ones((32, 32), bool)
    m = compare_view(img, mask, img, mask)
    assert m["iou"] == 1.0 and m["psnr"] == float("inf") and m["ssim"] == pytest.approx(1.0)
    assert masked_psnr(img, img * 0.5, mask) < 15


def test_chamfer_detects_offset():
    ref = trimesh.creation.icosphere(radius=0.5)
    same = chamfer_fscore(ref, ref.copy(), samples=40_000)
    moved = ref.copy()
    moved.apply_translation([0.05, 0, 0])
    off = chamfer_fscore(moved, ref, samples=40_000)
    assert same["fscore"] > 0.99 and off["fscore"] < same["fscore"]
    assert off["chamfer"] > same["chamfer"]


def test_mesh_health_reports_components():
    two = trimesh.util.concatenate([trimesh.creation.box(), trimesh.creation.box().apply_translation([3, 0, 0])])
    health = mesh_health(two)
    assert health["components"] == 2 and health["watertight"]


def test_proportions_reject_a_distorted_model(vase):
    dims = Dimensions(height=30, width=26.3, depth=20.5)
    assert proportion_error(vase, dims) < 0.02
    squashed = vase.copy()
    squashed.apply_scale([1.0, 1.0, 0.8])
    assert proportion_error(squashed, dims) > 0.2


def test_scale_to_height_uses_merchant_dimensions(vase):
    model = vase.copy()
    model.apply_scale(7.0)
    scaled = scale_to_height(model, Dimensions(height=30, width=26, depth=20))
    assert scaled.extents[2] == pytest.approx(0.30)
    assert scaled.bounds[0][2] == pytest.approx(0.0)


def test_glb_export_is_y_up_and_reloads(tmp_path, vase):
    path = export_glb(vase, tmp_path / "vase.glb")
    reloaded = make_z_up(load_mesh(path), "+y")
    assert reloaded.extents[2] == pytest.approx(0.30, rel=1e-3)
