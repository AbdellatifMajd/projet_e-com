import cv2
import numpy as np
import pytest

from recon3d.calib.charuco import BoardSpec, board_pose, reprojection_error
from recon3d.geometry.camera import intrinsics, look_at

SPEC = BoardSpec()
PX_PER_M = 4000


def _photo_of_board(cam):
    """Image synthétique de la mire vue par `cam` (homographie exacte du plan Z=0)."""
    board_px = SPEC.board().generateImage((round(SPEC.squares_x * SPEC.square_m * PX_PER_M),
                                           round(SPEC.squares_y * SPEC.square_m * PX_PER_M)))
    # pixel de mire -> repère mire (m) -> repère monde (centre, Y et Z retournés si besoin)
    to_board = np.diag([1 / PX_PER_M, 1 / PX_PER_M, 1.0])
    flip = np.diag([1.0, -1.0, 1.0])
    shift = np.array([[1, 0, -SPEC.center[0]], [0, 1, -SPEC.center[1]], [0, 0, 1.0]])
    world_plane = flip @ shift @ to_board  # (x, y, 1) monde sur le plan Z=0
    H = cam.K @ np.c_[cam.R[:, 0], cam.R[:, 1], cam.t] @ world_plane
    gray = cv2.warpPerspective(board_px, H, (cam.width, cam.height), borderValue=255)
    return cv2.cvtColor(gray, cv2.COLOR_GRAY2RGB)


@pytest.mark.parametrize("eye", [(0.0, -0.45, 0.35), (0.3, 0.2, 0.4), (-0.25, -0.3, 0.3)])
def test_board_pose_recovers_camera_position(eye):
    K = intrinsics(55, 1280, 960)
    truth = look_at(eye, (0, 0, 0.05), (0, 0, 1), K, 1280, 960)
    photo = _photo_of_board(truth)
    estimated = board_pose(photo, SPEC, K, np.zeros(5))
    assert estimated is not None
    assert np.linalg.norm(estimated.center - truth.center) < 0.005  # < 5 mm
    assert estimated.center[2] > 0  # Z vers les caméras
    assert reprojection_error(photo, SPEC, estimated) < 1.0
