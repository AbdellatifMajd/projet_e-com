"""Exécution d'un cas du benchmark : (objet, modèle, nombre de photos) -> mesures.

Étapes : sélection des vues -> préparation des entrées -> génération (adaptateur)
-> alignement sur les SEULES photos d'entrée -> évaluation de toutes les vues
-> variante « texture projetée depuis les photos » -> export web -> enregistrement.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image

from recon3d.geometry.align import align_to_silhouettes, refine_yaw_photometric
from recon3d.geometry.hull import carve, hull_mesh, occupied_bounds
from recon3d.geometry.projection import project_photos, to_vertex_colored
from recon3d.geometry.raster import render_albedo
from recon3d.meshops.postprocess import (export_glb, geometry_only, load_mesh, make_z_up, proportion_error,
                                         scale_to_height)
from recon3d.metrics.image import compare_view
from recon3d.metrics.mesh import chamfer_fscore, file_size_mb, mesh_health

from .dataset import Capture
from .selection import ViewInfo, select_views

ADAPTERS_DIR = Path(__file__).parent / "adapters"


@dataclass(frozen=True)
class ModelConfig:
    name: str
    command: list[str] | None = None   # None => reconstructeur intégré
    builtin: str | None = None
    up_axes: tuple[str, ...] = ("+y",)
    timeout_s: int = 900
    privileged: bool = False           # utilise des informations absentes en production
    license: str = ""


@dataclass
class Generation:
    glb: Path | None
    seconds: float
    peak_vram_mb: float | None
    error: str | None = None
    meta: dict = field(default_factory=dict)


def run_case(capture: Capture, model: ModelConfig, count: int, out_dir: Path, eval_size: int = 512) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    center = np.array([0.0, 0.0, capture.dimensions.height / 200.0])
    inputs, held = select_views(capture.cameras, count, center)
    small = _downscaled(capture, eval_size)
    record = _base_record(capture, model, count, inputs, held)
    record["_dir"] = str(out_dir)
    gen = _generate(model, capture, small, inputs, out_dir)
    record["generation"] = {"seconds": gen.seconds, "peak_vram_mb": gen.peak_vram_mb, "error": gen.error,
                            "meta": gen.meta}
    if gen.glb is None:
        record["status"] = "generation_failed"
        return _save(record, out_dir)
    record.update(_evaluate(load_mesh(gen.glb), capture, small, model, inputs, held, out_dir))
    record["status"] = "evaluated"
    return _save(record, out_dir)


def _base_record(capture: Capture, model: ModelConfig, count: int, inputs, held) -> dict:
    return {"object": capture.object_id, "tags": capture.tags, "model": model.name, "license": model.license,
            "privileged": model.privileged, "photos": count,
            "inputs": [{"name": capture.names[v.index], "role": v.role} for v in inputs],
            "held_out_count": len(held)}


# --- génération --------------------------------------------------------------------------

def _generate(model: ModelConfig, capture: Capture, small: Capture, inputs: list[ViewInfo],
              out_dir: Path) -> Generation:
    if model.builtin == "visual_hull":
        return _visual_hull(small, inputs, out_dir)
    staged = _stage_inputs(capture, inputs, out_dir / "inputs")  # pleine résolution, comme en production
    return _run_adapter(model, staged, out_dir / "model")


def _stage_inputs(capture: Capture, inputs: list[ViewInfo], folder: Path) -> Path:
    """Photos détourées RGBA, recadrées carrées autour de l'objet (comme en production)."""
    folder.mkdir(parents=True, exist_ok=True)
    views = []
    for v in inputs:
        rgba = _crop_rgba(capture.images[v.index], capture.masks[v.index])
        Image.fromarray(rgba).save(folder / f"{v.role}.png")
        views.append({"file": f"{v.role}.png", "role": v.role, "azimuth": v.azimuth, "elevation": v.elevation})
    (folder / "views.json").write_text(json.dumps(views, indent=1), encoding="utf-8")
    return folder


def _crop_rgba(image: np.ndarray, mask: np.ndarray, margin: float = 0.1) -> np.ndarray:
    ys, xs = np.nonzero(mask)
    cy, cx = (ys.min() + ys.max()) / 2, (xs.min() + xs.max()) / 2
    half = (1 + margin) * max(ys.max() - ys.min(), xs.max() - xs.min()) / 2
    y0, x0 = int(max(0, cy - half)), int(max(0, cx - half))
    y1, x1 = int(min(mask.shape[0], cy + half)), int(min(mask.shape[1], cx + half))
    rgba = np.dstack([image[y0:y1, x0:x1], mask[y0:y1, x0:x1]])
    return (rgba * 255).astype(np.uint8)


def _run_adapter(model: ModelConfig, inputs: Path, out: Path) -> Generation:
    out.mkdir(parents=True, exist_ok=True)
    command = [part.format(inputs=inputs, out=out, adapters=ADAPTERS_DIR) for part in model.command]
    sampler = _VramSampler()
    start = time.perf_counter()
    try:
        with open(out / "log.txt", "w", encoding="utf-8") as log, sampler:
            subprocess.run(command, check=True, timeout=model.timeout_s, stdout=log, stderr=subprocess.STDOUT)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
        return Generation(None, time.perf_counter() - start, sampler.peak_mb, f"{type(exc).__name__}: {exc}")
    meta = _read_json(out / "meta.json")
    glb = out / "model.glb"
    if not glb.exists():
        return Generation(None, time.perf_counter() - start, sampler.peak_mb, "model.glb absent")
    peak = max(filter(None, [sampler.peak_mb, meta.get("peak_vram_mb")]), default=None)
    return Generation(glb, meta.get("seconds", time.perf_counter() - start), peak, None, meta)


def _visual_hull(capture: Capture, inputs: list[ViewInfo], out_dir: Path) -> Generation:
    """Référence non générative (poses de la mire = information privilégiée)."""
    start = time.perf_counter()
    masks = [capture.masks[v.index] for v in inputs]
    cams = [capture.cameras[v.index] for v in inputs]
    bounds = _search_bounds(capture)
    occ = carve(masks, cams, bounds, resolution=96)
    mesh = hull_mesh(occ, bounds)
    proj = project_photos(mesh, [capture.images[v.index] for v in inputs], masks, cams)
    glb = export_glb(to_vertex_colored(mesh, proj), out_dir / "model" / "model.glb")
    return Generation(glb, time.perf_counter() - start, None, None, {"model": "visual_hull", "up_axis": "+y"})


class _VramSampler:
    """Relève la mémoire GPU via nvidia-smi pendant l'exécution (si disponible)."""

    def __init__(self, period_s: float = 0.5):
        self.period_s, self.peak_mb, self._stop = period_s, None, threading.Event()
        self._enabled = shutil.which("nvidia-smi") is not None

    def __enter__(self):
        if self._enabled:
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        if self._enabled:
            self._thread.join(timeout=2)

    def _loop(self):
        while not self._stop.wait(self.period_s):
            out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True)
            values = [float(x) for x in out.stdout.split() if x.strip()]
            if values:
                self.peak_mb = max(self.peak_mb or 0.0, max(values))


# --- évaluation --------------------------------------------------------------------------

def _evaluate(mesh, capture: Capture, small: Capture, model: ModelConfig, inputs, held, out_dir: Path) -> dict:
    alignment, up_axis = _best_alignment(mesh, small, inputs, model.up_axes)
    upright = make_z_up(mesh, up_axis)
    aligned = alignment.transform.apply(upright)
    result = {"up_axis": up_axis, "align_iou_inputs": alignment.mean_iou,
              "proportion_error": proportion_error(upright, capture.dimensions),
              "mesh": mesh_health(mesh)}
    result["views"] = _evaluate_views(aligned, small, inputs, held)
    result["projected"] = _evaluate_projection(aligned, small, inputs, held)
    result["asset"] = _export_asset(upright, capture, out_dir)
    if capture.ground_truth is not None:
        result["geometry"] = chamfer_fscore(aligned, capture.ground_truth)
    _save_panel(aligned, small, held, out_dir / "panel")
    return result


def _best_alignment(mesh, small: Capture, inputs, up_axes):
    masks = [small.masks[v.index] for v in inputs]
    cams = [small.cameras[v.index] for v in inputs]
    bounds = occupied_bounds(carve(masks, cams, _search_bounds(small), resolution=64), _search_bounds(small))
    best = None
    for axis in up_axes:
        upright = make_z_up(mesh, axis)
        sil = align_to_silhouettes(geometry_only(upright, 30_000), masks, cams, bounds)
        if best is None or sil.mean_iou > best[0].mean_iou:
            best = (sil, axis, upright)
    sil, axis, upright = best
    images = [small.images[v.index] for v in inputs]
    refined = refine_yaw_photometric(upright, sil, images, masks, cams)
    return (refined if refined.mean_iou >= sil.mean_iou - 0.01 else sil), axis


def _evaluate_views(aligned, small: Capture, inputs, held) -> list[dict]:
    rows = []
    for v, kind in [(v, "input") for v in inputs] + [(v, "held_out") for v in held]:
        render, rmask = render_albedo(aligned, small.cameras[v.index])
        metrics = compare_view(render, rmask, small.images[v.index], small.masks[v.index])
        rows.append({"view": small.names[v.index], "kind": kind, "role": v.role,
                     "nearest_input_deg": v.nearest_input_deg, **metrics})
    return rows


def _evaluate_projection(aligned, small: Capture, inputs, held) -> dict:
    """Variante fidélité : couleurs projetées depuis les photos d'entrée sur la géométrie générée."""
    proj = project_photos(aligned, [small.images[v.index] for v in inputs],
                          [small.masks[v.index] for v in inputs], [small.cameras[v.index] for v in inputs])
    colored = to_vertex_colored(aligned, proj)
    rows = _evaluate_views(colored, small, [], held)
    return {"observed_area_ratio": proj.observed_area_ratio(aligned), "views": rows}


def _export_asset(upright, capture: Capture, out_dir: Path) -> dict:
    path = export_glb(scale_to_height(upright, capture.dimensions), out_dir / "asset.glb")
    return {"glb_mb": file_size_mb(path), "faces": int(len(upright.faces))}


def _save_panel(aligned, small: Capture, held, folder: Path, count: int = 6) -> None:
    """Paires photo | rendu sur les vues tenues à l'écart, pour le jury humain."""
    folder.mkdir(parents=True, exist_ok=True)
    for v in sorted(held, key=lambda h: -h.nearest_input_deg)[:count]:
        render, _ = render_albedo(aligned, small.cameras[v.index], background=0.92)
        pair = np.concatenate([small.images[v.index], render], axis=1)
        Image.fromarray((np.clip(pair, 0, 1) * 255).astype(np.uint8)).save(
            folder / f"{Path(small.names[v.index]).stem}_{int(v.nearest_input_deg)}deg.png")


# --- utilitaires -------------------------------------------------------------------------

def _search_bounds(capture: Capture) -> np.ndarray:
    """Volume de recherche autour du centre de la mire, d'après les dimensions déclarées."""
    d = capture.dimensions
    half = 0.75 * max(d.width, d.depth) / 100.0
    return np.array([[-half, -half, 0.0], [half, half, 1.25 * d.height / 100.0]])


def _downscaled(capture: Capture, size: int) -> Capture:
    import cv2
    images, masks, cams = [], [], []
    for img, mask, cam in zip(capture.images, capture.masks, capture.cameras):
        factor = size / max(cam.width, cam.height)
        small = cam.scaled(factor)
        images.append(cv2.resize(img.astype(np.float32), (small.width, small.height),
                                 interpolation=cv2.INTER_AREA).astype(float))
        masks.append(cv2.resize(mask.astype(np.uint8), (small.width, small.height),
                                interpolation=cv2.INTER_NEAREST) > 0)
        cams.append(small)
    return Capture(capture.object_id, capture.names, images, masks, cams, capture.dimensions, capture.tags,
                   capture.ground_truth)


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _save(record: dict, out_dir: Path) -> dict:
    (out_dir / "record.json").write_text(json.dumps(record, indent=1, default=_json_default), encoding="utf-8")
    return record


def _json_default(value):
    if isinstance(value, (np.floating, np.integer)):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist()
    return str(value)
