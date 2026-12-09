"""Página de inicio: resumen regional y estado de los datos."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from core import ids_data as ids
from core.iati_data import DEFAULT_SNAPSHOT, IATI_SNAPSHOTS, load_iati_dataset
from core.dates import extract_transaction_years
from core.nav import PAGES
from core.theme import (
    ACCENT,
    MDB_LABELS,
    NEUTRAL,
    fmt_pct,
    fmt_usd,
    kpi_row,
    mdb_color_map,
    page_header,
    show_chart,
    source_note,
)


def render() -> None:
    meta = ids.load_metadata()
    last = ids.last_observed_year()
    page_header(
        "Sectorial MDBs",
        "Deuda externa de América Latina con los bancos multilaterales de desarrollo (Banco Mundial, IDS) "
        "y aprobaciones por sector reportadas en IATI.",
        eyebrow="Tablero de análisis",
    )

    df = ids.get_series(["DT.DOD.DPPG.CD", "DT.DOD.MLAT.CD"], counterparts=["WLD"])
    df = df[(df["year"] == last) & (df["country_code"] != "LAC")]
    wide = df.pivot_table(index=["country_code", "country"], columns="series_code", values="value").reset_index()
    wide["share"] = wide["DT.DOD.MLAT.CD"] / wide["DT.DOD.DPPG.CD"] * 100
    fp = ids.get_series(["DT.DOD.DPPG.CD"], counterparts=["898"])
    fp_last = fp[fp["year"] == last]["value"].sum()
    lac = ids.get_series(["DT.DOD.DPPG.CD", "DT.DOD.MLAT.CD"], ["LAC"], ["WLD"])
    lac = lac[lac["year"] == last].set_index("series_code")["value"]

    kpi_row(
        [
            {"label": f"Deuda PPG ALC {last}", "value": fmt_usd(lac.get("DT.DOD.DPPG.CD")),
             "sub": "Países de ingreso bajo y medio"},
            {"label": "Con multilaterales", "value": fmt_usd(lac.get("DT.DOD.MLAT.CD")),
             "sub": fmt_pct(lac.get("DT.DOD.MLAT.CD", 0) / lac.get("DT.DOD.DPPG.CD", 1) * 100) + " del total"},
            {"label": f"Cartera FONPLATA {last}", "value": fmt_usd(fp_last), "sub": "Saldo con ARG, BOL, BRA, PRY"},
            {"label": "Edición IDS", "value": meta.get("edicion_ids_lastupdated", "–"),
             "sub": f"Datos observados hasta {last}"},
        ]
    )

    c1, c2 = st.columns([1, 1], gap="large")
    with c1:
        wide = wide.dropna(subset=["share"]).sort_values("share")
        focus = wide["country_code"].isin(ids.FONPLATA_COUNTRIES)
        fig = px.bar(
            wide, x="share", y="country", orientation="h",
            labels={"share": "% de la deuda PPG", "country": ""},
            title=f"Peso de los multilaterales en la deuda pública externa, {last}",
        )
        fig.update_traces(
            marker_color=[ACCENT if f else NEUTRAL for f in focus],
            hovertemplate="<b>%{y}</b><br>%{x:,.1f}% de la deuda PPG<extra></extra>",
            texttemplate="%{x:,.0f}%", textposition="outside", cliponaxis=False,
        )
        fig.update_xaxes(showgrid=True, gridcolor="#e7e7e7", ticksuffix="%")
        fig.update_yaxes(showgrid=False)
        fig.update_layout(margin=dict(r=40))
        show_chart(fig, height=620)
        source_note("En azul, los países miembros de FONPLATA con datos en IDS (Uruguay no publica: ingreso alto).")

    with c2:
        iati = load_iati_dataset(IATI_SNAPSHOTS[DEFAULT_SNAPSHOT], ("transactiondate_isodate", "source", "value_usd"))
        if iati is not None and not iati.empty:
            iati = iati.assign(year=extract_transaction_years(iati["transactiondate_isodate"]))
            iati = iati[iati["year"].between(2014, 2025)]
            agg = iati.groupby(["year", "source"], as_index=False, observed=True)["value_usd"].sum()
            agg["label"] = agg["source"].astype(str).map(lambda s: MDB_LABELS.get(s, s))
            cmap = {MDB_LABELS.get(k, k): v for k, v in mdb_color_map(agg["source"].astype(str).unique()).items()}
            order = [MDB_LABELS[s] for s in ["FONPLATA", "IADB", "WorldBank", "CAF"] if MDB_LABELS[s] in set(agg["label"])]
            fig2 = px.bar(
                agg, x="year", y=agg["value_usd"] / 1e9, color="label",
                category_orders={"label": order}, color_discrete_map=cmap,
                labels={"year": "", "y": "Miles de millones de USD", "label": ""},
                title="Aprobaciones anuales por MDB (IATI)",
            )
            fig2.update_traces(hovertemplate="<b>%{fullData.name}</b><br>%{x}: US$ %{y:,.2f} mil M<extra></extra>")
            fig2.update_layout(barmode="stack")
            show_chart(fig2, height=380)
            source_note(f"IATI · snapshot {DEFAULT_SNAPSHOT}. 2025 puede estar incompleto según la fuente.")

        st.markdown("#### Explorar")
        st.page_link(PAGES["deuda"], label="Deuda por tipo de acreedor", icon=":material/account_balance:")
        st.page_link(PAGES["multilaterales"], label="Exposición por multilateral", icon=":material/hub:")
        st.page_link(PAGES["plazos-tasas"], label="Tasas, plazos y gracia de nuevos préstamos", icon=":material/percent:")
        st.page_link(PAGES["financiamiento"], label="Aprobaciones IATI por fuente y país", icon=":material/payments:")
        st.page_link(PAGES["sectores"], label="Panorama sectorial IATI", icon=":material/category:")
        st.page_link(PAGES["datos"], label="Bases de datos, calidad y descargas", icon=":material/database:")

