# Sectorial MDBs

Tablero en Streamlit sobre la deuda externa de América Latina con los bancos
multilaterales de desarrollo (Banco Mundial, *International Debt Statistics*) y las
aprobaciones por sector reportadas en IATI por FONPLATA, BID, Banco Mundial y CAF.

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Páginas

| Sección | Página | Gráficos |
|---|---|---|
| IDS | Deuda externa | Barras apiladas por tipo de acreedor (millones USD o % del PIB) y barras apiladas al 100% |
| | Multilaterales | Barras apiladas por acreedor multilateral y barras apiladas al 100% (excluye FMI) |
| | Plazos y Tasas | Un multilateral y un indicador (tasa, plazo, gracia, elemento de donación): barras para Argentina, Bolivia, Brasil y Paraguay |
| | Comprometido | Nuevos compromisos por multilateral: barras apiladas para Argentina, Bolivia, Brasil y Paraguay |
| IATI | Financiamiento para el desarrollo | Resumen por fuente, participación, intensidad y Sankey MDB → país |
| | Sectores | Panorama por macro sector, comparador, ficha, matrices de concentración, tabla maestra |
| Datos | Bases de datos | Explorador IDS, calidad de los snapshots IATI, metodología y descargas |

Colores fijos por entidad: FONPLATA `#c1121f`, BID (IADB) `#284b63`, Banco Mundial `#5fa8d3`,
CAF `#29bf12` en IATI; en IDS se mantiene la paleta original por multilateral (IDB `#0b2545`,
CAF `#f4a259`, FONPLATA `#af1d1d`, WB-IBRD `#c0c5ce`, WB-IDA `#7ba6de`, …) definida en `core/theme.py`.

## Datos

```
data/ids/      IDS en formato largo (ids_long.parquet), catálogo de series, PIB (WDI), metadata.json
data/iati/     snapshots IATI: iati_snapshot_2025_11.parquet, iati_snapshot_2026_05.parquet
data/legacy/   bases originales (IDS 2024 en formato ancho y extracciones crudas)
```

### Actualizar IDS (API del Banco Mundial)

```bash
python scripts/update_ids.py            # actualiza sólo si el Banco Mundial publicó una edición nueva
python scripts/update_ids.py --check    # sólo consulta (código de salida 10 si hay edición nueva)
python scripts/update_ids.py --force    # vuelve a descargar todo
```

El script:

1. consulta la fecha de la última edición de IDS en `api.worldbank.org/v2/sources/6` y la compara con
   `data/ids/metadata.json`;
2. descarga las series de deuda (saldo, desembolsos, amortizaciones, intereses, servicio, flujos y
   transferencias netas, compromisos y condiciones) para 22 países de ALC y el agregado regional, contra el
   total de acreedores y 15 acreedores multilaterales, además del PIB de WDI (~207 consultas, 10–30 min);
3. valida la base con `scripts/validate_ids.py`;
4. sólo si la validación no tiene errores reemplaza los archivos de `data/ids/` (escritura atómica).

Costa Rica, que salió de IDS al pasar a ingreso alto, se conserva con la edición 2024.

**Automático:** el workflow `.github/workflows/actualizar_ids.yml` corre el día 10 de cada mes (y a mano desde
la pestaña *Actions*), ejecuta el script y hace commit de `data/ids/` cuando hay una edición nueva.

### Validación

```bash
python scripts/validate_ids.py          # reglas internas
python scripts/validate_ids.py --live   # además contrasta observaciones al azar con la API
```

Reglas: claves únicas y sin vacíos; cobertura por país; identidades contables de IDS (la suma de acreedores
multilateral + bilateral + bonos + bancos + otros privados es igual al total de cada sector deudor;
OFFT = MLAT + BLAT; PRVT = PBND + PCBK + PROP; TDS = AMT + INT; NFL = DIS − AMT; NTR = NFL − INT); la suma de
multilaterales específicos no supera el total multilateral; saldos no negativos; rangos de tasas y plazos; PIB.
En años proyectados las diferencias sólo generan aviso, porque la API no publica todas las partes.

## Estructura del código

```
app.py         navegación (st.navigation)
core/          ids_data.py, iati_data.py, theme.py, dates.py, downloads.py, macrosectores.py
views/         una función render() por página
scripts/       update_ids.py (actualización), validate_ids.py (validación)
```
