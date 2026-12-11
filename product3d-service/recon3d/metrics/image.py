"""Métriques 2D entre un rendu du modèle et une photographie réelle.

L'éclairage d'une photo et celui d'un rendu ne coïncident jamais. Les métriques
de couleur compensent donc un gain de luminance global avant de comparer, et la
structure (motifs) est évaluée sur la luminance normalisée.
"""

from __future__ import annotations

import numpy as np
from skimage.color import deltaE_ciede2000, rgb2lab
from skimage.metrics import structural_similarity


def iou(a: np.ndarray, b: np.ndarray) -> float:
    union = np.logical_or(a, b).sum()
    return float(np.logical_and(a, b).sum() / union) if union else 1.0


def masked_psnr(render: np.ndarray, photo: np.ndarray, mask: np.ndarray) -> float:
    if not mask.any():
        return float("nan")
    mse = float(((render[mask] - photo[mask]) ** 2).mean())
    return float("inf") if mse == 0 else float(10 * np.log10(1.0 / mse))


def masked_ssim(render: np.ndarray, photo: np.ndarray, mask: np.ndarray) -> float:
    """SSIM sur la luminance, moyenné sur la zone commune (sensible aux motifs)."""
    if mask.sum() < 64:
        return float("nan")
    lum_r, lum_p = _luminance(render), _luminance(photo)
    _, ssim_map = structural_similarity(lum_r, lum_p, data_range=1.0, full=True, gaussian_weights=True)
    return float(ssim_map[mask].mean())


def color_delta_e(render: np.ndarray, photo: np.ndarray, mask: np.ndarray) -> dict[str, float]:
    """ΔE2000 après égalisation de la luminance médiane (compense l'éclairage global).

    Retourne la médiane et le 90e centile par pixel, plus l'écart entre les couleurs
    moyennes : c'est ce dernier qui reflète une teinte de produit mal restituée.
    """
    if not mask.any():
        return {"median": float("nan"), "p90": float("nan"), "mean_color": float("nan")}
    lab_r, lab_p = rgb2lab(np.clip(render, 0, 1)), rgb2lab(np.clip(photo, 0, 1))
    shift = np.median(lab_p[mask][:, 0]) - np.median(lab_r[mask][:, 0])
    lab_r[..., 0] = np.clip(lab_r[..., 0] + shift, 0, 100)
    per_pixel = deltaE_ciede2000(lab_r[mask], lab_p[mask])
    mean_delta = deltaE_ciede2000(lab_r[mask].mean(axis=0), lab_p[mask].mean(axis=0))
    return {"median": float(np.median(per_pixel)), "p90": float(np.percentile(per_pixel, 90)),
            "mean_color": float(mean_delta)}


def compare_view(render: np.ndarray, render_mask: np.ndarray, photo: np.ndarray, photo_mask: np.ndarray) -> dict:
    """Toutes les métriques d'une vue : silhouette, puis apparence sur la zone commune."""
    common = render_mask & photo_mask
    color = color_delta_e(render, photo, common)
    return {
        "iou": iou(render_mask, photo_mask),
        "psnr": masked_psnr(render, photo, common),
        "ssim": masked_ssim(render, photo, common),
        "delta_e_median": color["median"],
        "delta_e_p90": color["p90"],
        "delta_e_mean_color": color["mean_color"],
    }


def _luminance(rgb: np.ndarray) -> np.ndarray:
    return np.clip(rgb @ np.array([0.2126, 0.7152, 0.0722]), 0, 1)
