"""Agrégation des cas et verdict par (modèle, nombre de photos) au regard de thresholds.yaml."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np
import yaml


def load_records(results_dir: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(results_dir.rglob("record.json"))]


def case_checks(record: dict, hard: dict) -> dict[str, bool]:
    """Seuils « durs » d'un cas. Un cas non généré échoue à tout."""
    if record.get("status") != "evaluated":
        return {"generated": False}
    views = record["views"]
    inputs = [v for v in views if v["kind"] == "input"]
    near = [v for v in views if v["kind"] == "held_out" and v["nearest_input_deg"] <= hard["near_view_deg"]]
    checks = {
        "generated": True,
        "input_iou": min(v["iou"] for v in inputs) >= hard["input_iou_min"],
        "near_held_out_iou": _median(v["iou"] for v in near) >= hard["near_held_out_iou_min"],
        "proportions": record["proportion_error"] <= hard["proportion_error_max"],
        "input_color": _median(v["delta_e_mean_color"] for v in inputs) <= hard["input_delta_e_mean_color_max"],
        "glb_size": record["asset"]["glb_mb"] <= hard["glb_mb_max"],
        "generation_time": record["generation"]["seconds"] <= hard["generation_seconds_max"],
    }
    if "geometry" in record:
        checks["fscore"] = record["geometry"]["fscore"] >= hard["fscore_min"]
    return checks


def summarize(records: list[dict], thresholds: dict, gpu_hourly_usd: float) -> list[dict]:
    rows = []
    for (model, photos), group in _group(records).items():
        rows.append(_summary_row(model, photos, group, thresholds, gpu_hourly_usd))
    return sorted(rows, key=lambda r: (r["model"], r["photos"]))


def _summary_row(model, photos, group, thresholds, hourly) -> dict:
    hard, gate = thresholds["hard"], thresholds["acceptance"]
    checks = [case_checks(r, hard) for r in group]
    ok = [all(c.values()) for c in checks]
    done = [r for r in group if r.get("status") == "evaluated"]
    seconds = [r["generation"]["seconds"] for r in group if r["generation"]["seconds"] is not None]
    row = {
        "model": model, "photos": photos, "cases": len(group),
        "privileged": any(r.get("privileged") for r in group),
        "success_rate": float(np.mean(ok)) if ok else 0.0,
        "input_iou_median": _median(v["iou"] for r in done for v in r["views"] if v["kind"] == "input"),
        "far_held_out_iou_median": _median(v["iou"] for r in done for v in r["views"]
                                           if v["kind"] == "held_out" and v["nearest_input_deg"] > hard["near_view_deg"]),
        "held_out_ssim_generated": _median(v["ssim"] for r in done for v in r["views"] if v["kind"] == "held_out"),
        "held_out_ssim_projected": _median(v["ssim"] for r in done for v in r["projected"]["views"]),
        "observed_area_median": _median(r["projected"]["observed_area_ratio"] for r in done),
        "proportion_error_median": _median(r["proportion_error"] for r in done),
        "fscore_median": _median(r["geometry"]["fscore"] for r in done if "geometry" in r),
        "seconds_p50": _percentile(seconds, 50), "seconds_p95": _percentile(seconds, 95),
        "peak_vram_mb_max": max((r["generation"]["peak_vram_mb"] or 0 for r in group), default=0) or None,
        "glb_mb_median": _median(r["asset"]["glb_mb"] for r in done),
    }
    row["gpu_cost_usd_p50"] = None if row["seconds_p50"] is None else row["seconds_p50"] * hourly / 3600
    row["gate"] = _gate(row, gate, photos)
    return row


def _gate(row: dict, gate: dict, photos: int) -> str:
    """Verdict automatique ; le jury humain et le taux de faux acceptés restent à renseigner."""
    if row["privileged"]:
        return "référence (non éligible)"
    failures = []
    if row["success_rate"] < gate["success_rate_min"][photos]:
        failures.append("taux de réussite")
    if row["seconds_p95"] is None or row["seconds_p95"] > gate["p95_seconds_max"]:
        failures.append("temps p95")
    if row["gpu_cost_usd_p50"] is not None and row["gpu_cost_usd_p50"] > gate["gpu_cost_usd_max"]:
        failures.append("coût")
    return "REFUSÉ : " + ", ".join(failures) if failures else "OK automatique — jury humain requis"


def write_outputs(rows: list[dict], records: list[dict], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "summary.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (out_dir / "summary.md").write_text(_markdown(rows), encoding="utf-8")
    _write_jury_sheet(records, out_dir / "jury.csv")


def _write_jury_sheet(records: list[dict], path: Path) -> None:
    """Grille du jury humain : fidélité 1-5 (forme, motifs, couleurs) par paire photo | rendu."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["objet", "modèle", "photos", "image", "forme_1_5", "motifs_1_5", "couleurs_1_5",
                         "publiable_oui_non", "commentaire"])
        for r in records:
            panel = Path(r.get("_dir", "")) / "panel"
            for img in sorted(panel.glob("*.png")) if panel.exists() else []:
                writer.writerow([r["object"], r["model"], r["photos"], str(img), "", "", "", "", ""])


def _markdown(rows: list[dict]) -> str:
    cols = ["model", "photos", "cases", "success_rate", "input_iou_median", "far_held_out_iou_median",
            "held_out_ssim_generated", "held_out_ssim_projected", "proportion_error_median", "fscore_median",
            "seconds_p50", "seconds_p95", "peak_vram_mb_max", "gpu_cost_usd_p50", "glb_mb_median", "gate"]
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(_fmt(r[c]) for c in cols) + " |" for r in rows]
    return "# Résultats du benchmark\n\n" + "\n".join(lines) + "\n"


def _group(records):
    groups: dict = {}
    for r in records:
        groups.setdefault((r["model"], r["photos"]), []).append(r)
    return groups


def _median(values):
    vals = [v for v in values if v is not None and np.isfinite(v)]
    return float(np.median(vals)) if vals else None


def _percentile(values, q):
    vals = [v for v in values if v is not None]
    return float(np.percentile(vals, q)) if vals else None


def _fmt(value) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)


def load_thresholds(path: Path) -> dict:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    raw["acceptance"]["success_rate_min"] = {int(k): v for k, v in raw["acceptance"]["success_rate_min"].items()}
    return raw
