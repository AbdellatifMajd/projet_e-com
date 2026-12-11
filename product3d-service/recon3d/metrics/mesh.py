"""Métriques 3D : distance à un scan de référence et santé du maillage livré."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree


def chamfer_fscore(pred: trimesh.Trimesh, ref: trimesh.Trimesh, samples: int = 50_000,
                   tau_ratio: float = 0.01, seed: int = 0) -> dict[str, float]:
    """Distance de Chamfer et F-score, normalisés par la diagonale du scan de référence.

    `tau_ratio` = 1 % de la diagonale : pour un vase de 30 cm, environ 4 mm.
    L'échantillonnage doit être dense devant ce seuil (espacement moyen < tau),
    sinon le F-score est sous-estimé même pour deux maillages identiques.
    """
    rng = np.random.default_rng(seed)
    p = _sample(pred, samples, rng)
    r = _sample(ref, samples, rng)
    diag = float(np.linalg.norm(ref.bounds[1] - ref.bounds[0]))
    d_pr = cKDTree(r).query(p)[0] / diag
    d_rp = cKDTree(p).query(r)[0] / diag
    precision = float((d_pr < tau_ratio).mean())
    recall = float((d_rp < tau_ratio).mean())
    fscore = 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)
    return {"chamfer": float(d_pr.mean() + d_rp.mean()) / 2, "precision": precision,
            "recall": recall, "fscore": fscore}


def mesh_health(mesh: trimesh.Trimesh) -> dict:
    edges = np.sort(mesh.edges, axis=1)
    _, counts = np.unique(edges, axis=0, return_counts=True)
    return {
        "faces": int(len(mesh.faces)),
        "vertices": int(len(mesh.vertices)),
        "components": int(len(mesh.split(only_watertight=False))) if len(mesh.faces) else 0,
        "watertight": bool(mesh.is_watertight),
        "non_manifold_edges": int((counts > 2).sum()),
        "extents": [float(x) for x in mesh.extents],
    }


def file_size_mb(path: str | Path) -> float:
    return Path(path).stat().st_size / (1024 * 1024)


def _sample(mesh: trimesh.Trimesh, count: int, rng) -> np.ndarray:
    points, _ = trimesh.sample.sample_surface(mesh, count, seed=int(rng.integers(1 << 31)))
    return np.asarray(points)
