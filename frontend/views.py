from typing import Any

import pandas as pd
import pydeck as pdk
import streamlit as st

# Libellé affiché, champ de l'API et unité.
INDICATORS = [
    ("Véhicules", "total_vehicles", ""),
    ("Disponibles", "available_vehicles", ""),
    ("Critiques (< 20 %)", "critical_vehicles", ""),
    ("Désactivés", "disabled_vehicles", ""),
    ("Réservés", "reserved_vehicles", ""),
    ("Batterie moyenne", "avg_battery_percent", " %"),
    ("Autonomie moyenne", "avg_range_km", " km"),
]

# Couleur sur la carte selon le niveau de batterie.
COLORS = {
    "critical": [220, 38, 38],
    "low": [245, 158, 11],
    "ok": [22, 163, 74],
    "unknown": [128, 128, 128],
}
LEVELS = {"critical": "Critique", "low": "Faible", "ok": "Correct", "unknown": "Inconnu"}
STATUSES = {"available": "Disponible", "reserved": "Réservé",
            "disabled": "Désactivé", "unknown": "Inconnu"}


# Met en forme une valeur, même quand elle est inconnue.
def format_value(value: float | None, unit: str) -> str:
    return "n/d" if value is None else f"{value}{unit}"


# Affiche les indicateurs et la date de dernière ingestion.
def show_kpis(kpis: dict[str, Any]) -> None:
    moment = pd.Timestamp(kpis["snapshot_at"]).tz_convert("Europe/Paris")
    st.caption(f"Dernière ingestion : {moment:%d/%m/%Y %H:%M:%S} (heure de Paris)")
    columns = st.columns(4)
    for index, (label, field, unit) in enumerate(INDICATORS):
        columns[index % 4].metric(label, format_value(kpis[field], unit))


# Dessine un diagramme en barres, ou un message s'il n'y a rien.
def bar_chart(title: str, rows: list[dict[str, Any]], x: str) -> None:
    st.subheader(title)
    if rows:
        st.bar_chart(pd.DataFrame(rows), x=x, y="count", y_label="Véhicules")
    else:
        st.info("Aucune donnée")


# Affiche les trois répartitions de la flotte.
def show_distributions(data: dict[str, list[dict[str, Any]]]) -> None:
    levels = [{**row, "label": LEVELS[row["label"]]} for row in data["battery_levels"]]
    statuses = [{**row, "label": STATUSES[row["label"]]} for row in data["statuses"]]
    left, middle, right = st.columns(3)
    with left:
        bar_chart("Niveaux de batterie", levels, "label")
    with middle:
        bar_chart("Autonomies (tranches de 10 km)", data["ranges"], "from_km")
    with right:
        bar_chart("Statuts", statuses, "label")


# Affiche l'évolution de la batterie moyenne et des véhicules critiques.
def show_history(rows: list[dict[str, Any]]) -> None:
    if not rows:
        st.info("Aucun historique sur cette période")
        return
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["snapshot_at"], utc=True, format="ISO8601")
    df["date"] = df["date"].dt.tz_convert("Europe/Paris")
    left, right = st.columns(2)
    left.subheader("Batterie moyenne (%)")
    left.line_chart(df, x="date", y="avg_battery_percent", y_label="%")
    right.subheader("Véhicules critiques")
    right.line_chart(df, x="date", y="critical_vehicles", y_label="Véhicules")


# Construit la carte des véhicules, colorés selon la batterie.
def vehicle_map(vehicles: list[dict[str, Any]]) -> pdk.Deck:
    points = [{**item, "color": COLORS[item["battery_level"]]} for item in vehicles]
    layer = pdk.Layer(
        "ScatterplotLayer", points, id="vehicles", get_position="[lon, lat]",
        get_fill_color="color", get_radius=25, radius_min_pixels=3, pickable=True,
    )
    view = pdk.ViewState(latitude=48.8566, longitude=2.3522, zoom=11)
    return pdk.Deck(layers=[layer], initial_view_state=view, map_style=None,
                    tooltip={"text": "Batterie : {battery_percent} %"})


# Affiche la fiche du véhicule cliqué.
def show_detail(vehicle: dict[str, Any]) -> None:
    st.subheader(f"Véhicule {vehicle['bike_id']}")
    fields = {
        "Type": vehicle["vehicle_type_id"],
        "Batterie": format_value(vehicle["battery_percent"], " %"),
        "Niveau": LEVELS[vehicle["battery_level"]],
        "Autonomie": format_value(vehicle["range_km"], " km"),
        "Disponible": "oui" if vehicle["is_available"] else "non",
        "Désactivé": "oui" if vehicle["is_disabled"] else "non",
        "Réservé": "oui" if vehicle["is_reserved"] else "non",
        "Dernière remontée": vehicle["last_reported"] or "n/d",
    }
    st.table(pd.DataFrame({"Valeur": fields.values()}, index=list(fields)))


# Affiche la carte, la fiche au clic et la liste des véhicules filtrés.
def show_vehicles(vehicles: list[dict[str, Any]]) -> None:
    st.subheader(f"Carte : {len(vehicles)} véhicules")
    st.caption("Rouge : moins de 20 % · Orange : 20 à moins de 40 % · "
               "Vert : 40 % et plus · Gris : inconnu")
    if not vehicles:
        st.info("Aucun véhicule ne correspond aux filtres")
        return
    event = st.pydeck_chart(vehicle_map(vehicles), on_select="rerun",
                            selection_mode="single-object", key="map")
    selected = event.selection.objects.get("vehicles") if event else None
    shown = {item["bike_id"] for item in vehicles}
    if selected and selected[0]["bike_id"] in shown:
        show_detail(selected[0])
    else:
        st.caption("Clique sur un véhicule pour voir sa fiche.")
    with st.expander("Liste des véhicules filtrés"):
        st.dataframe(pd.DataFrame(vehicles), hide_index=True)