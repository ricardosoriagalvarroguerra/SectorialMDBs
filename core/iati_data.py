"""Carga y limpieza de los snapshots IATI (aprobaciones de los MDBs)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Iterable

import pandas as pd
from pandas.api.types import is_integer_dtype, is_object_dtype, is_string_dtype

from core.theme import MDB_ORDER, mdb_color_map

ROOT = Path(__file__).resolve().parents[1]
IATI_DIR = ROOT / "data" / "iati"

# Snapshot más reciente primero: es el que se muestra por defecto.
IATI_SNAPSHOTS = {
    "Mayo 2026": str(IATI_DIR / "iati_snapshot_2026_05.parquet"),
    "Noviembre 2025": str(IATI_DIR / "iati_snapshot_2025_11.parquet"),
}
DEFAULT_SNAPSHOT = next(iter(IATI_SNAPSHOTS))

_IATI_MANUAL_VALUE_FIXES = {"XM-DAC-46027-PY028": 354_200_000}
_IATI_EXCLUDED_IDENTIFIERS = {
    "ID_CAF-5", "ID_CAF-9", "ID_CAF-17", "ID_CAF-23", "ID_CAF-27", "ID_CAF-37",
    "ID_CAF-45", "ID_CAF-56", "ID_CAF-58", "ID_CAF-61", "ID_CAF-94", "ID_CAF-112",
    "ID_CAF-115", "ID_CAF-118", "ID_CAF-120", "ID_CAF-274",
}
# Proyectos del Banco Mundial en Dominica (DMA). Una regla previa los fusionaba
# con República Dominicana y el snapshot de mayo 2026 se generó con ese error.
_IATI_COUNTRY_FIXES = {
    "44000-P129992": "Dominica",
    "44000-P162149": "Dominica",
    "44000-P166328": "Dominica",
    "44000-P166537": "Dominica",
    "44000-P171224": "Dominica",
    "44000-P174927": "Dominica",
}

_COUNTRY_STANDARDISATION_MAP = {
    "Bolivia": "Bolivia (Plurinational State of)",
    "Brazil": "Brasil",
    "Bahamas (the)": "Bahamas",
    "Dominican Republic (the)": "Dominican Republic",
    "Venezuela (Bolivarian Republic of)": "Venezuela",
}

FOCUS_COUNTRIES = [
    "Argentina",
    "Bolivia (Plurinational State of)",
    "Brasil",
    "Paraguay",
    "Uruguay",
]
COUNTRY_SHORT = {"Bolivia (Plurinational State of)": "Bolivia"}


def order_sources(sources: Iterable[str]) -> list[str]:
    unique = [s for s in dict.fromkeys(sources) if s]
    ordered = [s for s in MDB_ORDER if s in unique]
    ordered.extend(sorted(s for s in unique if s not in MDB_ORDER))
    return ordered


def get_mdb_color_map(sources: Iterable[str]) -> dict[str, str]:
    return mdb_color_map(order_sources(sources))


def optimise_dataframe_memory(
    df: pd.DataFrame, *, max_category_values: int = 128, category_ratio: float = 0.5
) -> pd.DataFrame:
    """Convierte texto de baja cardinalidad a categoría y reduce enteros."""

    for column in df.columns:
        series = df[column]
        if is_object_dtype(series) or is_string_dtype(series):
            unique_values = series.nunique(dropna=True)
            if 0 < unique_values <= max_category_values and unique_values <= len(series) * category_ratio:
                df[column] = series.astype("category")
            continue
        if is_integer_dtype(series):
            df[column] = pd.to_numeric(series, downcast="integer")
    return df


def standardise_recipient_countries(
    df: pd.DataFrame, columns: Iterable[str] = ("recipientcountry_codename",)
) -> pd.DataFrame:
    if df is None:
        return df
    df = df.copy()
    for column in columns:
        if column not in df.columns:
            continue
        cleaned = df[column].astype("string").str.strip()
        df[column] = cleaned.replace(_COUNTRY_STANDARDISATION_MAP)
    return df


@lru_cache(maxsize=4)
def load_iati_dataset(path: str, columns: tuple[str, ...] | None = None) -> pd.DataFrame | None:
    """Snapshot IATI con correcciones manuales aplicadas.

    * corrige montos conocidos y excluye identificadores CAF duplicados;
    * reasigna a Dominica los proyectos mal etiquetados como República Dominicana;
    * elimina filas con monto ≤ 0 (no son aprobaciones y distorsionan conteos y tickets).
    """

    try:
        df = pd.read_parquet(path, columns=list(columns) if columns else None)
    except Exception:
        return None

    df = df.copy()
    if "iatiidentifier" in df.columns:
        df["iatiidentifier"] = df["iatiidentifier"].astype("string")
        if "value_usd" in df.columns:
            for identifier, corrected in _IATI_MANUAL_VALUE_FIXES.items():
                df.loc[df["iatiidentifier"] == identifier, "value_usd"] = corrected
        df = df[~df["iatiidentifier"].isin(_IATI_EXCLUDED_IDENTIFIERS)]
        if "recipientcountry_codename" in df.columns:
            df["recipientcountry_codename"] = df["recipientcountry_codename"].astype("string").str.strip()
            fix = df["iatiidentifier"].map(_IATI_COUNTRY_FIXES)
            df["recipientcountry_codename"] = fix.fillna(df["recipientcountry_codename"])
    if "value_usd" in df.columns:
        df = df[df["value_usd"] > 0]
    return optimise_dataframe_memory(df.reset_index(drop=True))


def data_quality_report(path: str) -> dict:
    """Resumen de calidad del snapshot crudo vs. el limpio."""

    raw = pd.read_parquet(path)
    clean = load_iati_dataset(path)
    country = raw["recipientcountry_codename"].astype("string")
    return {
        "filas_crudas": len(raw),
        "filas_limpias": len(clean) if clean is not None else 0,
        "excluidas_caf": int(raw["iatiidentifier"].isin(_IATI_EXCLUDED_IDENTIFIERS).sum()),
        "monto_cero_o_negativo": int((raw["value_usd"] <= 0).sum()),
        "reasignadas_dominica": int(raw["iatiidentifier"].isin(_IATI_COUNTRY_FIXES).sum()),
        "nombres_pais_con_espacios": int((country != country.str.strip()).sum()),
        "sin_macro_sector": int(raw["macro_sector"].isna().sum()) if "macro_sector" in raw else 0,
        "fecha_min": str(raw["transactiondate_isodate"].astype(str).min()),
        "fecha_max": str(raw["transactiondate_isodate"].astype(str).max()),
        "fuentes": raw["source"].astype(str).value_counts().to_dict(),
        "monto_total_usd": float(clean["value_usd"].sum()) if clean is not None else 0.0,
    }
