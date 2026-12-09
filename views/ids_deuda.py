"""Deuda externa por tipo de acreedor (IDS): barras apiladas en monto y en %."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from core import ids_data as ids
from core.theme import page_header, shade_projection, show_chart, source_note
from views import _common as ui

CREDITOR_ORDER = list(ids.CREDITORS.values()) + [ids.IMF_LABEL]


def render() -> None:
    country = ui.country_select("deuda_pais")
    measure = ui.measure_select("deuda_medida")
    debtor = ui.debtor_select("deuda_deudor")
    unit = ui.unit_select("deuda_unidad")
    include_imf = st.sidebar.checkbox(
        "Incluir FMI",
        value=True,
        key="deuda_fmi",
        disabled=debtor != "PPG",
        help="El crédito del FMI no forma parte de la deuda PPG; se muestra como categoría aparte.",
    )
    show_proj = st.sidebar.checkbox(
        "Mostrar proyecciones", value=False, key="deuda_proy", disabled=measure not in ids.PROJECTED_MEASURES,
        help="IDS proyecta el servicio de la deuda ya contratada a la fecha de corte.",
    )

    names = ids.countries()
    last_year = ids.last_observed_year(country)
    page_header(
        "Deuda externa",
        f"{ids.MEASURES[measure]} · {ids.DEBTORS[debtor]['label']}, por tipo de acreedor. "
        "Las categorías son excluyentes y suman el total del sector deudor.",
    )

    df = ids.debt_by_creditor(country, measure, debtor, include_imf and debtor == "PPG")
    if df.empty:
        st.info("No hay datos para esta combinación de país, indicador y sector deudor.")
        return
    max_year = int(df["year"].max()) if show_proj and measure in ids.PROJECTED_MEASURES else last_year
    df = df[df["year"] <= max_year]
    y0, y1 = ui.year_slider("deuda_anios", df["year"], default_start=0)
    df = df[df["year"].between(y0, y1)]
    df = ui.apply_unit(df, country, unit)
    order = [c for c in CREDITOR_ORDER if c in set(df["creditor"])]

    st.subheader(f"Gráficos para {names[country]}")

    fig = px.bar(
        df, x="year", y="plot_value", color="creditor",
        category_orders={"creditor": order}, color_discrete_map=ids.CREDITOR_COLORS,
        labels={"year": "", "plot_value": ui.unit_axis_title(unit), "creditor": ""},
        title=ui.unit_axis_title(unit),
    )
    fig.update_traces(hovertemplate="<b>%{fullData.name}</b><br>Año %{x}: " + ui.unit_hover(unit) + "<extra></extra>")
    fig.update_layout(barmode="relative")
    if show_proj:
        shade_projection(fig, last_year + 1, max_year)
    show_chart(fig, key="deuda_abs", height=440)

    if measure in {"NFL", "NTR"}:
        st.caption("La composición porcentual no se calcula para flujos netos, que pueden ser negativos.")
    else:
        share = df.copy()
        total = share.groupby("year")["value"].transform("sum")
        share = share[total != 0]
        share["proporcion"] = share["value"] / total[total != 0]
        fig = px.bar(
            share, x="year", y="proporcion", color="creditor",
            category_orders={"creditor": order}, color_discrete_map=ids.CREDITOR_COLORS,
            labels={"year": "", "proporcion": "Proporción", "creditor": ""},
            title="%",
        )
        fig.update_traces(hovertemplate="<b>%{fullData.name}</b><br>Año %{x}: %{y:.1%}<extra></extra>")
        fig.update_layout(barmode="stack", showlegend=False, yaxis_tickformat=".0%")
        if show_proj:
            shade_projection(fig, last_year + 1, max_year)
        show_chart(fig, key="deuda_pct", height=400)

    out = df.pivot_table(index="year", columns="creditor", values="value", aggfunc="sum").reindex(columns=order)
    out["Total"] = out.sum(axis=1)
    ui.data_table(
        (out / 1e6).round(1).reset_index().rename(columns={"year": "Año"}),
        ("deuda_externa", country, measure, debtor, "millones_usd"),
        label="Datos (millones de USD)",
    )
    source_note(ui.vintage_note(country))
