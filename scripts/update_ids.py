"""Descarga International Debt Statistics (IDS) del Banco Mundial.

Genera, en ``data/ids/``:

* ``ids_long.parquet``  – formato largo: país × acreedor (counterpart) × serie × año.
* ``ids_series.parquet`` – catálogo de series con la clasificación SC1–SC6.
* ``gdp.parquet``        – PIB corriente (WDI, NY.GDP.MKTP.CD) para calcular % del PIB.
* ``metadata.json``      – edición IDS, fecha de descarga y cobertura.

Uso::

    python scripts/update_ids.py            # descarga completa
    python scripts/update_ids.py --workers 6

La API (``api.worldbank.org/v2/sources/6``) tiene una latencia alta por consulta
(~1 minuto), así que las consultas se agrupan en lotes grandes y se ejecutan en
paralelo. Los países que salieron de IDS (p. ej. Costa Rica, ahora de ingreso
alto) se conservan con los datos de la edición anterior y quedan marcados con
``vintage = "IDS 2024 (legado)"``.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "ids"
LEGACY_DIR = ROOT / "data" / "legacy"
API = "https://api.worldbank.org/v2"

# ---------------------------------------------------------------------------
# Cobertura
# ---------------------------------------------------------------------------
COUNTRIES = {
    "ARG": "Argentina",
    "BOL": "Bolivia",
    "BRA": "Brasil",
    "PRY": "Paraguay",
    "PER": "Perú",
    "COL": "Colombia",
    "ECU": "Ecuador",
    "MEX": "México",
    "DOM": "República Dominicana",
    "GTM": "Guatemala",
    "HND": "Honduras",
    "SLV": "El Salvador",
    "NIC": "Nicaragua",
    "BLZ": "Belice",
    "HTI": "Haití",
    "JAM": "Jamaica",
    "GUY": "Guyana",
    "SUR": "Surinam",
    "DMA": "Dominica",
    "GRD": "Granada",
    "LCA": "Santa Lucía",
    "VCT": "San Vicente y las Granadinas",
    "LAC": "América Latina y el Caribe (excl. ingreso alto)",
}
# Países que ya no publica IDS y se toman de la edición anterior.
LEGACY_COUNTRIES = {"CRI": "Costa Rica"}

COUNTERPARTS = {
    "WLD": ("World", "Total acreedores"),
    "909": ("IDB", "MDB"),
    "920": ("CAF", "MDB"),
    "898": ("FONPLATA", "MDB"),
    "901": ("WB-IBRD", "MDB"),
    "905": ("WB-IDA", "MDB"),
    "902": ("WB-MIGA", "MDB"),
    "910": ("BCIE", "MDB"),
    "906": ("CDB", "MDB"),
    "887": ("NDB", "MDB"),
    "919": ("EIB", "Multilateral - Financiero"),
    "951": ("OPEC", "Otros multilaterales"),
    "988": ("IFAD", "Multilateral - Financiero"),
    "911": ("BIS", "Multilateral - Financiero"),
    "904": ("IIB", "Multilateral - Financiero"),
    "907": ("IMF", "FMI"),
}

FLOW_MEASURES = ["DOD", "DIS", "INT", "AMT", "NFL", "NTR", "TDS"]
CREDITORS = ["BLAT", "MLAT", "PBND", "PCBK", "PROP", "OFFT", "PRVT"]
DEBTOR_SUFFIX = ["", ".GG", ".PS", ".PRVG"]
DEBTOR_TOTALS = ["DPPG", "DEGG", "DEPS", "PRPG"]


def world_series() -> list[str]:
    """Series consultadas sólo contra el total de acreedores (WLD)."""

    codes: list[str] = []
    for m in FLOW_MEASURES:
        for c in CREDITORS:
            for s in DEBTOR_SUFFIX:
                codes.append(f"DT.{m}.{c}{s}.CD")
        for t in DEBTOR_TOTALS:
            codes.append(f"DT.{m}.{t}.CD")
        codes += [f"DT.{m}.MIBR.CD", f"DT.{m}.MIDA.CD"]
    codes += [f"DT.{m}.DIMF.CD" for m in ("DOD", "DIS", "AMT", "INT", "TDS")]
    codes += [f"DT.COM.{c}.CD" for c in ("DPPG", "BLAT", "MLAT", "OFFT", "PRVT", "MIBR", "MIDA")]
    codes += [f"DT.UND.{c}.CD" for c in ("DPPG", "OFFT", "PRVT")]
    codes += [f"DT.{m}.{c}" for m in ("GPA", "GRE", "INR", "MAT") for c in ("DPPG", "OFFT", "PRVT")]
    codes += [
        "DT.DOD.DECT.CD",
        "DT.DOD.DECT.GN.ZS",
        "DT.TDS.DECT.EX.ZS",
        "DT.DOD.DLXF.CD",
        "DT.DOD.DSTC.CD",
        "FI.RES.TOTL.CD",
        "NY.GNP.MKTP.CD",
        "BX.GSR.TOTL.CD",
    ]
    return list(dict.fromkeys(codes))


def counterpart_series() -> list[str]:
    """Series consultadas para cada multilateral (acreedor específico)."""

    codes = [f"DT.{m}.{t}.CD" for m in FLOW_MEASURES for t in DEBTOR_TOTALS]
    codes += ["DT.COM.DPPG.CD", "DT.UND.DPPG.CD"]
    codes += [f"DT.{m}.DPPG" for m in ("GPA", "GRE", "INR", "MAT")]
    return codes


# ---------------------------------------------------------------------------
# Descarga
# ---------------------------------------------------------------------------
SESSION = requests.Session()


def _get(url: str, retries: int = 4) -> dict:
    for attempt in range(retries):
        try:
            resp = SESSION.get(url, timeout=600)
            resp.raise_for_status()
            payload = resp.json()
            if isinstance(payload, list):  # mensaje de error de la API
                raise RuntimeError(json.dumps(payload)[:300])
            return payload
        except Exception as exc:  # noqa: BLE001 - reintentos de red
            if attempt == retries - 1:
                raise
            wait = 10 * (attempt + 1)
            print(f"  reintento {attempt + 1} en {wait}s: {exc}", file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError("unreachable")


def fetch_ids(countries: list[str], series: list[str], counterparts: list[str]) -> pd.DataFrame:
    rows = []
    page = 1
    while True:
        url = (
            f"{API}/sources/6/country/{';'.join(countries)}/series/{';'.join(series)}"
            f"/counterpart-area/{';'.join(counterparts)}/time/all"
            f"?format=json&per_page=50000&page={page}"
        )
        payload = _get(url)
        data = payload["source"]["data"] if isinstance(payload["source"], dict) else payload["source"][0]["data"]
        for rec in data:
            if rec.get("value") is None:
                continue
            var = {v["concept"]: v for v in rec["variable"]}
            rows.append(
                (
                    var["Country"]["id"],
                    var["Counterpart-Area"]["id"],
                    var["Series"]["id"],
                    var["Series"]["value"],
                    int(var["Time"]["value"]),
                    float(rec["value"]),
                )
            )
        if page >= int(payload.get("pages", 1)):
            break
        page += 1
    return pd.DataFrame(
        rows, columns=["country_code", "counterpart_code", "series_code", "series_name_api", "year", "value"]
    ), payload.get("lastupdated")


def fetch_gdp(countries: list[str]) -> pd.DataFrame:
    url = (
        f"{API}/country/{';'.join(countries)}/indicator/NY.GDP.MKTP.CD"
        "?source=2&format=json&per_page=20000&date=1970:2030"
    )
    resp = SESSION.get(url, timeout=600)
    resp.raise_for_status()
    meta, data = resp.json()
    rows = [
        (d["countryiso3code"] or d["country"]["id"], int(d["date"]), float(d["value"]))
        for d in data
        if d.get("value") is not None
    ]
    return pd.DataFrame(rows, columns=["country_code", "year", "gdp_usd"]), meta.get("lastupdated")


def chunks(seq: list[str], size: int) -> list[list[str]]:
    return [seq[i : i + size] for i in range(0, len(seq), size)]


# ---------------------------------------------------------------------------
# Datos heredados (edición anterior, formato ancho)
# ---------------------------------------------------------------------------
LEGACY_COUNTERPART_CODES = {
    "World": "WLD",
    "Inter-American Dev. Bank": "909",
    "Corporacion Andina de Fomento": "920",
    "Plata Basin Financial Dev. Fund": "898",
    "World Bank-IBRD": "901",
    "World Bank-IDA": "905",
    "World Bank-MIGA": "902",
    "Central American Bank for Econ. Integration (BCIE)": "910",
    "Caribbean Dev. Bank": "906",
    "New Development Bank (NDB)": "887",
    "European Investment Bank": "919",
    "OPEC Fund for International Dev.": "951",
    "International Fund for Agricultural Dev.": "988",
    "Bank for International Settlements (BIS)": "911",
    "International Investment Bank (IIB)": "904",
    "International Monetary Fund": "907",
}


def legacy_long(path: Path, column: str, country_code: str, keep_series: set[str]) -> pd.DataFrame:
    df = pd.read_parquet(path, columns=["Counterpart-Area Name", "Series Code", "Series Name", "Time", column])
    df["counterpart_code"] = df["Counterpart-Area Name"].astype(str).str.strip().map(LEGACY_COUNTERPART_CODES)
    df = df.dropna(subset=["counterpart_code"])
    df = df[df["Series Code"].isin(keep_series)]
    df["value"] = pd.to_numeric(df[column], errors="coerce")
    df = df.dropna(subset=["value"])
    return pd.DataFrame(
        {
            "country_code": country_code,
            "counterpart_code": df["counterpart_code"],
            "series_code": df["Series Code"],
            "series_name_api": df["Series Name"],
            "year": df["Time"].astype(int),
            "value": df["value"],
        }
    )


def build_series_catalog(series_names: pd.DataFrame) -> pd.DataFrame:
    """Une los nombres de la API con la clasificación SC1–SC6 del archivo previo."""

    legacy = pd.read_parquet(
        LEGACY_DIR / "IDS_2024_wide.parquet",
        columns=["Series Code", "SC1", "SC2", "SC3", "SC4", "SC5", "SC6"],
    ).drop_duplicates("Series Code")
    legacy = legacy.rename(columns={"Series Code": "series_code"})
    cat = series_names.drop_duplicates("series_code").merge(legacy, on="series_code", how="left")
    cat = cat.rename(columns={"series_name_api": "series_name"})
    # Normalizaciones de etiquetas usadas en la app
    cat["SC2"] = cat["SC2"].replace(
        {"interest payments": "Interest payments", "principal repayments": "Principal repayments"}
    )
    return cat


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    country_codes = list(COUNTRIES)
    jobs = []
    for cc in country_codes:
        for ser in chunks(world_series(), 35):
            jobs.append(([cc], ser, ["WLD"]))
        jobs.append(([cc], counterpart_series(), [c for c in COUNTERPARTS if c != "WLD"]))

    print(f"Descargando IDS: {len(jobs)} consultas, {args.workers} en paralelo…")
    frames, editions = [], set()
    started = time.time()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(fetch_ids, *job): job for job in jobs}
        for i, fut in enumerate(as_completed(futures), 1):
            job = futures[fut]
            df, edition = fut.result()
            frames.append(df)
            editions.add(edition)
            print(f"  [{i}/{len(jobs)}] {job[0][0]} {len(job[1])} series × {len(job[2])} acreedores → {len(df):,} obs "
                  f"({time.time() - started:.0f}s)")

    ids = pd.concat(frames, ignore_index=True)
    ids["vintage"] = "IDS " + (max(e for e in editions if e) if editions else "")

    # Países que salieron de IDS: se conservan los datos anteriores.
    keep_series = set(world_series()) | set(counterpart_series())
    legacy_frames = []
    for code, name in LEGACY_COUNTRIES.items():
        col = f"{'Costa Rica' if code == 'CRI' else name} [{code}]"
        legacy_frames.append(legacy_long(LEGACY_DIR / "IDS_CRI_DOM_2024_wide.parquet", col, code, keep_series))
    if legacy_frames:
        legacy = pd.concat(legacy_frames, ignore_index=True)
        legacy["vintage"] = "IDS 2024 (legado)"
        ids = pd.concat([ids, legacy], ignore_index=True)

    names = {**COUNTRIES, **LEGACY_COUNTRIES}
    ids["country"] = ids["country_code"].map(names)
    ids["counterpart"] = ids["counterpart_code"].map({k: v[0] for k, v in COUNTERPARTS.items()})
    ids["counterpart_type"] = ids["counterpart_code"].map({k: v[1] for k, v in COUNTERPARTS.items()})

    catalog = build_series_catalog(ids[["series_code", "series_name_api"]])
    ids = ids.drop(columns=["series_name_api"]).drop_duplicates(
        ["country_code", "counterpart_code", "series_code", "year"], keep="first"
    )
    for col in ["country_code", "country", "counterpart_code", "counterpart", "counterpart_type", "series_code", "vintage"]:
        ids[col] = ids[col].astype("category")
    ids["year"] = ids["year"].astype("int16")
    ids = ids.sort_values(["country_code", "counterpart_code", "series_code", "year"]).reset_index(drop=True)

    gdp, gdp_updated = fetch_gdp(country_codes + list(LEGACY_COUNTRIES))

    ids.to_parquet(OUT_DIR / "ids_long.parquet", index=False, compression="zstd")
    catalog.to_parquet(OUT_DIR / "ids_series.parquet", index=False, compression="zstd")
    gdp.to_parquet(OUT_DIR / "gdp.parquet", index=False, compression="zstd")

    last_actual = (
        ids[(ids["series_code"] == "DT.DOD.DPPG.CD") & (ids["counterpart_code"] == "WLD")]
        .groupby("country_code", observed=True)["year"].max()
    )
    meta = {
        "fuente": "World Bank – International Debt Statistics (API v2, source 6)",
        "edicion_ids_lastupdated": max(e for e in editions if e) if editions else None,
        "wdi_gdp_lastupdated": gdp_updated,
        "descargado_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "paises": names,
        "paises_legado": LEGACY_COUNTRIES,
        "acreedores": {k: v[0] for k, v in COUNTERPARTS.items()},
        "ultimo_anio_observado": int(last_actual.mode().iloc[0]) if not last_actual.empty else None,
        "observaciones": int(len(ids)),
        "series": int(ids["series_code"].nunique()),
    }
    (OUT_DIR / "metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2))
    print(json.dumps({k: v for k, v in meta.items() if k not in ("paises", "acreedores")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
