# Rapport — Phases 1 (audit) et 2 (recherche et benchmark)

Branche : `refonte/phase1-2-audit-benchmark-3d`, créée depuis `develop`. Rien n'a été poussé.

## Ce qui fonctionne réellement (testé)

| Élément | Preuve |
|---|---|
| Audit complet (`docs/audit/audit-2026-12.md`) | Lecture du code, build frontend, tests backend, mesures sur les 14 reconstructions existantes |
| 7 failles de sécurité reproduites | `backend/tests/Feature/SecurityAudit/SecurityAuditTest.php` : 7 échecs sur `develop` (exclus de la suite par défaut pour ne pas casser la CI) |
| Validation des photos (format, résolution, flou absolu et relatif, exposition, cadrage, doublons) | `tests/test_checks.py` |
| Rendu de référence NumPy (z-buffer, textures, couleurs de sommets) | `tests/test_geometry.py` (aire de sphère à < 1 % de la valeur analytique) |
| Alignement d'un modèle sur les photos (silhouettes + motifs pour les objets de révolution) | `tests/test_geometry.py` (IoU > 0,95 en entrée, > 0,93 sur vues tenues à l'écart) |
| Projection des photos sur le maillage et mesure de la surface observée | `tests/test_geometry.py` |
| Poses de caméra par mire ChArUco | `tests/test_charuco.py` (erreur < 5 mm, reprojection < 1 px, images synthétiques) |
| Métriques (IoU, PSNR, SSIM, ΔE2000 compensé, Chamfer, F-score, santé du maillage) | `tests/test_metrics_and_mesh.py` |
| Échelle par les dimensions du commerçant, contrôle des proportions, export GLB Y-up | `tests/test_metrics_and_mesh.py` |
| Harnais de benchmark complet `run → report → jury.csv`, avec reprise | `tests/test_benchmark.py` + `python -m benchmark.cli selftest` |

Total : **31 tests Python passent** (CPU, ~2 min).

Exemple de sortie du self-test (référence non générative `visual_hull`, vase synthétique) :

| Photos | IoU entrées | IoU vues lointaines | Erreur de proportions | F-score | Verdict |
|---|---|---|---|---|---|
| 3 | 0,978 | 0,819 | 12 % | 0,51 | échec (attendu) |
| 5 | 0,980 | 0,837 | 0,3 % | 0,68 | échec (attendu) |

Ces chiffres ne jugent aucun modèle IA : ils montrent que les métriques distinguent une
reconstruction incomplète d'une bonne, et que le passage de 3 à 5 photos est mesuré.

## Ce qui reste expérimental (écrit, non exécuté)

- Adaptateurs **TRELLIS.2**, **TRELLIS v1 multi-images** et **Hunyuan3D-2mv** : écrits d'après le code
  source officiel, jamais lancés. Points à vérifier au premier passage : orientation de sortie,
  sens de la vue « left » de Hunyuan3D-2mv.
- Seuils d'acceptation : proposés et justifiés, à confronter au jury humain.
- Estimations de temps et de coût GPU : extrapolées des chiffres publiés (H100), pas mesurées.

## Ce qui nécessite des ressources supplémentaires

| Besoin | Pourquoi | Décision attendue de votre part |
|---|---|---|
| Un GPU de 48 Go (L40S recommandé), quelques heures | Exécuter le benchmark réel | Autorisation et choix du fournisseur (aucune ressource payante n'a été provisionnée) |
| 20 à 30 objets artisanaux photographiés selon le protocole | Le benchmark ne peut pas être fait sur des données inventées | Accès aux objets, ou photos selon `docs/benchmark/protocole.md` |
| Une mire ChArUco imprimée (A3) et un plateau tournant | Poses exactes pour évaluer les vues non fournies | — |
| 3 personnes pour le jury | Note de fidélité, publiable ou non | — |
| Avis juridique sur la licence Hunyuan3D | Exclut l'UE, le Royaume-Uni et la Corée du Sud | Seulement si Hunyuan3D gagne le benchmark |
| Accès à SAM 3D Objects (formulaire Meta) | Candidat supplémentaire | Optionnel |

## Décisions proposées (phase 3, provisoires)

- `docs/adr/ADR-001` : abandon de COLMAP, stratégie « génération ancrée sur les photos »,
  TRELLIS.2 (MIT) par défaut, MapAnything (Apache 2.0) pour les poses, échelle par les dimensions saisies.
- `docs/adr/ADR-002` : PostgreSQL + Procrastinate, outbox transactionnelle, callbacks signés vers une
  URL fixée par configuration, clés S3 au lieu d'URL (supprime la SSRF).
- `docs/adr/ADR-003` : séparation produits / photos / jobs / versions ; une génération ne remplace
  jamais le modèle publié avant validation.

## Prochaines étapes

1. **Urgent, indépendamment de la suite** : régénérer le secret de callback versionné et ne pas
   exposer le microservice ni les routes `/api/admin` et `/api/order` en l'état.
2. Premier passage du benchmark sur GPU avec 3 à 5 objets pour valider les adaptateurs, puis le jeu complet.
3. Selon les résultats : ADR-001 accepté (ou révisé), puis phase 4 (microservice) et phase 5 (sécurité
   backend : les 7 tests d'audit deviennent verts).
