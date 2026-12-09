"""Bases de datos: explorador, calidad, metodología y descargas."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import streamlit as st

from core import ids_data as ids
from core.iati_data import IATI_SNAPSHOTS, data_quality_report, load_iati_dataset
from core.theme import MULTILATERAL_LABELS, fmt_num, fmt_usd, kpi_row, page_header

MAX_ROWS = 5_000


def render() -> None:
    page_header(
        "Bases de datos",
        "Explore, verifique y descargue las bases que alimentan el tablero.",
        eyebrow="Datos",
    )
    tab_ids, tab_iati, tab_meth = st.tabs(["IDS · Banco Mundial", "IATI · aprobaciones", "Metodología y calidad"])
    with tab_ids:
        _ids_explorer()
    with tab_iati:
        _iati_section()
    with tab_meth:
        _methodology()


def _ids_explorer() -> None:
    meta = ids.load_metadata()
    df = ids.load_ids()
    catalog = ids.load_series_catalog().set_index("series_code")
    kpi_row(
        [
            {"label": "Observaciones", "value": fmt_num(len(df)), "sub": "sin valores vacíos"},
            {"label": "Series", "value": fmt_num(df["series_code"].nunique())},
            {"label": "Economías", "value": fmt_num(df["country_code"].nunique()), "sub": "22 países + agregado ALC + Costa Rica (legado)"},
            {"label": "Actualización IDS", "value": meta.get("edicion_ids_lastupdated", "–"),
             "sub": f"Descargado {meta.get('descargado_utc', '')[:10]}"},
        ]
    )
    names = ids.countries()
    c1, c2, c3 = st.columns([1, 1, 2])
    with c1:
        sel_c = st.multiselect("Países", list(names), default=ids.FONPLATA_COUNTRIES, format_func=names.get, key="dx_paises")
    with c2:
        cps = sorted(df["counterpart"].astype(str).unique(), key=lambda c: (c != "World", c))
        sel_cp = st.multiselect("Acreedor", cps, default=["World"], format_func=lambda c: MULTILATERAL_LABELS.get(c, c), key="dx_cp")
    with c3:
        codes = sorted(df["series_code"].astype(str).unique())
        sel_s = st.multiselect(
            "Series", codes, default=["DT.DOD.DPPG.CD", "DT.DOD.MLAT.CD"],
            format_func=lambda c: f"{c} · {catalog['series_name'].get(c, '')}", key="dx_series",
        )
    sub = df[
        df["country_code"].isin(sel_c or list(names))
        & df["counterpart"].isin(sel_cp or cps)
        & df["series_code"].isin(sel_s or codes)
    ]
    in_millions = st.toggle("Montos en millones de USD (series en US$ corrientes)", value=True, key="dx_mill")
    shown = sub.copy()
    if in_millions:
        is_cd = shown["series_code"].astype(str).str.endswith(".CD")
        shown.loc[is_cd, "value"] = shown.loc[is_cd, "value"] / 1e6
    view = shown.pivot_table(
        index=["country", "counterpart", "series_code"], columns="year", values="value", observed=True
    )
    view = view[sorted(view.columns, reverse=True)].round(2).reset_index()
    view.insert(3, "serie", view["series_code"].astype(str).map(catalog["series_name"]))
    view["counterpart"] = view["counterpart"].astype(str).map(lambda c: MULTILATERAL_LABELS.get(c, c))
    view = view.rename(columns={"country": "País", "counterpart": "Acreedor", "series_code": "Código", "serie": "Serie"})
    view.columns = [str(c) for c in view.columns]
    st.caption(f"{fmt_num(len(sub))} observaciones · años en columnas, del más reciente al más antiguo")
    st.dataframe(view.head(MAX_ROWS), width="stretch", hide_index=True)
    d1, d2, d3 = st.columns(3)
    d1.download_button("CSV (selección, formato largo)", sub.to_csv(index=False).encode("utf-8"),
                       "ids_seleccion.csv", "text/csv", key="dx_csv")
    d2.download_button("Parquet completo (IDS)", (ids.IDS_DIR / "ids_long.parquet").read_bytes(),
                       "ids_long.parquet", "application/octet-stream", key="dx_parquet")
    d3.download_button("Catálogo de series", catalog.reset_index().to_csv(index=False).encode("utf-8"),
                       "ids_series.csv", "text/csv", key="dx_cat")


def _iati_section() -> None:
    for label, path in IATI_SNAPSHOTS.items():
        rep = data_quality_report(path)
        st.markdown(f"#### Snapshot {label}")
        kpi_row(
            [
                {"label": "Filas (limpias)", "value": fmt_num(rep["filas_limpias"]), "sub": f"de {fmt_num(rep['filas_crudas'])} crudas"},
                {"label": "Monto total", "value": fmt_usd(rep["monto_total_usd"])},
                {"label": "Período", "value": f"{rep['fecha_min'][:4]}–{rep['fecha_max'][:4]}"},
                {"label": "Fuentes", "value": str(len(rep["fuentes"])),
                 "sub": " · ".join(f"{k} {fmt_num(v)}" for k, v in rep["fuentes"].items())},
            ]
        )
        st.markdown(
            f"- Excluidas por duplicación CAF: **{rep['excluidas_caf']}** filas\n"
            f"- Filas con monto cero o negativo eliminadas: **{rep['monto_cero_o_negativo']}**\n"
            f"- Proyectos reasignados a Dominica (estaban como Rep. Dominicana): **{rep['reasignadas_dominica']}** filas\n"
            f"- Nombres de país con espacios sobrantes (normalizados): **{rep['nombres_pais_con_espacios']}**"
        )
        clean = load_iati_dataset(path)
        stem = Path(path).stem
        b1, b2, b3 = st.columns(3)
        b1.download_button("CSV limpio", clean.to_csv(index=False).encode("utf-8"), f"{stem}_limpio.csv",
                           "text/csv", key=f"iati_csv_{stem}")
        excel = BytesIO()
        clean.to_excel(excel, index=False)
        b2.download_button("Excel limpio", excel.getvalue(), f"{stem}_limpio.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key=f"iati_xlsx_{stem}")
        b3.download_button("Parquet original", Path(path).read_bytes(), Path(path).name,
                           "application/octet-stream", key=f"iati_pq_{stem}")
        with st.expander("Vista previa"):
            st.dataframe(clean.head(500), width="stretch", hide_index=True)
        st.divider()


def _methodology() -> None:
    meta = ids.load_metadata()
    st.markdown(
        f"""
**International Debt Statistics (IDS)** — Banco Mundial, API v2 (fuente 6), actualización
**{meta.get('edicion_ids_lastupdated', '–')}**. Datos observados hasta **{meta.get('ultimo_anio_observado', '–')}**;
los años posteriores son proyecciones del servicio de la deuda ya contratada y se muestran sólo si se activan.
La base se regenera con `python scripts/update_ids.py`.

* **Deuda por acreedor**: la deuda pública y con garantía pública (PPG) se descompone en categorías
  excluyentes — multilateral, bilateral, bonos, bancos comerciales y otros privados — que suman el total.
  La versión anterior apilaba también BIRF, AIF y subtotales, lo que duplicaba montos.
* **Multilaterales**: deuda del sector deudor elegido con cada acreedor (contraparte) específico.
  Antes se tomaba el máximo entre series distintas; ahora se usa la serie total del sector deudor.
* **Plazos y tasas**: promedios sobre nuevos compromisos PPG (`DT.INR/MAT/GPA/GRE.DPPG`).
  Se corrigió el filtro del período de gracia, que nunca se mostraba por un error de texto.
* **% del PIB**: PIB en USD corrientes de World Development Indicators (`NY.GDP.MKTP.CD`).
* **Costa Rica** dejó de publicarse en IDS (ingreso alto); se mantiene con la edición 2024 (hasta 2023).
* La edición actual incorpora **revisiones históricas** del Banco Mundial; los valores pueden diferir de la base anterior.

**IATI** — snapshots consolidados de FONPLATA, BID, Banco Mundial y CAF, con macro sector asignado.
Correcciones aplicadas al cargar: monto manual `XM-DAC-46027-PY028`, exclusión de 16 actividades CAF
duplicadas, reasignación de 6 proyectos del Banco Mundial a **Dominica** (estaban fusionados con
República Dominicana) y eliminación de filas con monto ≤ 0.

**Organización del repositorio**

```
data/ids/      IDS en formato largo + catálogo de series + PIB + metadata.json
data/iati/     snapshots IATI (noviembre 2025, mayo 2026)
data/legacy/   bases originales (IDS 2024 en formato ancho y extracciones crudas)
core/          carga de datos, tema visual y utilidades
views/         páginas del tablero
scripts/       actualización de datos
```
"""
    )
