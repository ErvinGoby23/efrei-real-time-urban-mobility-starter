# Stockage des données

Deux technologies sont attendues dans le projet :
- PostgreSQL : données courantes, référentiels et/ou données relationnelles ;
- Cassandra : historisation des snapshots et requêtes temporelles adaptées au modèle NoSQL.

Vous devez proposer les schémas, expliquer les clés de partition/clustering Cassandra et documenter le mécanisme d'alimentation des deux bases.

Il ne s'agit pas d'une réplication native PostgreSQL-Cassandra : la synchronisation doit être gérée explicitement par le pipeline ou par un mécanisme applicatif.

## Solution mise en place

| Base | Rôle | Tables | Alimentation |
|---|---|---|---|
| PostgreSQL | état actuel | `vehicles_current`, `weather_current` | contenu remplacé à chaque chargement, en une transaction |
| Cassandra | historique | `mobility.vehicle_history`, `mobility.weather_history` | ajout à chaque chargement |

- `vehicle_history` : clé de partition `snapshot_at` (une partition par collecte), clustering `bike_id`.
- `weather_history` : clé de partition `day`, clustering `snapshot_at` décroissant.
- Schémas : `postgres.sql` et `cassandra.cql`, appliqués automatiquement par le pipeline.
- Chargement : `python -m data_pipeline.silver` (code dans `data_pipeline/load.py`).
- En local : un seul nœud Cassandra (RF=1).

