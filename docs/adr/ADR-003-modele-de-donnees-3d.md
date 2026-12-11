# ADR-003 — Modèle de données des produits, photos, reconstructions et versions 3D

- Statut : **proposé** (migrations en phase 5)
- Date : 2026-12-10

## Contexte

La table `product3ds` (une ligne unique par produit, `updateOrCreate`) mélange les photos, l'état du
job et le modèle publié : lancer une génération efface le modèle en ligne (audit §4.2).

## Décision (côté Laravel, MySQL)

| Table | Rôle | Colonnes clés |
|---|---|---|
| `products` (existante) | Produit commercial | + `height_cm`, `width_cm`, `depth_cm` (obligatoires pour l'AR), `currency`, `published_model_version_id` (nullable) |
| `product_photos` | Photos sources | `product_id`, `role` (front/right/back/left/top), `storage_key`, `sha256`, `width`, `height`, `validation` (JSON) |
| `reconstruction_jobs` | Une tentative de génération | `uuid`, `product_id`, `status` (queued, processing, succeeded, failed, quality_rejected), `stage`, `progress`, `idempotency_key` (unique), `last_event_seq`, `error_code`, `error_message`, `requested_by` |
| `model_versions` | Résultat d'un job réussi | `product_id`, `job_id`, `version`, `glb_key`, `usdz_key`, `poster_key`, `qc` (JSON : IoU, proportions, ΔE, part observée), `observed_area_ratio`, `status` (draft, approved, published, archived, rejected), `approved_by`, `published_at` |

Règles :

1. Une génération crée un **nouveau** job puis, en cas de succès, une **nouvelle** version en `draft`.
2. Publier = mettre à jour `products.published_model_version_id` dans une transaction (et archiver
   l'ancienne version). Le modèle en ligne ne change qu'à ce moment.
3. Les fichiers (photos, GLB, USDZ) sont dans le stockage objet ; la base ne stocke que les clés.
4. Migration des données existantes : chaque ligne `product3ds` terminée devient une `model_version`
   publiée ; les photos référencées deviennent des `product_photos` (rôle inconnu). La table
   `product3ds` est conservée en lecture seule une version, puis supprimée.

États affichés à l'administrateur : en attente, en cours (avec étape), prêt à valider, échec
(message lisible), qualité insuffisante (photo à remplacer identifiée), publié.
