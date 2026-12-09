"""Plazos y tasas de los nuevos compromisos con un multilateral (IDS)."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from core import ids_data as ids
from core.downloads import build_csv_filename, download_csv_button
from core.theme import MULTILATERAL_ORDER, page_header, show_chart, source_note
from views import _common as ui

BAR_COLOR = "#fca311"  # color original de esta página
GRID_COUNTRIES = ["ARG", "BOL", "BRA", "PRY"]
COUNTERPART_CODES = {
    "IDB": "909", "WB-IBRD": "901", "WB-IDA": "905", "WB-MIGA": "902", "CAF": "920", "FONPLATA": "898",
    "BCIE": "910", "CDB": "906", "EIB": "919", "IFAD": "988", "IIB": "904", "OPEC": "951", "NDB": "887",
    "BIS": "911",
}


def render() -> None:
    choices = [m for m in MULTILATERAL_ORDER if m in COUNTERPART_CODES]
    multilateral = st.sidebar.selectbox(
        "Multilateral", choices, index=choices.index("FONPLATA"), key="cond_multilateral"
    )
    indicator = st.sidebar.selectbox(
        "Indicador", list(ids.CONDITIONS), format_func=lambda c: ids.CONDITIONS[c][0], key="cond_ind"
    )
    label, unit = ids.CONDITIONS[indicator]
    page_header(
        "Plazos y Tasas",
        f"{label} ({unit}) de los nuevos compromisos de deuda pública con {multilateral}. "
        "Los años sin nuevos préstamos de ese acreedor no tienen barra.",
    )

    df = ids.conditions(GRID_COUNTRIES, indicator, [COUNTERPART_CODES[multilateral]])
    df = df[df["year"] <= ids.last_observed_year()]
    if df.empty:
        st.info(f"No hay compromisos de {multilateral} con estos países.")
        return
    y0, y1 = ui.year_slider("cond_anios", df["year"], default_start=0)
    df = df[df["year"].between(y0, y1)]

    names = ids.countries()
    cols = st.columns(2) + st.columns(2)
    for col, cc in zip(cols, GRID_COUNTRIES):
        with col:
            st.markdown(f"<h3 style='text-align:center'>{names.get(cc, cc)}</h3>", unsafe_allow_html=True)
            sub = df[df["country_code"] == cc].sort_values("year")
            if sub.empty:
                st.info(f"Sin compromisos de {multilateral} en el período.")
                continue
            fig = px.bar(
                sub, x="year", y="value", color_discrete_sequence=[BAR_COLOR],
                labels={"year": "", "value": unit},
            )
            fig.update_traces(hovertemplate="Año %{x}: %{y:,.2f} " + unit + "<extra></extra>")
            fig.update_xaxes(tickangle=45)
            fig.update_layout(margin=dict(t=10))
            show_chart(fig, key=f"cond_{cc}", height=300)
            download_csv_button(
                sub[["year", "value"]].rename(columns={"year": "Anio", "value": "valor"}),
                build_csv_filename("plazos_tasas", multilateral, cc, indicator),
                key=f"dl_cond_{cc}",
            )
    source_note(ui.vintage_note("ARG"))
