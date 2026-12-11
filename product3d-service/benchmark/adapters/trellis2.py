"""Adaptateur TRELLIS.2-4B (Microsoft, licence MIT) — image unique.

NON EXÉCUTÉ dans l'environnement de développement (pas de GPU). Écrit d'après le
code source officiel (Trellis2ImageTo3DPipeline.run, o_voxel.postprocess.to_glb).
À lancer dans l'image construite depuis https://github.com/microsoft/TRELLIS.2.

TRELLIS.2 ne prend officiellement qu'une image : on lui donne la photo de face.
Les autres photos servent à l'alignement, à la projection de texture et au contrôle.
"""

import os

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

from common import load_views, measured, parse_args, write_meta  # noqa: E402


def _extra(parser):
    parser.add_argument("--pipeline-type", default="1024_cascade",
                        choices=["512", "1024", "1024_cascade", "1536_cascade"])
    parser.add_argument("--max-faces", type=int, default=150_000)  # budget web/mobile
    parser.add_argument("--texture-size", type=int, default=2048)


def main() -> None:
    args = parse_args(_extra)
    import o_voxel
    from trellis2.pipelines import Trellis2ImageTo3DPipeline

    views = dict(load_views(args.inputs))
    pipeline = Trellis2ImageTo3DPipeline.from_pretrained("microsoft/TRELLIS.2-4B")
    pipeline.cuda()
    with measured() as stats:
        mesh = pipeline.run(views["front"], seed=args.seed, pipeline_type=args.pipeline_type)[0]
        mesh.simplify(16_777_216)  # limite nvdiffrast, cf. README officiel
        glb = o_voxel.postprocess.to_glb(
            vertices=mesh.vertices, faces=mesh.faces, attr_volume=mesh.attrs, coords=mesh.coords,
            attr_layout=mesh.layout, voxel_size=mesh.voxel_size,
            aabb=[[-0.5, -0.5, -0.5], [0.5, 0.5, 0.5]],
            decimation_target=args.max_faces, texture_size=args.texture_size,
            remesh=True, remesh_band=1, remesh_project=0,
        )
    args.out.mkdir(parents=True, exist_ok=True)
    glb.export(str(args.out / "model.glb"), extension_webp=True)
    write_meta(args.out, model="TRELLIS.2-4B", version=args.pipeline_type, seed=args.seed,
               up_axis="+y", inputs_used=["front"], **stats)


if __name__ == "__main__":
    main()
