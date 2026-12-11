"""Projection des photos réelles sur le maillage et mesure de la surface réellement observée.

C'est la brique « fidélité » de la stratégie retenue : la couleur des zones vues
vient des photos, pas du modèle génératif. La part de surface non observée est
mesurée et doit être signalée comme reconstruite par IA.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import trimesh

from .camera import Camera
from .raster import rasterize


@dataclass(frozen=True)
class Projection:
    colors: np.ndarray    # (V, 3) dans [0, 1], gris pour les sommets non observés
    observed: np.ndarray  # (V,) booléen
    source_view: np.ndarray  # (V,) indice de la photo utilisée, -1 si aucune

    def observed_area_ratio(self, mesh: trimesh.Trimesh) -> float:
        """Part de la surface dont les trois sommets sont vus sur au moins une photo."""
        seen = self.observed[mesh.faces].all(axis=1)
        return float(mesh.area_faces[seen].sum() / mesh.area_faces.sum())


def project_photos(mesh: trimesh.Trimesh, images: list[np.ndarray], masks: list[np.ndarray],
                   cameras: list[Camera], min_cos: float = 0.25, depth_tol: float = 0.01) -> Projection:
    """Pour chaque sommet, prend la couleur de la photo qui le voit le plus de face."""
    n = len(mesh.vertices)
    best_cos = np.full(n, min_cos)
    colors = np.full((n, 3), 0.5)
    source = np.full(n, -1)
    for index, (image, mask, cam) in enumerate(zip(images, masks, cameras)):
        visible, pix, cos = _visible_vertices(mesh, mask, cam, depth_tol)
        better = visible & (cos > best_cos)
        colors[better] = _sample(image, pix[better])
        best_cos[better] = cos[better]
        source[better] = index
    return Projection(colors, source >= 0, source)


def to_vertex_colored(mesh: trimesh.Trimesh, projection: Projection) -> trimesh.Trimesh:
    out = trimesh.Trimesh(mesh.vertices, mesh.faces, process=False)
    rgba = np.c_[np.clip(projection.colors, 0, 1) * 255, np.full(len(mesh.vertices), 255)]
    out.visual = trimesh.visual.ColorVisuals(out, vertex_colors=rgba.astype(np.uint8))
    return out


def _visible_vertices(mesh: trimesh.Trimesh, mask: np.ndarray, cam: Camera, depth_tol: float):
    frags = rasterize(mesh.vertices, mesh.faces, cam)
    uv, depth = cam.project(mesh.vertices)
    x, y = np.floor(uv[:, 0]).astype(int), np.floor(uv[:, 1]).astype(int)
    in_frame = (depth > 0) & (x >= 0) & (y >= 0) & (x < cam.width) & (y < cam.height)
    visible = np.zeros(len(depth), dtype=bool)
    xs, ys = x[in_frame], y[in_frame]
    zbuf = frags.depth[ys, xs]
    visible[in_frame] = (depth[in_frame] <= zbuf * (1 + depth_tol)) & mask[ys, xs]
    to_cam = cam.center - mesh.vertices
    to_cam /= np.linalg.norm(to_cam, axis=1, keepdims=True)
    # Valeur absolue : les maillages générés n'ont pas toujours des normales orientées
    # vers l'extérieur ; l'occultation est déjà traitée par le test de profondeur.
    cos = np.abs(np.einsum("ij,ij->i", mesh.vertex_normals, to_cam))
    return visible, uv, cos


def _sample(image: np.ndarray, pix: np.ndarray) -> np.ndarray:
    """Échantillonnage bilinéaire, image float dans [0, 1]."""
    h, w = image.shape[:2]
    x = np.clip(pix[:, 0] - 0.5, 0, w - 1.001)
    y = np.clip(pix[:, 1] - 0.5, 0, h - 1.001)
    x0, y0 = x.astype(int), y.astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    top = image[y0, x0] * (1 - fx) + image[y0, x0 + 1] * fx
    bottom = image[y0 + 1, x0] * (1 - fx) + image[y0 + 1, x0 + 1] * fx
    return top * (1 - fy) + bottom * fy
