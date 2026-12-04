#!/bin/bash
# Usage : sudo bash consistency.sh <numéro du scénario>
SCENARIO=${1:?indiquer le numéro du scénario}

# Exécute une commande CQL depuis le premier nœud Cassandra.
cql() {
    kubectl exec -n urban-mobility cassandra-0 -- cqlsh -e "$1" 2>&1
}

echo "### Scénario $SCENARIO - $(date)"
kubectl exec -n urban-mobility cassandra-0 -- nodetool status

for LEVEL in ONE QUORUM ALL; do
    ID="s$SCENARIO-$LEVEL"
    echo "=== $LEVEL : écriture de $ID"
    cql "CONSISTENCY $LEVEL; INSERT INTO mobility.consistency_test (id, written_at) VALUES ('$ID', toTimestamp(now()));" && echo "code retour : succès" || echo "code retour : échec"
    echo "=== $LEVEL : lecture de $ID"
    cql "CONSISTENCY $LEVEL; SELECT * FROM mobility.consistency_test WHERE id = '$ID';" || echo "code retour : échec"
done
