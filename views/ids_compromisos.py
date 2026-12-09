"""Nuevos compromisos de deuda por acreedor multilateral (IDS)."""

from __future__ import annotations

import math

import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from core import ids_data as ids
from core.theme import (
    MULTILATERAL_COLORS,
    MULTILATERAL_LABELS,
    MULTILATERAL_ORDER,
    fmt_usd,
    kpi_row,
    page_header,
    show_chart,
    source_note,
)
from views import _common as ui

MAIN = [m for m in MULTILATERAL_ORDER if m != "Otros"]


def render() -> None:
    names = ids.countries()
    st.sidebar.markdown("### Filtros")
    countries = st.sidebar.multiselect(
        "Países", list(names), default=[c for c in ids.FONPLATA_COUNTRIES if c in names],
        format_func=names.get, key="com_paises", max_selections=9,
    )
    page_header(
        "Compromisos multilaterales",
        "Nuevos préstamos comprometidos por cada multilateral con el sector público (deuda PPG), en millones de USD.",
        eyebrow="International Debt Statistics",
    )
    if not countries:
        st.info("Seleccione al menos un país.")
        return

    raw = ids.commitments(countries)
    last = ids.last_observed_year()
    raw = raw[(raw["year"] <= last) & (raw["counterpart_code"] != "WLD") & (raw["counterpart"] != "IMF")]
    if raw.empty:
        st.info("No hay compromisos registrados para esta selección.")
        return
    y0, y1 = ui.year_slider("com_anios", raw["year"], default_start=2005)
    raw = raw[raw["year"].between(y0, y1)]
    raw = raw.assign(group=raw["counterpart"].where(raw["counterpart"].isin(MAIN), "Otros"))
    df = raw.groupby(["country_code", "year", "group"], as_index=False)["value"].sum()

    # KPIs: total del período por los principales acreedores
    period = df.groupby("group")["value"].sum()
    kpi_row(
        [{"label": f"Total {y0}–{y1}", "value": fmt_usd(period.sum()), "sub": f"{len(countries)} países"}]
        + [
            {"label": MULTILATERAL_LABELS[g], "value": fmt_usd(period.get(g, 0.0)),
             "sub": f"{period.get(g, 0.0) / period.sum() * 100:,.1f}% del total".replace(".", ",") if period.sum() else ""}
            for g in ["IDB", "WB-IBRD", "CAF", "FONPLATA"]
        ]
    )

    order = [g for g in MULTILATERAL_ORDER if g in set(df["group"])]
    ncols = 2 if len(countries) > 1 else 1
    nrows = math.ceil(len(countries) / ncols)
    fig = make_subplots(
        rows=nrows, cols=ncols, shared_xaxes=True,
        subplot_titles=[names[c] for c in countries], vertical_spacing=0.12 if nrows > 1 else 0.08,
        horizontal_spacing=0.06,
    )
    for i, cc in enumerate(countries):
        r, c = i // ncols + 1, i % ncols + 1
        for g in order:
            sub = df[(df["country_code"] == cc) & (df["group"] == g)]
            if sub.empty:
                continue
            fig.add_trace(
                go.Bar(
                    x=sub["year"], y=sub["value"] / 1e6, name=MULTILATERAL_LABELS.get(g, g),
                    marker_color=MULTILATERAL_COLORS[g], legendgroup=g, legendrank=MULTILATERAL_ORDER.index(g), showlegend=g not in {t.legendgroup for t in fig.data},
                    hovertemplate=f"<b>{MULTILATERAL_LABELS.get(g, g)}</b><br>%{{x}}: US$ %{{y:,.1f}} M<extra>{names[cc]}</extra>",
                ),
                row=r, col=c,
            )
    fig.update_layout(barmode="stack", legend=dict(y=1.0 + 0.07 / nrows, yanchor="bottom", traceorder="normal"), margin=dict(t=70))
    fig.update_yaxes(title_text="Millones de USD", col=1)
    fig.update_annotations(font=dict(size=13))
    show_chart(fig, height=300 * nrows + 80)

    table = raw.pivot_table(index=["country", "year"], columns="counterpart", values="value", aggfunc="sum") / 1e6
    table = table.rename(columns=lambda c: MULTILATERAL_LABELS.get(c, c)).round(1).reset_index().rename(
        columns={"country": "País", "year": "Año"}
    )
    ui.data_table(table, ("compromisos", *countries))
    source_note(ui.vintage_note(countries[0]) + " “Otros” agrupa BEI, Fondo OPEP, FIDA, NDB, BPI, IIB y MIGA.")
