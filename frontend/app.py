from typing import Any

import streamlit as st

from frontend import api_client, filters, views

REFRESH = "60s"


# Charge les données de l'API et affiche le tableau de bord.
def render(vehicle_filters: dict[str, Any], period: dict[str, str]) -> None:
    try:
        views.show_kpis(api_client.get("/api/kpis"))
        views.show_vehicles(api_client.get("/api/vehicles", vehicle_filters))
        st.header("Répartitions (ensemble de la flotte)")
        views.show_distributions(api_client.get("/api/distributions"))
        st.header("Évolution sur la période")
        views.show_history(api_client.get("/api/kpis/history", period))
    except api_client.ApiError as error:
        st.error(str(error))


# Construit la page, avec actualisation manuelle ou automatique.
def main() -> None:
    st.set_page_config(page_title="Mobilité urbaine", layout="wide")
    st.title("Mobilité urbaine à Paris")
    vehicle_filters, period = filters.sidebar()
    st.button("Actualiser")
    automatic = st.toggle("Actualisation automatique (60 s)", value=True)
    st.fragment(run_every=REFRESH if automatic else None)(render)(vehicle_filters, period)


if __name__ == "__main__":
    main()