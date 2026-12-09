"""Tablero Sectorial MDBs: deuda externa (IDS) y aprobaciones (IATI)."""

import streamlit as st

st.set_page_config(
    page_title="Sectorial MDBs",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

from core.nav import PAGES  # noqa: E402
from core.theme import inject_css  # noqa: E402  (tras set_page_config)
from views import (  # noqa: E402
    datos,
    ids_compromisos,
    ids_condiciones,
    ids_deuda,
    ids_multilaterales,
    iati_financiamiento,
    iati_sectores,
    inicio,
)

inject_css()

pages = {
    "": [st.Page(inicio.render, title="Inicio", icon=":material/home:", url_path="inicio", default=True)],
    "Deuda externa · IDS": [
        st.Page(ids_deuda.render, title="Deuda por acreedor", icon=":material/account_balance:", url_path="deuda"),
        st.Page(ids_multilaterales.render, title="Multilaterales", icon=":material/hub:", url_path="multilaterales"),
        st.Page(ids_condiciones.render, title="Plazos y tasas", icon=":material/percent:", url_path="plazos-tasas"),
        st.Page(ids_compromisos.render, title="Compromisos", icon=":material/handshake:", url_path="compromisos"),
    ],
    "Aprobaciones · IATI": [
        st.Page(iati_financiamiento.render, title="Financiamiento", icon=":material/payments:", url_path="financiamiento"),
        st.Page(iati_sectores.render, title="Sectores", icon=":material/category:", url_path="sectores"),
    ],
    "Datos": [
        st.Page(datos.render, title="Bases y descargas", icon=":material/database:", url_path="datos"),
    ],
}

PAGES.update({p.url_path: p for group in pages.values() for p in group})
st.navigation(pages, position="sidebar").run()
