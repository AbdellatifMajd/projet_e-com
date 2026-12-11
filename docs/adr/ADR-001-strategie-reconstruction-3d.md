# ADR-001 — Stratégie de reconstruction 3D

- Statut : **proposé — en attente du benchmark GPU** (ne devient « accepté » qu'après mesures)
- Date : 2026-12-10
- Contexte détaillé : `docs/research/comparatif-modeles-3d.md`, `docs/audit/audit-2026-12.md` §4

## Contexte

Le pipeline COLMAP actuel produit des maillages de 7 à 337 triangles, même avec 8 à 12 photos d'un
jeu académique calibré. L'objectif est un modèle fidèle à partir de 3 à 5 photos, sur notre GPU,
sous une licence commerciale compatible avec des clients dans l'UE.

## Décision

1. **Abandon de COLMAP en production.** Conservé seulement comme outil hors ligne de création de
   scans de référence pour le benchmark.
2. **Stratégie « génération ancrée sur les photos »** : un modèle génératif fournit la géométrie
   complète ; elle est alignée sur les photos ; les zones vues reçoivent la couleur projetée depuis
   les photos ; la part de surface non observée est mesurée et signalée.
3. **Modèle de géométrie par défaut : TRELLIS.2-4B (MIT)**, meilleur compromis qualité/licence parmi
   les modèles publiés. Challengers mesurés : TRELLIS v1 multi-images (MIT) et Hunyuan3D-2mv.
4. **Hunyuan3D (toutes versions ouvertes) exclu de la production** tant qu'un avis juridique n'a pas
   confirmé que la licence, qui exclut l'UE, le Royaume-Uni et la Corée du Sud, autorise l'affichage
   des modèles à des clients situés dans ces territoires. Il reste dans le benchmark comme référence.
5. **Poses en production : MapAnything `map-anything-apache` (Apache 2.0)** ; VGGT-1B-Commercial en
   alternative.
6. **Échelle** : uniquement depuis les dimensions saisies par le commerçant ; ces dimensions servent
   aussi de contrôle de proportions.
7. **Protocole de prise de vue** imposé au commerçant (sans assistant) : face, côté droit, dos
   (+ côté gauche, + vue plongeante à 45°). Il correspond aux rôles attendus par les modèles multi-vues
   et au protocole du benchmark.

## Conditions pour passer à « accepté »

Résultats du benchmark (`benchmark/thresholds.yaml`) sur au moins 20 objets artisanaux réels :
taux de réussite ≥ 80 % (3 photos) et ≥ 90 % (5 photos), p95 ≤ 300 s, coût GPU médian ≤ 0,15 $,
médiane du jury humain ≥ 4/5, faux acceptés du contrôle automatique ≤ 5 %. Si TRELLIS.2 échoue et
qu'un challenger réussit, l'ADR est révisé avec les chiffres.

## Conséquences

- Le modèle génératif devient remplaçable : seul l'adaptateur change.
- La projection de texture impose des poses fiables : la qualité de MapAnything sur 3–5 photos
  d'objet détouré est un risque à mesurer (le benchmark compare ses poses à celles de la mire).
- Le contrôle qualité repose sur des mesures explicables pour l'administrateur.

## Alternatives écartées

| Alternative | Raison |
|---|---|
| Conserver COLMAP (dense MVS) | Échec mesuré ; nécessite beaucoup plus de 5 vues |
| ReconViaGen, UniRecGen | Code non publié |
| API commerciales (Hunyuan 3.x, Tripo, Meshy…) | Exclues par le cahier des charges |
| SPAR3D / SF3D | Licence plafonnée à 1 M$ de chiffre d'affaires ; fidélité inférieure |
| Image unique sans projection de texture | Motifs et couleurs inventés, non vérifiables |
