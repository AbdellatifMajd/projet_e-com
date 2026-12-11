# ADR-002 — File de tâches, workers GPU et communication avec Laravel

- Statut : **proposé** (implémentation en phase 4, après le benchmark)
- Date : 2026-12-10

## Contexte

Aujourd'hui, Flask lance la reconstruction dans un thread `daemon` (perdu au redémarrage), sans
limite de concurrence ; Laravel relance jusqu'à 3 fois sans idempotence ; le callback reçoit une URL
choisie par l'appelant et le secret part vers cette URL (audit S7).

Besoins : file persistante, workers GPU indépendants, concurrence configurable (1 job par GPU),
reprise après interruption, idempotence, progression réelle, callbacks fiables et signés.

## Options comparées

| Option | Persistance / reprise | Idempotence | Exploitation | Retenue |
|---|---|---|---|---|
| Thread Flask (actuel) | Aucune | Aucune | — | Non |
| Celery + Redis | Redis à configurer en persistant ; délai de visibilité à régler finement pour des tâches longues | À construire | Redis + Celery à opérer | Non |
| RQ / Dramatiq + Redis | Correcte | À construire | Redis en plus de la base | Non |
| Temporal | Excellente | Native | Lourde pour un seul flux | Non |
| **PostgreSQL + Procrastinate** | Jobs en base, détection des jobs bloqués documentée (`retry_stalled_jobs`, battements de cœur des workers) | Verrou de mise en file (`queueing_lock`) + clé d'idempotence en base | Une seule dépendance : PostgreSQL | **Oui** |
| PostgreSQL + PgQueuer | Battement de cœur par job | À construire | Idem | Repli |

## Décision

1. **PostgreSQL est la source de vérité du microservice** : table `jobs` (machine à états), table
   `outbox` (événements à notifier), et file Procrastinate dans la même base. Un changement d'état et
   l'événement à envoyer sont écrits dans **la même transaction** : pas de double écriture incohérente.
2. **Workers GPU** : un processus par GPU, concurrence 1 par défaut (paramétrable), modèles chargés une
   fois au démarrage. Délai maximal par étape ; un job bloqué (worker mort) est remis en file.
3. **Idempotence** : clé = empreinte SHA-256 des photos + version du pipeline + paramètres. Une demande
   identique renvoie le job existant au lieu d'en créer un.
4. **Reprise** : chaque étape écrit son résultat dans le stockage objet ; une reprise repart de la
   dernière étape terminée.
5. **API Laravel → service** : `POST /v1/jobs` signé HMAC (horodatage + corps), avec les **clés S3**
   des photos (plus d'URL arbitraire, donc plus de SSRF) ; réponse 202 + identifiant.
6. **Service → Laravel** : URL de callback **fixée par configuration**, jamais par la requête ;
   corps signé HMAC-SHA256 avec horodatage et numéro de séquence ; envoi par un expéditeur de l'outbox
   avec reprises exponentielles jusqu'à accusé de réception. Laravel ignore un événement plus ancien
   que l'état connu. `GET /v1/jobs/{id}` permet de réconcilier.
7. **Stockage** : objet compatible S3 (MinIO en local, fournisseur S3 en production) ; fichiers
   temporaires du worker supprimés à la fin de chaque job ; intrants et artefacts intermédiaires
   expirés par règle de cycle de vie (30 jours), modèles publiés conservés.
8. **Observabilité** : logs JSON (identifiant de job à chaque ligne), métriques Prometheus (durée par
   étape, pic de VRAM, taux d'échec par code, profondeur de file).

## Risque et mitigation

Procrastinate cherche de nouveaux mainteneurs (annonce sur PyPI). Mitigation : la machine à états et
l'outbox sont nos propres tables ; la bibliothèque ne fait que distribuer des identifiants de job.
La remplacer (PgQueuer ou implémentation `SELECT … FOR UPDATE SKIP LOCKED`) ne touche qu'un module.
