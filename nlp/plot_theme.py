from matplotlib.axes import Axes
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure

# Paleta dark armonizada con PicoCSS v2 (dark) y acentos de Ecos de Birán (#0172ad / #ffcd02)
FIG_BG = "#161b24"
AX_BG = "#161b24"
CARD_BORDER = "#263244"
SPINE_COLOR = "#2c3a4f"
GRID_COLOR = "#253245"

TEXT_PRIMARY = "#eef2f7"
TEXT_MUTED = "#94a3b8"

BRAND_BLUE = "#0172ad"
ACCENT_CYAN = "#38bdf8"
ACCENT_GOLD = "#ffcd02"

SERIES_COLORS = [
    "#38bdf8",  # cyan / azul vivo
    "#fbbf24",  # ámbar / dorado
    "#f87171",  # coral
    "#34d399",  # esmeralda
    "#a78bfa",  # violeta
    "#fb923c",  # naranja
    "#2dd4bf",  # turquesa
    "#f472b6",  # rosa
]

# Mapa de calor oscuro: azul pizarra -> azul marca -> cyan -> dorado pico
BRAND_HEATMAP_CMAP = LinearSegmentedColormap.from_list(
    "biran_dark",
    ["#1b2333", "#0b4f7c", "#0172ad", "#38bdf8", "#ffcd02"],
)


def create_dark_figure(figsize: tuple[float, float], dpi: int = 150) -> Figure:
    """Crea una Figure con fondo oscuro y tight_layout activado."""
    fig = Figure(figsize=figsize, dpi=dpi, facecolor=FIG_BG)
    fig.set_tight_layout(True)
    return fig


def style_axes(
    ax: Axes,
    *,
    title: str | None = None,
    xlabel: str | None = None,
    ylabel: str | None = None,
    grid_axis: str = "y",
    despine: bool = True,
) -> None:
    """Aplica el tema oscuro minimalista (sin caja cerrada) a un eje Matplotlib."""
    ax.set_facecolor(AX_BG)

    if despine:
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
    for spine in ("bottom", "left", "top", "right"):
        if ax.spines[spine].get_visible():
            ax.spines[spine].set_color(SPINE_COLOR)
            ax.spines[spine].set_linewidth(0.9)

    ax.tick_params(colors=TEXT_MUTED, labelsize=9, length=3, width=0.8)
    ax.xaxis.label.set_color(TEXT_MUTED)
    ax.yaxis.label.set_color(TEXT_MUTED)

    if grid_axis:
        ax.grid(
            True,
            axis=grid_axis,
            color=GRID_COLOR,
            linestyle="--",
            linewidth=0.75,
            alpha=0.85,
        )
        ax.set_axisbelow(True)

    if title:
        ax.set_title(
            title,
            color=TEXT_PRIMARY,
            fontsize=11.5,
            fontweight="bold",
            pad=12,
        )
    if xlabel:
        ax.set_xlabel(xlabel, color=TEXT_MUTED, fontsize=9.5, labelpad=6)
    if ylabel:
        ax.set_ylabel(ylabel, color=TEXT_MUTED, fontsize=9.5, labelpad=6)


def style_legend(ax: Axes, **kwargs) -> None:
    """Añade una leyenda discreta integrada en el fondo oscuro."""
    defaults = {
        "frameon": True,
        "facecolor": "#1c2331",
        "edgecolor": SPINE_COLOR,
        "labelcolor": TEXT_PRIMARY,
        "fontsize": 8.8,
    }
    defaults.update(kwargs)
    leg = ax.legend(**defaults)
    if leg is not None:
        leg.get_frame().set_linewidth(0.8)
