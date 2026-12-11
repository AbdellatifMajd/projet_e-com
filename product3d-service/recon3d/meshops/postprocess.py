"""Post-traitement du maillage : orientation, échelle réelle, contrôle des proportions, export web.

L'échelle vient TOUJOURS des dimensions saisies par le commerçant, jamais des photos.
Ces dimensions servent aussi de contrôle : si les proportions du modèle généré
s'en écartent, le modèle déforme le produit et doit être rejeté.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import trimesh

UP_AXES = {"+y": np.array([0, 1.0, 0]), "+z": np.array([0, 0, 1.0]), "-y": np.array([0, -1.0, 0])}


@dataclass(frozen=True)
class Dimensions:
    """Dimensions physiques du produit, en centimètres (hauteur selon la verticale)."""
    height: float
    width: float
    depth: float

    def __post_init__(self):
        if min(self.height, self.width, self.depth) <= 0:
            raise ValueError("Les dimensions doivent être strictement positives.")


def load_mesh(path: str | Path) -> trimesh.Trimesh:
    """Charge un GLB/OBJ/PLY en un seul maillage, en conservant la texture si possible."""
    loaded = trimesh.load(str(path), force=None)
    if isinstance(loaded, trimesh.Scene):
        geometries = [g for g in loaded.dump() if isinstance(g, trimesh.Trimesh)]
        if not geometries:
            raise ValueError(f"Aucun maillage dans {path}")
        return geometries[0] if len(geometries) == 1 else trimesh.util.concatenate(geometries)
    if not isinstance(loaded, trimesh.Trimesh):
        raise ValueError(f"Type de géométrie inattendu : {type(loaded).__name__}")
    return loaded


def make_z_up(mesh: trimesh.Trimesh, up_axis: str) -> trimesh.Trimesh:
    """Réoriente le modèle pour que sa verticale soit +Z (convention du benchmark)."""
    out = mesh.copy()
    rotation = trimesh.geometry.align_vectors(UP_AXES[up_axis], [0, 0, 1.0])
    out.apply_transform(rotation)
    return out


def proportion_error(mesh: trimesh.Trimesh, dims: Dimensions) -> float:
    """Écart relatif maximal entre les rapports largeur/hauteur du modèle et du produit réel.

    Le modèle est supposé Z-up. Les deux côtés horizontaux sont comparés triés,
    car l'orientation horizontale (lacet) du modèle généré est arbitraire.
    """
    ex = mesh.extents
    model = np.sort(ex[:2]) / ex[2]
    real = np.sort([dims.width, dims.depth]) / dims.height
    return float(np.max(np.abs(model - real) / real))


def scale_to_height(mesh: trimesh.Trimesh, dims: Dimensions, unit_per_cm: float = 0.01) -> trimesh.Trimesh:
    """Met le modèle à l'échelle réelle (mètres par défaut, unité de glTF) et le pose sur Z=0."""
    out = mesh.copy()
    out.apply_scale(dims.height * unit_per_cm / out.extents[2])
    center = out.bounds.mean(axis=0)
    out.apply_translation([-center[0], -center[1], -out.bounds[0][2]])
    return out


def decimate(mesh: trimesh.Trimesh, max_faces: int) -> trimesh.Trimesh:
    """Décimation géométrique. Les UV seraient perdues : un maillage texturé doit être
    décimé par l'exportateur du modèle (re-cuisson de la texture), pas ici."""
    if len(mesh.faces) <= max_faces:
        return mesh
    if isinstance(mesh.visual, trimesh.visual.TextureVisuals):
        raise ValueError("Maillage texturé : demander le budget de faces à l'exportateur du modèle.")
    return mesh.simplify_quadric_decimation(face_count=max_faces)


def geometry_only(mesh: trimesh.Trimesh, max_faces: int) -> trimesh.Trimesh:
    """Copie allégée, sans apparence, pour les calculs de silhouette (alignement)."""
    light = trimesh.Trimesh(mesh.vertices, mesh.faces, process=False)
    return decimate(light, max_faces)


def export_glb(mesh: trimesh.Trimesh, path: str | Path) -> Path:
    """Exporte en GLB avec Y vers le haut, comme l'exige glTF (et donc model-viewer / AR)."""
    out = mesh.copy()
    out.apply_transform(trimesh.geometry.align_vectors([0, 0, 1.0], [0, 1.0, 0]))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    out.export(str(path), file_type="glb")
    return path
