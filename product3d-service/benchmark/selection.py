"""Choix déterministe des photos d'entrée, calqué sur le protocole demandé au commerçant.

3 photos : face, côté, dos.  4 photos : + autre côté.  5 photos : + vue plongeante (≈45°)
qui montre l'ouverture (bol, tajine, vase). Toutes les autres vues sont tenues à
l'écart et servent uniquement à l'évaluation.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from recon3d.geometry.camera import Camera

# rôle -> (azimut, élévation) cibles en degrés ; azimut 0 = face, 90 = côté droit vu de face
TARGETS = {
    3: [("front", 0, 15), ("right", 90, 15), ("back", 180, 15)],
    4: [("front", 0, 15), ("right", 90, 15), ("back", 180, 15), ("left", 270, 15)],
    5: [("front", 0, 15), ("right", 90, 15), ("back", 180, 15), ("left", 270, 15), ("top", 45, 45)],
}


@dataclass(frozen=True)
class ViewInfo:
    index: int
    role: str | None
    azimuth: float
    elevation: float
    nearest_input_deg: float = 0.0


def view_angles(cam: Camera, target: np.ndarray) -> tuple[float, float]:
    d = cam.center - target
    azimuth = float(np.degrees(np.arctan2(d[0], -d[1])) % 360)
    elevation = float(np.degrees(np.arctan2(d[2], np.hypot(d[0], d[1]))))
    return azimuth, elevation


def select_views(cameras: list[Camera], count: int, target: np.ndarray):
    """Retourne (vues d'entrée avec rôle, vues tenues à l'écart avec écart angulaire)."""
    if count not in TARGETS:
        raise ValueError("Le protocole prévoit 3, 4 ou 5 photos.")
    angles = [view_angles(c, target) for c in cameras]
    chosen: list[ViewInfo] = []
    for role, az, el in TARGETS[count]:
        free = [i for i in range(len(cameras)) if i not in {v.index for v in chosen}]
        best = min(free, key=lambda i: _angular_distance(angles[i], (az, el)))
        chosen.append(ViewInfo(best, role, *angles[best]))
    inputs = {v.index for v in chosen}
    held = [ViewInfo(i, None, *angles[i], min(_angular_distance(angles[i], (v.azimuth, v.elevation)) for v in chosen))
            for i in range(len(cameras)) if i not in inputs]
    return chosen, held


def _angular_distance(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Angle (degrés) entre deux directions données en (azimut, élévation)."""
    va, vb = _unit(*a), _unit(*b)
    return float(np.degrees(np.arccos(np.clip(va @ vb, -1.0, 1.0))))


def _unit(azimuth: float, elevation: float) -> np.ndarray:
    az, el = np.radians(azimuth), np.radians(elevation)
    return np.array([np.cos(el) * np.sin(az), -np.cos(el) * np.cos(az), np.sin(el)])
