"""Deuda con acreedores multilaterales (IDS, por contraparte)."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from core import ids_data as ids
from core.theme import (
    MULTILATERAL_COLORS,
    MULTILATERAL_LABELS,
    MULTILATERAL_ORDER,
    fmt_pct,
    fmt_usd,
    kpi_row,
    page_header,
    shade_projection,
    show_chart,
    source_note,
)
from views import _common as ui

MAIN = [m for m in MULTILATERAL_ORDER if m != "Otros"]


def render() -> None:
    st.sidebar.markdown("### Filtros")
    country = ui.country_select("mlat_pais")
    measure = ui.measure_select("mlat_medida")
    debtor = ui.debtor_select("mlat_deudor")
    unit = ui.unit_select("mlat_unidad")
    show_proj = st.sidebar.checkbox(
        "Mostrar proyecciones", value=False, key="mlat_proy", disabled=measure not in ids.PROJECTED_MEASURES
    )

    names = ids.countries()
    last_year = ids.last_observed_year(country)
    page_header(
        f"Multilaterales en {names[country]}",
        "Deuda con cada banco multilateral de desarrollo y otros organismos financieros multilaterales.",
        eyebrow="International Debt Statistics",
    )

    raw = ids.debt_by_multilateral(country, measure, debtor)
    if raw.empty:
        st.info("No hay datos de acreedores multilaterales para esta selección.")
        return
    max_year = int(raw["year"].max()) if show_proj and measure in ids.PROJECTED_MEASURES else last_year
    raw = raw[raw["year"] <= max_year]
    y0, y1 = ui.year_slider("mlat_anios", raw["year"])
    raw = raw[raw["year"].between(y0, y1)]

    # KPIs del último año observado (saldo)
    stock = ids.debt_by_multilateral(country, "DOD", debtor)
    st_last = stock[stock["year"] == last_year].groupby("counterpart")["value"].sum()
    st_last = st_last.drop(labels=["IMF"], errors="ignore")
    total_mlat = st_last.sum()
    top = st_last.sort_values(ascending=False)
    fp = st_last.get("FONPLATA", 0.0)
    kpi_row(
        [
            {"label": f"Deuda multilateral {last_year}", "value": fmt_usd(total_mlat), "sub": "Saldo, sin FMI"},
            {"label": "Principal acreedor", "value": MULTILATERAL_LABELS.get(top.index[0], top.index[0]) if len(top) else "–",
             "sub": fmt_pct(top.iloc[0] / total_mlat * 100) + " del saldo" if len(top) and total_mlat else ""},
            {"label": "FONPLATA", "value": fmt_usd(fp) if fp else "–",
             "sub": fmt_pct(fp / total_mlat * 100) + " del saldo multilateral" if fp and total_mlat else "Sin saldo"},
            {"label": "Acreedores con saldo", "value": str(int((st_last > 0).sum())), "sub": "organismos multilaterales"},
        ]
    )

    df = ids.fold_multilaterals(raw, MAIN, include_imf=False)
    df = ui.apply_unit(df, country, unit)
    order = [g for g in MULTILATERAL_ORDER if g in set(df["group"])]
    df["label"] = df["group"].map(lambda g: MULTILATERAL_LABELS.get(g, g))
    label_order = [MULTILATERAL_LABELS.get(g, g) for g in order]
    color_map = {MULTILATERAL_LABELS.get(g, g): MULTILATERAL_COLORS[g] for g in order}

    c1, c2 = st.columns([3, 2], gap="large")
    with c1:
        fig = px.bar(
            df, x="year", y="plot_value", color="label",
            category_orders={"label": label_order}, color_discrete_map=color_map,
            labels={"year": "", "plot_value": ui.unit_axis_title(unit), "label": ""},
            title=f"{ids.MEASURES[measure]} por acreedor",
        )
        fig.update_traces(hovertemplate="<b>%{fullData.name}</b><br>%{x}: " + ui.unit_hover(unit) + "<extra></extra>")
        fig.update_layout(barmode="relative")
        if show_proj:
            shade_projection(fig, last_year + 1, max_year)
        show_chart(fig, height=440)
    with c2:
        ref_year = min(last_year, int(df["year"].max()))
        rank = (
            raw[raw["year"] == ref_year]
            .assign(label=lambda d: d["counterpart"].map(lambda g: MULTILATERAL_LABELS.get(g, g)))
            .query("counterpart != 'IMF'")
            .sort_values("value")
        )
        rank = rank[rank["value"] != 0]
        rank = ui.apply_unit(rank, country, unit)
        rank["color"] = rank["counterpart"].map(lambda g: MULTILATERAL_COLORS.get(g, MULTILATERAL_COLORS["Otros"]))
        fig_r = px.bar(
            rank, x="plot_value", y="label", orientation="h",
            labels={"plot_value": ui.unit_axis_title(unit), "label": ""},
            title=f"Ranking {ref_year}",
        )
        fig_r.update_traces(marker_color=rank["color"].tolist(), texttemplate="%{x:,.0f}" if unit == "usd" else "%{x:,.2f}%", textposition="outside",
                            cliponaxis=False,
                            hovertemplate="<b>%{y}</b><br>" + ui.unit_hover(unit).replace("%{y", "%{x") + "<extra></extra>")
        fig_r.update_xaxes(showgrid=True, gridcolor="#e7e7e7")
        fig_r.update_yaxes(showgrid=False)
        fig_r.update_layout(showlegend=False, margin=dict(r=40))
        show_chart(fig_r, height=440)

    if measure not in {"NFL", "NTR"}:
        share = df.copy()
        tot = share.groupby("year")["value"].transform("sum")
        share = share[tot != 0]
        share["share"] = share["value"] / tot[tot != 0] * 100
        fig_s = px.area(
            share, x="year", y="share", color="label",
            category_orders={"label": label_order}, color_discrete_map=color_map,
            labels={"year": "", "share": "% del total multilateral", "label": ""},
            title="Participación de cada acreedor en el total multilateral",
        )
        fig_s.update_traces(line=dict(width=0.5), hovertemplate="<b>%{fullData.name}</b><br>%{x}: %{y:,.1f}%<extra></extra>")
        fig_s.update_yaxes(range=[0, 100], ticksuffix="%")
        fig_s.update_layout(hovermode="x unified")
        show_chart(fig_s, height=380)

    table = raw.pivot_table(index="year", columns="counterpart", values="value", aggfunc="sum") / 1e6
    table = table.rename(columns=lambda c: MULTILATERAL_LABELS.get(c, c)).round(1).reset_index().rename(columns={"year": "Año"})
    ui.data_table(table, ("multilaterales", country, measure, debtor), label="Ver datos por acreedor (millones de USD)")
    source_note(ui.vintage_note(country) + " “Otros” agrupa BEI, Fondo OPEP, FIDA, NDB, BPI, IIB y MIGA.")
