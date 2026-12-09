"""Identidad visual compartida: paletas, plantilla Plotly, CSS y componentes."""

from __future__ import annotations

import html
from typing import Iterable

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# ---------------------------------------------------------------------------
# Tokens
# ---------------------------------------------------------------------------
SURFACE = "#ffffff"
INK = "#191919"
INK_2 = "#5f6368"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
ACCENT = "#0b2545"

# Fuentes IATI: colores originales del tablero (color_utils.BASE_SOURCE_COLORS).
MDB_ORDER = ["FONPLATA", "IADB", "WorldBank", "CAF"]
MDB_COLORS = {
    "FONPLATA": "#c1121f",
    "IADB": "#284b63",
    "WorldBank": "#5fa8d3",
    "CAF": "#29bf12",
}

# Acreedores multilaterales en IDS: paleta original (MULTILATERAL_COLOR_MAP).
MULTILATERAL_COLORS = {
    "BIS": "#fff15c",
    "BCIE": "#7cc6fe",
    "CAF": "#f4a259",
    "EIB": "#f1d8a7",
    "IDB": "#0b2545",
    "IFAD": "#2d6a4f",
    "IIB": "#5ca06a",
    "OPEC": "#386641",
    "FONPLATA": "#af1d1d",
    "World": "#6b6b6b",
    "WB-IBRD": "#c0c5ce",
    "WB-IDA": "#7ba6de",
    "WB-MIGA": "#1f78d1",
    "NDB": "#5e2b97",
    "IFC": "#7f3f98",
    # Acreedores nuevos en la edición actual (no existían en la base anterior).
    "CDB": "#9c6644",
    "IMF": "#8B2F2F",
}
# Orden de apilado: los multilaterales de foco primero.
MULTILATERAL_ORDER = [
    "IDB", "WB-IBRD", "WB-IDA", "WB-MIGA", "CAF", "FONPLATA", "BCIE", "CDB",
    "EIB", "IFAD", "IIB", "OPEC", "NDB", "BIS",
]


def mdb_color_map(sources: Iterable[str]) -> dict[str, str]:
    """Color fijo por fuente; fuentes desconocidas toman colores Plotly en orden."""

    import plotly.express as px

    palette = px.colors.qualitative.Plotly + px.colors.qualitative.D3
    color_map: dict[str, str] = {}
    extra = 0
    for s in sources:
        if s in MDB_COLORS:
            color_map[s] = MDB_COLORS[s]
        else:
            color_map[s] = palette[extra % len(palette)]
            extra += 1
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
        bargap=0.2,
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



# ---------------------------------------------------------------------------
# Componentes de interfaz
# ---------------------------------------------------------------------------
_CSS = f"""
<style>
.block-container {{ padding-top: 3rem; padding-bottom: 3rem; max-width: 1400px; }}
h1 {{ font-weight: 600 !important; font-size: 2rem !important; letter-spacing: -0.01em; color: {ACCENT} !important; }}
h2, h3 {{ font-weight: 600 !important; }}
[data-testid="stSidebar"] {{ border-right: 1px solid {GRID}; }}
.page-sub {{ color: {INK_2}; margin: -0.6rem 0 1.2rem 0; font-size: .97rem; max-width: 80ch; }}
.note {{ color: {INK_2}; font-size: .8rem; margin-top: .4rem; }}
div[data-testid="stDownloadButton"] button {{ font-size: .82rem; padding: .2rem .7rem; min-height: 0; }}
</style>
"""


def inject_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def page_header(title: str, subtitle: str | None = None) -> None:
    st.title(title)
    if subtitle:
        st.markdown(f'<div class="page-sub">{html.escape(subtitle)}</div>', unsafe_allow_html=True)


def source_note(text: str) -> None:
    st.markdown(f'<div class="note">{html.escape(text)}</div>', unsafe_allow_html=True)
