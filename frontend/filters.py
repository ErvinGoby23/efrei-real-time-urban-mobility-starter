from datetime import date, timedelta
from typing import Any
import pandas as pd
import streamlit as st
from frontend import api_client

MAX_RANGE = 150
AVAILABILITY = {"Tous": None, "Disponibles": True, "Indisponibles": False}


# Traduit les choix de l'utilisateur en paramètres de l'API.
def vehicle_params(
    critical_only: bool, threshold: int, ranges: tuple[int, int],
    availability: str, vehicle_type: str,
) -> dict[str, Any]:
    params: dict[str, Any] = {}
    if critical_only:
        params["battery_below"] = 20
    elif threshold < 100:
        params["battery_below"] = threshold
    if ranges[0] > 0:
        params["range_min"] = ranges[0]
    if ranges[1] < MAX_RANGE:
        params["range_max"] = ranges[1]
    if AVAILABILITY[availability] is not None:
        params["available"] = AVAILABILITY[availability]
    if vehicle_type != "Tous":
        params["vehicle_type"] = vehicle_type
    return params


# Convertit les dates choisies (heure de Paris) en période pour l'API.
def period_params(days: tuple[date, ...]) -> dict[str, str]:
    start, end = days[0], days[-1] + timedelta(days=1)
    return {
        "start": pd.Timestamp(start, tz="Europe/Paris").isoformat(),
        "end": pd.Timestamp(end, tz="Europe/Paris").isoformat(),
    }


# Affiche les filtres dans la barre latérale.
def sidebar() -> tuple[dict[str, Any], dict[str, str]]:
    box = st.sidebar
    box.header("Filtres")
    critical_only = box.toggle("Critiques uniquement (< 20 %)")
    threshold = box.slider("Batterie inférieure à (%)", 1, 100, 100,
                           disabled=critical_only, help="100 : aucun filtre")
    ranges = box.slider("Autonomie (km)", 0, MAX_RANGE, (0, MAX_RANGE))
    availability = box.selectbox("Disponibilité", list(AVAILABILITY))
    try:
        types = api_client.get("/api/vehicle-types")
    except api_client.ApiError:
        types = []
    vehicle_type = box.selectbox("Type de véhicule", ["Tous", *types])
    today = date.today()
    days = box.date_input("Période de l'historique", (today - timedelta(days=7), today))
    vehicles = vehicle_params(critical_only, threshold, ranges, availability, vehicle_type)
    return vehicles, period_params(days or (today,))