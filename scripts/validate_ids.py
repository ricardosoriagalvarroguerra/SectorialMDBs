"""Validación de la base IDS (``data/ids``).

Comprueba que los datos descargados del Banco Mundial sean internamente
consistentes antes de publicarlos en el tablero. ``update_ids.py`` ejecuta
estas mismas reglas y no escribe nada si alguna falla.

Uso::

    python scripts/validate_ids.py           # valida los archivos actuales
    python scripts/validate_ids.py --live    # además contrasta una muestra con la API

Reglas (sólo sobre la edición vigente; Costa Rica, de la edición 2024, se excluye
de las identidades):

* estructura: sin claves duplicadas, sin valores vacíos, años plausibles;
* cobertura: cada país tiene saldo de deuda PPG hasta el último año observado;
* identidades contables de IDS:
    - suma de acreedores excluyentes (MLAT+BLAT+PBND+PCBK+PROP) = total del sector deudor,
    - OFFT = MLAT + BLAT y PRVT = PBND + PCBK + PROP,
    - TDS = AMT + INT, NFL = DIS − AMT, NTR = NFL − INT;
* acreedores específicos: la suma de los multilaterales no supera el total multilateral;
* rangos: saldos no negativos, tasas y plazos dentro de valores posibles;
* PIB: positivo y disponible para los años observados.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
IDS_DIR = ROOT / "data" / "ids"

EXCLUSIVE = ["MLAT", "BLAT", "PBND", "PCBK", "PROP"]
DEBTORS = {"": "DPPG", ".GG": "DEGG", ".PS": "DEPS", ".PRVG": "PRPG"}
FLOWS = ["DOD", "DIS", "AMT", "INT", "TDS", "NFL", "NTR"]
CONDITION_RANGES = {"INR": (0, 30), "MAT": (0, 60), "GPA": (0, 40), "GRE": (-100, 100)}


@dataclass
class Check:
    name: str
    ok: bool
    detail: str
    severity: str = "error"  # error | warning

    def line(self) -> str:
        mark = "OK " if self.ok else ("ERR" if self.severity == "error" else "AVI")
        return f"[{mark}] {self.name}: {self.detail}"


def _tolerance(reference: pd.Series) -> pd.Series:
    # Redondeos de la API: 0,1% del valor o US$ 0,5 millones, lo que sea mayor.
    return (reference.abs() * 1e-3).clip(lower=5e5)


def _wide(df: pd.DataFrame, codes: list[str]) -> pd.DataFrame:
    sub = df[df["series_code"].isin(codes)]
    return sub.pivot_table(index=["country_code", "year"], columns="series_code", values="value", aggfunc="first")


def _identity(df: pd.DataFrame, name: str, total: str, parts: dict[str, int], severity: str = "error") -> Check:
    """Comprueba total = Σ signo·parte donde existen el total y al menos una parte."""

    w = _wide(df, [total, *parts])
    if total not in w or w.empty:
        return Check(name, True, "sin datos para contrastar", "warning")
    w = w.dropna(subset=[total])
    cols = [c for c in parts if c in w]
    w = w.dropna(subset=cols, how="all")
    calc = sum(w[c].fillna(0) * s for c, s in parts.items() if c in w)
    diff = (w[total] - calc).abs()
    bad = diff > _tolerance(w[total])
    if bad.any():
        worst = diff[bad].sort_values(ascending=False).head(3)
        ex = ", ".join(f"{c} {y}: dif {v / 1e6:,.1f} M" for (c, y), v in worst.items())
        return Check(name, False, f"{int(bad.sum())} de {len(w)} país-año no cuadran ({ex})", severity)
    return Check(name, True, f"{len(w)} país-año cuadran", severity)


def validate(ids: pd.DataFrame, gdp: pd.DataFrame, meta: dict | None = None) -> list[Check]:
    checks: list[Check] = []
    for col in ("country_code", "counterpart_code", "series_code", "vintage"):
        ids[col] = ids[col].astype(str)

    # --- Estructura -------------------------------------------------------
    key = ["country_code", "counterpart_code", "series_code", "year"]
    dups = int(ids.duplicated(key).sum())
    checks.append(Check("Claves únicas", dups == 0, f"{dups} duplicados"))
    nulls = int(ids["value"].isna().sum())
    checks.append(Check("Valores no vacíos", nulls == 0, f"{nulls} vacíos"))
    yr_ok = ids["year"].between(1970, 2040).all()
    checks.append(Check("Años plausibles", bool(yr_ok), f"{ids['year'].min()}–{ids['year'].max()}"))

    current = ids[~ids["vintage"].str.contains("legado")]
    world = current[current["counterpart_code"] == "WLD"]

    # --- Cobertura --------------------------------------------------------
    stock = world[world["series_code"] == "DT.DOD.DPPG.CD"]
    last = stock.groupby("country_code")["year"].max()
    expected = int(last.mode().iloc[0]) if not last.empty else None
    lagging = last[last < (expected or 0)]
    checks.append(
        Check(
            "Cobertura por país",
            lagging.empty and len(last) > 0,
            f"{len(last)} economías con saldo PPG hasta {expected}"
            + (f"; atrasadas: {', '.join(f'{c} ({y})' for c, y in lagging.items())}" if not lagging.empty else ""),
            "warning",
        )
    )
    if meta and meta.get("ultimo_anio_observado") and expected:
        prev = int(meta["ultimo_anio_observado"])
        checks.append(
            Check("Último año no retrocede", expected >= prev, f"anterior {prev}, nuevo {expected}")
        )

    # --- Identidades contables -------------------------------------------
    # En años observados una diferencia es un error; en las proyecciones el
    # Banco Mundial no siempre publica todas las partes (p. ej. bonos), así que
    # sólo se avisa.
    rules: list[tuple[str, str, dict[str, int]]] = []
    for suffix, total in DEBTORS.items():
        for m in FLOWS:
            rules.append((f"Σ acreedores = total · {m}{suffix or ' (PPG)'}", f"DT.{m}.{total}.CD",
                          {f"DT.{m}.{c}{suffix}.CD": 1 for c in EXCLUSIVE}))
    for m in FLOWS:
        rules.append((f"OFFT = MLAT + BLAT · {m}", f"DT.{m}.OFFT.CD", {f"DT.{m}.MLAT.CD": 1, f"DT.{m}.BLAT.CD": 1}))
        rules.append((f"PRVT = PBND + PCBK + PROP · {m}", f"DT.{m}.PRVT.CD",
                      {f"DT.{m}.PBND.CD": 1, f"DT.{m}.PCBK.CD": 1, f"DT.{m}.PROP.CD": 1}))
    for c in ["DPPG", *EXCLUSIVE]:
        rules.append((f"TDS = AMT + INT · {c}", f"DT.TDS.{c}.CD", {f"DT.AMT.{c}.CD": 1, f"DT.INT.{c}.CD": 1}))
        rules.append((f"NFL = DIS − AMT · {c}", f"DT.NFL.{c}.CD", {f"DT.DIS.{c}.CD": 1, f"DT.AMT.{c}.CD": -1}))
        rules.append((f"NTR = NFL − INT · {c}", f"DT.NTR.{c}.CD", {f"DT.NFL.{c}.CD": 1, f"DT.INT.{c}.CD": -1}))
    observed = world[world["year"] <= (expected or 9999)]
    projected = world[world["year"] > (expected or 9999)]
    for name, total, parts in rules:
        checks.append(_identity(observed, name, total, parts))
        checks.append(_identity(projected, f"{name} (proyección)", total, parts, "warning"))

    # --- Acreedores específicos ------------------------------------------
    mdb = current[
        (current["series_code"] == "DT.DOD.DPPG.CD") & ~current["counterpart_code"].isin(["WLD", "907"])
    ]
    by_cp = mdb.groupby(["country_code", "year"])["value"].sum()
    mlat = world[world["series_code"] == "DT.DOD.MLAT.CD"].set_index(["country_code", "year"])["value"]
    joined = pd.concat([by_cp.rename("cp"), mlat.rename("mlat")], axis=1).dropna()
    over = joined["cp"] > joined["mlat"] + _tolerance(joined["mlat"])
    checks.append(
        Check(
            "Σ multilaterales específicos ≤ MLAT",
            not over.any(),
            f"{int(over.sum())} de {len(joined)} país-año exceden el total multilateral",
        )
    )

    # --- Rangos -----------------------------------------------------------
    neg = current[current["series_code"].str.startswith("DT.DOD.") & (current["value"] < -1)]
    checks.append(Check("Saldos no negativos", neg.empty, f"{len(neg)} saldos negativos"))
    for ind, (lo, hi) in CONDITION_RANGES.items():
        sub = current[current["series_code"] == f"DT.{ind}.DPPG"]
        out = sub[~sub["value"].between(lo, hi)]
        checks.append(
            Check(f"Rango {ind}", out.empty, f"{len(out)} valores fuera de [{lo}, {hi}] de {len(sub)}", "warning")
        )

    # --- PIB --------------------------------------------------------------
    nonpos = int((gdp["gdp_usd"] <= 0).sum())
    checks.append(Check("PIB positivo", nonpos == 0, f"{nonpos} valores ≤ 0"))
    if expected:
        have = set(gdp.loc[gdp["year"] == expected - 1, "country_code"])
        missing = sorted(set(last.index) - have - {"LAC"})
        checks.append(
            Check(
                "PIB disponible",
                not missing,
                f"PIB {expected - 1} disponible para {len(last) - len(missing)} de {len(last)} economías"
                + (f"; faltan {', '.join(missing)}" if missing else ""),
                "warning",
            )
        )
    return checks


def live_sample(ids: pd.DataFrame, n: int = 6, seed: int | None = None) -> list[Check]:
    """Contrasta observaciones al azar con la API del Banco Mundial."""

    import requests

    rng = random.Random(seed)
    current = ids[~ids["vintage"].astype(str).str.contains("legado")]
    sample = current.iloc[rng.sample(range(len(current)), n)]
    checks = []
    for _, r in sample.iterrows():
        url = (
            f"https://api.worldbank.org/v2/sources/6/country/{r.country_code}/series/{r.series_code}"
            f"/counterpart-area/{r.counterpart_code}/time/YR{r.year}?format=json"
        )
        label = f"{r.country_code} {r.series_code} {r.counterpart_code} {r.year}"
        try:
            src = requests.get(url, timeout=300).json()["source"]
            data = (src if isinstance(src, dict) else src[0])["data"]
            api_value = data[0]["value"] if data else None
        except Exception as exc:  # noqa: BLE001
            checks.append(Check(f"API {label}", False, f"sin respuesta ({exc})", "warning"))
            continue
        ok = api_value is not None and abs(float(api_value) - r.value) <= max(1e-6, abs(r.value) * 1e-6)
        checks.append(Check(f"API {label}", ok, f"base {r.value:,.2f} · API {api_value}"))
    return checks


def report(checks: list[Check]) -> bool:
    for c in checks:
        if not c.ok or c.severity == "error":
            print(c.line())
    errors = [c for c in checks if not c.ok and c.severity == "error"]
    warnings = [c for c in checks if not c.ok and c.severity == "warning"]
    print(f"\n{len(checks)} reglas · {len(errors)} errores · {len(warnings)} avisos")
    return not errors


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--live", action="store_true", help="contrastar una muestra con la API")
    parser.add_argument("--sample", type=int, default=6)
    args = parser.parse_args()

    ids = pd.read_parquet(IDS_DIR / "ids_long.parquet")
    gdp = pd.read_parquet(IDS_DIR / "gdp.parquet")
    checks = validate(ids, gdp)
    if args.live:
        checks += live_sample(ids, args.sample)
    sys.exit(0 if report(checks) else 1)


if __name__ == "__main__":
    main()
