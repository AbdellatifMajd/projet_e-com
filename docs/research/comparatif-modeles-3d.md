# Comparatif des modèles de reconstruction / génération 3D (décembre 2026)

Objectif : produire, à partir de 3 à 5 photos d'un objet artisanal réel, un modèle 3D **fidèle**
(silhouette, proportions, motifs, couleurs), exploitable commercialement et hébergé sur notre propre GPU.

> Statut : analyse documentaire. **Aucun de ces modèles n'a été exécuté** : l'environnement de
> travail n'a pas de GPU. Les chiffres ci-dessous sont ceux publiés par les auteurs ; le benchmark
> (`product3d-service/benchmark`) est prêt à les mesurer sur nos objets.

## 1. Ce que le cas d'usage exige

1. **Fidélité avant créativité** : un modèle génératif complète les zones non vues ; c'est utile pour
   obtenir un objet fermé, mais ces zones ne doivent jamais être présentées comme certaines.
2. **Multi-vues réel** : 3 à 5 photos doivent améliorer la fidélité, pas seulement servir de décor.
3. **Licence** : usage commercial, sur notre serveur, avec des clients potentiellement dans l'UE
   (artisanat marocain vendu en France, en Espagne, etc.).
4. **Coût et délais** : génération en quelques minutes, sur un seul GPU loué.

## 2. Tableau comparatif

| Famille | Entrées | Licence (poids) | VRAM publiée | Temps publié | Sortie | Verdict |
|---|---|---|---|---|---|---|
| **TRELLIS.2-4B** (Microsoft, déc. 2025) | 1 image | MIT | ≥ 24 Go (testé A100/H100) | H100 : ~3 s (512³), ~17 s (1024³), ~60 s (1536³) | GLB PBR (couleur, rugosité, métal, opacité) | **Candidat principal pour la géométrie** |
| **TRELLIS-image-large** (v1) | 1 ou plusieurs images (mode multi-images officiel, sans réentraînement) | MIT | ≥ 16 Go | non publié pour le multi-images | GLB, gaussiennes | **Challenger multi-vues** à mesurer |
| **Hunyuan3D-2mv** + Paint 2.0 (Tencent) | jusqu'à 4 vues nommées (face, gauche, dos, droite) | Tencent Hunyuan Community — **non valable dans l'UE, au Royaume-Uni et en Corée du Sud** | 6 Go forme, 16 Go forme + texture | ~20 s (2.0, selon tiers) | maillage + texture RVB | **Challenger multi-vues** ; risque juridique |
| Hunyuan3D-2.1 | 1 image | même licence territoriale | 10 Go forme, 21 Go texture, 29 Go total | quelques minutes | PBR | Référence de qualité, même risque |
| Hunyuan3D-Omni | 1 image + nuage de points / boîte / voxels | même licence territoriale | — | — | maillage | Idée intéressante (boîte = dimensions du commerçant), écarté pour la licence |
| Hunyuan3D 3.x | API commerciale | poids non publiés | — | — | — | Écarté (pas de dépendance à une API externe) |
| **SAM 3D Objects** (Meta, nov. 2025) | 1 image + masque | SAM License : commerciale autorisée, conditions (contrôles à l'export, usages interdits), accès sur demande | non publiée | — | maillage texturé ou gaussiennes | À intégrer au benchmark dès l'accès obtenu |
| MV-SAM3D (PKU/JD, mars 2026) | multi-vues, sans réentraînement, poses via Depth Anything 3 | code publié, licence à vérifier ; hérite de la SAM License | — | — | — | Piste multi-vues, après SAM 3D |
| ReconViaGen (CUHK-SZ, ICLR 2026) | multi-vues (TRELLIS + VGGT) | **code non publié** (revue interne), démo seulement | — | — | — | Meilleurs résultats publiés en multi-vues objet, **non déployable aujourd'hui** |
| UniRecGen (avr. 2026) | multi-vues non posées | code annoncé, non publié | — | — | — | Veille |
| TripoSG (VAST) | 1 image | MIT | > 8 Go | — | forme seule | Option géométrie légère |
| SPAR3D / SF3D (Stability) | 1 image | Community License : gratuite sous 1 M$ de chiffre d'affaires annuel | ~8 Go | < 1 s | maillage PBR | Prévisualisation rapide uniquement |
| TripoSR, InstantMesh, CRM (2024) | 1 image | MIT / Apache 2.0 / MIT (d'après les dépôts, non revérifié) | 6–16 Go | secondes | maillage | Génération antérieure, fidélité inférieure |

Briques complémentaires (non génératives) :

| Brique | Rôle | Licence |
|---|---|---|
| MapAnything, variante `map-anything-apache` (Meta) | poses de caméra et géométrie métrique à partir des 3–5 photos | Apache 2.0 (la variante principale est CC-BY-NC) |
| VGGT-1B-Commercial (Meta/Oxford) | idem | commerciale autorisée hors usage militaire, accès sur demande (le point de contrôle d'origine reste non commercial) |
| BiRefNet via rembg | détourage | MIT |

## 3. Ce que ces modèles font réellement en multi-vues

- **TRELLIS.2** : l'API officielle ne prend qu'une image. Des nœuds communautaires concatènent les
  jetons DINOv3 de plusieurs images (même astuce que TRELLIS v1), sans validation officielle.
- **TRELLIS v1** : `run_multi_image(images, mode="stochastic" | "multidiffusion")` existe dans le code
  officiel ; le README précise que la méthode est sans réentraînement et ne donne pas toujours les
  meilleurs résultats.
- **Hunyuan3D-2mv** : quatre rôles fixes (`front`, `left`, `back`, `right`) avec un plongement de
  vue appris ; une vue plongeante n'est pas exploitable. Le code définit `left` comme « front
  clockwise 90 » : le sens exact doit être vérifié au premier passage (deux variantes dans le benchmark).
- **Aucun** de ces modèles ne garantit que les motifs générés correspondent aux photos ; leur texture
  est elle-même générée. D'où la stratégie ci-dessous.

## 4. Stratégie recommandée : « génération ancrée sur les photos »

Plutôt que de faire confiance au modèle génératif pour tout, on le cantonne à ce qu'il fait bien
(produire une géométrie complète et propre) et on rattache le résultat aux photos réelles :

1. **Validation et détourage** des 3–5 photos (`recon3d/imaging/checks.py`).
2. **Poses des photos** par MapAnything (Apache 2.0) — en production il n'y a pas de mire.
3. **Géométrie** par le modèle génératif retenu au benchmark (TRELLIS.2 par défaut).
4. **Alignement** du modèle généré sur les silhouettes des photos, puis levée de l'ambiguïté de
   rotation des objets de révolution par les motifs (`recon3d/geometry/align.py`).
5. **Texture des zones vues projetée depuis les photos** ; la texture générée ne sert que pour les
   zones non observées (`recon3d/geometry/projection.py`). La part de surface réellement observée
   est mesurée, enregistrée et affichable (« 85 % de la surface provient de vos photos »).
6. **Contrôle qualité automatique** : IoU des silhouettes, écart de proportions avec les dimensions
   saisies par le commerçant, couleur, santé du maillage, poids. Échec ⇒ message explicite, ou
   demande de remplacement d'une photo précise (rôle identifié).
7. **Mise à l'échelle** par les dimensions du commerçant (jamais déduites des photos) et export web.

Pourquoi cette stratégie plutôt qu'un modèle « multi-vues de bout en bout » : les meilleures
approches multi-vues publiées (ReconViaGen, UniRecGen) ne sont pas disponibles ; celles qui le sont
(TRELLIS v1 multi-images, Hunyuan3D-2mv) restent stochastiques. La projection des photos donne une
fidélité de couleur et de motif que l'on peut **mesurer** et **expliquer**, et reste valable quel que
soit le modèle de géométrie, qui devient remplaçable.

### Place de COLMAP

Non retenu en production : avec 3 à 5 photos, la structure-from-motion par appariement de points
échoue souvent, et l'audit montre des maillages inutilisables même avec 8 à 12 vues. Seul usage
conservé : construire, **hors ligne**, des scans de référence denses (40 à 60 photos) pour le
benchmark, si l'on ne dispose pas d'un scanner.

## 5. Dimensionnement GPU et coût (estimation à confirmer par le benchmark)

Hypothèses : TRELLIS.2 en `1024_cascade` + MapAnything + post-traitement, un job à la fois par GPU.

| GPU | VRAM | Prix horaire constaté (RunPod, déc. 2026) | Adapté ? |
|---|---|---|---|
| RTX 4090 | 24 Go | — | Limite (TRELLIS.2 exige ≥ 24 Go, sans marge pour le modèle de poses) |
| **L40S** | 48 Go | ~0,86 à 1,19 $/h selon offre | **Recommandé** : marge mémoire, coût modéré |
| A100 80 Go | 80 Go | ~1,39 à 2,19 $/h | Confortable, plus cher |
| H100 80 Go | 80 Go | ~2,69 à 4,39 $/h | Le plus rapide ; rentable seulement à fort volume |

Temps par génération estimé sur L40S : 1 à 3 minutes (génération 40–60 s estimée à partir des
temps H100 publiés, export GLB avec dépliage UV, poses, alignement et contrôle qualité).
Coût GPU marginal : **environ 0,02 à 0,06 $ par génération** à 1 $/h. Le coût réel dépend surtout du
mode d'hébergement :

- **GPU dédié 24 h/24** : ~720 $/mois à 1 $/h, indépendamment du volume.
- **GPU à la demande avec mise à l'arrêt** (serverless) : facturation à la seconde (~1,9 $/h en
  « flex » pour la classe L40S sur RunPod), plus un démarrage à froid (chargement de ~10 Go de poids)
  de l'ordre de la minute.

Ces chiffres sont des estimations ; le benchmark mesure les temps réels, le pic de VRAM et calcule le
coût par génération (`gpu_hourly_usd` du manifeste). **Aucune infrastructure payante n'a été provisionnée.**

## Sources

- TRELLIS.2 : https://github.com/microsoft/TRELLIS.2 · https://huggingface.co/microsoft/TRELLIS.2-4B
- TRELLIS : https://github.com/microsoft/TRELLIS (`example_multi_image.py`, `run_multi_image`)
- Hunyuan3D-2 / 2mv : https://github.com/Tencent/Hunyuan3D-2 · https://huggingface.co/tencent/Hunyuan3D-2mv
- Hunyuan3D-2.1 : https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1 · licence : https://huggingface.co/tencent/Hunyuan3D-2/blob/main/LICENSE
- Hunyuan3D-Omni : https://arxiv.org/abs/2509.21245
- SAM 3D Objects : https://huggingface.co/facebook/sam-3d-objects · SAM License : https://huggingface.co/facebook/sam3/blob/main/LICENSE
- MV-SAM3D : https://arxiv.org/abs/2603.11633
- ReconViaGen : https://arxiv.org/abs/2510.23306 · https://jiahao620.github.io/reconviagen
- UniRecGen : https://github.com/zsh523/UniRecGen
- TripoSG : https://huggingface.co/VAST-AI/TripoSG
- SPAR3D : https://huggingface.co/stabilityai/stable-point-aware-3d
- MapAnything (Apache) : https://huggingface.co/facebook/map-anything-apache
- VGGT : https://huggingface.co/facebook/VGGT-1B-Commercial
- Tarifs GPU : https://www.runpod.io/pricing (pages consultées le 10/12/2026, valeurs variables selon l'offre)
