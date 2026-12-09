# Sectorial MDBs

Tablero en Streamlit sobre la deuda externa de América Latina con los bancos
multilaterales de desarrollo (Banco Mundial, *International Debt Statistics*) y las
aprobaciones por sector reportadas en IATI por FONPLATA, BID, Banco Mundial y CAF.

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Páginas

| Sección | Página | Qué muestra |
|---|---|---|
| — | Inicio | KPIs regionales, peso multilateral por país, aprobaciones IATI |
| Deuda externa · IDS | Deuda por acreedor | Saldo, desembolsos, servicio, flujos netos por tipo de acreedor (USD o % del PIB), comparación entre países |
| | Multilaterales | Deuda con cada MDB (BID, BIRF, AIF, CAF, FONPLATA, BCIE…), ranking y participación |
| | Plazos y tasas | Tasa, plazo, gracia y elemento de donación de nuevos compromisos por acreedor |
| | Compromisos | Nuevos préstamos comprometidos por multilateral |
| Aprobaciones · IATI | Financiamiento | Evolución y participación por fuente, intensidad (ticket vs. total), Sankey MDB → país |
| | Sectores | Panorama por macro sector, comparador, fichas, matrices de concentración, tabla maestra |
| Datos | Bases y descargas | Explorador IDS, calidad de los snapshots IATI, metodología y descargas |

## Datos

```
data/ids/      IDS en formato largo (ids_long.parquet), catálogo de series, PIB (WDI), metadata.json
data/iati/     snapshots IATI: iati_snapshot_2025_11.parquet, iati_snapshot_2026_05.parquet
data/legacy/   bases originales (IDS 2024 en formato ancho y extracciones crudas)
```

### Actualizar IDS

```bash
python scripts/update_ids.py --workers 8
```

Descarga desde `api.worldbank.org/v2/sources/6` las series de deuda (saldo, desembolsos,
amortizaciones, intereses, servicio, flujos y transferencias netas, compromisos y condiciones)
para 22 países de ALC + el agregado regional, contra el total de acreedores y 15 acreedores
multilaterales, además del PIB de WDI. Costa Rica, que salió de IDS al pasar a ingreso alto, se
conserva con la edición 2024.

## Estructura del código

```
app.py         navegación (st.navigation) y tema
core/          ids_data.py, iati_data.py, theme.py, dates.py, downloads.py, macrosectores.py
views/         una función render() por página
scripts/       update_ids.py
```
