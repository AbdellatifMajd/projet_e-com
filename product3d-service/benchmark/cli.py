"""Ligne de commande du benchmark.

    python -m benchmark.cli run --manifest data/manifest.yaml --models trellis2_single,visual_hull --photos 3,5
    python -m benchmark.cli report --results results/ --manifest data/manifest.yaml
    python -m benchmark.cli selftest --out /tmp/selftest      # auto-test CPU sur objet synthétique
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

from .dataset import load_capture, load_manifest
from .report import load_records, load_thresholds, summarize, write_outputs
from .runner import ModelConfig, run_case

HERE = Path(__file__).parent


def load_models(path: Path = HERE / "models.yaml") -> dict[str, ModelConfig]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))["models"]
    return {name: ModelConfig(name=name, command=cfg.get("command"), builtin=cfg.get("builtin"),
                              up_axes=tuple(cfg.get("up_axes", ["+y"])), timeout_s=cfg.get("timeout_s", 900),
                              privileged=cfg.get("privileged", False), license=cfg.get("license", ""))
            for name, cfg in raw.items()}


def cmd_run(args) -> None:
    manifest = load_manifest(args.manifest)
    models = load_models()
    chosen = [models[name] for name in args.models.split(",")]
    for entry in manifest.objects:
        capture = load_capture(entry, manifest)
        for model in chosen:
            for count in (int(c) for c in args.photos.split(",")):
                out = args.results / capture.object_id / model.name / f"{count}_photos"
                if (out / "record.json").exists() and not args.force:
                    continue  # reprise après interruption : les cas terminés ne sont pas relancés
                record = run_case(capture, model, count, out, eval_size=args.eval_size)
                print(json.dumps({k: record.get(k) for k in ("object", "model", "photos", "status")}))


def cmd_report(args) -> None:
    manifest = load_manifest(args.manifest)
    rows = summarize(load_records(args.results), load_thresholds(args.thresholds), manifest.gpu_hourly_usd)
    write_outputs(rows, load_records(args.results), args.results)
    print((args.results / "summary.md").read_text(encoding="utf-8"))


def cmd_selftest(args) -> None:
    """Chaîne complète sur un vase synthétique avec la référence visual_hull (CPU, ~1 min)."""
    from .synthetic import capture_rig, make_vase, render_capture, write_dataset
    vase = make_vase()
    rig = capture_rig(size=384)
    images, masks = render_capture(vase, rig)
    data = args.out / "data"
    write_dataset(data / "vase_synthetique", vase, rig, images, masks)
    manifest = {"gpu_hourly_usd": 1.0, "objects": [{"id": "vase_synthetique", "path": "vase_synthetique",
                                                    "dimensions_cm": {"height": 30.0, "width": 26.3, "depth": 20.5},
                                                    "tags": ["synthétique", "motifs", "anse"]}]}
    (data / "manifest.yaml").write_text(yaml.safe_dump(manifest, allow_unicode=True), encoding="utf-8")
    run_args = argparse.Namespace(manifest=data / "manifest.yaml", models="visual_hull", photos=args.photos,
                                  results=args.out / "results", eval_size=256, force=True)
    cmd_run(run_args)
    cmd_report(argparse.Namespace(manifest=data / "manifest.yaml", results=args.out / "results",
                                  thresholds=HERE / "thresholds.yaml"))


def main() -> None:
    parser = argparse.ArgumentParser(prog="benchmark")
    sub = parser.add_subparsers(required=True)
    run = sub.add_parser("run")
    run.add_argument("--manifest", type=Path, required=True)
    run.add_argument("--models", required=True)
    run.add_argument("--photos", default="3,5")
    run.add_argument("--results", type=Path, default=Path("results"))
    run.add_argument("--eval-size", type=int, default=512)
    run.add_argument("--force", action="store_true")
    run.set_defaults(func=cmd_run)
    report = sub.add_parser("report")
    report.add_argument("--manifest", type=Path, required=True)
    report.add_argument("--results", type=Path, default=Path("results"))
    report.add_argument("--thresholds", type=Path, default=HERE / "thresholds.yaml")
    report.set_defaults(func=cmd_report)
    selftest = sub.add_parser("selftest")
    selftest.add_argument("--out", type=Path, default=Path("/tmp/benchmark-selftest"))
    selftest.add_argument("--photos", default="3,5")
    selftest.set_defaults(func=cmd_selftest)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
