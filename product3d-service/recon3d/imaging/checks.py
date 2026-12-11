"""Validation des photographies sources avant toute reconstruction.

Chaque contrôle renvoie un `Finding` lisible par l'interface administrateur.
Les seuils par défaut sont des valeurs de départ : le benchmark (phase 2)
mesure leur taux de faux rejets sur de vraies photos et les recalibre.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

Image.MAX_IMAGE_PIXELS = 60_000_000  # refuse les « bombes de décompression »

ERROR, WARNING = "error", "warning"


@dataclass(frozen=True)
class Policy:
    min_photos: int = 3
    max_photos: int = 5
    allowed_formats: frozenset = frozenset({"JPEG", "PNG", "WEBP"})
    max_bytes: int = 25 * 1024 * 1024
    min_short_side: int = 1024
    min_sharpness: float = 60.0        # variance du laplacien, image ramenée à 1024 px
    relative_sharpness: float = 0.35   # part minimale de la netteté médiane du lot
    max_clipped: float = 0.08          # part maximale de pixels brûlés ou bouchés
    min_object_fill: float = 0.10      # surface objet / surface image
    max_object_fill: float = 0.80
    border_margin: float = 0.01        # l'objet ne doit pas toucher les bords
    duplicate_distance: int = 5        # distance de Hamming maximale (dHash 64 bits)


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str
    message: str
    photo: int | None = None
    value: float | None = None


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not any(f.severity == ERROR for f in self.findings)

    def add(self, finding: Finding | None) -> None:
        if finding is not None:
            self.findings.append(finding)


def decode(data: bytes, policy: Policy = Policy()) -> tuple[np.ndarray, str]:
    """Décode une photo, applique l'orientation EXIF et retourne (RGB uint8, format)."""
    if len(data) > policy.max_bytes:
        raise ValueError(f"Fichier trop lourd ({len(data) // 1024 // 1024} Mo).")
    try:
        with Image.open(io.BytesIO(data)) as img:
            fmt = img.format or "?"
            img = ImageOps.exif_transpose(img).convert("RGB")
            return np.asarray(img), fmt
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
        raise ValueError(f"Image illisible : {exc}") from exc


def check_format(fmt: str, policy: Policy, photo: int) -> Finding | None:
    if fmt in policy.allowed_formats:
        return None
    return Finding("format", ERROR, f"Format {fmt} non accepté (JPEG, PNG ou WEBP).", photo)


def check_resolution(rgb: np.ndarray, policy: Policy, photo: int) -> Finding | None:
    short = min(rgb.shape[:2])
    if short >= policy.min_short_side:
        return None
    return Finding("resolution", ERROR,
                   f"Résolution insuffisante : {short} px sur le petit côté, minimum {policy.min_short_side}.",
                   photo, float(short))


def sharpness(rgb: np.ndarray, mask: np.ndarray | None = None) -> float:
    """Variance du laplacien sur l'objet (image ramenée à 1024 px de grand côté)."""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    scale = 1024 / max(gray.shape)
    gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    lap = cv2.Laplacian(gray.astype(np.float32), cv2.CV_32F)
    if mask is None:
        return float(lap.var())
    region = cv2.resize(mask.astype(np.uint8), lap.shape[::-1], interpolation=cv2.INTER_NEAREST) > 0
    region = cv2.dilate(region.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    return float(lap[region].var()) if region.sum() > 100 else float(lap.var())


def check_sharpness(value: float, policy: Policy, photo: int) -> Finding | None:
    if value >= policy.min_sharpness:
        return None
    return Finding("blur", ERROR, "Photo floue : refaites-la avec l'appareil stable et la mise au point sur l'objet.",
                   photo, value)


def check_exposure(rgb: np.ndarray, policy: Policy, photo: int, mask: np.ndarray | None = None) -> Finding | None:
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    pixels = gray[mask] if mask is not None and mask.any() else gray.ravel()
    clipped = float(((pixels <= 3) | (pixels >= 252)).mean())
    if clipped <= policy.max_clipped:
        return None
    return Finding("exposure", ERROR, "Zones brûlées ou trop sombres sur l'objet : évitez le flash et le contre-jour.",
                   photo, clipped)


def check_framing(mask: np.ndarray, policy: Policy, photo: int) -> list[Finding]:
    """Contrôle que l'objet est entier, ni trop petit ni trop serré dans le cadre."""
    if not mask.any():
        return [Finding("no_object", ERROR, "Aucun objet détecté sur la photo.", photo, 0.0)]
    findings = []
    fill = float(mask.mean())
    if fill < policy.min_object_fill:
        findings.append(Finding("too_small", ERROR, "Objet trop petit : rapprochez-vous.", photo, fill))
    if fill > policy.max_object_fill:
        findings.append(Finding("too_tight", ERROR, "Objet trop serré : reculez un peu.", photo, fill))
    if _touches_border(mask, policy.border_margin):
        findings.append(Finding("cut_off", ERROR, "L'objet est coupé par le bord de la photo.", photo))
    return findings


def dhash(rgb: np.ndarray, size: int = 8) -> int:
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    small = cv2.resize(gray, (size + 1, size), interpolation=cv2.INTER_AREA)
    bits = (small[:, 1:] > small[:, :-1]).ravel()
    return int(sum(1 << i for i, bit in enumerate(bits) if bit))


def find_duplicates(hashes: dict[int, int], policy: Policy) -> list[Finding]:
    """`hashes` associe l'indice de la photo à son dHash."""
    findings = []
    items = sorted(hashes.items())
    for a, (i, hash_i) in enumerate(items):
        for j, hash_j in items[a + 1:]:
            distance = bin(hash_i ^ hash_j).count("1")
            if distance <= policy.duplicate_distance:
                findings.append(Finding("duplicate", ERROR,
                                        f"Les photos {i + 1} et {j + 1} montrent le même angle : changez l'une d'elles.",
                                        j, float(distance)))
    return findings


def validate_set(photos: list[bytes], masks: list[np.ndarray] | None = None, policy: Policy = Policy()) -> Report:
    """Valide un lot de 3 à 5 photos. Les masques (segmentation) sont optionnels."""
    report = Report()
    if not policy.min_photos <= len(photos) <= policy.max_photos:
        report.add(Finding("count", ERROR, f"Il faut entre {policy.min_photos} et {policy.max_photos} photos."))
        return report
    decoded = [_decode_or_report(data, policy, i, report) for i, data in enumerate(photos)]
    _check_each(decoded, masks, policy, report)
    hashes = {i: dhash(rgb) for i, rgb in enumerate(decoded) if rgb is not None}
    report.findings.extend(find_duplicates(hashes, policy))
    return report


def _decode_or_report(data: bytes, policy: Policy, index: int, report: Report):
    try:
        rgb, fmt = decode(data, policy)
    except ValueError as exc:
        report.add(Finding("unreadable", ERROR, str(exc), index))
        return None
    report.add(check_format(fmt, policy, index))
    report.add(check_resolution(rgb, policy, index))
    return rgb


def _check_each(decoded, masks, policy: Policy, report: Report) -> None:
    values = {}
    for i, rgb in enumerate(decoded):
        if rgb is None:
            continue
        mask = masks[i] if masks is not None else None
        values[i] = sharpness(rgb, mask)
        report.add(check_sharpness(values[i], policy, i))
        report.add(check_exposure(rgb, policy, i, mask))
        if mask is not None:
            report.findings.extend(check_framing(mask, policy, i))
    report.findings.extend(_relative_blur(values, policy))


def _relative_blur(values: dict[int, float], policy: Policy) -> list[Finding]:
    """Repère une photo nettement plus floue que les autres (bougé), même sur un objet peu texturé."""
    if len(values) < 3:
        return []
    median = float(np.median(list(values.values())))
    return [Finding("relative_blur", ERROR, "Cette photo est plus floue que les autres : refaites-la.", i, v)
            for i, v in values.items() if v < policy.relative_sharpness * median]


def _touches_border(mask: np.ndarray, margin: float) -> bool:
    h, w = mask.shape
    my, mx = max(1, round(h * margin)), max(1, round(w * margin))
    return bool(mask[:my].any() or mask[-my:].any() or mask[:, :mx].any() or mask[:, -mx:].any())
