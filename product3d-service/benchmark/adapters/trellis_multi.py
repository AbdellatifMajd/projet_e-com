"""Adaptateur TRELLIS-image-large (Microsoft, licence MIT) — mode multi-images officiel.

NON EXÉCUTÉ dans l'environnement de développement (pas de GPU). Écrit d'après le
code source officiel : TrellisImageTo3DPipeline.run_multi_image(images, mode=...)
et trellis.utils.postprocessing_utils.to_glb. Le README le qualifie de méthode
« sans réentraînement » qui ne donne pas toujours les meilleurs résultats :
c'est précisément ce que le benchmark doit mesurer face à l'image unique.
"""

import os

os.environ.setdefault("SPCONV_ALGO", "native")

from common import load_views, measured, parse_args, write_meta  # noqa: E402


def _extra(parser):
    parser.add_argument("--mode", default="stochastic", choices=["stochastic", "multidiffusion"])
    parser.add_argument("--texture-size", type=int, default=2048)
    parser.add_argument("--simplify", type=float, default=0.9)


def main() -> None:
    args = parse_args(_extra)
    from trellis.pipelines import TrellisImageTo3DPipeline
    from trellis.utils import postprocessing_utils

    views = load_views(args.inputs)
    pipeline = TrellisImageTo3DPipeline.from_pretrained("microsoft/TRELLIS-image-large")
    pipeline.cuda()
    with measured() as stats:
        outputs = pipeline.run_multi_image([img for _, img in views], seed=args.seed, mode=args.mode,
                                           formats=["mesh", "gaussian"])
        glb = postprocessing_utils.to_glb(outputs["gaussian"][0], outputs["mesh"][0],
                                          simplify=args.simplify, texture_size=args.texture_size)
    args.out.mkdir(parents=True, exist_ok=True)
    glb.export(str(args.out / "model.glb"))
    write_meta(args.out, model="TRELLIS-image-large", version=f"multi-{args.mode}", seed=args.seed,
               up_axis="+y", inputs_used=[role for role, _ in views], **stats)


if __name__ == "__main__":
    main()
