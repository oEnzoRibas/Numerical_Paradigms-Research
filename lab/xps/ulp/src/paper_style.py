"""
paper_style.py
Identidade visual padronizada para todas as figuras do artigo.
Paleta: Semântica Agrupada (Twin-Tone Logic: extremos opostos, empates quentes, arredondamentos frios).

Uso:
    import paper_style as ps
"""

from pathlib import Path
from cycler import cycler
import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm

# ==============================================================================
# 1. PALETA SEMÂNTICA AGRUPADA (Twin-Tone Logic)
# ==============================================================================
PALETTE = {
    # Estados de arredondamento (Heatmaps / Regiões)
    "absorbed":     "#C81E3A",  # Carmim profundo (extremo absorvido)
    "tie_down":     "#EA580C",  # Laranja queimado (empate para baixo - família quente)
    "tie_up":       "#FBBF24",  # Âmbar luminoso (empate para cima - família quente)
    "rounded_down": "#4338CA",  # Índigo escuro (arredondamento comum baixo - família fria)
    "rounded_up":   "#93C5FD",  # Azul-celeste claro (arredondamento comum alto - família fria)
    "preserved":    "#0D9488",  # Teal profundo (extremo preservado)

    # Tokens semânticos de alto contraste para linhas/marcadores no branco
    "primary":      "#0D9488",  # Teal profundo
    "secondary":    "#4338CA",  # Índigo escuro
    "danger":       "#C81E3A",  # Carmim profundo
    "warning":      "#EA580C",  # Laranja queimado
    "info":         "#0284C7",  # Azul cobalto

    # Neutros e tipografia
    "ink":          "#111827",  # Texto principal e eixos
    "muted":        "#4B5563",  # Rótulos secundários e moldura
    "grid":         "#E5E7EB",  # Grade sutil sobre fundo branco
    "accent":       "#0F172A",  # Trajetórias, curvas sobrepostas e marcadores-alvo
    "white":        "#FFFFFF",
}

# Aliases de compatibilidade
RED          = PALETTE["absorbed"]
ORANGE       = PALETTE["tie_down"]
PURPLE       = PALETTE["tie_up"]
LIGHT_PURPLE = PALETTE["rounded_down"]
YELLOW       = PALETTE["rounded_up"]
GREEN        = PALETTE["preserved"]

# Ordem canônica dos estados [0..5]
STATE_KEYS = [
    "absorbed",
    "tie_down",
    "tie_up",
    "rounded_down",
    "rounded_up",
    "preserved",
]

STATE_LABELS = [
    "Absorbed",
    "Tie down",
    "Tie up",
    "Rounded down",
    "Rounded up",
    "Preserved",
]

STATE_COLORS = [PALETTE[k] for k in STATE_KEYS]
STATE_CMAP = ListedColormap(STATE_COLORS)
STATE_NORM = BoundaryNorm(np.arange(-0.5, len(STATE_COLORS) + 0.5, 1), STATE_CMAP.N)

# Ciclo padrão para gráficos de linha/dispersão (alto contraste sobre fundo branco)
SERIES_COLORS = [
    PALETTE["primary"],    # #0D9488 (Teal profundo)
    PALETTE["secondary"],  # #4338CA (Índigo escuro)
    PALETTE["danger"],     # #C81E3A (Carmim profundo)
    PALETTE["warning"],    # #EA580C (Laranja queimado)
    PALETTE["info"],       # #0284C7 (Azul cobalto)
    PALETTE["ink"],        # #111827 (Preto-ardósia)
]

SERIES_LINESTYLES = ["-", "--", "-.", ":", (0, (5, 1.5)), (0, (3, 1, 1, 1))]
SERIES_MARKERS = ["o", "s", "^", "D", "v", "P"]

# ==============================================================================
# 2. DIMENSÕES PADRÃO PARA LATEX (IEEE / ACM / Artigo Científico)
# ==============================================================================
WIDTH_SINGLE_COL = 3.50   # 1 coluna (two-column layout)
WIDTH_DOUBLE_COL = 7.16   # 2 colunas / largura total de texto
WIDTH_WIDE       = 9.50   # Mapas densos / figuras panorâmicas

FIG_SIZES = {
    "single":      (WIDTH_SINGLE_COL, 2.50),
    "single_tall": (WIDTH_SINGLE_COL, 3.20),
    "double":      (WIDTH_DOUBLE_COL, 3.40),
    "grid_3x1":    (WIDTH_DOUBLE_COL, 4.80),
    "heatmap":     (WIDTH_WIDE, 4.60),
    "square":      (4.20, 4.20),
}

# ==============================================================================
# 3. ESTILO GLOBAL MATPLOTLIB (Computer Modern / LaTeX)
# ==============================================================================
def apply_paper_style(base_font_size: float = 10.0) -> None:
    """
    Aplica globalmente a tipografia Computer Modern (LaTeX), ciclo de cores,
    espessuras de linha e parâmetros de exportação vetorial.
    """
    mpl.rcParams.update({
        # Tipografia LaTeX
        "font.family": "serif",
        "font.serif": ["CMU Serif", "Computer Modern Roman", "DejaVu Serif"],
        "mathtext.fontset": "cm",

        # Hierarquia tipográfica proporcional ao documento
        "font.size": base_font_size,
        "axes.titlesize": base_font_size * 1.15,
        "axes.labelsize": base_font_size,
        "xtick.labelsize": base_font_size * 0.90,
        "ytick.labelsize": base_font_size * 0.90,
        "legend.fontsize": base_font_size * 0.88,
        "legend.title_fontsize": base_font_size * 0.95,

        # Cores base
        "text.color": PALETTE["ink"],
        "axes.labelcolor": PALETTE["ink"],
        "xtick.color": PALETTE["ink"],
        "ytick.color": PALETTE["ink"],
        "axes.edgecolor": PALETTE["muted"],
        "axes.linewidth": 0.75,
        "axes.facecolor": PALETTE["white"],
        "figure.facecolor": PALETTE["white"],

        # Ciclo padrão de séries (cor + estilo de linha sincronizados)
        "axes.prop_cycle": cycler(color=SERIES_COLORS) + cycler(linestyle=SERIES_LINESTYLES),

        # Eixos, ticks e grades
        "axes.spines.top": False,
        "axes.spines.right": False,
        "xtick.major.size": 3.5,
        "ytick.major.size": 3.5,
        "xtick.major.width": 0.75,
        "ytick.major.width": 0.75,
        "xtick.major.pad": 5,
        "ytick.major.pad": 5,
        "grid.color": PALETTE["grid"],
        "grid.linestyle": ":",
        "grid.linewidth": 0.7,

        # Linhas e marcadores
        "lines.linewidth": 1.5,
        "lines.markersize": 5.0,

        # Legendas
        "legend.frameon": False,
        "legend.handlelength": 1.5,
        "legend.handletextpad": 0.5,
        "legend.columnspacing": 1.4,

        # Exportação de alta qualidade (PDF vetorial sem fontes Type 3 + PNG 600 DPI)
        "figure.dpi": 150,
        "savefig.dpi": 600,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.04,
        "savefig.facecolor": PALETTE["white"],
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })


# ==============================================================================
# 4. HELPER PADRÃO DE EXPORTAÇÃO
# ==============================================================================
def save_figure(fig: plt.Figure, output_dir: str | Path, name: str) -> Path:
    """Salva simultaneamente em PDF (vetorial) e PNG (600 DPI) no diretório alvo."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path / f"{name}.pdf")
    fig.savefig(out_path / f"{name}.png")
    return out_path


# Aplica automaticamente ao importar o módulo
apply_paper_style(base_font_size=10.0)