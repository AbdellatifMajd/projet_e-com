"""Objet et captures synthétiques pour l'AUTO-TEST du harnais (pas pour juger un modèle IA).

Le vase généré a une anse et un motif asymétrique : sans eux, l'orientation
(lacet) d'un objet de révolution serait indéterminable et l'évaluation des vues
tenues à l'écart n'aurait pas de sens.
"""

from __future__ import annotations

import numpy as np
import trimesh

from recon3d.geometry.camera import Camera, intrinsics, orbit_cameras
from recon3d.geometry.raster import render_albedo


def make_vase(height: float = 0.30, sections: int = 96) -> trimesh.Trimesh:
    """Vase de révolution (mètres, Z vers le haut, base sur Z=0) avec anse et motif coloré."""
    z = np.linspace(0, height, 48)
    radius = 0.06 + 0.045 * np.sin(np.pi * z / height) ** 2 - 0.02 * (z / height) ** 3
    body = trimesh.creation.revolve(np.c_[radius, z], sections=sections)
    handle = trimesh.creation.torus(major_radius=0.045, minor_radius=0.010, major_sections=48, minor_sections=12)
    handle.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    handle.apply_translation([0.105, 0, 0.17])
    vase = trimesh.util.concatenate([body, handle])
    vase.visual = trimesh.visual.ColorVisuals(vase, vertex_colors=_pattern(vase.vertices, height))
    return vase


def _pattern(vertices: np.ndarray, height: float) -> np.ndarray:
    """Terre cuite, bande bleue en zigzag et médaillon blanc sur la face avant (-Y)."""
    az = np.arctan2(vertices[:, 0], -vertices[:, 1])
    h = vertices[:, 2] / height
    colors = np.tile([176, 92, 52], (len(vertices), 1)).astype(float)
    zigzag = np.abs(h - (0.55 + 0.05 * np.sign(np.sin(8 * az)))) < 0.04
    colors[zigzag] = [30, 60, 150]
    medallion = (np.abs(az) < 0.35) & (np.abs(h - 0.35) < 0.08)
    colors[medallion] = [235, 230, 215]
    return np.c_[colors, np.full(len(vertices), 255)].astype(np.uint8)


def capture_rig(size: int = 384, distance: float = 0.75) -> list[Camera]:
    """Deux couronnes de caméras : 24 vues à 15° d'élévation, 12 vues à 45° (protocole plateau)."""
    K = intrinsics(35, size, size)
    target = (0, 0, 0.15)
    low = orbit_cameras(24, distance, 15, target, K, size, size)
    high = orbit_cameras(12, distance, 45, target, K, size, size, start_azimuth_deg=15)
    return low + high


def render_capture(mesh: trimesh.Trimesh, cameras: list[Camera], background: float = 0.92,
                   gains: list[float] | None = None):
    """Photos synthétiques (albédo × gain d'exposition variable par vue) et masques exacts."""
    rng = np.random.default_rng(0)
    gains = gains or list(rng.uniform(0.85, 1.1, len(cameras)))
    images, masks = [], []
    for cam, gain in zip(cameras, gains):
        rgb, mask = render_albedo(mesh, cam, background=background)
        rgb[mask] = np.clip(rgb[mask] * gain, 0, 1)
        images.append(rgb)
        masks.append(mask)
    return images, masks


def write_dataset(folder, mesh: trimesh.Trimesh, cameras: list[Camera], images, masks) -> None:
    """Écrit une capture au format du benchmark (poses exactes à la place de la mire)."""
    import json
    from pathlib import Path

    from PIL import Image

    folder = Path(folder)
    (folder / "images").mkdir(parents=True, exist_ok=True)
    (folder / "masks").mkdir(parents=True, exist_ok=True)
    views = {}
    for i, (cam, rgb, mask) in enumerate(zip(cameras, images, masks)):
        name = f"view_{i:02d}.png"
        Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8)).save(folder / "images" / name)
        Image.fromarray(mask.astype(np.uint8) * 255).save(folder / "masks" / name)
        views[name] = {"K": cam.K.tolist(), "R": cam.R.tolist(), "t": cam.t.tolist(),
                       "width": cam.width, "height": cam.height}
    (folder / "poses.json").write_text(json.dumps({"calibration_rms_px": 0.0, "views": views}), encoding="utf-8")
    mesh.export(str(folder / "gt.ply"))
