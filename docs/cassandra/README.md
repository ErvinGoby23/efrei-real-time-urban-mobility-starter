
# Cassandra : réplication et cohérence

Tests exécutés le 04/12/2026 sur Kubernetes (Docker Desktop, kubeadm).

## Configuration

| Élément     | Valeur                                                                                     |
| ------------- | ------------------------------------------------------------------------------------------ |
| Déploiement  | StatefulSet `cassandra`, 3 réplicas (`k8s/cassandra.yaml`), image `cassandra:5.0.9` |
| Découverte   | Service headless `cassandra`, seed `cassandra-0`                                       |
| Stockage      | un volume persistant de 2 Gi par pod                                                       |
| Topologie     | `datacenter1`, `rack1`                                                                 |
| Keyspace      | `mobility`, `NetworkTopologyStrategy`, `datacenter1: 3` (RF=3)                       |
| Table de test | `mobility.consistency_test (id text PRIMARY KEY, written_at timestamp)`                  |

Limite : les trois nœuds Cassandra sont trois pods distincts, mais ils tournent sur une seule machine physique. La panne d'un nœud Cassandra est démontrée, pas la panne d'un serveur.

```powershell
kubectl exec -n urban-mobility cassandra-0 -- cqlsh -e "CREATE KEYSPACE IF NOT EXISTS mobility WITH replication = {'class': 'NetworkTopologyStrategy', 'datacenter1': 3};"
kubectl exec -n urban-mobility cassandra-0 -- cqlsh -e "CREATE TABLE IF NOT EXISTS mobility.consistency_test (id text PRIMARY KEY, written_at timestamp);"
```

## Facteur de réplication et niveau de cohérence

- Le **facteur de réplication (RF)** est le nombre de copies de chaque donnée. Il se règle sur le keyspace.
- Le **niveau de cohérence (CL)** est le nombre de réplicas qui doivent répondre pour valider une lecture ou une écriture. Il se choisit à chaque requête.

| CL (RF=3) | Réplicas requis | Nœuds arrêtés tolérés |
| --------- | ---------------- | -------------------------- |
| ONE       | 1                | 2                          |
| QUORUM    | 2                | 1                          |
| ALL       | 3                | 0                          |

Si le nombre de réplicas lus (R) ajouté au nombre de réplicas écrits (W) dépasse RF, la lecture touche au moins un réplica à jour. C'est le cas de QUORUM + QUORUM (2 + 2 > 3).

Les pannes sont simulées en réduisant le nombre de réplicas du StatefulSet. Les volumes sont conservés. Les scénarios 1, 2 et 4 utilisent `database/consistency.sh`, lancé depuis la racine du dépôt :

```powershell
& "C:\Program Files\Git\bin\bash.exe" -c "bash database/consistency.sh <numéro> | tee docs/cassandra/scenario<numéro>.txt"
```

## Résumé

| Scénario                | Nœuds     | ONE     | QUORUM  | ALL     |
| ------------------------ | ---------- | ------- | ------- | ------- |
| 1. Cluster sain          | 3 UN       | succès | succès | succès |
| 2. Un nœud arrêté     | 2 UN, 1 DN | succès | succès | échec  |
| 4. Deux nœuds arrêtés | 1 UN, 2 DN | succès | échec  | échec  |

## Scénario 1 : cluster sain

- **Commande** : `consistency.sh 1`
- **État** : 3 nœuds `UN`, chacun possède 100 % des données (RF=3)
- **Résultat** : écritures et lectures réussies avec ONE, QUORUM et ALL ([sortie](scenario1.txt))
- **Interprétation** : tous les réplicas répondent, chaque niveau est satisfait.

## Scénario 2 : un nœud indisponible

- **Commandes** :
  ```powershell
  kubectl scale statefulset cassandra -n urban-mobility --replicas=2
  ```

  puis `consistency.sh 2`
- **État** : 2 nœuds `UN`, `cassandra-2` `DN`
- **Résultat** : ONE et QUORUM réussissent. ALL échoue en écriture et en lecture : `required_replicas: 3, alive_replicas: 2` ([sortie](scenario2.txt))
- **Interprétation** : QUORUM tolère la perte d'un réplica, ALL n'en tolère aucune.

## Scénario 3 : retour du nœud

- **Commandes** :
  ```powershell
  kubectl scale statefulset cassandra -n urban-mobility --replicas=3
  kubectl exec -n urban-mobility cassandra-0 -- nodetool status
  kubectl exec -n urban-mobility cassandra-2 -- cqlsh -e "CONSISTENCY ONE; SELECT * FROM mobility.consistency_test WHERE id IN ('s2-ONE','s2-QUORUM');"
  kubectl exec -n urban-mobility cassandra-2 -- nodetool repair mobility consistency_test
  kubectl exec -n urban-mobility cassandra-2 -- cqlsh -e "CONSISTENCY ALL; SELECT * FROM mobility.consistency_test WHERE id IN ('s2-ONE','s2-QUORUM');"
  ```
- **Niveaux** : ONE avant réparation, ALL après
- **État** : 3 nœuds `UN`. Le nœud revenu a une nouvelle adresse IP mais le même identifiant, grâce à son volume
- **Résultat** : les lignes écrites pendant la panne sont lues, la réparation se termine avec succès, puis la lecture ALL réussit ([sortie](scenario3.txt))
- **Interprétation** : le nœud s'est réintégré. Le rattrapage automatique (hinted handoff) rejoue les écritures manquées, et `nodetool repair` synchronise les réplicas. La lecture ONE seule ne prouve pas quel réplica a répondu.

## Scénario 4 : deux nœuds indisponibles

- **Commandes** :
  ```powershell
  kubectl scale statefulset cassandra -n urban-mobility --replicas=1
  ```

  puis `consistency.sh 4`
- **État** : 1 nœud `UN`, 2 nœuds `DN`
- **Résultat** : seul ONE réussit. QUORUM échoue (`required_replicas: 2, alive_replicas: 1`), ALL échoue (`required_replicas: 3, alive_replicas: 1`) ([sortie](scenario4.txt))
- **Interprétation** : avec un seul réplica, le service reste utilisable uniquement avec ONE, sans garantie que les autres réplicas aient la donnée.

## Scénario 5 : cohérence des lectures

Objectif : tenter de créer un réplica en retard, rattrapage automatique désactivé.

- **Commandes** :
  ```powershell
  kubectl scale statefulset cassandra -n urban-mobility --replicas=3
  kubectl exec -n urban-mobility cassandra-0 -- nodetool disablehandoff
  kubectl exec -n urban-mobility cassandra-1 -- nodetool disablehandoff
  kubectl scale statefulset cassandra -n urban-mobility --replicas=2
  kubectl exec -n urban-mobility cassandra-0 -- cqlsh -e "CONSISTENCY ONE; INSERT INTO mobility.consistency_test (id, written_at) VALUES ('s5-ONE', toTimestamp(now()));"
  kubectl exec -n urban-mobility cassandra-0 -- cqlsh -e "CONSISTENCY QUORUM; INSERT INTO mobility.consistency_test (id, written_at) VALUES ('s5-QUORUM', toTimestamp(now()));"
  kubectl scale statefulset cassandra -n urban-mobility --replicas=3
  # Lectures ONE, QUORUM puis ONE depuis cassandra-2
  kubectl exec -n urban-mobility cassandra-2 -- cqlsh -e "CONSISTENCY ONE; SELECT * FROM mobility.consistency_test WHERE id IN ('s5-ONE','s5-QUORUM');"
  kubectl exec -n urban-mobility cassandra-0 -- nodetool enablehandoff
  kubectl exec -n urban-mobility cassandra-1 -- nodetool enablehandoff
  ```
- **État** : écritures avec 2 nœuds `UN`, lectures avec les 3 nœuds revenus
- **Résultat** : les deux écritures réussissent. Les trois lectures (ONE, QUORUM, ONE) renvoient les deux lignes avec les mêmes dates ([sortie](scenario5.txt))
- **Interprétation** : aucune donnée ancienne n'a été observée, contrairement à ce qui pouvait arriver à la première lecture ONE. Une explication possible est qu'un autre réplica, à jour, a servi cette lecture : demander la lecture à `cassandra-2` ne garantit pas qu'il réponde avec sa propre copie. Aucune trace de requête n'a été relevée pour le confirmer. ONE ne garantit donc pas la fraîcheur, même quand le résultat est correct. QUORUM en écriture et en lecture la garantit.

## Limites

Les niveaux de cohérence ne remplacent pas une stratégie applicative de gestion des conflits ou de synchronisation : en cas d'écritures concurrentes, Cassandra garde la valeur à l'horodatage le plus récent. Un nœud resté longtemps arrêté doit être réparé avec `nodetool repair`.

Le pipeline utilise le niveau par défaut du pilote Python (LOCAL_ONE). Il privilégie la disponibilité : la collecte continue tant qu'un réplica répond.

## Répartition des réplicas d'une clé

```powershell
kubectl exec -n urban-mobility cassandra-0 -- nodetool getendpoints mobility consistency_test s1-ONE
```

Résultat du 04/12/2026 : `10.1.0.61`, `10.1.0.63`, `10.1.0.66`, soit les trois nœuds Cassandra. La ligne `s1-ONE` est donc répliquée trois fois (RF = 3). Sortie dans [`../captures/kubernetes.txt`](../captures/kubernetes.txt).
