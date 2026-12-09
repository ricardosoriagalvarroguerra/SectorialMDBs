"""Acceso a International Debt Statistics (formato largo en ``data/ids``)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
IDS_DIR = ROOT / "data" / "ids"

# ---------------------------------------------------------------------------
# Taxonomía
# ---------------------------------------------------------------------------
MEASURES = {
    "DOD": "Saldo de deuda (DOD)",
    "DIS": "Desembolsos",
    "AMT": "Amortizaciones",
    "INT": "Pagos de intereses",
    "TDS": "Servicio de la deuda (amort. + intereses)",
    "NFL": "Flujos netos (desembolsos − amort.)",
    "NTR": "Transferencias netas (flujos netos − intereses)",
}
# Medidas que IDS publica con proyecciones (compromisos ya contratados).
PROJECTED_MEASURES = {"DIS", "AMT", "INT", "TDS", "NFL", "NTR"}

DEBTORS = {
    "PPG": {"label": "Público y con garantía pública (PPG)", "suffix": "", "total": "DPPG"},
    "GG": {"label": "Gobierno general", "suffix": ".GG", "total": "DEGG"},
    "PS": {"label": "Sector público", "suffix": ".PS", "total": "DEPS"},
    "PRVG": {"label": "Privado con garantía pública", "suffix": ".PRVG", "total": "PRPG"},
}

# Descomposición exhaustiva y sin solapamiento de la deuda PPG por acreedor.
CREDITORS = {
    "MLAT": "Multilateral",
    "BLAT": "Bilateral",
    "PBND": "Bonos",
    "PCBK": "Bancos comerciales",
    "PROP": "Otros privados",
}
IMF_LABEL = "FMI"
CREDITOR_COLORS = {
    "Multilateral": "#257de0",
    "Bilateral": "#f47230",
    "Bonos": "#00b894",
    "Bancos comerciales": "#f2a600",
    "Otros privados": "#ee7fac",
    IMF_LABEL: "#6a4ce2",
}

CONDITIONS = {
    "INR": ("Tasa de interés promedio", "%"),
    "MAT": ("Plazo de vencimiento promedio", "años"),
    "GPA": ("Período de gracia promedio", "años"),
    "GRE": ("Elemento de donación promedio", "%"),
}

FONPLATA_COUNTRIES = ["ARG", "BOL", "BRA", "PRY"]
DEFAULT_COUNTRY = "ARG"


def series_code(measure: str, creditor: str, debtor: str) -> str:
    return f"DT.{measure}.{creditor}{DEBTORS[debtor]['suffix']}.CD"


def total_code(measure: str, debtor: str) -> str:
    return f"DT.{measure}.{DEBTORS[debtor]['total']}.CD"


# ---------------------------------------------------------------------------
# Carga
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner="Cargando International Debt Statistics…")
def load_ids() -> pd.DataFrame:
    df = pd.read_parquet(IDS_DIR / "ids_long.parquet")
    df["year"] = df["year"].astype(int)
    return df


@st.cache_resource(show_spinner=False)
def load_series_catalog() -> pd.DataFrame:
    return pd.read_parquet(IDS_DIR / "ids_series.parquet")


@st.cache_resource(show_spinner=False)
def load_gdp() -> pd.DataFrame:
    return pd.read_parquet(IDS_DIR / "gdp.parquet")


@st.cache_data(show_spinner=False)
def load_metadata() -> dict:
    path = IDS_DIR / "metadata.json"
    return json.loads(path.read_text()) if path.exists() else {}


def countries() -> dict[str, str]:
    """Código → nombre, con los países de foco FONPLATA primero."""

    meta = load_metadata()
    names = meta.get("paises", {})
    ordered = [c for c in FONPLATA_COUNTRIES if c in names]
    ordered += sorted((c for c in names if c not in ordered and c != "LAC"), key=lambda c: names[c])
    if "LAC" in names:
        ordered.append("LAC")
    return {c: names[c] for c in ordered}


def last_observed_year(country_code: str | None = None) -> int:
    """Último año con datos observados (no proyectados) del saldo PPG."""

    df = load_ids()
    sel = df[(df["series_code"] == "DT.DOD.DPPG.CD") & (df["counterpart_code"] == "WLD")]
    if country_code:
        sel = sel[sel["country_code"] == country_code]
    return int(sel["year"].max()) if not sel.empty else 2025


def vintage(country_code: str) -> str:
    df = load_ids()
    v = df.loc[df["country_code"] == country_code, "vintage"]
    return str(v.iloc[0]) if not v.empty else ""


def get_series(
    codes: list[str],
    country_codes: list[str] | None = None,
    counterparts: list[str] | None = None,
) -> pd.DataFrame:
    df = load_ids()
    mask = df["series_code"].isin(codes)
    if country_codes is not None:
        mask &= df["country_code"].isin(country_codes)
    if counterparts is not None:
        mask &= df["counterpart_code"].isin(counterparts)
    out = df.loc[mask].copy()
    for col in ("series_code", "country_code", "country", "counterpart_code", "counterpart", "counterpart_type", "vintage"):
        if col in out.columns:
            out[col] = out[col].astype(str)
    return out


def gdp_for(country_code: str) -> pd.Series:
    gdp = load_gdp()
    g = gdp[gdp["country_code"] == country_code].set_index("year")["gdp_usd"]
    return g


# ---------------------------------------------------------------------------
# Vistas analíticas
# ---------------------------------------------------------------------------
def debt_by_creditor(country_code: str, measure: str, debtor: str, include_imf: bool) -> pd.DataFrame:
    """Serie anual por tipo de acreedor (contra el total mundial)."""

    codes = {series_code(measure, c, debtor): label for c, label in CREDITORS.items()}
    imf_code = f"DT.{measure}.DIMF.CD"
    if include_imf:
        codes[imf_code] = IMF_LABEL
    df = get_series(list(codes), [country_code], ["WLD"])
    df["creditor"] = df["series_code"].map(codes)
    return df[["year", "creditor", "value"]]


def debt_total(country_code: str, measure: str, debtor: str) -> pd.Series:
    df = get_series([total_code(measure, debtor)], [country_code], ["WLD"])
    return df.set_index("year")["value"]


def debt_by_multilateral(country_code: str, measure: str, debtor: str) -> pd.DataFrame:
    df = get_series([total_code(measure, debtor)], [country_code])
    df = df[df["counterpart_code"] != "WLD"]
    return df[["year", "counterpart", "counterpart_type", "value"]]


def fold_multilaterals(df: pd.DataFrame, keep: list[str], include_imf: bool) -> pd.DataFrame:
    """Agrupa los acreedores fuera de ``keep`` en "Otros" (máx. 8 colores)."""

    out = df.copy()
    if not include_imf:
        out = out[out["counterpart"] != "IMF"]
    out["group"] = out["counterpart"].where(out["counterpart"].isin(keep + ["IMF"]), "Otros")
    return out.groupby(["year", "group"], as_index=False)["value"].sum()


def conditions(country_codes: list[str], indicator: str, counterparts: list[str]) -> pd.DataFrame:
    """Condiciones promedio de nuevos compromisos.

    IDS publica 0 en los años sin compromisos nuevos con ese acreedor; esos ceros
    no son tasas/plazos reales, así que se descartan cuando el compromiso es 0.
    """

    df = get_series([f"DT.{indicator}.DPPG"], country_codes, counterparts)
    com = get_series(["DT.COM.DPPG.CD"], country_codes, counterparts)
    com = com.set_index(["country_code", "counterpart_code", "year"])["value"]
    key = pd.MultiIndex.from_frame(df[["country_code", "counterpart_code", "year"]])
    df["commitments"] = com.reindex(key).to_numpy()
    df = df[df["commitments"].fillna(0) > 0]
    return df[["year", "country_code", "country", "counterpart", "value", "commitments"]]


def commitments(country_codes: list[str]) -> pd.DataFrame:
    df = get_series(["DT.COM.DPPG.CD"], country_codes)
    return df[["year", "country_code", "country", "counterpart_code", "counterpart", "value"]]
