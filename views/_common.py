"""Controles y utilidades compartidas por las páginas IDS."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core import ids_data as ids
from core.downloads import build_csv_filename, download_csv_button

UNITS = {"usd": "Millones de USD", "gdp": "% del PIB"}


def country_select(key: str, label: str = "País", default: str = ids.DEFAULT_COUNTRY) -> str:
    options = ids.countries()
    codes = list(options)
    if "ids_country" not in st.session_state:
        st.session_state["ids_country"] = default if default in codes else codes[0]
    code = st.sidebar.selectbox(
        label,
        codes,
        index=codes.index(st.session_state["ids_country"]) if st.session_state["ids_country"] in codes else 0,
        format_func=lambda c: options[c],
        key=key,
    )
    st.session_state["ids_country"] = code
    return code


def measure_select(key: str, default: str = "DOD") -> str:
    codes = list(ids.MEASURES)
    return st.sidebar.selectbox(
        "Indicador", codes, index=codes.index(default), format_func=ids.MEASURES.get, key=key
    )


def debtor_select(key: str) -> str:
    codes = list(ids.DEBTORS)
    return st.sidebar.selectbox(
        "Sector deudor", codes, index=0, format_func=lambda c: ids.DEBTORS[c]["label"], key=key
    )


def unit_select(key: str) -> str:
    return st.sidebar.radio("Unidad", list(UNITS), format_func=UNITS.get, horizontal=True, key=key)


def year_slider(key: str, years: pd.Series, default_start: int = 2000) -> tuple[int, int]:
    lo, hi = int(years.min()), int(years.max())
    start = max(lo, min(default_start, hi))
    if lo == hi:
        return lo, hi
    return st.sidebar.slider("Años", lo, hi, (start, hi), key=key)


def apply_unit(df: pd.DataFrame, country_code: str, unit: str, value_col: str = "value") -> pd.DataFrame:
    out = df.copy()
    if unit == "gdp":
        gdp = ids.gdp_for(country_code)
        out["plot_value"] = out[value_col] / out["year"].map(gdp) * 100
    else:
        out["plot_value"] = out[value_col] / 1e6
    return out


def unit_axis_title(unit: str) -> str:
    return "% del PIB" if unit == "gdp" else "Millones de USD"


def unit_hover(unit: str) -> str:
    return "%{y:,.2f}% del PIB" if unit == "gdp" else "US$ %{y:,.1f} M"


def data_table(df: pd.DataFrame, filename_parts: tuple[str, ...], label: str = "Ver datos") -> None:
    with st.expander(label):
        st.dataframe(df, width="stretch", hide_index=True)
        download_csv_button(df, build_csv_filename(*filename_parts), key="dl_" + "_".join(filename_parts))


def vintage_note(country_code: str) -> str:
    meta = ids.load_metadata()
    v = ids.vintage(country_code)
    if "legado" in v:
        return (
            "Fuente: Banco Mundial, International Debt Statistics, edición 2024 (último año 2023). "
            "El país dejó de publicarse en IDS al pasar a ingreso alto."
        )
    return (
        "Fuente: Banco Mundial, International Debt Statistics "
        f"(actualización {meta.get('edicion_ids_lastupdated', '')}). "
        "PIB: World Development Indicators."
    )


def iati_snapshot_select() -> tuple[str, str]:
    """Selector de snapshot IATI compartido entre páginas (persistente en sesión)."""

    from core.iati_data import IATI_SNAPSHOTS

    labels = list(IATI_SNAPSHOTS)
    if st.session_state.get("iati_snapshot_value") not in labels:
        st.session_state["iati_snapshot_value"] = labels[0]
    label = st.sidebar.selectbox(
        "Snapshot IATI", labels, index=labels.index(st.session_state["iati_snapshot_value"]), key="iati_snapshot_widget"
    )
    st.session_state["iati_snapshot_value"] = label
    return IATI_SNAPSHOTS[label], label
