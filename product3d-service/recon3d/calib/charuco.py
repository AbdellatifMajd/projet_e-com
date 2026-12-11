"""Poses de référence par mire ChArUco (protocole de capture du benchmark uniquement).

L'objet est posé au centre d'une mire imprimée. Chaque photo donne une pose de
caméra exacte et l'échelle métrique, ce qui permet d'évaluer les vues tenues à
l'écart sans dépendre d'un estimateur de pose IA. Repère monde : origine au
centre de la mire, Z vers le haut (côté caméras).
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from ..geometry.camera import Camera


@dataclass(frozen=True)
class BoardSpec:
    squares_x: int = 9
    squares_y: int = 7
    square_m: float = 0.04
    marker_m: float = 0.03
    dictionary: int = cv2.aruco.DICT_5X5_100

    def board(self) -> cv2.aruco.CharucoBoard:
        dictionary = cv2.aruco.getPredefinedDictionary(self.dictionary)
        return cv2.aruco.CharucoBoard((self.squares_x, self.squares_y), self.square_m, self.marker_m, dictionary)

    @property
    def center(self) -> np.ndarray:
        return np.array([self.squares_x * self.square_m / 2, self.squares_y * self.square_m / 2, 0.0])


def detect(image_rgb: np.ndarray, spec: BoardSpec):
    """Retourne (points 3D mire, points 2D image) des coins détectés, ou None."""
    board = spec.board()
    detector = cv2.aruco.CharucoDetector(board)
    gray = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY)
    corners, ids, _, _ = detector.detectBoard(gray)
    if ids is None or len(ids) < 6:
        return None
    obj, img = board.matchImagePoints(corners, ids)
    return obj.reshape(-1, 3), img.reshape(-1, 2)


def calibrate(images_rgb: list[np.ndarray], spec: BoardSpec):
    """Intrinsèques communes à une séance de prise de vue (même appareil, même focale)."""
    detections = [d for d in (detect(im, spec) for im in images_rgb) if d is not None]
    if len(detections) < 3:
        raise ValueError("Mire détectée sur moins de 3 photos : calibration impossible.")
    h, w = images_rgb[0].shape[:2]
    obj = [d[0].astype(np.float32) for d in detections]
    img = [d[1].astype(np.float32) for d in detections]
    rms, K, dist, _, _ = cv2.calibrateCamera(obj, img, (w, h), None, None)
    return K, dist, float(rms)


def board_pose(image_rgb: np.ndarray, spec: BoardSpec, K: np.ndarray, dist: np.ndarray) -> Camera | None:
    """Caméra dans le repère monde (centre de mire, Z vers les caméras), ou None si mire non vue."""
    found = detect(image_rgb, spec)
    if found is None:
        return None
    obj, img = found
    ok, rvec, tvec = cv2.solvePnP(obj, img, K, dist, flags=cv2.SOLVEPNP_ITERATIVE)
    if not ok:
        return None
    R_board = cv2.Rodrigues(rvec)[0]
    h, w = image_rgb.shape[:2]
    return _to_world(R_board, tvec.ravel(), spec, K, w, h)


def reprojection_error(image_rgb: np.ndarray, spec: BoardSpec, cam: Camera) -> float:
    found = detect(image_rgb, spec)
    if found is None:
        return float("nan")
    obj, img = found
    world = _board_to_world(obj, spec)
    uv, _ = cam.project(world)
    return float(np.sqrt(((uv - img) ** 2).sum(axis=1).mean()))


# La face imprimée de la mire n'est visible que depuis le côté -Z du repère OpenCV de la
# mire. Une rotation de 180° autour de X ramène Z vers les caméras (vers le haut).
_FLIP = np.diag([1.0, -1.0, -1.0])


def _to_world(R_board: np.ndarray, t_board: np.ndarray, spec: BoardSpec, K, w, h) -> Camera | None:
    """Change de repère : origine au centre de la mire, Z orienté vers les caméras."""
    if (-R_board.T @ t_board)[2] > 0:
        return None  # pose physiquement impossible (mire vue « par transparence »)
    # p_board = FLIP @ p_world + center  =>  p_cam = (R_board FLIP) p_world + (R_board center + t)
    return Camera(K, R_board @ _FLIP, R_board @ spec.center + t_board, w, h)


def _board_to_world(obj: np.ndarray, spec: BoardSpec) -> np.ndarray:
    return (obj - spec.center) @ _FLIP.T
