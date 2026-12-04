import os
from typing import Any

import requests

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")


# Erreur affichable quand l'API ne répond pas correctement.
class ApiError(Exception):
    pass


# Appelle un endpoint de l'API et renvoie le JSON reçu.
def get(path: str, params: dict[str, Any] | None = None) -> Any:
    try:
        response = requests.get(API_URL + path, params=params, timeout=10)
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError) as error:
        raise ApiError(f"API indisponible ({path})") from error