"""Caméra sténopé, convention OpenCV : x à droite, y vers le bas, z vers l'avant."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Camera:
    K: np.ndarray  # intrinsèques 3x3
    R: np.ndarray  # rotation monde -> caméra 3x3
    t: np.ndarray  # translation monde -> caméra (3,)
    width: int
    height: int

    @property
    def center(self) -> np.ndarray:
        """Position de la caméra dans le repère monde."""
        return -self.R.T @ self.t

    def to_camera(self, points: np.ndarray) -> np.ndarray:
        return points @ self.R.T + self.t

    def project(self, points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Retourne (pixels Nx2, profondeur N) pour des points monde Nx3."""
        cam = self.to_camera(points)
        depth = cam[:, 2]
        safe = np.where(np.abs(depth) < 1e-9, 1e-9, depth)
        uv = (cam[:, :2] / safe[:, None]) @ self.K[:2, :2].T + self.K[:2, 2]
        return uv, depth

    def scaled(self, factor: float) -> "Camera":
        """Même caméra pour une image redimensionnée d'un facteur donné."""
        K = self.K.copy()
        K[:2] *= factor
        return Camera(K, self.R, self.t, round(self.width * factor), round(self.height * factor))


def intrinsics(fov_x_deg: float, width: int, height: int) -> np.ndarray:
    focal = 0.5 * width / np.tan(np.radians(fov_x_deg) / 2)
    return np.array([[focal, 0, width / 2], [0, focal, height / 2], [0, 0, 1.0]])


def look_at(eye, target, up, K: np.ndarray, width: int, height: int) -> Camera:
    """Caméra placée en `eye` qui regarde `target` ; `up` donne le haut de l'image."""
    eye, target, up = (np.asarray(v, dtype=float) for v in (eye, target, up))
    forward = _normalize(target - eye)
    right = _normalize(np.cross(forward, up))
    down = np.cross(forward, right)
    R = np.stack([right, down, forward])
    return Camera(K, R, -R @ eye, width, height)


def orbit_cameras(n: int, radius: float, elevation_deg: float, target, K, width, height,
                  start_azimuth_deg: float = 0.0) -> list[Camera]:
    """Caméras réparties autour de l'axe vertical Z (protocole plateau tournant)."""
    target = np.asarray(target, dtype=float)
    elev = np.radians(elevation_deg)
    cams = []
    for i in range(n):
        az = np.radians(start_azimuth_deg + 360.0 * i / n)
        offset = radius * np.array([np.cos(elev) * np.sin(az), -np.cos(elev) * np.cos(az), np.sin(elev)])
        cams.append(look_at(target + offset, target, (0, 0, 1), K, width, height))
    return cams


def azimuth_deg(camera: Camera, target=(0.0, 0.0, 0.0)) -> float:
    """Azimut de la caméra autour de Z, 0° = face (-Y), croissant dans le sens trigonométrique."""
    d = camera.center - np.asarray(target, dtype=float)
    return float(np.degrees(np.arctan2(d[0], -d[1])) % 360.0)


def _normalize(v: np.ndarray) -> np.ndarray:
    norm = np.linalg.norm(v)
    if norm < 1e-12:
        raise ValueError("Vecteur nul : caméra et cible confondues ou 'up' colinéaire.")
    return v / norm
