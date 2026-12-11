"""Enveloppe visuelle (« space carving ») à partir de silhouettes et de caméras connues.

Usage dans le benchmark : (1) estimer la boîte englobante de l'objet pour initialiser
l'alignement ; (2) servir de référence géométrique non générative et d'auto-test du
harnais. Ce n'est PAS un candidat de production : avec 3 à 5 vues, l'enveloppe ne
peut pas représenter les concavités (intérieur d'un bol, cavité d'un vase).
"""

from __future__ import annotations

import numpy as np
import trimesh
from skimage.measure import marching_cubes

from .camera import Camera


def carve(masks: list[np.ndarray], cameras: list[Camera], bounds: np.ndarray, resolution: int = 96) -> np.ndarray:
    """Grille d'occupation (resolution³) : un voxel survit s'il tombe dans toutes les silhouettes."""
    axes = [np.linspace(lo, hi, resolution) for lo, hi in zip(bounds[0], bounds[1])]
    grid = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1).reshape(-1, 3)
    occupied = np.ones(len(grid), dtype=bool)
    for mask, cam in zip(masks, cameras):
        occupied &= _inside_silhouette(grid, mask, cam)
    return occupied.reshape((resolution,) * 3)


def hull_mesh(occupancy: np.ndarray, bounds: np.ndarray) -> trimesh.Trimesh:
    if not occupancy.any():
        raise ValueError("Enveloppe vide : silhouettes ou caméras incohérentes.")
    padded = np.pad(occupancy.astype(np.float32), 1)
    spacing = (bounds[1] - bounds[0]) / (np.array(occupancy.shape) - 1)
    verts, faces, _, _ = marching_cubes(padded, level=0.5, spacing=tuple(spacing))
    verts += bounds[0] - spacing
    mesh = trimesh.Trimesh(verts, faces, process=True)
    if mesh.volume < 0:  # marching_cubes oriente les faces vers l'intérieur ici
        mesh.invert()
    return mesh


def occupied_bounds(occupancy: np.ndarray, bounds: np.ndarray) -> np.ndarray:
    """Boîte englobante (2x3) des voxels occupés, dans le repère monde."""
    idx = np.argwhere(occupancy)
    if not len(idx):
        raise ValueError("Enveloppe vide.")
    step = (bounds[1] - bounds[0]) / (np.array(occupancy.shape) - 1)
    return np.stack([bounds[0] + idx.min(axis=0) * step, bounds[0] + idx.max(axis=0) * step])


def _inside_silhouette(points: np.ndarray, mask: np.ndarray, cam: Camera) -> np.ndarray:
    uv, depth = cam.project(points)
    x, y = np.floor(uv[:, 0]).astype(int), np.floor(uv[:, 1]).astype(int)
    seen = (depth > 0) & (x >= 0) & (y >= 0) & (x < mask.shape[1]) & (y < mask.shape[0])
    # Hors champ = hors objet : la validation impose que l'objet soit entier sur chaque photo.
    inside = np.zeros(len(points), dtype=bool)
    inside[seen] = mask[y[seen], x[seen]]
    return inside
