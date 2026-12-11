"""Chargement des captures du benchmark.

Arborescence d'un objet :
    <path>/images/*.jpg|png     photos du plateau tournant, mire ChArUco visible
    <path>/masks/<même nom>.png  masques binaires (optionnel : sinon segmentation)
    <path>/poses.json           cache des poses calculées depuis la mire (créé au 1er passage)
    <path>/gt.ply|glb           scan de référence dans le repère de la mire (optionnel)
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import trimesh
import yaml
from PIL import Image, ImageOps

from recon3d.calib.charuco import BoardSpec, board_pose, calibrate
from recon3d.geometry.camera import Camera
from recon3d.meshops.postprocess import Dimensions, load_mesh

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}


@dataclass
class Capture:
    object_id: str
    names: list[str]
    images: list[np.ndarray]   # float RGB [0, 1]
    masks: list[np.ndarray]    # bool
    cameras: list[Camera]
    dimensions: Dimensions
    tags: list[str]
    ground_truth: trimesh.Trimesh | None = None


@dataclass(frozen=True)
class Manifest:
    root: Path
    board: BoardSpec
    gpu_hourly_usd: float
    objects: list[dict]


def load_manifest(path: str | Path) -> Manifest:
    path = Path(path)
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    board = BoardSpec(**raw.get("board", {}))
    return Manifest(path.parent, board, float(raw.get("gpu_hourly_usd", 0.0)), raw["objects"])


def load_capture(entry: dict, manifest: Manifest, segmenter=None) -> Capture:
    folder = manifest.root / entry["path"]
    files = sorted(p for p in (folder / "images").iterdir() if p.suffix.lower() in IMAGE_SUFFIXES)
    images = [_read_rgb(p) for p in files]
    cameras = _load_or_compute_poses(folder, files, images, manifest.board)
    keep = [i for i, cam in enumerate(cameras) if cam is not None]
    masks = [_load_mask(folder, files[i], images[i], segmenter) for i in keep]
    dims = Dimensions(**entry["dimensions_cm"])
    gt = _load_ground_truth(folder)
    return Capture(entry["id"], [files[i].name for i in keep], [images[i] for i in keep], masks,
                   [cameras[i] for i in keep], dims, entry.get("tags", []), gt)


def _read_rgb(path: Path) -> np.ndarray:
    with Image.open(path) as img:
        return np.asarray(ImageOps.exif_transpose(img).convert("RGB"), dtype=float) / 255.0


def _load_mask(folder: Path, image_file: Path, image: np.ndarray, segmenter) -> np.ndarray:
    mask_path = folder / "masks" / (image_file.stem + ".png")
    if mask_path.exists():
        with Image.open(mask_path) as m:
            return np.asarray(m.convert("L")) > 127
    if segmenter is None:
        raise FileNotFoundError(f"Masque absent ({mask_path}) et aucun segmenteur configuré.")
    return segmenter(image)


def _load_or_compute_poses(folder: Path, files: list[Path], images: list[np.ndarray], board: BoardSpec):
    cache = folder / "poses.json"
    if cache.exists():
        return _read_poses(cache, files)
    uint8 = [(im * 255).astype(np.uint8) for im in images]
    K, dist, rms = calibrate(uint8, board)
    cams = [board_pose(im, board, K, dist) for im in uint8]
    _write_poses(cache, files, cams, rms)
    return cams


def _write_poses(cache: Path, files: list[Path], cams: list[Camera | None], rms: float) -> None:
    data = {"calibration_rms_px": rms, "views": {}}
    for f, cam in zip(files, cams):
        data["views"][f.name] = None if cam is None else {
            "K": cam.K.tolist(), "R": cam.R.tolist(), "t": cam.t.tolist(), "width": cam.width, "height": cam.height}
    cache.write_text(json.dumps(data, indent=1), encoding="utf-8")


def _read_poses(cache: Path, files: list[Path]) -> list[Camera | None]:
    views = json.loads(cache.read_text(encoding="utf-8"))["views"]
    out = []
    for f in files:
        v = views.get(f.name)
        out.append(None if v is None else Camera(np.array(v["K"]), np.array(v["R"]), np.array(v["t"]),
                                                 v["width"], v["height"]))
    return out


def _load_ground_truth(folder: Path) -> trimesh.Trimesh | None:
    for name in ("gt.ply", "gt.glb", "gt.obj"):
        if (folder / name).exists():
            return load_mesh(folder / name)
    return None
