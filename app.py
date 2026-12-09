"""Tablero Sectorial MDBs: deuda externa (IDS) y aprobaciones (IATI)."""

import streamlit as st

st.set_page_config(page_title="Sectorial MDBs", layout="wide", initial_sidebar_state="expanded")

from core.theme import inject_css  # noqa: E402  (tras set_page_config)
from views import (  # noqa: E402
    datos,
    ids_compromisos,
    ids_condiciones,
    ids_deuda,
    ids_multilaterales,
    iati_financiamiento,
    iati_sectores,
)

inject_css()

pages = {
    "IDS": [
        st.Page(ids_deuda.render, title="Deuda externa", url_path="deuda", default=True),
        st.Page(ids_multilaterales.render, title="Multilaterales", url_path="multilaterales"),
        st.Page(ids_condiciones.render, title="Plazos y Tasas", url_path="plazos-tasas"),
        st.Page(ids_compromisos.render, title="Comprometido", url_path="compromisos"),
    ],
    "IATI": [
        st.Page(iati_financiamiento.render, title="Financiamiento para el desarrollo", url_path="financiamiento"),
        st.Page(iati_sectores.render, title="Sectores", url_path="sectores"),
    ],
    "Datos": [
        st.Page(datos.render, title="Bases de datos", url_path="datos"),
    ],
}

st.navigation(pages, position="sidebar").run()
