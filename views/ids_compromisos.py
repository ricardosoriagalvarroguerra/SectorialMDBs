"""Nuevos compromisos de deuda por acreedor multilateral (IDS)."""

from __future__ import annotations

import html

import plotly.express as px
import streamlit as st

from core import ids_data as ids
from core.downloads import build_csv_filename, download_csv_button
from core.theme import MULTILATERAL_COLORS, MULTILATERAL_ORDER, page_header, show_chart, source_note
from views import _common as ui

GRID_COUNTRIES = ["ARG", "BOL", "BRA", "PRY"]


def _legend(order: list[str]) -> None:
    items = "".join(
        f'<span style="display:inline-flex;align-items:center;margin-right:16px;font-size:.85rem;color:#5f6368">'
        f'<span style="width:11px;height:11px;background:{MULTILATERAL_COLORS.get(m, "#999")};'
        f'display:inline-block;margin-right:6px"></span>{html.escape(m)}</span>'
        for m in order
    )
    st.markdown(f"<div style='margin:.2rem 0 .6rem 0'>{items}</div>", unsafe_allow_html=True)


def render() -> None:
    page_header(
        "Comprometido",
        "Nuevos préstamos comprometidos por cada acreedor multilateral con el sector público (deuda PPG).",
    )
    raw = ids.commitments(GRID_COUNTRIES)
    raw = raw[
        (raw["year"] <= ids.last_observed_year())
        & (raw["counterpart_code"] != "WLD")
        & (raw["counterpart"] != "IMF")
        & (raw["value"] > 0)
    ]
    if raw.empty:
        st.info("No hay compromisos registrados.")
        return
    y0, y1 = ui.year_slider("com_anios", raw["year"], default_start=0)
    df = raw[raw["year"].between(y0, y1)].copy()
    df["valor_millones"] = df["value"] / 1e6
    present = set(df["counterpart"])
    order = [m for m in MULTILATERAL_ORDER if m in present] + sorted(present - set(MULTILATERAL_ORDER))
    _legend(order)

    names = ids.countries()
    cols = st.columns(2) + st.columns(2)
    for col, cc in zip(cols, GRID_COUNTRIES):
        with col:
            st.markdown(f"<h3 style='text-align:center'>{names.get(cc, cc)}</h3>", unsafe_allow_html=True)
            sub = df[df["country_code"] == cc]
            if sub.empty:
                st.info("Sin compromisos en el período.")
                continue
            fig = px.bar(
                sub, x="year", y="valor_millones", color="counterpart",
                category_orders={"counterpart": order}, color_discrete_map=MULTILATERAL_COLORS,
                labels={"year": "", "valor_millones": "Millones de USD", "counterpart": ""},
                title="Millones USD",
            )
            fig.update_traces(hovertemplate="<b>%{fullData.name}</b><br>Año %{x}: US$ %{y:,.1f} M<extra></extra>")
            fig.update_xaxes(tickangle=45)
            fig.update_layout(showlegend=False, barmode="stack")
            show_chart(fig, key=f"com_{cc}", height=320)
            download_csv_button(
                sub[["year", "counterpart", "value", "valor_millones"]].rename(
                    columns={"year": "Anio", "counterpart": "Multilateral", "value": "valor_usd",
                             "valor_millones": "valor_millones_usd"}
                ),
                build_csv_filename("comprometido", cc),
                key=f"dl_com_{cc}",
            )
    source_note(ui.vintage_note("ARG"))
