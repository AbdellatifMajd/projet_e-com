# Protocole du benchmark de reconstruction 3D

Le benchmark décide du modèle retenu (ADR-001). Il mesure la fidélité aux **objets réels**, pas la
beauté des démonstrations : un GLB généré sans erreur n'est pas, à lui seul, une réussite.

## 1. Jeu d'objets (minimum 20, idéalement 30)

| Catégorie | Nombre | Difficultés couvertes |
|---|---|---|
| Vases (dont un à anses) | 4 | révolution, motifs peints, anses fines |
| Tajines (plat + couvercle) | 3 | cône, émail brillant, motifs |
| Bols, assiettes | 4 | cavité visible seulement de dessus, faible épaisseur |
| Poteries brutes (terre cuite mate) | 3 | peu de texture (cas difficile pour la netteté et les poses) |
| Lampes, lanternes ajourées (métal) | 3 | ajours, reflets métalliques |
| Objets asymétriques (théière, figurine, panier) | 4 | bec, anse, forme non symétrique |
| Verre, émail très réfléchissant | 2 | cas limite : échec attendu, à détecter proprement |
| Textiles / tapis roulés, objets mous | 2 | contrôle hors domaine |

Chaque objet : dimensions mesurées au mètre ruban (hauteur, largeur, profondeur), étiquettes de
difficulté dans le manifeste, et si possible un scan de référence (scanner, ou photogrammétrie dense
hors ligne sur 40 à 60 photos).

## 2. Prise de vue

- Objet posé au centre d'une **mire ChArUco** imprimée (9 × 7 cases de 4 cm, dictionnaire 5×5,
  `recon3d/calib/charuco.py`), sur un plateau tournant, lumière diffuse, sans flash.
- **Couronne basse** : 24 photos à ~15° d'élévation (tous les 15°). **Couronne haute** : 12 photos à
  ~45°. Même téléphone, focale fixe, mise au point sur l'objet.
- La mire donne pour chaque photo une pose exacte et l'échelle métrique. Les masques sont produits
  par détourage puis vérifiés à la main (ce sont des vérités terrain).

## 3. Conditions évaluées

Pour chaque objet et chaque modèle : **3, 4 et 5 photos** choisies de façon déterministe selon le
protocole commerçant (`benchmark/selection.py`) :

| Photos | Vues d'entrée |
|---|---|
| 3 | face (0°), côté droit (90°), dos (180°) |
| 4 | + côté gauche (270°) |
| 5 | + vue plongeante (45° d'azimut, 45° d'élévation) |

Les **31 à 33 autres photos ne sont jamais fournies au modèle** : elles mesurent la capacité à
reconstruire les angles non observés, classées par écart angulaire à la photo d'entrée la plus proche.

Le modèle ne reçoit que les photos détourées, comme en production. Les poses de la mire servent
uniquement à l'évaluation (et à la référence `visual_hull`, marquée « privilégiée »).

## 4. Mesures

| Mesure | Comment | Ce qu'elle détecte |
|---|---|---|
| IoU des silhouettes (entrées) | rendu du modèle aligné vs masque | forme et proportions fausses |
| IoU des silhouettes (vues tenues à l'écart) | idem, par tranche d'écart angulaire | invention des parties non vues |
| Erreur de proportions | rapports largeur/hauteur du modèle vs dimensions mesurées | déformation |
| ΔE2000 couleur moyenne | luminance égalisée (l'éclairage diffère) | teinte du produit fausse |
| SSIM luminance | zone commune rendu/photo | motifs déformés ou inventés |
| Variante « texture projetée » | mêmes mesures avec les couleurs projetées des photos d'entrée | gain apporté par la projection |
| Part de surface observée | sommets vus sur au moins une photo | ce qui doit être signalé « reconstruit par IA » |
| Chamfer, F-score à 1 % | contre le scan de référence | erreur géométrique absolue |
| Santé du maillage | composantes, arêtes non manifold, étanchéité | maillage inexploitable |
| Temps, pic de VRAM | adaptateur (PyTorch) + `nvidia-smi` | dimensionnement GPU |
| Coût GPU | temps × tarif horaire du manifeste | viabilité économique |
| Poids du GLB livré | après mise à l'échelle et export | performance mobile |
| Jury humain | 3 personnes, notes 1–5 forme/motifs/couleurs + « publiable ? » (`jury.csv`) | ce que les métriques ne voient pas |

Alignement : le modèle généré est recalé (échelle, rotation, translation) **uniquement sur les photos
d'entrée**, par les silhouettes puis par les motifs pour les objets de révolution
(`recon3d/geometry/align.py`). Une erreur d'alignement pénalise donc le modèle, jamais l'inverse.

## 5. Seuils proposés et justification (`benchmark/thresholds.yaml`)

| Seuil | Valeur | Justification |
|---|---|---|
| IoU minimale sur chaque photo d'entrée | 0,92 | Pour une forme compacte, IoU ≈ 1 − 2 × (erreur radiale relative) : 0,92 ⇔ ~4 % d'erreur, soit ~6 mm sur un vase de 30 cm de diamètre, à la limite du visible à l'écran |
| IoU médiane, vues proches (≤ 45°) | 0,88 | Tolérance supplémentaire pour l'interpolation entre deux photos |
| Erreur de proportions | ≤ 5 % | Au-delà, un client qui mesure le produit reçu constate l'écart |
| ΔE2000 couleur moyenne (entrées) | ≤ 5 | ΔE ≈ 2 est à peine perceptible ; 5 tolère les écarts d'éclairage restants sans laisser passer une teinte erronée |
| F-score à 1 % de la diagonale | ≥ 0,80 | Pratique courante en évaluation de reconstruction ; 1 % ≈ 4 mm pour 40 cm de diagonale |
| GLB livré | ≤ 10 Mo | Téléchargement de quelques secondes en 4G ; budget de 150 000 triangles et textures 2048 px |
| Temps par génération | ≤ 600 s (cas), p95 ≤ 300 s (lot) | L'administrateur peut fermer la page, mais une file doit rester fluide sur un seul GPU |
| Coût GPU médian | ≤ 0,15 $ | Négligeable devant la marge d'un produit artisanal, régénérations comprises |
| Taux de réussite | ≥ 80 % (3 photos), 85 % (4), 90 % (5) | Les échecs restants doivent être **détectés** (contrôle auto), pas publiés |
| Jury : médiane | ≥ 4/5 | « Fidèle, défauts mineurs » |
| Faux acceptés du contrôle auto | ≤ 5 % | Cas passés par le contrôle automatique mais jugés non publiables par le jury |

Ces seuils sont **proposés** : ils seront confrontés aux notes du jury lors du premier passage, puis
figés dans l'ADR-001. Un seuil qui accepte des modèles jugés non publiables sera durci.

## 6. Exécution sur le serveur GPU

Voir `product3d-service/benchmark/README.md`. Résumé : installer chaque modèle dans son environnement,
écrire le manifeste, lancer `run` (reprise automatique des cas déjà terminés), puis `report` qui
produit `summary.md`, `summary.csv` et `jury.csv`.

## 7. Ce qui a été validé sans GPU

- Rendu, alignement, projection, enveloppe visuelle, métriques, poses ChArUco, validation des photos :
  **31 tests automatisés** (`product3d-service/tests`).
- Chaîne complète `run → report` sur un vase synthétique avec la référence `visual_hull` :
  `python -m benchmark.cli selftest`.
- **Non validé** : l'exécution des adaptateurs TRELLIS.2, TRELLIS v1 et Hunyuan3D (aucun GPU disponible).
