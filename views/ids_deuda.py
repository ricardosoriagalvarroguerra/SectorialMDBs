"""Deuda externa por tipo de acreedor (IDS)."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from core import ids_data as ids
from core.theme import (
    INK_2,
    fmt_pct,
    fmt_usd,
    kpi_row,
    page_header,
    shade_projection,
    show_chart,
    source_note,
)
from views import _common as ui

CREDITOR_ORDER = list(ids.CREDITORS.values()) + [ids.IMF_LABEL]


def _kpis(country: str, debtor: str, last_year: int) -> None:
    stock = ids.debt_total(country, "DOD", debtor)
    service = ids.debt_total(country, "TDS", debtor)
    by_cred = ids.debt_by_creditor(country, "DOD", debtor, include_imf=False)
    gdp = ids.gdp_for(country)

    s_now, s_prev = stock.get(last_year), stock.get(last_year - 1)
    delta = (s_now / s_prev - 1) * 100 if s_now and s_prev else None
    mlat = by_cred[(by_cred["year"] == last_year) & (by_cred["creditor"] == "Multilateral")]["value"].sum()
    gdp_now = gdp.get(last_year)
    kpi_row(
        [
            {"label": f"Saldo de deuda {last_year}", "value": fmt_usd(s_now), "sub": f"vs {last_year - 1}", "delta": delta},
            {"label": "Saldo / PIB", "value": fmt_pct(s_now / gdp_now * 100 if s_now and gdp_now else None),
             "sub": f"PIB {last_year}: {fmt_usd(gdp_now)}"},
            {"label": "Participación multilateral", "value": fmt_pct(mlat / s_now * 100 if s_now else None),
             "sub": fmt_usd(mlat)},
            {"label": f"Servicio de deuda {last_year}", "value": fmt_usd(service.get(last_year)),
             "sub": f"Proyectado {last_year + 1}: {fmt_usd(service.get(last_year + 1))}"},
        ]
    )


def render() -> None:
    st.sidebar.markdown("### Filtros")
    country = ui.country_select("deuda_pais")
    measure = ui.measure_select("deuda_medida")
    debtor = ui.debtor_select("deuda_deudor")
    unit = ui.unit_select("deuda_unidad")
    include_imf = st.sidebar.checkbox(
        "Incluir crédito del FMI",
        value=False,
        key="deuda_fmi",
        disabled=measure in {"NFL", "NTR"} or debtor != "PPG",
        help="El crédito del FMI no forma parte de la deuda PPG; se agrega como categoría aparte.",
    )
    show_proj = st.sidebar.checkbox(
        "Mostrar proyecciones", value=False, key="deuda_proy", disabled=measure not in ids.PROJECTED_MEASURES,
        help="IDS proyecta el servicio de la deuda contratada a la fecha de corte.",
    )

    names = ids.countries()
    last_year = ids.last_observed_year(country)
    page_header(
        f"Deuda externa de {names[country]}",
        "Composición por tipo de acreedor. Las categorías son excluyentes y suman el total del sector deudor elegido.",
        eyebrow="International Debt Statistics",
    )
    _kpis(country, debtor, last_year)

    df = ids.debt_by_creditor(country, measure, debtor, include_imf and debtor == "PPG")
    if df.empty:
        st.info("No hay datos para esta combinación de país, indicador y sector deudor.")
        return
    max_year = int(df["year"].max()) if show_proj and measure in ids.PROJECTED_MEASURES else last_year
    df = df[df["year"] <= max_year]
    y0, y1 = ui.year_slider("deuda_anios", df["year"])
    df = df[df["year"].between(y0, y1)]
    df = ui.apply_unit(df, country, unit)
    order = [c for c in CREDITOR_ORDER if c in set(df["creditor"])]

    tab_abs, tab_pct, tab_cmp = st.tabs(["Monto", "Composición %", "Comparar países"])

    with tab_abs:
        fig = px.bar(
            df, x="year", y="plot_value", color="creditor",
            category_orders={"creditor": order}, color_discrete_map=ids.CREDITOR_COLORS,
            labels={"year": "", "plot_value": ui.unit_axis_title(unit), "creditor": ""},
            title=f"{ids.MEASURES[measure]} · {ids.DEBTORS[debtor]['label']}",
        )
        fig.update_traces(hovertemplate="<b>%{fullData.name}</b><br>%{x}: " + ui.unit_hover(unit) + "<extra></extra>")
        total = df.groupby("year", as_index=False)["plot_value"].sum()
        if measure in {"NFL", "NTR"}:  # con valores negativos el total no es el tope de la barra
            fig.add_trace(
                go.Scatter(
                    x=total["year"], y=total["plot_value"], mode="markers", name="Total neto",
                    marker=dict(symbol="line-ew", size=14, color=INK_2, line=dict(width=2, color=INK_2)),
                    hovertemplate="<b>Total neto</b><br>%{x}: " + ui.unit_hover(unit) + "<extra></extra>",
                )
            )
        fig.update_layout(barmode="relative", hovermode="x unified" if len(order) <= 6 else "closest")
        if show_proj:
            shade_projection(fig, last_year + 1, max_year)
        show_chart(fig, height=440)

    with tab_pct:
        share = df[df["year"].isin(df.groupby("year")["value"].sum().loc[lambda s: s != 0].index)].copy()
        if measure in {"NFL", "NTR"}:
            st.info("La composición porcentual no aplica a flujos netos (pueden ser negativos).")
        else:
            share["share"] = share["value"] / share.groupby("year")["value"].transform("sum") * 100
            fig = px.area(
                share, x="year", y="share", color="creditor",
                category_orders={"creditor": order}, color_discrete_map=ids.CREDITOR_COLORS,
                labels={"year": "", "share": "% del total", "creditor": ""},
                title=f"Participación por acreedor · {ids.MEASURES[measure]}",
            )
            fig.update_traces(line=dict(width=0.5), hovertemplate="<b>%{fullData.name}</b><br>%{x}: %{y:,.1f}%<extra></extra>")
            fig.update_yaxes(range=[0, 100], ticksuffix="%")
            fig.update_layout(hovermode="x unified")
            show_chart(fig, height=420)

    with tab_cmp:
        _compare_countries(country, measure, debtor, unit, last_year)

    out = df.pivot_table(index="year", columns="creditor", values="value", aggfunc="sum").reindex(columns=order)
    out["Total"] = out.sum(axis=1)
    ui.data_table(
        (out / 1e6).round(1).reset_index().rename(columns={"year": "Año"}),
        ("deuda", country, measure, debtor, "millones_usd"),
        label="Ver datos (millones de USD)",
    )
    source_note(ui.vintage_note(country))


def _compare_countries(country: str, measure: str, debtor: str, unit: str, last_year: int) -> None:
    names = ids.countries()
    default = list(dict.fromkeys([country] + ids.FONPLATA_COUNTRIES))[:5]
    sel = st.multiselect(
        "Países a comparar", list(names), default=default, format_func=names.get, key="deuda_cmp_paises",
        max_selections=8,
    )
    metric = st.radio(
        "Métrica", ["share_mlat", "level"], horizontal=True, key="deuda_cmp_metric",
        format_func=lambda m: {"share_mlat": "Participación multilateral (%)", "level": ui.UNITS[unit]}[m],
    )
    if not sel:
        st.info("Seleccione al menos un país.")
        return
    rows = []
    for cc in sel:
        tot = ids.debt_total(cc, measure, debtor)
        if metric == "share_mlat":
            ml = ids.get_series([ids.series_code(measure, "MLAT", debtor)], [cc], ["WLD"]).set_index("year")["value"]
            s = (ml / tot * 100).dropna()
        else:
            s = ui.apply_unit(tot.rename("value").reset_index(), cc, unit).set_index("year")["plot_value"]
        s = s[(s.index <= last_year) & (s.index >= 2000)]
        rows.append(pd.DataFrame({"year": s.index, "value": s.values, "country": names[cc]}))
    data = pd.concat(rows)
    fig = px.line(
        data, x="year", y="value", color="country", markers=False,
        labels={"year": "", "value": "% del total" if metric == "share_mlat" else ui.unit_axis_title(unit), "country": ""},
        title=("Peso de los acreedores multilaterales" if metric == "share_mlat" else ids.MEASURES[measure]),
    )
    fig.update_traces(hovertemplate="<b>%{fullData.name}</b><br>%{x}: %{y:,.1f}<extra></extra>")
    # Etiqueta directa al final de cada línea
    for tr in fig.data:
        if len(tr.x):
            fig.add_annotation(x=tr.x[-1], y=tr.y[-1], text=tr.name, showarrow=False, xanchor="left", xshift=6,
                               font=dict(size=11, color=tr.line.color))
    fig.update_layout(margin=dict(r=110), hovermode="x unified")
    show_chart(fig, height=420)
