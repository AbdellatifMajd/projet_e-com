"""Rastériseur de référence en NumPy (z-buffer, barycentriques corrigées en perspective).

Il sert aux métriques du benchmark et aux tests sur CPU. Sur le serveur GPU,
un rendu nvdiffrast pourra le remplacer ; ce module reste la référence testée.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import trimesh

from .camera import Camera

_MAX_CANDIDATES = 4_000_000  # pixels candidats traités par lot (borne mémoire)


@dataclass(frozen=True)
class Fragments:
    face: np.ndarray   # (H, W) indice de face visible, -1 pour le fond
    bary: np.ndarray   # (H, W, 3) barycentriques corrigées en perspective
    depth: np.ndarray  # (H, W) profondeur caméra, +inf pour le fond

    @property
    def mask(self) -> np.ndarray:
        return self.face >= 0


def rasterize(vertices: np.ndarray, faces: np.ndarray, camera: Camera, near: float = 1e-4) -> Fragments:
    uv, z = camera.project(np.asarray(vertices, dtype=float))
    tri_uv, tri_z = uv[faces], z[faces]
    lo, hi = _pixel_bounds(tri_uv, camera)
    visible = (tri_z > near).all(axis=1) & (hi >= lo).all(axis=1)
    ids = np.flatnonzero(visible)
    sizes = (hi[ids] - lo[ids] + 1).max(axis=1)
    parts = [_raster_bucket(ids[bucket], tile, tri_uv, tri_z, lo, camera)
             for tile, bucket in _buckets(sizes)]
    return _resolve(parts, camera)


def render_mask(mesh: trimesh.Trimesh, camera: Camera) -> np.ndarray:
    return rasterize(mesh.vertices, mesh.faces, camera).mask


def render_albedo(mesh: trimesh.Trimesh, camera: Camera, background: float = 0.0):
    """Couleur de base non éclairée (texture ou couleurs de sommets), dans [0, 1]."""
    frags = rasterize(mesh.vertices, mesh.faces, camera)
    image = np.full((camera.height, camera.width, 3), background, dtype=float)
    if frags.mask.any():
        image[frags.mask] = _shade_albedo(mesh, frags)
    return image, frags.mask


def render_normals(mesh: trimesh.Trimesh, camera: Camera):
    """Normales de faces dans le repère caméra, utiles pour les rendus de contrôle."""
    frags = rasterize(mesh.vertices, mesh.faces, camera)
    image = np.zeros((camera.height, camera.width, 3))
    normals = mesh.face_normals @ camera.R.T
    image[frags.mask] = normals[frags.face[frags.mask]]
    return image, frags.mask


def _pixel_bounds(tri_uv: np.ndarray, camera: Camera):
    lo = np.floor(tri_uv.min(axis=1) - 0.5).astype(np.int64)
    hi = np.ceil(tri_uv.max(axis=1) - 0.5).astype(np.int64)
    lo = np.maximum(lo, 0)
    hi = np.minimum(hi, [camera.width - 1, camera.height - 1])
    return lo, hi


def _buckets(sizes: np.ndarray):
    """Regroupe les faces par taille de boîte englobante (tuiles carrées 2^k)."""
    tiles = np.maximum(1, 2 ** np.ceil(np.log2(np.maximum(sizes, 1)))).astype(np.int64)
    for tile in np.unique(tiles):
        yield int(tile), np.flatnonzero(tiles == tile)


def _raster_bucket(face_ids, tile, tri_uv, tri_z, lo, camera):
    chunk = max(1, _MAX_CANDIDATES // (tile * tile))
    return [_raster_chunk(face_ids[i:i + chunk], tile, tri_uv, tri_z, lo, camera)
            for i in range(0, len(face_ids), chunk)]


def _raster_chunk(face_ids, tile, tri_uv, tri_z, lo, camera):
    offsets = np.stack(np.meshgrid(np.arange(tile), np.arange(tile)), axis=-1).reshape(-1, 2)
    pix = lo[face_ids][:, None, :] + offsets[None]                    # (F, T², 2)
    in_image = (pix[..., 0] < camera.width) & (pix[..., 1] < camera.height)
    w = _barycentric(tri_uv[face_ids], pix + 0.5)                    # (F, T², 3)
    inside = in_image & (w >= -1e-7).all(axis=-1)
    f_idx, c_idx = np.nonzero(inside)
    w = w[f_idx, c_idx]
    inv_z = (w / tri_z[face_ids][f_idx]).sum(axis=1)
    bary = (w / tri_z[face_ids][f_idx]) / inv_z[:, None]
    p = pix[f_idx, c_idx]
    linear = p[:, 1] * camera.width + p[:, 0]
    return linear, 1.0 / inv_z, face_ids[f_idx], bary


def _barycentric(tri: np.ndarray, points: np.ndarray) -> np.ndarray:
    a, b, c = (tri[:, None, i, :] for i in range(3))
    area = _edge(a, b, c)
    area = np.where(np.abs(area) < 1e-12, np.nan, area)
    w0 = _edge(b, c, points) / area
    w1 = _edge(c, a, points) / area
    w = np.stack([w0, w1, 1.0 - w0 - w1], axis=-1)
    return np.nan_to_num(w, nan=-1.0)


def _edge(a, b, p):
    return (b[..., 0] - a[..., 0]) * (p[..., 1] - a[..., 1]) - (b[..., 1] - a[..., 1]) * (p[..., 0] - a[..., 0])


def _resolve(parts, camera: Camera) -> Fragments:
    """Test de profondeur : garde le fragment le plus proche pour chaque pixel."""
    h, w = camera.height, camera.width
    flat = [frag for bucket in parts for frag in bucket]
    face = np.full(h * w, -1, dtype=np.int64)
    depth = np.full(h * w, np.inf)
    bary = np.zeros((h * w, 3))
    if flat:
        pix, z, fid, b = (np.concatenate(cols) for cols in zip(*flat))
        if len(pix):
            order = np.lexsort((z, pix))
            first = order[np.unique(pix[order], return_index=True)[1]]
            face[pix[first]], depth[pix[first]], bary[pix[first]] = fid[first], z[first], b[first]
    return Fragments(face.reshape(h, w), bary.reshape(h, w, 3), depth.reshape(h, w))


def _shade_albedo(mesh: trimesh.Trimesh, frags: Fragments) -> np.ndarray:
    face = frags.face[frags.mask]
    bary = frags.bary[frags.mask]
    corners = mesh.faces[face]
    visual = mesh.visual
    if isinstance(visual, trimesh.visual.TextureVisuals) and visual.uv is not None:
        image, factor = _base_color(visual.material)
        if image is not None:
            uv = (visual.uv[corners] * bary[..., None]).sum(axis=1)
            rgba = trimesh.visual.color.uv_to_color(uv, image).astype(float) / 255.0
            return rgba[:, :3] * factor[:3]
        return np.broadcast_to(factor[:3], (len(face), 3)).copy()
    if visual.kind == "vertex":
        colors = visual.vertex_colors[:, :3].astype(float) / 255.0
        return (colors[corners] * bary[..., None]).sum(axis=1)
    if visual.kind == "face":
        return visual.face_colors[face, :3].astype(float) / 255.0
    return np.full((len(face), 3), 0.5)


def _base_color(material):
    """Texture de couleur de base et facteur multiplicatif (glTF PBR ou matériau simple)."""
    factor = np.ones(4)
    image = getattr(material, "baseColorTexture", None)
    raw_factor = getattr(material, "baseColorFactor", None)
    if raw_factor is not None:
        raw = np.asarray(raw_factor, dtype=float)
        factor = raw / 255.0 if raw.max() > 1.0 else raw
    if image is None:
        image = getattr(material, "image", None)
    return image, factor
