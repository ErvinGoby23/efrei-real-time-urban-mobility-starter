# Real-Time Urban Mobility Intelligence

**EFREI, M2 DE2, Intégration et déploiement continu. Projet individuel.**

Plateforme de suivi des véhicules Dott en libre-service à Paris : collecte, traitement, stockage, API, tableau de bord, chaîne CI/CD, Kubernetes et supervision.

## 1. Architecture

```text
Dott GBFS + Open-Meteo
        |
   Pipeline (Bronze -> Silver -> Gold), toutes les 5 minutes
        |                         |
   PostgreSQL                 Cassandra (3 nœuds, RF=3)
   état courant, KPI          historique des collectes
        |
   API FastAPI  ->  Dashboard Streamlit

GitHub (dev) -> Jenkins -> tests -> SonarQube -> images Docker -> Docker Hub -> Kubernetes
Kubernetes   -> kube-state-metrics + kubelet -> Prometheus -> Grafana
```

| Domaine | Choix |
|---|---|
| Collecte et ETL | Python, Pandas, Parquet |
| Stockage | PostgreSQL 16, Cassandra 5.0.9 |
| API et dashboard | FastAPI, Streamlit |
| CI/CD et qualité | Jenkins, pytest, SonarQube |
| Conteneurs | Docker, Docker Compose, Docker Hub |
| Orchestration | Kubernetes (Docker Desktop, kubeadm) |
| Supervision | Prometheus, Grafana |

### Organisation du dépôt

| Dossier | Contenu |
|---|---|
| `data_pipeline/` | pipeline Bronze, Silver, Gold et chargement |
| `backend/` | API FastAPI |
| `frontend/` | dashboard Streamlit |
| `database/` | schémas PostgreSQL et Cassandra, script de test de cohérence |
| `tests/` | tests automatisés |
| `ci/jenkins/` | image Jenkins |
| `k8s/` | manifests Kubernetes |
| `monitoring/` | Prometheus, kube-state-metrics, Grafana |
| `docs/cassandra/` | protocole et résultats RF=3 |
| `starter/` | clients API issus du starter kit |

## 2. Données et règles métier

| Couche | Rôle |
|---|---|
| Bronze | réponses JSON brutes dans `data/bronze/` |
| Silver | nettoyage et validation, Parquet |
| Gold | indicateurs, Parquet |

- Zone retenue : latitude 48.6 à 49.1, longitude 2.0 à 2.7.
- Doublons : la donnée la plus récente est conservée.
- Batterie en %, autonomie en km (au-delà de 150 km : inconnue).
- Date dans le futur de plus de 5 minutes : rejetée. Donnée de plus de 24 h ou sans date : périmée.
- Batterie critique sous 20 %, faible sous 40 %.
- **Disponible** = ni désactivé ni réservé. C'est une estimation, pas une garantie de disponibilité commerciale.
- Un échec météo n'est pas bloquant. En cas d'échec Dott, les bases ne sont pas modifiées.

PostgreSQL contient l'état courant (remplacé à chaque collecte) et l'historique des indicateurs. Cassandra conserve les snapshots des véhicules, de la météo et des indicateurs. Le pipeline alimente les deux bases.

## 3. Variables d'environnement

| Variable | Rôle |
|---|---|
| `APP_DB_PASSWORD` | mot de passe PostgreSQL (secret) |
| `SONAR_DB_PASSWORD` | mot de passe de la base SonarQube (secret) |
| `POSTGRES_HOST`, `POSTGRES_PORT` | adresse de PostgreSQL |
| `CASSANDRA_HOST`, `CASSANDRA_PORT` | adresse de Cassandra |
| `API_URL` | adresse de l'API pour le dashboard |
| `LOG_LEVEL` | niveau de logs |

En local, les secrets sont dans `.env` (modèle : `.env.example`), jamais versionné. Sur Kubernetes, ils sont dans des Secrets créés à la main.

## 4. Lancement avec Docker Compose

```powershell
Copy-Item .env.example .env   # puis renseigner les mots de passe
docker compose up -d postgres cassandra
docker compose --profile app up -d --build
```

Dashboard : http://localhost:8501. API et documentation : http://localhost:8000/docs.

Endpoints : `/api/health`, `/api/vehicles`, `/api/vehicles/{bike_id}`, `/api/vehicle-types`, `/api/kpis`, `/api/kpis/history`, `/api/distributions`, `/api/weather`.

### Exécution sur un environnement distinct (SSH et Docker)

Test réalisé le 04/12/2026 dans une VM Ubuntu 24.04 (Multipass), avec connexion SSH par clé. La VM ne reçoit que `docker-compose.yml` : les images viennent de Docker Hub, sans code source ni construction.

Depuis le PC (remplacer `IP` par l'adresse de la VM) :

```powershell
scp -i "$env:USERPROFILE\.ssh\um-vm" docker-compose.yml ubuntu@IP:/home/ubuntu/um-run/
ssh -i "$env:USERPROFILE\.ssh\um-vm" ubuntu@IP
```

Dans la VM (le `.env` est généré sur place, sans affichage des valeurs) :

```bash
cd ~/um-run
printf 'APP_DB_PASSWORD=%s\nSONAR_DB_PASSWORD=%s\n' "$(openssl rand -hex 16)" "$(openssl rand -hex 16)" > .env
chmod 600 .env
export IMAGE_TAG=e098181
docker compose --profile app pull postgres cassandra api dashboard pipeline
docker compose --profile app up -d --no-build postgres cassandra api dashboard pipeline
docker compose --profile app ps
curl http://localhost:8000/api/health
```

Accès depuis le PC par un tunnel SSH, puis http://localhost:8601 (dashboard) et http://localhost:8600/docs (API) :

```powershell
ssh -i "$env:USERPROFILE\.ssh\um-vm" -L 8601:localhost:8501 -L 8600:localhost:8000 ubuntu@IP
```

Résultat : les cinq services démarrent, l'API répond `{"status":"ok","database":"up"}` et le pipeline charge 4951 véhicules. Cette VM est locale : elle ne remplace pas un serveur VPS ou cloud.

## 5. Tests et qualité

```powershell
pip install -r requirements.txt
python -m pytest --cov=. --cov-fail-under=80
```

98 tests, couverture 95,5 % (build Jenkins du 04/12/2026). `starter/main.py`, script de démonstration, est exclu de la couverture SonarQube. Le Quality Gate `urban-mobility` exige une couverture d'au moins 80 % et une duplication d'au plus 2,9 %. S'il échoue, le pipeline s'arrête.

## 6. Pipeline Jenkins

`docker compose up -d jenkins sonarqube`, puis Jenkins sur http://localhost:8080 et SonarQube sur http://localhost:9000.

| Étape | Rôle |
|---|---|
| Checkout | récupère la branche `dev` |
| Preparation | environnement Python et dépendances |
| Tests | pytest, rapport de couverture |
| Analyse SonarQube / Quality Gate | bloque en cas d'échec |
| Build Docker | construit les 3 images |
| Publication Docker Hub | pousse les images, tag = commit court |
| Deploiement | applique les manifests avec ce tag |
| Verification | attend les rollouts, liste pods et services, teste le dashboard |

Configuration requise dans Jenkins (aucune valeur dans Git) :

| Élément | Type |
|---|---|
| `dockerhub` | credential identifiant et token |
| `kubeconfig` | credential fichier secret, compte limité défini dans `k8s/jenkins-rbac.yaml` |
| `sonarqube` | serveur SonarQube et son token |
| `sonar-scanner` | outil SonarQube Scanner |

Le fichier `kubeconfig` utilise le jeton du Secret `jenkins-token`, le serveur `https://host.docker.internal:6443` et `tls-server-name: kubernetes.docker.internal`.

Choix propres à un usage local : Jenkins accède au moteur Docker de l'hôte par `/var/run/docker.sock` (contrôle étendu de la machine), et la validation du webhook SonarQube est désactivée.

## 7. Images Docker Hub

- https://hub.docker.com/r/ervin23/urban-mobility-api
- https://hub.docker.com/r/ervin23/urban-mobility-dashboard
- https://hub.docker.com/r/ervin23/urban-mobility-pipeline

Images `python:3.11-slim`, utilisateur non root, tag égal au commit court. Elles ont aussi été téléchargées et exécutées sur un environnement distinct (VM Ubuntu avec K3s).

## 8. Déploiement Kubernetes

Le cahier des charges prévoit un VPS ou un cloud. **Sur consigne du formateur (coût du cloud), le cluster est local** : Docker Desktop, méthode kubeadm.

Première installation :

```powershell
kubectl apply -f k8s/namespace.yaml -f k8s/config.yaml
$s = Read-Host "Mot de passe PostgreSQL" -AsSecureString
$pw = [System.Net.NetworkCredential]::new("", $s).Password
kubectl create secret generic app-secrets -n urban-mobility --from-literal=APP_DB_PASSWORD="$pw"
Remove-Variable s, pw
kubectl apply -f k8s/postgres.yaml -f k8s/cassandra.yaml
kubectl rollout status statefulset/cassandra -n urban-mobility --timeout=900s
kubectl exec -n urban-mobility cassandra-0 -- cqlsh -e "CREATE KEYSPACE IF NOT EXISTS mobility WITH replication = {'class': 'NetworkTopologyStrategy', 'datacenter1': 3};"
kubectl apply -f k8s/api.yaml -f k8s/dashboard.yaml -f k8s/pipeline.yaml -f k8s/jenkins-rbac.yaml
```

Le keyspace doit être créé avant le pipeline, sinon il serait créé avec RF=1. Dashboard : http://localhost:30501.

| Composant | Type | Exposition |
|---|---|---|
| API (2 réplicas) | Deployment | ClusterIP 8000 |
| Dashboard | Deployment | NodePort 30501 |
| Pipeline | Deployment avec volume | aucune |
| PostgreSQL | StatefulSet avec volume | ClusterIP 5432 |
| Cassandra | StatefulSet, 3 réplicas | service headless |

Chaque composant a des probes et des demandes et limites CPU/mémoire. La politique de redémarrage est `Always` (valeur par défaut). La configuration est dans la ConfigMap `app-config`.

Vérification :

```powershell
kubectl get pods,services,endpointslices,pvc -n urban-mobility
```

### Mise à jour et retour arrière

Une mise à jour se fait en poussant sur `dev` : Jenkins publie puis déploie les nouvelles images.

```powershell
kubectl rollout history deployment/api -n urban-mobility
kubectl rollout undo deployment/api -n urban-mobility --to-revision=<numéro>
kubectl rollout status deployment/api -n urban-mobility
kubectl get deployment api -n urban-mobility -o wide
```

La même procédure vaut pour `dashboard` et `pipeline`. Elle a été testée sur l'API. Le retour arrière ne modifie pas Git : le prochain déploiement Jenkins réapplique le dernier commit. Pour un retour durable, annuler le commit avec `git revert`.

## 9. Cassandra : réplication et cohérence

Configuration, protocole et résultats des cinq scénarios : [docs/cassandra/README.md](docs/cassandra/README.md).

## 10. Supervision

```powershell
kubectl apply -f monitoring/kube-state-metrics.yaml -f monitoring/prometheus.yaml
$s = Read-Host "Mot de passe Grafana" -AsSecureString
$pw = [System.Net.NetworkCredential]::new("", $s).Password
kubectl create secret generic grafana-admin -n monitoring --from-literal=password="$pw"
Remove-Variable s, pw
kubectl apply -f monitoring/grafana.yaml
```

- Prometheus : http://localhost:30090 (cibles dans `/targets`, alertes dans `/alerts`).
- Grafana : http://localhost:30300, utilisateur `admin`, tableau de bord *Urban Mobility - Supervision technique*.

| Alerte | Déclenchement |
|---|---|
| `PodIndisponible` | un pod non prêt pendant 1 minute |
| `CassandraInjoignable` | moins de 3 nœuds prêts pendant 1 minute |
| `MemoireElevee` | plus de 90 % de la limite mémoire pendant 5 minutes |

Les alertes sont visibles dans Prometheus et Grafana, sans envoi de notification. Les métriques de requêtes et de latence de l'API ne sont pas collectées.

Le **dashboard métier** (Streamlit) montre la flotte de véhicules à un utilisateur. La **supervision technique** (Grafana) montre l'état de la plateforme à un exploitant.

## 11. Sécurité

Aucun mot de passe, token ou fichier `.env` réel n'est versionné ni intégré aux images.

## 12. Code externe et aide utilisée

Le dossier `starter/` et le jeu `data/sample.json` viennent du [starter kit](https://github.com/Santoudllo/efrei-real-time-urban-mobility-starter). Une partie du code, des manifests et de la documentation a été rédigée avec l'aide d'un assistant IA (Claude), puis exécutée et vérifiée.
