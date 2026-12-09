"""Identidad visual compartida: paletas, plantilla Plotly, CSS y componentes."""

from __future__ import annotations

import html
from typing import Iterable, Sequence

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# ---------------------------------------------------------------------------
# Tokens
# ---------------------------------------------------------------------------
SURFACE = "#ffffff"
PAGE = "#f6f7f9"
INK = "#191919"
INK_2 = "#5f6368"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
NEUTRAL = "#a3a3a3"  # "Otros" / referencia
ACCENT = "#1d4f91"

# Paleta categórica de referencia (orden validado para series adyacentes).
CATEGORICAL = [
    "#257de0",  # azul
    "#f47230",  # naranja
    "#00b894",  # aqua
    "#f2a600",  # amarillo
    "#ee7fac",  # magenta
    "#008a17",  # verde
    "#6a4ce2",  # violeta
    "#ec4647",  # rojo
]

# Rampa secuencial (un solo tono, claro → oscuro) para mapas de calor.
SEQUENTIAL = ["#f3f8fe", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]

# Fuentes IATI: color fijo por entidad (validado en orden de apilado).
MDB_ORDER = ["FONPLATA", "IADB", "WorldBank", "CAF"]
MDB_COLORS = {
    "FONPLATA": "#ec4647",
    "IADB": "#257de0",
    "WorldBank": "#00b894",
    "CAF": "#008a17",
}
MDB_LABELS = {"FONPLATA": "FONPLATA", "IADB": "BID", "WorldBank": "Banco Mundial", "CAF": "CAF"}

# Acreedores multilaterales en IDS: mismos tonos por entidad que en IATI.
MULTILATERAL_ORDER = ["IDB", "WB-IBRD", "WB-IDA", "CAF", "FONPLATA", "BCIE", "CDB", "Otros"]
MULTILATERAL_COLORS = {
    "IDB": "#257de0",
    "WB-IBRD": "#00b894",
    "WB-IDA": "#6a4ce2",
    "CAF": "#008a17",
    "FONPLATA": "#ec4647",
    "BCIE": "#f2a600",
    "CDB": "#ee7fac",
    "Otros": NEUTRAL,
    "IMF": "#5f6368",
    "World": INK_2,
}
MULTILATERAL_LABELS = {
    "IDB": "BID",
    "WB-IBRD": "BIRF (Banco Mundial)",
    "WB-IDA": "AIF (Banco Mundial)",
    "WB-MIGA": "MIGA",
    "CAF": "CAF",
    "FONPLATA": "FONPLATA",
    "BCIE": "BCIE",
    "CDB": "BDC (Caribe)",
    "NDB": "NDB",
    "EIB": "BEI",
    "OPEC": "Fondo OPEP",
    "IFAD": "FIDA",
    "BIS": "BPI",
    "IIB": "IIB",
    "IMF": "FMI",
    "World": "Todos los acreedores",
    "Otros": "Otros multilaterales",
}

MACRO_ORDER = [
    "Infraestructura",
    "Social",
    "Productivo",
    "Gobernanza/Público",
    "Ambiental",
    "Multisectorial/Otros",
    "Administrativo / No asignado",
]
MACRO_COLORS = {m: CATEGORICAL[i] for i, m in enumerate(MACRO_ORDER)}


def mdb_color_map(sources: Iterable[str]) -> dict[str, str]:
    """Color por entidad; fuentes desconocidas toman slots libres en orden fijo."""

    color_map: dict[str, str] = {}
    spare = [c for c in CATEGORICAL if c not in MDB_COLORS.values()]
    for s in sources:
        if s in MDB_COLORS:
            color_map[s] = MDB_COLORS[s]
        else:
            color_map[s] = spare[len([k for k in color_map if k not in MDB_COLORS]) % len(spare)]
    return color_map


# ---------------------------------------------------------------------------
# Plotly
# ---------------------------------------------------------------------------
FONT = "Inter, 'Source Sans 3', 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"


def _register_template() -> None:
    tpl = go.layout.Template()
    tpl.layout = go.Layout(
        font=dict(family=FONT, size=13, color=INK),
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        colorway=CATEGORICAL,
        separators=",.",
        margin=dict(l=8, r=8, t=52, b=8),
        title=dict(font=dict(size=15, color=INK), x=0, xanchor="left", y=0.97, yanchor="top"),
        xaxis=dict(
            showgrid=False,
            linecolor=AXIS,
            ticks="outside",
            tickcolor=AXIS,
            ticklen=4,
            tickfont=dict(color=INK_2, size=12),
            title=dict(font=dict(color=INK_2, size=12)),
            zeroline=False,
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor=GRID,
            gridwidth=1,
            zeroline=True,
            zerolinecolor=AXIS,
            zerolinewidth=1,
            linecolor="rgba(0,0,0,0)",
            tickfont=dict(color=INK_2, size=12),
            title=dict(font=dict(color=INK_2, size=12)),
            tickformat=",~r",
        ),
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.09,
            xanchor="left",
            x=0,
            title_text="",
            font=dict(color=INK_2, size=12),
            bgcolor="rgba(0,0,0,0)",
            itemclick="toggleothers",
        ),
        hoverlabel=dict(bgcolor="#ffffff", bordercolor=GRID, font=dict(family=FONT, color=INK, size=12)),
        hovermode="closest",
        bargap=0.22,
        barcornerradius=3,
    )
    tpl.data.bar = [go.Bar(marker=dict(line=dict(color=SURFACE, width=1)))]
    tpl.data.scatter = [go.Scatter(line=dict(width=2), marker=dict(size=8, line=dict(color=SURFACE, width=1.5)))]
    pio.templates["mdb"] = tpl
    pio.templates.default = "plotly_white+mdb"


_register_template()

PLOTLY_CONFIG = {
    "displaylogo": False,
    "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"],
    "toImageButtonOptions": {"format": "png", "scale": 2},
}


def show_chart(fig: go.Figure, *, key: str | None = None, height: int | None = None) -> None:
    if height:
        fig.update_layout(height=height)
    st.plotly_chart(fig, width="stretch", config=PLOTLY_CONFIG, key=key)


def shade_projection(fig: go.Figure, first_projected_year: int | None, last_year: int | None) -> None:
    """Sombrea los años proyectados (IDS publica proyecciones del servicio de deuda)."""

    if first_projected_year is None or last_year is None or first_projected_year > last_year:
        return
    fig.add_vrect(
        x0=first_projected_year - 0.5,
        x1=last_year + 0.5,
        fillcolor="#f1f3f4",
        line_width=0,
        layer="below",
        annotation_text="Proyección",
        annotation_position="top left",
        annotation_font=dict(color=INK_2, size=11),
    )


# ---------------------------------------------------------------------------
# Formato
# ---------------------------------------------------------------------------
def fmt_num(value: float | None, decimals: int = 0) -> str:
    if value is None or value != value:  # NaN
        return "–"
    s = f"{value:,.{decimals}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def fmt_usd(value: float | None) -> str:
    """USD con escala legible (mil millones / millones)."""

    if value is None or value != value:
        return "–"
    a = abs(value)
    if a >= 1e9:
        return f"US$ {fmt_num(value / 1e9, 1)} mil M"
    if a >= 1e6:
        return f"US$ {fmt_num(value / 1e6, 1)} M"
    return f"US$ {fmt_num(value, 0)}"


def fmt_pct(value: float | None, decimals: int = 1) -> str:
    if value is None or value != value:
        return "–"
    return f"{fmt_num(value, decimals)}%"


# ---------------------------------------------------------------------------
# Componentes de interfaz
# ---------------------------------------------------------------------------
_CSS = f"""
<style>
:root {{ --accent: {ACCENT}; --ink: {INK}; --ink2: {INK_2}; --grid: {GRID}; }}
.block-container {{ padding-top: 3.6rem; padding-bottom: 3rem; max-width: 1400px; }}
h1, h2, h3 {{ letter-spacing: -0.01em; }}
h1 {{ font-weight: 700; }}
[data-testid="stSidebar"] {{ border-right: 1px solid var(--grid); }}
[data-testid="stSidebarNav"] a span {{ font-size: 0.95rem; }}
.page-head {{ margin: 0 0 1.1rem 0; }}
.page-head .eyebrow {{ color: var(--accent); font-size: .78rem; font-weight: 700; letter-spacing: .08em;
  text-transform: uppercase; margin-bottom: .2rem; }}
.page-head h1 {{ margin: 0; padding: 0; font-size: 2rem; line-height: 1.2; }}
.page-head p {{ color: var(--ink2); margin: .35rem 0 0 0; font-size: 1rem; max-width: 70ch; }}
.kpi-row {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(165px, 1fr)); gap: 12px; margin: .25rem 0 1.25rem 0; }}
.kpi {{ background: #fff; border: 1px solid var(--grid); border-radius: 10px; padding: 14px 16px; }}
.kpi .label {{ color: var(--ink2); font-size: .8rem; font-weight: 600; text-transform: uppercase; letter-spacing: .04em; }}
.kpi .value {{ color: var(--ink); font-size: clamp(1.1rem, 1.5vw, 1.55rem); font-weight: 700; margin-top: 4px; line-height: 1.2; white-space: nowrap;
  font-variant-numeric: tabular-nums; }}
.kpi .sub {{ color: var(--ink2); font-size: .82rem; margin-top: 2px; }}
.kpi .up {{ color: #006c10; font-weight: 600; }}
.kpi .down {{ color: #b3261e; font-weight: 600; }}
.note {{ color: var(--ink2); font-size: .82rem; }}
.badge {{ display:inline-block; padding: 2px 8px; border-radius: 999px; background: #eef3fb; color: var(--accent);
  font-size: .75rem; font-weight: 600; margin-right: 6px; }}
div[data-testid="stTabs"] button p {{ font-size: .95rem; font-weight: 600; }}
div[data-testid="stDownloadButton"] button {{ font-size: .82rem; padding: .2rem .7rem; min-height: 0; }}
</style>
"""


def inject_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def page_header(title: str, subtitle: str | None = None, eyebrow: str | None = None) -> None:
    parts = ['<div class="page-head">']
    if eyebrow:
        parts.append(f'<div class="eyebrow">{html.escape(eyebrow)}</div>')
    parts.append(f"<h1>{html.escape(title)}</h1>")
    if subtitle:
        parts.append(f"<p>{html.escape(subtitle)}</p>")
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)


def kpi_row(items: Sequence[dict]) -> None:
    """Fila de indicadores. Cada item: label, value, sub (opcional), delta (opcional, número)."""

    cards = []
    for it in items:
        sub = it.get("sub") or ""
        delta = it.get("delta")
        delta_html = ""
        if delta is not None and delta == delta:
            cls = "up" if delta >= 0 else "down"
            arrow = "▲" if delta >= 0 else "▼"
            delta_html = f'<span class="{cls}">{arrow} {fmt_pct(abs(delta))}</span> '
        cards.append(
            '<div class="kpi">'
            f'<div class="label">{html.escape(it["label"])}</div>'
            f'<div class="value">{html.escape(str(it["value"]))}</div>'
            f'<div class="sub">{delta_html}{html.escape(sub)}</div>'
            "</div>"
        )
    st.markdown(f'<div class="kpi-row">{"".join(cards)}</div>', unsafe_allow_html=True)


def source_note(text: str) -> None:
    st.markdown(f'<div class="note">{html.escape(text)}</div>', unsafe_allow_html=True)
