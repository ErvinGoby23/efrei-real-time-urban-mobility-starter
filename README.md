# Real-Time Urban Mobility Intelligence

**EFREI, M2 DE2, Intégration et déploiement continu. Projet individuel.**

Ce document présente le projet et retrace sa réalisation, dans l'ordre de l'historique Git (travail des 04 et 05/12/2026).

## Présentation du projet

Plateforme de suivi des véhicules Dott en libre-service à Paris : collecte (Dott GBFS et météo Open-Meteo), traitement, stockage, API, tableau de bord, chaîne CI/CD, Kubernetes et supervision.

## Architecture technique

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
Docker Hub   -> AWS EC2 (Docker Compose, sans Kubernetes), lancement manuel par SSH
```

## Règles métier et stockage

- **Disponible** = ni désactivé ni réservé. C'est une estimation, pas une garantie de disponibilité commerciale.
- Un échec météo n'est pas bloquant. En cas d'échec Dott, les bases ne sont pas modifiées.

PostgreSQL contient l'état courant (remplacé à chaque collecte) et l'historique des indicateurs. Cassandra conserve les snapshots des véhicules, de la météo et des indicateurs. Le pipeline alimente les deux bases.

## Choix technologiques

| Domaine              | Choix                                |
| -------------------- | ------------------------------------ |
| Collecte et ETL      | Python, Pandas, Parquet              |
| Stockage             | PostgreSQL 16, Cassandra 5.0.9       |
| API et dashboard     | FastAPI, Streamlit                   |
| CI/CD et qualité    | Jenkins, pytest, SonarQube           |
| Conteneurs           | Docker, Docker Compose, Docker Hub   |
| Orchestration        | Kubernetes (Docker Desktop, kubeadm) |
| Supervision          | Prometheus, Grafana                  |
| Déploiement distant | AWS EC2, Docker Compose, SSH         |

## Organisation du dépôt

| Dossier ou fichier                            | Contenu                                                        |
| --------------------------------------------- | -------------------------------------------------------------- |
| `data_pipeline/`                            | pipeline Bronze, Silver, Gold et chargement                    |
| `backend/`                                  | API FastAPI                                                    |
| `frontend/`                                 | dashboard Streamlit                                            |
| `database/`                                 | schémas PostgreSQL et Cassandra, script de test de cohérence |
| `tests/`                                    | tests automatisés                                             |
| `ci/jenkins/`                               | image Jenkins                                                  |
| `Jenkinsfile`, `sonar-project.properties` | pipeline CI/CD et périmètre SonarQube                        |
| `docker-compose.yml`                        | lancement des composants avec Docker                           |
| `k8s/`                                      | manifests Kubernetes                                           |
| `monitoring/`                               | Prometheus, kube-state-metrics, Grafana                        |
| `docs/`                                     | captures, protocole et résultats Cassandra                    |
| `starter/`                                  | clients API issus du starter kit                               |

## Prérequis et installation

- Git (avec Git Bash) ;
- Docker Desktop, avec Kubernetes activé (méthode kubeadm) ;
- Python 3 (les images utilisent Python 3.11) ;
- Un compte AWS (instance EC2) et un client SSH, pour l'étape 14.

```powershell
git clone https://github.com/ErvinGoby23/efrei-real-time-urban-mobility-starter.git
cd efrei-real-time-urban-mobility-starter
python -m venv C:\venvs\um
C:\venvs\um\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # puis renseigner les mots de passe
```

Les mots de passe restent dans `.env`, qui n'est pas versionné.

| Variable                               | Rôle                                      |
| -------------------------------------- | ------------------------------------------ |
| `APP_DB_PASSWORD`                    | mot de passe PostgreSQL (secret)           |
| `SONAR_DB_PASSWORD`                  | mot de passe de la base SonarQube (secret) |
| `POSTGRES_HOST`, `POSTGRES_PORT`   | adresse de PostgreSQL                      |
| `CASSANDRA_HOST`, `CASSANDRA_PORT` | adresse de Cassandra                       |
| `API_URL`                            | adresse de l'API pour le dashboard         |
| `LOG_LEVEL`                          | niveau de logs                             |

## Sommaire

0. Point de départ
1. Nettoyage des véhicules Dott
2. Jenkins : tests et couverture
3. SonarQube et Quality Gate
4. Pipeline Bronze et Silver avec les bases
5. Couche Gold
6. API FastAPI
7. Dashboard Streamlit
8. Images Docker
9. Publication sur Docker Hub
10. Kubernetes
11. Déploiement par Jenkins
12. Supervision
13. Cassandra : réplication et cohérence
14. Déploiement sur AWS avec Docker par SSH
15. Fusion dans `main`

En fin de document : redémarrer et arrêter l'environnement.

## Étape 0 : point de départ

Fork du starter kit, puis travail sur la branche `dev`.

- Fork : https://github.com/ErvinGoby23/efrei-real-time-urban-mobility-starter
- Starter kit : https://github.com/Santoudllo/efrei-real-time-urban-mobility-starter

Toutes les commandes se lancent dans PowerShell, à la racine du dépôt, sauf mention contraire :

```powershell
cd "C:\Users\ervin\Documents\efrei\master2\intriduction_integratrion_et_deploiment_continue\efrei-real-time-urban-mobility-starter"
```

## Étape 1 : nettoyage des véhicules Dott

Nettoyage et normalisation des véhicules, puis règles de fraîcheur des remontées et plafond d'autonomie.

Règles retenues dans la version finale :

- zone : latitude 48.6 à 49.1, longitude 2.0 à 2.7 ;
- doublons : la donnée la plus récente est conservée ;
- autonomie au-delà de 150 km : inconnue ;
- date dans le futur de plus de 5 minutes : rejetée ;
- donnée de plus de 24 h ou sans date : périmée ;
- batterie critique sous 20 %, faible sous 40 %.

## Étape 2 : Jenkins, tests et couverture

Jenkins a été mis en place tôt, avec un `docker-compose.yml` propre au projet et une image dans `ci/jenkins/`. GitHub Actions a été abandonné.

```powershell
docker compose up -d jenkins
```

Jenkins : http://localhost:8080. Il suit la branche `dev`.

Lancer les tests en local :

```powershell
C:\venvs\um\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pytest --cov=. --cov-fail-under=80
```

### Ce que vérifient les tests

| Fichier                                       | Ce qui est testé                                                                                           |
| --------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `test_dott_api.py`, `test_weather_api.py` | clients des API, structure de réponse invalide, météo absente                                            |
| `test_bronze.py`                            | enregistrement des données brutes, avec ou sans météo                                                    |
| `test_silver.py`, `test_silver_files.py`  | unités, lignes inutilisables, valeurs invalides, doublons, seuils de batterie, fraîcheur, fichiers Silver |
| `test_gold.py`                              | calcul des indicateurs, données vides, base indisponible                                                   |
| `test_load.py`                              | chargement dans PostgreSQL et Cassandra, bases indisponibles                                                |
| `test_run.py`, `test_logs.py`             | exécution complète du pipeline, signalement des échecs, répétition, niveau de logs                     |
| `test_api.py`                               | santé, filtres, paramètres refusés, données absentes, erreur de base (503)                              |
| `test_dashboard.py`                         | appels à l'API, filtres, couleurs de la carte, fiche détaillée, page sans données ou en erreur          |

98 tests au total, couverture 95,5 %. La couverture porte sur `data_pipeline`, `backend`, `frontend` et `starter` ; `starter/main.py`, script de démonstration, est exclu de la couverture SonarQube.

![Jenkins : configuration du job](docs/captures/jenkins-job.png)

*Configuration du job `urban-mobility` : pipeline lu depuis Git, adresse du dépôt GitHub et branche `*/dev`. Aucun identifiant n'est nécessaire pour lire ce dépôt.*

![Jenkins : liste des credentials](docs/captures/jenkins-credentials.png)

*Identifiants enregistrés dans Jenkins : `sonar-token`, `dockerhub` et `kubeconfig`. Aucune valeur secrète n'est affichée.*

## Étape 3 : SonarQube et Quality Gate

Ajout de l'analyse SonarQube et du Quality Gate, avec une version de SonarQube figée.

```powershell
docker compose up -d jenkins sonar-db sonarqube
```

SonarQube : http://localhost:9000. Le Quality Gate `urban-mobility` exige, sur l'ensemble du code, au moins 80 % de couverture et au plus 2,9 % de duplication. S'il échoue, le pipeline s'arrête.

Résultat final : Quality Gate **Passed**, couverture **95,5 %**, duplication **0 %**, 0 problème.

![SonarQube : Quality Gate Passed](docs/captures/sonarqube.png)

*Résultat de l'analyse du projet `urban-mobility` : Quality Gate *Passed*, 0 problème, couverture 95,5 %, duplication 0 %.*

![SonarQube : conditions du Quality Gate](docs/captures/sonarqube-quality-gate.png)

*Conditions du Quality Gate. Sur l'ensemble du code : couverture d'au moins 80 % et duplication d'au plus 2,9 %. Sur le nouveau code : aucun problème, 100 % des points sensibles de sécurité revus, couverture d'au moins 80 % et duplication d'au plus 3 %.*

## Étape 4 : pipeline Bronze et Silver avec les bases

Architecture en médaillons :

- **Bronze** : réponses JSON brutes dans `data/bronze/` ;
- **Silver** : nettoyage et validation, stockage en Parquet, chargement dans PostgreSQL et Cassandra.

Le pipeline peut être répété à intervalle régulier et écrit des logs.

Un échec météo n'est pas bloquant. En cas d'échec Dott, les bases ne sont pas modifiées.

Lancer le pipeline en Python (bases dans Docker, mots de passe lus dans `.env`). Si les conteneurs de l'application tournent, les arrêter d'abord :

```powershell
docker compose --profile app stop api dashboard pipeline
docker compose up -d postgres cassandra
C:\venvs\um\Scripts\Activate.ps1
python -m data_pipeline.run                  # une collecte
python -m data_pipeline.run --interval 300   # une collecte toutes les 5 minutes
```

![Pipeline : véhicules chargés](docs/captures/pipeline-logs.png)

*Exécution d'une collecte avec `python -m data_pipeline.run` : le pipeline se termine avec 5029 véhicules chargés.*

## Étape 5 : couche Gold

Calcul des indicateurs, enregistrés en Parquet, avec leur historique.

PostgreSQL contient l'état courant et l'historique des indicateurs. Cassandra conserve les snapshots des véhicules, de la météo et des indicateurs.

![Dossiers des médaillons](docs/captures/medaillons-data.png)

*Dossier `data/` du projet : `bronze` (avec `vehicles` et `weather`), `silver` et `gold` (avec `kpis`).*

## Étape 6 : API FastAPI

API avec contrôle de santé, véhicules et indicateurs.

Endpoints : `/api/health`, `/api/vehicles`, `/api/vehicles/{bike_id}`, `/api/vehicle-types`, `/api/kpis`, `/api/kpis/history`, `/api/distributions`, `/api/weather`.

Documentation avec Docker Compose : http://localhost:8000/docs.

Lancer l'API en Python, dans un deuxième terminal :

```powershell
C:\venvs\um\Scripts\Activate.ps1
python -m uvicorn backend.main:app --port 8000
```

![API : Swagger](docs/captures/api-swagger.png)

*Documentation Swagger de l'API (`/docs`) : les endpoints sont classés en Santé, Véhicules, Indicateurs et Météo.*

![API : contrôle de santé](docs/captures/api-health.png)

*Contrôle de santé : l'API répond `ok` et la base de données est `up`.*

## Étape 7 : dashboard Streamlit

Tableau de bord avec indicateurs, carte, filtres, répartitions, évolution sur une période et actualisation manuelle ou automatique (60 s).

Lancer le dashboard en Python, dans un troisième terminal (API démarrée) :

```powershell
C:\venvs\um\Scripts\Activate.ps1
python -m streamlit run frontend/app.py
```

Dashboard : http://localhost:8501.

![Dashboard : vue globale](docs/captures/dashboard-global.png)

*Vue sans filtre : 5029 véhicules, les indicateurs, la date de dernière ingestion et la carte colorée selon le niveau de batterie.*

![Dashboard : filtre des batteries critiques](docs/captures/dashboard-batterie-critique.png)

*Filtre *Critiques uniquement* : la carte affiche 503 véhicules, le même nombre que l'indicateur des batteries sous 20 %.*

![Dashboard : répartitions et évolution](docs/captures/dashboard-historique.png)

*En haut, les répartitions par niveau de batterie, autonomie et statut. En bas, l'évolution de la batterie moyenne et du nombre de véhicules critiques.*

## Étape 8 : images Docker

Trois images : API, dashboard et pipeline. Base `python:3.11-slim`, utilisateur non root.

```powershell
Copy-Item .env.example .env   # première installation seulement, puis renseigner les mots de passe
docker compose up -d postgres cassandra
docker compose --profile app up -d --build
```

Dashboard : http://localhost:8501. API : http://localhost:8000/docs.

Vérifier les conteneurs et suivre le pipeline :

```powershell
docker compose --profile app ps
docker compose --profile app logs -f pipeline
```

La copie de `.env.example` ne sert qu'à la première installation : elle écrase un `.env` existant.

![Docker Compose : services démarrés](docs/captures/docker-compose-ps.png)

*Services démarrés avec Docker Compose : l'application (API, dashboard, pipeline), les bases PostgreSQL et Cassandra, Jenkins, SonarQube et sa base.*

## Étape 9 : publication sur Docker Hub

Jenkins construit les images et les publie, avec le commit court comme tag. Les chemins du rapport de couverture ont ensuite été corrigés.

- Profil : https://hub.docker.com/u/ervin23
- https://hub.docker.com/r/ervin23/urban-mobility-api
- https://hub.docker.com/r/ervin23/urban-mobility-dashboard
- https://hub.docker.com/r/ervin23/urban-mobility-pipeline

![Docker Hub : image API](docs/captures/dockerhub-api.png)

*Image de l'API publiée sur Docker Hub avec le tag `d92ac11`, égal au commit court.*

![Docker Hub : image dashboard](docs/captures/dockerhub-dashboard.png)

*Image du dashboard publiée avec le même tag `d92ac11`.*

![Docker Hub : image pipeline](docs/captures/dockerhub-pipeline.png)

*Image du pipeline publiée avec le même tag `d92ac11`.*

## Étape 10 : Kubernetes

Le cluster est celui de **Docker Desktop** (kubeadm), sur le PC.

Le cahier des charges prévoit un VPS ou un cloud : le cluster est resté local à cause du coût du cloud. Un déploiement distant avec Docker, sans Kubernetes, a été réalisé sur AWS (étape 14).

| Manifest                                      | Contenu                                     |
| --------------------------------------------- | ------------------------------------------- |
| [k8s/namespace.yaml](k8s/namespace.yaml)       | namespace `urban-mobility`                |
| [k8s/config.yaml](k8s/config.yaml)             | ConfigMap `app-config`                    |
| [k8s/postgres.yaml](k8s/postgres.yaml)         | Service et StatefulSet PostgreSQL           |
| [k8s/cassandra.yaml](k8s/cassandra.yaml)       | Service headless et StatefulSet Cassandra   |
| [k8s/api.yaml](k8s/api.yaml)                   | Service et Deployment de l'API              |
| [k8s/dashboard.yaml](k8s/dashboard.yaml)       | Service et Deployment du dashboard          |
| [k8s/pipeline.yaml](k8s/pipeline.yaml)         | volume et Deployment du pipeline            |
| [k8s/jenkins-rbac.yaml](k8s/jenkins-rbac.yaml) | compte, jeton et droits limités de Jenkins |

Procédure de première installation :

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

Le keyspace doit être créé avant le pipeline, sinon il serait créé avec RF=1.

| Composant         | Type                     | Exposition       |
| ----------------- | ------------------------ | ---------------- |
| API (2 réplicas) | Deployment               | ClusterIP 8000   |
| Dashboard         | Deployment               | NodePort 30501   |
| Pipeline          | Deployment avec volume   | aucune           |
| PostgreSQL        | StatefulSet avec volume  | ClusterIP 5432   |
| Cassandra         | StatefulSet, 3 réplicas | service headless |

```powershell
kubectl get pods,services,endpointslices,pvc -n urban-mobility
```

Sortie enregistrée (pods `Running`, 5 volumes `Bound`) : [docs/captures/kubernetes.txt](docs/captures/kubernetes.txt).

Consulter les logs :

```powershell
kubectl logs -n urban-mobility deployment/pipeline --tail=50
kubectl logs -n urban-mobility deployment/api --tail=50
```

![Kubernetes : pods, services et volumes](docs/captures/kubernetes-pods.png)

*État du namespace `urban-mobility` : 8 pods `Running`, les services, leurs adresses (endpoints) et 5 volumes `Bound`.*

![Dashboard sur Kubernetes](docs/captures/dashboard-kubernetes.png)

*Dashboard servi par Kubernetes sur `localhost:30501`, avec 5010 véhicules.*

### Retour arrière

Testé sur l'API :

```powershell
kubectl rollout history deployment/api -n urban-mobility
kubectl rollout undo deployment/api -n urban-mobility --to-revision=<numéro>
kubectl rollout status deployment/api -n urban-mobility
kubectl get deployment api -n urban-mobility -o wide
```

![Kubernetes : retour arrière de l'API](docs/captures/kubernetes-rollback.png)

*Retour arrière de l'API : après `rollout undo`, le déploiement utilise l'ancienne image `e098181`, avec 2 réplicas sur 2 disponibles.*

![Kubernetes : retour à la version actuelle](docs/captures/kubernetes-rollback-retour.png)

*Second `rollout undo` : l'API revient à l'image `d92ac11`, avec 2 réplicas sur 2 disponibles.*

La même procédure vaut pour `dashboard` et `pipeline`. Le retour arrière ne modifie pas Git : le prochain déploiement Jenkins réapplique le dernier commit. Pour un retour durable, annuler le commit avec `git revert`.

## Étape 11 : déploiement par Jenkins

Ajout des étapes de déploiement et de vérification.

| Étape Jenkins         | Rôle                                      |
| ---------------------- | ------------------------------------------ |
| Checkout               | récupère le code                         |
| Preparation            | environnement Python et dépendances       |
| Tests                  | pytest, couverture d'au moins 80 %         |
| Analyse SonarQube      | analyse du code                            |
| Quality Gate           | bloque en cas d'échec                     |
| Build Docker           | construit les 3 images                     |
| Publication Docker Hub | pousse les images                          |
| Deploiement            | applique les manifests avec le nouveau tag |
| Verification           | attend les rollouts et teste le dashboard  |

### Configuration requise dans Jenkins

Aucune valeur secrète n'est dans Git.

| Élément         | Type                            | Usage                                                             |
| ----------------- | ------------------------------- | ----------------------------------------------------------------- |
| `sonar-token`   | credential                      | token d'accès à SonarQube                                       |
| `dockerhub`     | credential identifiant et token | publication des images                                            |
| `kubeconfig`    | credential fichier secret       | déploiement, avec le compte limité de `k8s/jenkins-rbac.yaml` |
| `sonarqube`     | serveur SonarQube               | analyse et Quality Gate                                           |
| `sonar-scanner` | outil SonarQube Scanner         | analyse du code                                                   |

Le fichier `kubeconfig` utilise le jeton du Secret `jenkins-token`, le serveur `https://host.docker.internal:6443` et `tls-server-name: kubernetes.docker.internal`.

Build du commit `d92ac11` : **SUCCESS**, déclenché par un changement Git. 98 tests. Journal complet : [docs/captures/jenkins-build-d92ac11.txt](docs/captures/jenkins-build-d92ac11.txt).

![Jenkins : fin du pipeline](docs/captures/jenkins-fin-pipeline.png)

*Fin du journal d'un build : le test de santé du dashboard répond `ok` et le pipeline se termine par `SUCCESS`.*

![Jenkins : résumé du build 26](docs/captures/jenkins-etapes.png)

*Résumé du build `#26` : révision `d92ac117`, branche `dev`, lancé par un changement dans le dépôt, tests sans erreur.*

Choix propres à un usage local : Jenkins accède au moteur Docker de l'hôte par `/var/run/docker.sock` (contrôle étendu de la machine), et la validation du webhook SonarQube est désactivée.

## Étape 12 : supervision

Prometheus, kube-state-metrics et Grafana.

Le **dashboard métier** (Streamlit) montre la flotte de véhicules à un utilisateur. La **supervision technique** (Grafana) montre l'état de la plateforme à un exploitant.

```powershell
kubectl apply -f monitoring/kube-state-metrics.yaml -f monitoring/prometheus.yaml
$s = Read-Host "Mot de passe Grafana" -AsSecureString
$pw = [System.Net.NetworkCredential]::new("", $s).Password
kubectl create secret generic grafana-admin -n monitoring --from-literal=password="$pw"
Remove-Variable s, pw
kubectl apply -f monitoring/grafana.yaml
```

Prometheus : http://localhost:30090. Grafana : http://localhost:30300.

### Accès et lecture

**Prometheus** (http://localhost:30090) : la page `/targets` montre les sources collectées toutes les 15 secondes. `UP` signifie que la collecte fonctionne. La page `/alerts` montre l'état des règles : `inactive` (condition non remplie), `pending` (remplie depuis moins que la durée prévue), `firing` (alerte active).

| Cible                  | Mesures                                    |
| ---------------------- | ------------------------------------------ |
| `prometheus`         | Prometheus lui-même                       |
| `kube-state-metrics` | état des pods, réplicas et redémarrages |
| `kubelet-ressources` | CPU et mémoire                            |

**Grafana** (http://localhost:30300, utilisateur `admin`, mot de passe choisi à la création du secret `grafana-admin`) : tableau de bord *Urban Mobility - Supervision technique*.

Le tableau de bord est défini dans [monitoring/grafana.yaml](monitoring/grafana.yaml). Il affiche par défaut les 30 dernières minutes et s'actualise toutes les 15 secondes. Les quatre chiffres du haut donnent l'état actuel, les courbes montrent l'évolution.

| Panneau | Ce qui est mesuré | Comment le lire |
|---|---|---|
| Nœuds Cassandra prêts | réplicas prêts du StatefulSet `cassandra` | 3 attendus ; en dessous, un nœud manque |
| Pods prêts | somme des pods prêts dans `urban-mobility` | 8 en fonctionnement normal |
| Pods indisponibles | pods existants mais non prêts | 0 en fonctionnement normal |
| Alertes actives | alertes à l'état `firing` | 0 en fonctionnement normal ; une alerte `pending` n'est pas encore comptée |
| Disponibilité par pod | état de chaque pod dans le temps | 1 = prêt, 0 = non prêt |
| Réplicas disponibles par service | réplicas disponibles de `api`, `dashboard` et `pipeline` | 2 pour l'API, 1 pour les deux autres |
| CPU par pod | consommation en cœurs, moyennée sur 2 minutes | un pic durable signale une charge anormale |
| Mémoire par pod | mémoire utilisée par chaque pod | une hausse continue est à surveiller |
| Mémoire utilisée / limite | part de la limite mémoire consommée | l'alerte `MemoireElevee` se déclenche au-delà de 90 % pendant 5 minutes |
| Redémarrages des conteneurs | nombre cumulé de redémarrages | une hausse signale un conteneur instable |

Exemple, quand un nœud est retiré avec `kubectl scale statefulset cassandra -n urban-mobility --replicas=2` :

- « Nœuds Cassandra prêts » passe de 3 à 2 et « Pods prêts » de 8 à 7 ;
- « Pods indisponibles » peut rester à 0 : le pod retiré n'existe plus, il n'est donc pas compté comme non prêt ;
- si le nœud manque plus d'une minute, l'alerte `CassandraInjoignable` passe à `firing` et « Alertes actives » l'affiche ;
- après le retour à `--replicas=3`, les valeurs reviennent à 3 et 8 quand le nœud est prêt.

![Prometheus : 3 cibles UP](docs/captures/prometheus-targets.png)

*Les 3 cibles collectées par Prometheus sont `UP` : `kube-state-metrics`, `kubelet-ressources` et `prometheus`.*

![Grafana : supervision technique](docs/captures/grafana.png)

*Tableau de bord de supervision : 3 nœuds Cassandra prêts, 8 pods prêts, aucun pod indisponible ni alerte active au moment de la capture, puis les courbes de disponibilité, CPU et mémoire.*

| Alerte                   | Déclenchement                                       |
| ------------------------ | ---------------------------------------------------- |
| `PodIndisponible`      | un pod non prêt pendant 1 minute                    |
| `CassandraInjoignable` | moins de 3 nœuds prêts pendant 1 minute            |
| `MemoireElevee`        | plus de 90 % de la limite mémoire pendant 5 minutes |

Limites : aucune notification envoyée, et les métriques de requêtes et de latence de l'API ne sont pas collectées.

Vérifier la supervision :

```powershell
kubectl get pods,services -n monitoring
```

![Prometheus : alertes](docs/captures/prometheus-alertes.png)

*Les 3 règles d'alerte sont chargées et inactives : aucune condition d'alerte n'est remplie.*

## Étape 13 : Cassandra, réplication et cohérence

3 nœuds, RF = 3. Détail des commandes et interprétations : [docs/cassandra/README.md](docs/cassandra/README.md).

| Configuration | Valeur                                                               |
| ------------- | -------------------------------------------------------------------- |
| Déploiement  | StatefulSet `cassandra`, 3 réplicas, image `cassandra:5.0.9`    |
| Découverte   | Service headless `cassandra`, seed `cassandra-0`                 |
| Stockage      | un volume persistant de 2 Gi par pod                                 |
| Topologie     | `datacenter1`, `rack1` (`GossipingPropertyFileSnitch`)         |
| Keyspace      | `mobility`, `NetworkTopologyStrategy`, `datacenter1: 3` (RF=3) |
| Table de test | `mobility.consistency_test`                                        |

Le facteur de réplication (RF) est le nombre de copies de chaque donnée. Le niveau de cohérence est le nombre de réplicas qui doivent répondre : 1 pour ONE, 2 pour QUORUM, 3 pour ALL.

**Protocole** : écrire et lire à chaque niveau, sur le cluster sain puis après avoir arrêté un ou deux nœuds en réduisant le nombre de réplicas du StatefulSet (les volumes sont conservés).

| Scénario                | Nœuds     | ONE     | QUORUM  | ALL     | Sortie                                   |
| ------------------------ | ---------- | ------- | ------- | ------- | ---------------------------------------- |
| 1. Cluster sain          | 3 UN       | succès | succès | succès | [scenario1](docs/cassandra/scenario1.txt) |
| 2. Un nœud arrêté     | 2 UN, 1 DN | succès | succès | échec  | [scenario2](docs/cassandra/scenario2.txt) |
| 4. Deux nœuds arrêtés | 1 UN, 2 DN | succès | échec  | échec  | [scenario4](docs/cassandra/scenario4.txt) |

- **Scénario 3, retour du nœud** : les lignes écrites pendant la panne sont lues, `nodetool repair` réussit, puis la lecture ALL réussit ([sortie](docs/cassandra/scenario3.txt)).
- **Scénario 5, cohérence des lectures** : rattrapage automatique désactivé, aucune lecture ancienne observée ([sortie](docs/cassandra/scenario5.txt)).
- **Répartition d'une clé** : `nodetool getendpoints` montre que `s1-ONE` est sur les 3 nœuds.

Limite : les trois nœuds tournent sur une seule machine physique.

À lancer dans l'ordre. Attendre que les pods soient prêts après chaque `scale`. Les commandes `tee` remplacent les sorties déjà enregistrées dans `docs/cassandra/`.

Les captures ci-dessous viennent d'une seconde exécution, le 04/12 vers 23 h, sans réécrire les fichiers de sortie. Les fichiers `scenario*.txt` contiennent la première exécution : les dates et les adresses IP diffèrent.

Scénario 1 :

```powershell
kubectl exec -n urban-mobility cassandra-0 -- nodetool status
& "C:\Program Files\Git\bin\bash.exe" -c "bash database/consistency.sh 1 | tee docs/cassandra/scenario1.txt"
```

![Cassandra : scénario 1](docs/captures/cassandra-scenario1.png)

*Scénario 1 : les 3 nœuds sont `UN`. Écritures et lectures réussissent avec ONE, QUORUM et ALL.*

Scénario 2 :

```powershell
kubectl scale statefulset cassandra -n urban-mobility --replicas=2
& "C:\Program Files\Git\bin\bash.exe" -c "bash database/consistency.sh 2 | tee docs/cassandra/scenario2.txt"
```

![Cassandra : scénario 2](docs/captures/cassandra-scenario2.png)

*Scénario 2 : un nœud est `DN`. ONE et QUORUM réussissent, ALL échoue (3 réplicas requis, 2 disponibles).*

Scénario 3 :

```powershell
kubectl scale statefulset cassandra -n urban-mobility --replicas=3
kubectl exec -n urban-mobility cassandra-0 -- nodetool status
kubectl exec -n urban-mobility cassandra-2 -- cqlsh -e "CONSISTENCY ONE; SELECT * FROM mobility.consistency_test WHERE id IN ('s2-ONE','s2-QUORUM');"
kubectl exec -n urban-mobility cassandra-2 -- nodetool repair mobility consistency_test
kubectl exec -n urban-mobility cassandra-2 -- cqlsh -e "CONSISTENCY ALL; SELECT * FROM mobility.consistency_test WHERE id IN ('s2-ONE','s2-QUORUM');"
```

![Cassandra : scénario 3](docs/captures/cassandra-scenario3.png)

*Scénario 3 : le nœud est revenu (nouvelle adresse, même identifiant). Les lignes sont lues, la réparation réussit, puis la lecture ALL réussit.*

Scénario 4 :

```powershell
kubectl scale statefulset cassandra -n urban-mobility --replicas=1
& "C:\Program Files\Git\bin\bash.exe" -c "bash database/consistency.sh 4 | tee docs/cassandra/scenario4.txt"
```

![Cassandra : scénario 4](docs/captures/cassandra-scenario4.png)

*Scénario 4 : deux nœuds sont `DN`. Seul ONE réussit, QUORUM et ALL échouent faute de réplicas.*

Scénario 5 (ne pas oublier les deux `enablehandoff` à la fin) :

```powershell
kubectl scale statefulset cassandra -n urban-mobility --replicas=3
kubectl exec -n urban-mobility cassandra-0 -- nodetool disablehandoff
kubectl exec -n urban-mobility cassandra-1 -- nodetool disablehandoff
kubectl scale statefulset cassandra -n urban-mobility --replicas=2
kubectl exec -n urban-mobility cassandra-0 -- cqlsh -e "CONSISTENCY ONE; INSERT INTO mobility.consistency_test (id, written_at) VALUES ('s5-ONE', toTimestamp(now()));"
kubectl exec -n urban-mobility cassandra-0 -- cqlsh -e "CONSISTENCY QUORUM; INSERT INTO mobility.consistency_test (id, written_at) VALUES ('s5-QUORUM', toTimestamp(now()));"
kubectl scale statefulset cassandra -n urban-mobility --replicas=3
kubectl exec -n urban-mobility cassandra-2 -- cqlsh -e "CONSISTENCY ONE; SELECT * FROM mobility.consistency_test WHERE id IN ('s5-ONE','s5-QUORUM');"
kubectl exec -n urban-mobility cassandra-2 -- cqlsh -e "CONSISTENCY QUORUM; SELECT * FROM mobility.consistency_test WHERE id IN ('s5-ONE','s5-QUORUM');"
kubectl exec -n urban-mobility cassandra-2 -- cqlsh -e "CONSISTENCY ONE; SELECT * FROM mobility.consistency_test WHERE id IN ('s5-ONE','s5-QUORUM');"
kubectl exec -n urban-mobility cassandra-0 -- nodetool enablehandoff
kubectl exec -n urban-mobility cassandra-1 -- nodetool enablehandoff
```

![Cassandra : scénario 5](docs/captures/cassandra-scenario5.png)

*Scénario 5 : écritures avec un nœud arrêté et rattrapage désactivé, puis trois lectures après son retour. Les deux lignes sont renvoyées à chaque fois. La désactivation précède le début de la capture, qui montre la réactivation à la fin.*

Répartition d'une clé :

```powershell
kubectl exec -n urban-mobility cassandra-0 -- nodetool getendpoints mobility consistency_test s1-ONE
```

![Cassandra : répartition des réplicas](docs/captures/cassandra-replicas.png)

*`nodetool getendpoints` : la clé `s1-ONE` est stockée sur les 3 nœuds, ce qui correspond à RF = 3.*

## Étape 14 : déploiement sur AWS avec Docker par SSH

Déploiement du 05/12/2026 sur un serveur distant, **avec Docker Compose et sans Kubernetes**. Les images (tag `d92ac11`) viennent de Docker Hub et sont lancées à la main.

| Élément | Valeur                                             |
| --------- | -------------------------------------------------- |
| Service   | AWS EC2, région `eu-west-3` (Paris)             |
| Instance  | `um-aws`, `m7i-flex.large` (8 Go)              |
| Système  | Ubuntu 24.04 LTS, disque de 30 Gio                 |
| Accès    | SSH par clé (ED25519) ; HTTP et HTTPS non ouverts |
| Docker    | 29.1.3, Compose 2.40.3                             |

![AWS : instance EC2 en cours d'exécution](docs/captures/aws-instance.png)

*Console AWS : l'instance `um-aws` est en cours d'exécution. L'adresse IP publique change après chaque arrêt.*

Connexion depuis le PC (remplacer `IP` par l'adresse IPv4 publique) :

```powershell
ssh -i "$env:USERPROFILE\.ssh\um-aws.pem" ubuntu@IP
```

Installation, à faire une seule fois sur le serveur, puis se reconnecter :

```bash
sudo apt-get update
sudo apt-get install -y docker.io docker-compose-v2
sudo usermod -aG docker ubuntu
exit
```

Préparation du dossier à la première installation (le `.env` est généré sur le serveur, sans affichage des valeurs) :

```bash
mkdir -p ~/um-run && cd ~/um-run
curl -fsSLO https://raw.githubusercontent.com/ErvinGoby23/efrei-real-time-urban-mobility-starter/main/docker-compose.yml
printf 'APP_DB_PASSWORD=%s\nSONAR_DB_PASSWORD=%s\n' "$(openssl rand -hex 16)" "$(openssl rand -hex 16)" > .env
chmod 600 .env
```

La ligne `printf` remplace un fichier `.env` existant : ne pas la relancer ensuite.

Lancement et vérification :

```bash
cd ~/um-run
export IMAGE_TAG=d92ac11
docker compose --profile app pull postgres cassandra api dashboard pipeline
docker compose --profile app up -d --no-build postgres cassandra api dashboard pipeline
docker compose --profile app ps
curl http://localhost:8000/api/health
```

![AWS : services Docker et santé de l'API](docs/captures/aws-docker-ps.png)

*Sur le serveur : les 5 services sont démarrés, les images applicatives sont en `d92ac11`, les ports publiés sont liés à `127.0.0.1` et l'API répond que la base est `up`.*

![AWS : services toujours actifs après 2 heures](docs/captures/aws-services-2h.png)

*Nouvelle vérification avec `docker compose --profile app ps; curl http://localhost:8000/api/health` : les 5 services tournent depuis 2 heures et l'API répond que la base est `up`.*

Tunnel SSH depuis le PC (à laisser ouvert), puis http://localhost:8601 (dashboard) et http://localhost:8600/docs (API) :

```powershell
ssh -i "$env:USERPROFILE\.ssh\um-aws.pem" -L 8601:localhost:8501 -L 8600:localhost:8000 ubuntu@IP
```

![AWS : dashboard par tunnel SSH](docs/captures/aws-dashboard.png)

*Dashboard du serveur AWS ouvert depuis le PC par le tunnel SSH : 5102 véhicules, ingestion du 05/12/2026 à 11:41.*

Arrêt après utilisation, pour ne pas consommer de crédits :

```bash
docker compose --profile app stop
exit
```

Puis, dans la console AWS : **Arrêter l'instance**.

Limites : ce serveur n'exécute pas Kubernetes et Cassandra n'y a qu'un nœud. Le cluster Kubernetes et les trois nœuds Cassandra sont sur le PC (étapes 10 et 13). Jenkins ne déploie pas sur AWS.

## Étape 15 : fusion dans `main`

README du projet, fusion de la supervision et de la documentation dans `dev`, puis de la version finale dans `main`.

![Historique Git : branches et fusions](docs/captures/git-historique.png)

*Graphe `git log` : le travail passe pour l'essentiel par des branches `feature/*`, fusionnées dans `dev`, puis `dev` dans `main`.*

## Sécurité

Aucun mot de passe, token ou fichier `.env` réel n'est versionné ni intégré aux images.

## Redémarrer l'environnement (installation déjà faite)

```powershell
docker desktop start
docker compose up -d jenkins sonar-db sonarqube
kubectl config use-context docker-desktop
kubectl get pods -n urban-mobility
kubectl get pods -n monitoring
```

| Service                | Adresse                                            |
| ---------------------- | -------------------------------------------------- |
| Dashboard (Kubernetes) | http://localhost:30501                             |
| Prometheus             | http://localhost:30090 (`/targets`, `/alerts`) |
| Grafana                | http://localhost:30300 (utilisateur `admin`)     |
| Jenkins                | http://localhost:8080                              |
| SonarQube              | http://localhost:9000                              |

## Tout arrêter

```powershell
docker compose --profile app stop
docker desktop stop
```

Pour AWS : arrêter les services sur le serveur, puis l'instance dans la console (étape 14).

Ne pas utiliser `docker compose down -v` ou *Reset Kubernetes Cluster* : les données seraient effacées.
