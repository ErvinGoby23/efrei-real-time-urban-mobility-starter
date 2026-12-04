# Tests et qualité logicielle

Vous devez développer les éléments suivants :
- tests unitaires des transformations et règles métier ;
- tests du backend FastAPI ;
- tests des composants frontend ;
- tests des cas d'erreur et des données invalides ;
- configuration SonarQube.

Seuils attendus dans le projet :
- couverture de code : au moins 80 % ;
- duplication : strictement inférieure à 3 %.

Le périmètre analysé et les exclusions doivent être explicités dans la configuration SonarQube. Les seuils doivent être contrôlés par le Quality Gate.

## Périmètre de couverture

La couverture porte sur `data_pipeline`, `backend`, `frontend` et `starter`.

`starter/main.py` est exclu de la couverture SonarQube (`sonar.coverage.exclusions`) : c'est le script de démonstration du starter kit, remplacé par le pipeline `data_pipeline`. Il reste analysé pour la qualité du code.
