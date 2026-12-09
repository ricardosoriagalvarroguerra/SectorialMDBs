"""Deuda con cada acreedor multilateral (IDS): barras apiladas en monto y en %."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from core import ids_data as ids
from core.theme import MULTILATERAL_COLORS, MULTILATERAL_ORDER, page_header, shade_projection, show_chart, source_note
from views import _common as ui


def render() -> None:
    country = ui.country_select("ml_pais")
    measure = ui.measure_select("ml_medida")
    debtor = ui.debtor_select("ml_deudor")
    unit = ui.unit_select("ml_unidad")
    show_proj = st.sidebar.checkbox(
        "Mostrar proyecciones", value=False, key="ml_proy", disabled=measure not in ids.PROJECTED_MEASURES,
        help="IDS proyecta el servicio de la deuda ya contratada a la fecha de corte.",
    )

    names = ids.countries()
    last_year = ids.last_observed_year(country)
    page_header(
        "Multilaterales",
        f"{ids.MEASURES[measure]} · {ids.DEBTORS[debtor]['label']}, por acreedor multilateral "
        "(excluye FMI).",
    )

    df = ids.debt_by_multilateral(country, measure, debtor)
    df = df[df["counterpart"] != "IMF"]
    max_year = int(df["year"].max()) if show_proj and measure in ids.PROJECTED_MEASURES and not df.empty else last_year
    df = df[(df["year"] <= max_year) & (df["value"] != 0)]
    if df.empty:
        st.info("No hay datos de acreedores multilaterales para esta selección.")
        return
    y0, y1 = ui.year_slider("ml_anios", df["year"], default_start=0)
    df = df[df["year"].between(y0, y1)]
    df = ui.apply_unit(df, country, unit)
    present = set(df["counterpart"])
    order = [m for m in MULTILATERAL_ORDER if m in present] + sorted(present - set(MULTILATERAL_ORDER))

    st.subheader(f"Gráficos para {names[country]}")

    fig = px.bar(
        df, x="year", y="plot_value", color="counterpart",
        category_orders={"counterpart": order}, color_discrete_map=MULTILATERAL_COLORS,
        labels={"year": "", "plot_value": ui.unit_axis_title(unit), "counterpart": ""},
        title=ui.unit_axis_title(unit),
    )
    fig.update_traces(hovertemplate="<b>%{fullData.name}</b><br>Año %{x}: " + ui.unit_hover(unit) + "<extra></extra>")
    fig.update_layout(barmode="relative")
    if show_proj:
        shade_projection(fig, last_year + 1, max_year)
    show_chart(fig, key="ml_abs", height=440)

    if measure in {"NFL", "NTR"}:
        st.caption("La composición porcentual no se calcula para flujos netos, que pueden ser negativos.")
    else:
        share = df.copy()
        total = share.groupby("year")["value"].transform("sum")
        share = share[total != 0]
        share["proporcion"] = share["value"] / total[total != 0]
        fig = px.bar(
            share, x="year", y="proporcion", color="counterpart",
            category_orders={"counterpart": order}, color_discrete_map=MULTILATERAL_COLORS,
            labels={"year": "", "proporcion": "Proporción", "counterpart": ""},
            title="%",
        )
        fig.update_traces(hovertemplate="<b>%{fullData.name}</b><br>Año %{x}: %{y:.1%}<extra></extra>")
        fig.update_layout(barmode="stack", showlegend=False, yaxis_tickformat=".0%")
        if show_proj:
            shade_projection(fig, last_year + 1, max_year)
        show_chart(fig, key="ml_pct", height=400)

    out = df.pivot_table(index="year", columns="counterpart", values="value", aggfunc="sum").reindex(columns=order)
    ui.data_table(
        (out / 1e6).round(1).reset_index().rename(columns={"year": "Año"}),
        ("multilaterales", country, measure, debtor, "millones_usd"),
        label="Datos (millones de USD)",
    )
    source_note(ui.vintage_note(country))
