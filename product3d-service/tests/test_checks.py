import io

import cv2
import numpy as np
from PIL import Image

from recon3d.imaging.checks import ERROR, Policy, check_framing, sharpness, validate_set


def _textured_photo(seed: int, size=(1200, 1600)) -> np.ndarray:
    rng = np.random.default_rng(seed)
    base = rng.integers(60, 200, (size[0] // 20, size[1] // 20, 3), dtype=np.uint8)
    img = cv2.resize(base, (size[1], size[0]), interpolation=cv2.INTER_NEAREST)
    cv2.putText(img, f"motif {seed}", (200, 600), cv2.FONT_HERSHEY_SIMPLEX, 6, (10, 10, 10), 12)
    return img


def _encode(rgb: np.ndarray, fmt="JPEG") -> bytes:
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format=fmt, quality=92)
    return buf.getvalue()


def _codes(report):
    return {f.code for f in report.findings if f.severity == ERROR}


def test_valid_set_passes():
    photos = [_encode(_textured_photo(s)) for s in range(4)]
    assert validate_set(photos).ok


def test_count_outside_3_to_5_is_rejected():
    photos = [_encode(_textured_photo(s)) for s in range(6)]
    assert _codes(validate_set(photos)) == {"count"}


def test_blurred_photo_is_detected():
    photos = [_textured_photo(s) for s in range(3)]
    photos[1] = cv2.GaussianBlur(photos[1], (0, 0), 6)
    report = validate_set([_encode(p) for p in photos])
    flagged = {f.photo for f in report.findings if f.code in {"blur", "relative_blur"}}
    assert flagged == {1}


def test_recompressed_copy_is_a_duplicate():
    original = _textured_photo(7)
    copy = cv2.resize(original, (1400, 1050))
    copy = cv2.resize(copy, (1600, 1200))
    report = validate_set([_encode(original), _encode(copy, "PNG"), _encode(_textured_photo(8))])
    assert "duplicate" in _codes(report)


def test_low_resolution_and_bad_format_are_rejected():
    small = _encode(_textured_photo(1, size=(600, 800)))
    gif = io.BytesIO()
    Image.fromarray(_textured_photo(2)).save(gif, format="GIF")
    report = validate_set([small, gif.getvalue(), _encode(_textured_photo(3))])
    assert {"resolution", "format"} <= _codes(report)


def test_garbage_bytes_are_reported_not_raised():
    report = validate_set([b"not an image", _encode(_textured_photo(1)), _encode(_textured_photo(2))])
    assert "unreadable" in _codes(report)


def test_framing_detects_cut_off_object():
    mask = np.zeros((100, 100), dtype=bool)
    mask[30:70, 0:40] = True  # touche le bord gauche
    assert "cut_off" in {f.code for f in check_framing(mask, Policy(), 0)}


def test_sharpness_is_measured_on_the_object_region():
    img = np.full((1000, 1000, 3), 128, np.uint8)
    img[300:700, 300:700] = _textured_photo(3, size=(400, 400))
    mask = np.zeros((1000, 1000), bool)
    mask[300:700, 300:700] = True
    assert sharpness(img, mask) > sharpness(img)
