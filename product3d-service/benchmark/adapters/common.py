"""Contrat commun des adaptateurs de modèles (exécutés dans l'environnement du modèle).

Entrée  : <inputs>/views.json  [{"file": "front.png", "role": "front", "azimuth": 0, "elevation": 15}, ...]
          <inputs>/<rôle>.png  photo détourée RGBA, objet centré
Sortie  : <out>/model.glb      maillage texturé, Y vers le haut (convention glTF)
          <out>/meta.json      {"model", "version", "seed", "seconds", "peak_vram_mb", "up_axis", "notes"}

Ce module n'importe que la bibliothèque standard, PIL et torch : il doit tourner
dans les conteneurs des modèles, sans dépendre du paquet recon3d.
"""

from __future__ import annotations

import argparse
import json
import time
from contextlib import contextmanager
from pathlib import Path


def parse_args(extra=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--seed", type=int, default=42)
    if extra:
        extra(parser)
    return parser.parse_args()


def load_views(inputs: Path):
    """Retourne la liste [(rôle, PIL.Image RGBA)] dans l'ordre de views.json."""
    from PIL import Image
    views = json.loads((inputs / "views.json").read_text(encoding="utf-8"))
    return [(v["role"], Image.open(inputs / v["file"]).convert("RGBA")) for v in views]


@contextmanager
def measured():
    """Mesure le temps réel et le pic de mémoire GPU alloué par PyTorch."""
    import torch
    torch.cuda.reset_peak_memory_stats()
    torch.cuda.synchronize()
    stats = {}
    start = time.perf_counter()
    try:
        yield stats
    finally:
        torch.cuda.synchronize()
        stats["seconds"] = time.perf_counter() - start
        stats["peak_vram_mb"] = torch.cuda.max_memory_allocated() / 2 ** 20


def write_meta(out: Path, **meta) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
