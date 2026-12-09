"""Condiciones financieras de los nuevos compromisos (IDS)."""

from __future__ import annotations

import math

import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from core import ids_data as ids
from core.theme import MULTILATERAL_COLORS, MULTILATERAL_LABELS, page_header, show_chart, source_note
from views import _common as ui

CREDITOR_CHOICES = ["World", "IDB", "WB-IBRD", "CAF", "FONPLATA", "BCIE", "WB-IDA", "CDB"]
CODE_BY_NAME = {"World": "WLD", "IDB": "909", "WB-IBRD": "901", "CAF": "920", "FONPLATA": "898",
                "BCIE": "910", "WB-IDA": "905", "CDB": "906"}


def render() -> None:
    names = ids.countries()
    st.sidebar.markdown("### Filtros")
    indicator = st.sidebar.selectbox(
        "Condición", list(ids.CONDITIONS), format_func=lambda c: ids.CONDITIONS[c][0], key="cond_ind"
    )
    countries = st.sidebar.multiselect(
        "Países", list(names), default=[c for c in ids.FONPLATA_COUNTRIES if c in names],
        format_func=names.get, key="cond_paises", max_selections=9,
    )
    creditors = st.sidebar.multiselect(
        "Acreedores", CREDITOR_CHOICES, default=["World", "IDB", "WB-IBRD", "CAF", "FONPLATA"],
        format_func=lambda c: MULTILATERAL_LABELS.get(c, c), key="cond_acreedores",
    )
    label, unit = ids.CONDITIONS[indicator]
    page_header(
        "Plazos y tasas",
        f"{label} ({unit}) de los nuevos compromisos de deuda pública y con garantía pública, por acreedor. "
        "Los años sin nuevos préstamos de un acreedor quedan en blanco.",
        eyebrow="International Debt Statistics",
    )
    if not countries or not creditors:
        st.info("Seleccione al menos un país y un acreedor.")
        return

    df = ids.conditions(countries, indicator, [CODE_BY_NAME[c] for c in creditors])
    last = ids.last_observed_year()
    df = df[df["year"] <= last]
    if df.empty:
        st.info("No hay datos para esta selección.")
        return
    y0, y1 = ui.year_slider("cond_anios", df["year"], default_start=2000)
    df = df[df["year"].between(y0, y1)]

    ncols = 2 if len(countries) > 1 else 1
    nrows = math.ceil(len(countries) / ncols)
    fig = make_subplots(
        rows=nrows, cols=ncols, shared_xaxes=True, shared_yaxes=True,
        subplot_titles=[names[c] for c in countries], vertical_spacing=0.12 if nrows > 1 else 0.08,
        horizontal_spacing=0.05,
    )
    for i, cc in enumerate(countries):
        r, c = i // ncols + 1, i % ncols + 1
        for cred in creditors:
            sub = df[(df["country_code"] == cc) & (df["counterpart"] == cred)].sort_values("year")
            if sub.empty:
                continue
            is_ref = cred == "World"
            # Serie completa de años para mostrar huecos (sin nuevos compromisos)
            full = sub.set_index("year")["value"].reindex(range(y0, y1 + 1))
            fig.add_trace(
                go.Scatter(
                    x=full.index, y=full.values, mode="lines+markers", connectgaps=False,
                    name=MULTILATERAL_LABELS.get(cred, cred), legendgroup=cred, showlegend=i == 0,
                    line=dict(color=MULTILATERAL_COLORS.get(cred, "#888"), width=2 if not is_ref else 1.5,
                              dash="solid"),
                    marker=dict(size=6 if not is_ref else 5, line=dict(width=0)),
                    opacity=0.85 if is_ref else 1,
                    hovertemplate=f"<b>{MULTILATERAL_LABELS.get(cred, cred)}</b><br>%{{x}}: %{{y:,.2f}} {unit}<extra>{names[cc]}</extra>",
                ),
                row=r, col=c,
            )
    fig.update_yaxes(title_text=unit, col=1)
    fig.update_yaxes(showgrid=True, gridcolor="#e7e7e7")
    fig.update_annotations(font=dict(size=13))
    fig.update_layout(legend=dict(y=1.0 + 0.07 / nrows, yanchor="bottom"), margin=dict(t=70))
    show_chart(fig, height=300 * nrows + 80)

    table = df.pivot_table(index=["country", "year"], columns="counterpart", values="value").round(2)
    table = table.rename(columns=lambda c: MULTILATERAL_LABELS.get(c, c)).reset_index().rename(
        columns={"country": "País", "year": "Año"}
    )
    ui.data_table(table, ("plazos_tasas", indicator))
    source_note(ui.vintage_note(countries[0]) + " “Todos los acreedores” sirve de referencia.")
