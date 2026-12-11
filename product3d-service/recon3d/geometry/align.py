"""Alignement d'un modèle généré (repère canonique, échelle arbitraire) sur les photos d'entrée.

Le modèle est supposé Z-up. On cherche une similitude (échelle, lacet, petites
inclinaisons, translation) qui maximise l'IoU moyen des silhouettes rendues avec
les masques des SEULES photos d'entrée. Les vues tenues à l'écart restent intactes
pour l'évaluation.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import trimesh
from scipy.optimize import minimize
from scipy.spatial.transform import Rotation

from ..metrics.image import iou, masked_ssim
from .camera import Camera
from .raster import render_albedo, render_mask


@dataclass(frozen=True)
class Similarity:
    scale: float
    rotation: np.ndarray  # 3x3
    translation: np.ndarray  # (3,)

    def matrix(self) -> np.ndarray:
        m = np.eye(4)
        m[:3, :3] = self.scale * self.rotation
        m[:3, 3] = self.translation
        return m

    def apply(self, mesh: trimesh.Trimesh) -> trimesh.Trimesh:
        out = mesh.copy()
        out.apply_transform(self.matrix())
        return out


@dataclass(frozen=True)
class Alignment:
    transform: Similarity
    mean_iou: float
    per_view_iou: list[float]


def align_to_silhouettes(mesh: trimesh.Trimesh, masks: list[np.ndarray], cameras: list[Camera],
                         object_bounds: np.ndarray, work_size: int = 160, yaw_step_deg: float = 10.0,
                         refine_iterations: int = 200) -> Alignment:
    """`object_bounds` (2x3) : boîte approximative de l'objet, p. ex. issue de l'enveloppe visuelle."""
    small_cams, small_masks = _downscale(cameras, masks, work_size)
    base = _canonical(mesh)
    init = _initial_params(base, object_bounds)
    score = _scorer(base, small_masks, small_cams)
    yaw = max(np.arange(0.0, 360.0, yaw_step_deg), key=lambda y: score(np.r_[y, init[1:]]))
    start = np.r_[yaw, init[1:]]
    result = minimize(lambda p: -score(p), start, method="Nelder-Mead",
                      options={"maxfev": refine_iterations, "initial_simplex": _simplex(start, object_bounds),
                               "xatol": 1e-3, "fatol": 1e-4})
    best = result.x if -result.fun >= score(start) else start
    transform = _similarity(base, best)
    per_view = _per_view_iou(transform.apply(base), small_masks, small_cams)
    return Alignment(_compose(mesh, base, transform), float(np.mean(per_view)), per_view)


def refine_yaw_photometric(mesh: trimesh.Trimesh, alignment: Alignment, images: list[np.ndarray],
                           masks: list[np.ndarray], cameras: list[Camera], work_size: int = 160,
                           coarse_step_deg: float = 10.0) -> Alignment:
    """Lève l'ambiguïté de lacet des objets de révolution (vase, tajine) grâce aux motifs.

    Pour ces objets, toutes les rotations autour de l'axe vertical donnent la même
    silhouette. On fait tourner le modèle aligné autour de son axe et on garde
    l'angle qui maximise IoU + SSIM sur les photos d'entrée (`mesh` doit avoir une
    texture ou des couleurs de sommets).
    """
    small_cams, small_masks = _downscale(cameras, masks, work_size)
    small_images = [_resize_image(img, cam) for img, cam in zip(images, small_cams)]
    posed = alignment.transform.apply(mesh)
    axis_point = posed.bounds.mean(axis=0)

    def score(yaw: float) -> float:
        turned = _spin(posed, yaw, axis_point)
        return float(np.mean([_view_score(turned, img, m, c)
                              for img, m, c in zip(small_images, small_masks, small_cams)]))

    # Recherche globale des orientations candidates
    angles = np.arange(-180.0, 180.0, coarse_step_deg)
    scores = np.array([score(float(angle)) for angle in angles])

    # Détection de tous les maxima locaux (rotation circulaire)
    peaks = [
        angles[i]
        for i in range(len(angles))
        if scores[i] >= scores[(i - 1) % len(angles)]
        and scores[i] >= scores[(i + 1) % len(angles)]
    ]

    # Affinement autour de chaque orientation prometteuse
    candidates = set()

    for peak in peaks:
        for angle in np.arange(
            peak - coarse_step_deg,
            peak + coarse_step_deg + 1.0,
            1.0
        ):
            normalized = (float(angle) + 180.0) % 360.0 - 180.0
            candidates.add(normalized)

    # Comparaison globale des candidats affinés
    best = max(sorted(candidates), key=score)

    spin = _spin_matrix(best, axis_point)
    combined = spin @ alignment.transform.matrix()
    scale = alignment.transform.scale
    transform = Similarity(scale, combined[:3, :3] / scale, combined[:3, 3])
    per_view = _per_view_iou(transform.apply(mesh), small_masks, small_cams)
    return Alignment(transform, float(np.mean(per_view)), per_view)


def _view_score(mesh, image, mask, cam) -> float:
    render, rmask = render_albedo(mesh, cam)
    common = rmask & mask
    ssim = masked_ssim(render, image, common)
    return iou(rmask, mask) + (0.0 if np.isnan(ssim) else ssim)


def _spin_matrix(yaw_deg: float, point: np.ndarray) -> np.ndarray:
    return trimesh.transformations.rotation_matrix(np.radians(yaw_deg), [0, 0, 1], point)


def _spin(mesh: trimesh.Trimesh, yaw_deg: float, point: np.ndarray) -> trimesh.Trimesh:
    out = mesh.copy()
    out.apply_transform(_spin_matrix(yaw_deg, point))
    return out


def _resize_image(image: np.ndarray, cam: Camera) -> np.ndarray:
    import cv2
    return cv2.resize(image.astype(np.float32), (cam.width, cam.height), interpolation=cv2.INTER_AREA).astype(float)


def _canonical(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    """Recentre le modèle : base posée sur Z=0, centre horizontal à l'origine."""
    out = trimesh.Trimesh(mesh.vertices.copy(), mesh.faces, process=False)
    center = out.bounds.mean(axis=0)
    out.apply_translation([-center[0], -center[1], -out.bounds[0][2]])
    return out


def _initial_params(base: trimesh.Trimesh, bounds: np.ndarray) -> np.ndarray:
    """Paramètres [lacet, incl_x, incl_y, log_échelle, tx, ty, tz] déduits de la boîte de l'objet."""
    scale = (bounds[1][2] - bounds[0][2]) / max(base.extents[2], 1e-9)
    center = bounds.mean(axis=0)
    return np.array([0.0, 0.0, 0.0, np.log(scale), center[0], center[1], bounds[0][2]])


def _similarity(base: trimesh.Trimesh, params: np.ndarray) -> Similarity:
    yaw, tilt_x, tilt_y, log_s, tx, ty, tz = params
    rotation = Rotation.from_euler("zxy", [yaw, tilt_x, tilt_y], degrees=True).as_matrix()
    return Similarity(float(np.exp(log_s)), rotation, np.array([tx, ty, tz]))


def _scorer(base, masks, cams):
    def score(params: np.ndarray) -> float:
        posed = _similarity(base, params).apply(base)
        return float(np.mean(_per_view_iou(posed, masks, cams)))
    return score


def _per_view_iou(mesh, masks, cams) -> list[float]:
    return [iou(render_mask(mesh, cam), mask) for mask, cam in zip(masks, cams)]


def _simplex(start: np.ndarray, bounds: np.ndarray) -> np.ndarray:
    size = float(np.max(bounds[1] - bounds[0]))
    steps = np.array([6.0, 3.0, 3.0, 0.05, 0.03 * size, 0.03 * size, 0.02 * size])
    return np.vstack([start, start + np.diag(steps)])


def _compose(original: trimesh.Trimesh, base: trimesh.Trimesh, transform: Similarity) -> Similarity:
    """Exprime la transformation pour le maillage d'origine (avant recentrage)."""
    shift = base.vertices[0] - original.vertices[0]
    return Similarity(transform.scale, transform.rotation,
                      transform.translation + transform.scale * transform.rotation @ shift)


def _downscale(cameras: list[Camera], masks: list[np.ndarray], size: int):
    import cv2
    out_cams, out_masks = [], []
    for cam, mask in zip(cameras, masks):
        factor = size / max(cam.width, cam.height)
        small = cam.scaled(factor)
        out_cams.append(small)
        out_masks.append(cv2.resize(mask.astype(np.uint8), (small.width, small.height),
                                    interpolation=cv2.INTER_AREA) > 0)
    return out_cams, out_masks
