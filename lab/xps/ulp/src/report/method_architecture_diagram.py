from __future__ import annotations

from pathlib import Path
import sys

import matplotlib as mpl
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch


def _load_paper_style():
    module_path = Path(__file__).resolve()
    src_dir = next(
        (parent for parent in module_path.parents if (parent / "paper_style.py").is_file()),
        None,
    )
    if src_dir is None:
        raise ImportError("Could not locate paper_style.py in parent directories.")
    if str(src_dir) not in sys.path:
        sys.path.insert(0, str(src_dir))

    import paper_style as ps
    return ps


ps = _load_paper_style()


def _tint(hex_color: str, amount: float = 0.92) -> str:
    rgb = mcolors.to_rgb(hex_color)
    blended = tuple(c + (1.0 - c) * amount for c in rgb)
    return mcolors.to_hex(blended)


def _draw_container(
    ax: plt.Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    tag: str,
    title: str,
    accent: str,
) -> None:
    base_fs = float(mpl.rcParams.get("font.size", 8.5))

    outer = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.012,rounding_size=0.08",
        facecolor=_tint(accent, 0.95),
        edgecolor=accent,
        linewidth=1.15,
        zorder=1,
    )
    ax.add_patch(outer)

    pill_w = 0.62
    pill_h = 0.22
    pill_x = x + 0.12
    pill_y = y + h - pill_h - 0.13
    pill = FancyBboxPatch(
        (pill_x, pill_y),
        pill_w,
        pill_h,
        boxstyle="round,pad=0.008,rounding_size=0.05",
        facecolor=accent,
        edgecolor="none",
        zorder=2,
    )
    ax.add_patch(pill)
    ax.text(
        pill_x + pill_w / 2.0,
        pill_y + pill_h / 2.0,
        tag,
        ha="center",
        va="center",
        fontsize=base_fs * 0.62,
        fontweight="bold",
        color=ps.PALETTE["white"],
        zorder=3,
    )

    ax.text(
        pill_x + pill_w + 0.08,
        pill_y + pill_h / 2.0,
        title,
        ha="left",
        va="center",
        fontsize=base_fs * 0.72,
        fontweight="bold",
        color=ps.PALETTE["ink"],
        zorder=3,
    )


def _draw_chip(
    ax: plt.Axes,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    detail: str,
    accent: str,
    mono: bool = False,
) -> tuple[float, float, float, float]:
    base_fs = float(mpl.rcParams.get("font.size", 8.5))

    card = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle="round,pad=0.008,rounding_size=0.05",
        facecolor=ps.PALETTE["white"],
        edgecolor=ps.PALETTE["grid"],
        linewidth=0.85,
        zorder=3,
    )
    ax.add_patch(card)

    stripe = FancyBboxPatch(
        (x, y + 0.03),
        0.055,
        h - 0.06,
        boxstyle="round,pad=0.0,rounding_size=0.02",
        facecolor=accent,
        edgecolor="none",
        zorder=4,
    )
    ax.add_patch(stripe)

    ax.text(
        x + 0.12,
        y + h * 0.66,
        title,
        ha="left",
        va="center",
        fontsize=base_fs * 0.70,
        fontweight="bold",
        family="monospace" if mono else None,
        color=ps.PALETTE["ink"],
        zorder=5,
    )
    ax.text(
        x + 0.12,
        y + h * 0.28,
        detail,
        ha="left",
        va="center",
        fontsize=base_fs * 0.59,
        color=ps.PALETTE["muted"],
        zorder=5,
    )
    return (x, x + w, y, y + h)


def _connect(
    ax: plt.Axes,
    p0: tuple[float, float],
    p1: tuple[float, float],
    label: str = "",
    rad: float = 0.0,
    color: str | None = None,
) -> None:
    col = color or ps.PALETTE["ink"]
    base_fs = float(mpl.rcParams.get("font.size", 8.5))
    arr = FancyArrowPatch(
        p0,
        p1,
        connectionstyle=f"arc3,rad={rad}",
        arrowstyle="-|>",
        mutation_scale=9.5,
        linewidth=1.1,
        color=col,
        zorder=6,
    )
    ax.add_patch(arr)
    if label:
        mx = 0.5 * (p0[0] + p1[0])
        my = 0.5 * (p0[1] + p1[1]) + 0.14
        ax.text(
            mx,
            my,
            label,
            ha="center",
            va="center",
            fontsize=base_fs * 0.61,
            fontweight="bold",
            color=col,
            bbox=dict(
                boxstyle="round,pad=0.14,rounding_size=0.04",
                facecolor=ps.PALETTE["white"],
                edgecolor=ps.PALETTE["grid"],
                linewidth=0.6,
            ),
            zorder=7,
        )


def plot_reproduction_architecture(
    output_dir: str | Path | None = None,
    output_name: str = "reproduction_architecture",
    show: bool = True,
) -> plt.Figure:
    """
    Generate Figure 3.3: Clean layered software architecture diagram showing
    parameterized notebooks, reusable IEEE-754 core modules, and dual output paths.
    """
    c_in = ps.PALETTE["muted"]
    c_core = ps.PALETTE["primary"]
    c_vis = ps.PALETTE.get("secondary", ps.PALETTE["info"])
    c_out = ps.PALETTE["info"]

    fig, ax = plt.subplots(figsize=(ps.WIDTH_DOUBLE_COL, 3.25))
    ax.set_xlim(0.0, 10.0)
    ax.set_ylim(0.0, 3.70)
    ax.axis("off")

    # Column 1: Experiment Configuration Layer (Notebooks)
    _draw_container(ax, 0.10, 0.18, 2.55, 3.12, "LAYER 1", "Experiment Drivers", c_in)

    _draw_chip(
        ax, 0.23, 2.25, 2.29, 0.56,
        "Increment Families",
        r"$\mathcal{C}_2, \mathcal{C}_{\mathrm{odd}}, \mathcal{C}_{\mathrm{even}}, \mathcal{C}_{\mathrm{dyadic}}, \mathcal{C}_3$",
        c_in,
    )
    _draw_chip(
        ax, 0.23, 1.56, 2.29, 0.56,
        "Precision & Domain",
        r"$\mathtt{float32}$ / $\mathtt{float64}$, $[x_{\min}, x_{\max}]$",
        c_in,
    )
    _draw_chip(
        ax, 0.23, 0.87, 2.29, 0.56,
        "Reproducible Seeds",
        r"$\mathtt{default\_rng(42)}$ + exact sweeps",
        c_in,
    )
    _draw_chip(
        ax, 0.23, 0.30, 2.29, 0.44,
        "Notebooks (01–10)",
        "Thin parameter-only entrypoints",
        c_in,
    )

    # Column 2: Core Numerical & Visualization Engine (src/report/)
    _draw_container(ax, 3.25, 0.18, 3.50, 3.12, "LAYER 2", r"Core Engine ($\mathtt{src/report/}$)", c_core)

    _draw_chip(
        ax, 3.39, 2.25, 3.22, 0.56,
        "IEEE-754 RNE Arithmetic Kernel",
        r"Typed $\mathtt{np.add/subtract}$, $\mathtt{np.spacing(y)}$",
        c_core,
    )
    _draw_chip(
        ax, 3.39, 1.56, 3.22, 0.56,
        "Six-State Regime Classifier",
        "Preserved, Up/Down, Tie Up/Down, Absorbed",
        c_core,
    )
    _draw_chip(
        ax, 3.39, 0.87, 3.22, 0.56,
        "2D & 3D Rendering Modules",
        r"$\mathtt{absorption\_maps}$, $\mathtt{relative\_error\_3d}$",
        c_vis,
    )
    _draw_chip(
        ax, 3.39, 0.30, 3.22, 0.44,
        "paper_style.py",
        "Unified palette, LaTeX fonts & DPI export",
        c_vis,
        mono=True,
    )

    # Column 3: Verified Research Outputs
    _draw_container(ax, 7.35, 0.18, 2.55, 3.12, "LAYER 3", "Verified Artifacts", c_out)

    _draw_chip(
        ax, 7.48, 2.15, 2.29, 0.66,
        "Publication Figures",
        "Vector PDF + 600-DPI PNG",
        c_out,
    )
    _draw_chip(
        ax, 7.48, 1.32, 2.29, 0.66,
        "Interactive 3D Surfaces",
        "Interactive WebGL HTML scenes",
        c_vis,
    )
    _draw_chip(
        ax, 7.48, 0.49, 2.29, 0.66,
        "Validation Enumerations",
        r"Exact counts ($780$ & $1{,}611$ suites)",
        c_core,
    )

    # Inter-layer Flow Connectors
    _connect(ax, (2.67, 2.10), (3.23, 2.10), label="Config")
    _connect(ax, (2.67, 1.25), (3.23, 1.25), label="Grids")

    _connect(ax, (6.77, 2.48), (7.33, 2.48), label="Matplotlib")
    _connect(ax, (6.77, 1.65), (7.33, 1.65), label="Plotly")
    _connect(ax, (6.77, 0.82), (7.33, 0.82), label="Tables")

    ax.set_title(
        "Decoupled Software Architecture for Reproducible IEEE-754 Experiments",
        loc="left",
        pad=6,
        fontsize=mpl.rcParams["axes.titlesize"],
        color=ps.PALETTE["ink"],
    )

    fig.tight_layout()

    if output_dir is not None:
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        ps.save_figure(fig, out_path, output_name)

    if show:
        try:
            from IPython import get_ipython
            from IPython.display import display
            if get_ipython() is not None:
                display(fig)
            else:
                plt.show()
        except Exception:
            plt.show()
    plt.close(fig)
    return fig


if __name__ == "__main__":
    plot_reproduction_architecture(output_dir=Path("figs/00_method"), show=False)