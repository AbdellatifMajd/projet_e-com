"""Adaptateur Hunyuan3D-2mv (forme multi-vues) + Hunyuan3D-Paint (texture), Tencent.

NON EXÉCUTÉ dans l'environnement de développement (pas de GPU). Écrit d'après
examples/textured_shape_gen_multiview.py et MVImageProcessorV2 du dépôt officiel.

ATTENTION LICENCE : « Tencent Hunyuan 3D 2.0 Community License », non valable dans
l'Union européenne, au Royaume-Uni et en Corée du Sud. À faire valider
juridiquement avant tout usage commercial (voir docs/research). Utilisé ici comme
référence de comparaison multi-vues.

Hunyuan3D-2mv accepte au plus 4 vues nommées front / left / back / right ; la vue
plongeante (« top ») n'est pas utilisable par ce modèle. Le code définit « left »
comme « front clockwise 90 » : le sens exact par rapport à notre azimut est à
vérifier au premier passage GPU (option --left-azimuth, comparer 90 et 270).
"""

from common import load_views, measured, parse_args, write_meta

OUR_ROLE_AZIMUTH = {"front": 0, "right": 90, "back": 180, "left": 270}


def _extra(parser):
    parser.add_argument("--left-azimuth", type=int, default=270, choices=[90, 270])
    parser.add_argument("--steps", type=int, default=50)
    parser.add_argument("--octree-resolution", type=int, default=380)
    parser.add_argument("--no-texture", action="store_true")


def to_hunyuan_views(views, left_azimuth: int) -> dict:
    """Associe nos rôles (azimut) aux clés attendues par Hunyuan3D-2mv."""
    right_azimuth = (left_azimuth + 180) % 360
    names = {0: "front", 180: "back", left_azimuth: "left", right_azimuth: "right"}
    return {names[OUR_ROLE_AZIMUTH[role]]: img for role, img in views if role in OUR_ROLE_AZIMUTH}


def main() -> None:
    args = parse_args(_extra)
    import torch
    from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
    from hy3dgen.texgen import Hunyuan3DPaintPipeline

    views = to_hunyuan_views(load_views(args.inputs), args.left_azimuth)
    shape = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained("tencent/Hunyuan3D-2mv",
                                                             subfolder="hunyuan3d-dit-v2-mv", variant="fp16")
    paint = None if args.no_texture else Hunyuan3DPaintPipeline.from_pretrained("tencent/Hunyuan3D-2")
    with measured() as stats:
        mesh = shape(image=views, num_inference_steps=args.steps, octree_resolution=args.octree_resolution,
                     num_chunks=20000, generator=torch.manual_seed(args.seed), output_type="trimesh")[0]
        if paint is not None:
            mesh = paint(mesh, image=views["front"])
    args.out.mkdir(parents=True, exist_ok=True)
    mesh.export(str(args.out / "model.glb"))
    write_meta(args.out, model="Hunyuan3D-2mv+Paint-2.0", version=f"left{args.left_azimuth}", seed=args.seed,
               up_axis="+y", inputs_used=sorted(views), **stats)


if __name__ == "__main__":
    main()
