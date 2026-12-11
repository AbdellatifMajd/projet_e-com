# Benchmark de reconstruction 3D

Protocole complet et justification des seuils : `docs/benchmark/protocole.md`.

## Installation (machine d'évaluation)

```bash
cd product3d-service
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-recon3d.txt
python -m pytest -q tests          # 31 tests, ~2 min sur CPU
python -m benchmark.cli selftest   # chaîne complète sur un objet synthétique
```

Chaque modèle s'installe dans **son propre environnement** (dépendances incompatibles), en suivant
son README officiel, sur un GPU Linux de 24 Go minimum (48 Go recommandés) :

| Environnement | Dépôt | Adaptateur |
|---|---|---|
| `trellis2` | https://github.com/microsoft/TRELLIS.2 | `adapters/trellis2.py` |
| `trellis` | https://github.com/microsoft/TRELLIS | `adapters/trellis_multi.py` |
| `hunyuan3d` | https://github.com/Tencent/Hunyuan3D-2 | `adapters/hunyuan3d_mv.py` |

Les adaptateurs n'ont **pas** été exécutés (pas de GPU lors de leur écriture). Au premier passage :
lancer un seul objet, ouvrir `results/<objet>/<modèle>/<n>_photos/panel/` et `model/log.txt`, et
vérifier l'orientation (`up_axes` dans `models.yaml`) et, pour Hunyuan3D-2mv, laquelle des deux
variantes `left90` / `left270` donne la meilleure IoU.

## Données

```
data/manifest.yaml
data/<objet>/images/*.jpg     # 36 photos : 24 à ~15°, 12 à ~45°, mire ChArUco visible
data/<objet>/masks/*.png      # masques vérifiés (même nom de fichier)
data/<objet>/gt.ply           # optionnel : scan de référence dans le repère de la mire
```

```yaml
# data/manifest.yaml
board: {squares_x: 9, squares_y: 7, square_m: 0.04, marker_m: 0.03}
gpu_hourly_usd: 0.86            # tarif réel du GPU utilisé
objects:
  - id: tajine_bleu_01
    path: tajine_bleu_01
    dimensions_cm: {height: 24, width: 31, depth: 31}
    tags: [tajine, brillant, motifs]
```

Les poses sont calculées depuis la mire au premier passage et mises en cache dans `poses.json`.

## Lancer

```bash
python -m benchmark.cli run --manifest data/manifest.yaml \
    --models visual_hull,trellis2_single,trellis_multi_stochastic,hunyuan3d_2mv_left270 --photos 3,4,5
python -m benchmark.cli report --manifest data/manifest.yaml --results results
```

`run` reprend là où il s'est arrêté (un cas terminé a son `record.json`). `report` écrit
`summary.md`, `summary.csv` et `jury.csv` (grille du jury humain).
