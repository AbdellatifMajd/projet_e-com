import numpy as np
import pytest
import trimesh

from recon3d.geometry.align import Similarity, align_to_silhouettes
from recon3d.geometry.camera import intrinsics, look_at
from recon3d.geometry.hull import carve, hull_mesh, occupied_bounds
from recon3d.geometry.projection import project_photos
from recon3d.geometry.raster import render_albedo, render_mask
from recon3d.metrics.image import iou

SEARCH = np.array([[-0.2, -0.2, 0.0], [0.2, 0.2, 0.4]])


def test_sphere_silhouette_matches_analytic_area():
    K = intrinsics(40, 256, 256)
    cam = look_at((0, -3, 0), (0, 0, 0), (0, 0, 1), K, 256, 256)
    sphere = trimesh.creation.icosphere(subdivisions=5, radius=0.5)
    radius_px = K[0, 0] * 0.5 / np.sqrt(9 - 0.25)
    assert render_mask(sphere, cam).sum() == pytest.approx(np.pi * radius_px ** 2, rel=0.01)


def test_nearest_surface_wins_depth_test():
    K = intrinsics(40, 64, 64)
    cam = look_at((0, -3, 0), (0, 0, 0), (0, 0, 1), K, 64, 64)
    front = trimesh.creation.box(extents=(1, 0.1, 1))
    front.apply_translation([0, -0.5, 0])
    back = trimesh.creation.box(extents=(1, 0.1, 1))
    front.visual.vertex_colors = [255, 0, 0, 255]
    back.visual.vertex_colors = [0, 0, 255, 255]
    scene = trimesh.util.concatenate([back, front])
    rgb, mask = render_albedo(scene, cam)
    assert rgb[32, 32].tolist() == pytest.approx([1.0, 0.0, 0.0])


def test_visual_hull_contains_object_and_is_bounded(vase, rig, capture):
    _, masks = capture
    inputs = [0, 6, 12, 18, 30]
    occ = carve([masks[i] for i in inputs], [rig[i] for i in inputs], SEARCH, resolution=64)
    box = occupied_bounds(occ, SEARCH)
    assert box[1][2] - box[0][2] == pytest.approx(0.30, abs=0.02)
    hull = hull_mesh(occ, SEARCH)
    assert hull.volume >= vase.convex_hull.volume * 0.6  # sur-estimation attendue, jamais vide


def test_alignment_recovers_pose_of_a_rescaled_rotated_copy(vase, rig, capture):
    _, masks = capture
    inputs = [0, 6, 12, 30]
    canonical = vase.copy()
    canonical.apply_transform(trimesh.transformations.rotation_matrix(np.radians(70), [0, 0, 1]))
    canonical.apply_scale(3.3)  # échelle arbitraire, comme une sortie de modèle génératif
    occ = carve([masks[i] for i in inputs], [rig[i] for i in inputs], SEARCH, resolution=64)
    result = align_to_silhouettes(canonical, [masks[i] for i in inputs], [rig[i] for i in inputs],
                                  occupied_bounds(occ, SEARCH), work_size=128)
    assert result.mean_iou > 0.95
    aligned = result.transform.apply(canonical)
    held_out = [3, 9, 15, 21, 27, 33]
    scores = [iou(render_mask(aligned, rig[i]), masks[i]) for i in held_out]
    assert min(scores) > 0.93


def test_similarity_matrix_roundtrip():
    sim = Similarity(2.0, np.eye(3), np.array([1.0, 2.0, 3.0]))
    assert (sim.matrix() @ [1, 1, 1, 1])[:3].tolist() == [3.0, 4.0, 5.0]


def test_projection_restores_photo_colors_and_reports_coverage(vase, rig, capture):
    images, masks = capture
    front_only = [0, 1, 23]
    proj = project_photos(vase, [images[i] for i in front_only], [masks[i] for i in front_only],
                          [rig[i] for i in front_only])
    ratio = proj.observed_area_ratio(vase)
    assert 0.2 < ratio < 0.8  # le dos n'est pas vu : il ne doit pas être compté comme observé
    truth = vase.visual.vertex_colors[:, :3] / 255.0
    error = np.abs(proj.colors[proj.observed] - truth[proj.observed]).mean()
    assert error < 0.12  # écart dû au gain d'exposition simulé (0,85 à 1,1)


def test_photometric_yaw_resolves_symmetric_object(rig):
    """Corps de révolution sans anse : seule la couleur permet de retrouver le lacet."""
    from benchmark.synthetic import make_vase, render_capture
    from recon3d.geometry.align import refine_yaw_photometric
    body = make_vase()
    body = body.split(only_watertight=False)[0]  # garde le corps, retire l'anse
    images, masks = render_capture(body, rig)
    inputs = [0, 6, 12, 30]
    model = body.copy()
    model.apply_transform(trimesh.transformations.rotation_matrix(np.radians(120), [0, 0, 1]))
    occ = carve([masks[i] for i in inputs], [rig[i] for i in inputs], SEARCH, resolution=64)
    sil = align_to_silhouettes(model, [masks[i] for i in inputs], [rig[i] for i in inputs],
                               occupied_bounds(occ, SEARCH), work_size=128)
    fixed = refine_yaw_photometric(model, sil, [images[i] for i in inputs], [masks[i] for i in inputs],
                                   [rig[i] for i in inputs], work_size=128)
    aligned = fixed.transform.apply(model)
    # le médaillon (face avant) doit revenir devant la caméra 0
    front_truth = body.vertices[:, 1].argmin()
    assert np.linalg.norm(aligned.vertices[front_truth] - body.vertices[front_truth]) < 0.02
