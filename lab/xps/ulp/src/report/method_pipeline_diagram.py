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


def _tint(hex_color: str, amount: float = 0.88) -> str:
    """Blend a palette color toward white for clean, low-glare card fills."""
    rgb = mcolors.to_rgb(hex_color)
    blended = tuple(c + (1.0 - c) * amount for c in rgb)
    return mcolors.to_hex(blended)


def _draw_node(
    ax: plt.Axes,
    center: tuple[float, float],
    width: float,
    height: float,
    title: str,
    subtitle: str,
    accent_color: str,
    fill_tint: float = 0.90,
) -> tuple[float, float, float, float]:
    cx, cy = center
    x0 = cx - width / 2.0
    y0 = cy - height / 2.0

    # Subtle drop shadow for publication depth
    shadow = FancyBboxPatch(
        (x0 + 0.03, y0 - 0.035),
        width,
        height,
        boxstyle="round,pad=0.015,rounding_size=0.07",
        facecolor=ps.PALETTE["grid"],
        edgecolor="none",
        alpha=0.55,
        zorder=2,
    )
    ax.add_patch(shadow)

    box = FancyBboxPatch(
        (x0, y0),
        width,
        height,
        boxstyle="round,pad=0.015,rounding_size=0.07",
        facecolor=_tint(accent_color, fill_tint),
        edgecolor=accent_color,
        linewidth=1.1,
        zorder=3,
    )
    ax.add_patch(box)

    base_fs = float(mpl.rcParams.get("font.size", 8.5))
    ax.text(
        cx,
        cy + height * 0.17,
        title,
        ha="center",
        va="center",
        fontsize=base_fs * 0.90,
        fontweight="bold",
        color=ps.PALETTE["ink"],
        zorder=4,
    )
    ax.text(
        cx,
        cy - height * 0.21,
        subtitle,
        ha="center",
        va="center",
        fontsize=base_fs * 0.80,
        color=ps.PALETTE["muted"],
        zorder=4,
    )
    return (x0, x0 + width, y0, y0 + height)


def _draw_arrow(
    ax: plt.Axes,
    start: tuple[float, float],
    end: tuple[float, float],
    label: str = "",
    label_offset: tuple[float, float] = (0.0, 0.14),
    badge_accent: str | None = None,
    rad: float = 0.0,
) -> None:
    arrow = FancyArrowPatch(
        start,
        end,
        connectionstyle=f"arc3,rad={rad}",
        arrowstyle="-|>",
        mutation_scale=9.5,
        linewidth=1.05,
        color=ps.PALETTE["ink"],
        zorder=2,
    )
    ax.add_patch(arrow)

    if label:
        mx = 0.5 * (start[0] + end[0]) + label_offset[0]
        my = 0.5 * (start[1] + end[1]) + label_offset[1]
        base_fs = float(mpl.rcParams.get("font.size", 8.5))
        bbox_props = None
        if badge_accent is not None:
            bbox_props = dict(
                boxstyle="round,pad=0.18,rounding_size=0.05",
                facecolor=_tint(badge_accent, 0.84),
                edgecolor=badge_accent,
                linewidth=0.65,
            )
        ax.text(
            mx,
            my,
            label,
            ha="center",
            va="center",
            fontsize=base_fs * 0.74,
            fontweight="bold" if badge_accent else "normal",
            color=ps.PALETTE["ink"],
            bbox=bbox_props,
            zorder=5,
        )


def plot_rounding_pipeline_diagram(
    output_dir: str | Path | None = None,
    output_name: str = "rounding_pipeline",
    show: bool = True,
) -> plt.Figure:
    """
    Generate Figure 3.1: Computational evaluation order and IEEE-754 RNE
    rounding events (R0..R4) styled with paper_style.py.
    """
    c_neutral = ps.PALETTE["muted"]
    c_primary = ps.PALETTE["primary"]
    c_secondary = ps.PALETTE.get("secondary", ps.PALETTE["info"])
    c_info = ps.PALETTE["info"]
    c_warn = ps.PALETTE.get("warning", ps.PALETTE["accent"])
    c_danger = ps.PALETTE["danger"]

    fig, ax = plt.subplots(figsize=(ps.WIDTH_DOUBLE_COL, 2.55))
    ax.set_xlim(0.0, 10.0)
    ax.set_ylim(0.0, 3.50)
    ax.axis("off")

    # Top path: input x -> x_hat -> materialized y = fl(g(x_hat))
    b_x = _draw_node(
        ax, (0.88, 2.48), 1.32, 0.74,
        r"Input $x$", r"Domain grid",
        c_neutral, fill_tint=0.92,
    )
    b_xhat = _draw_node(
        ax, (3.10, 2.48), 1.52, 0.74,
        r"Stored $\hat{x}$", r"$\hat{x} = \mathrm{fl}(x)$",
        c_info, fill_tint=0.90,
    )
    b_y = _draw_node(
        ax, (5.52, 2.48), 1.84, 0.74,
        r"Materialized $y$", r"$y = \mathrm{fl}(g(\hat{x}))$",
        c_primary, fill_tint=0.89,
    )

    # Bottom path: increment c -> c_hat -> shifted sum s -> recovered f_c(x)
    b_c = _draw_node(
        ax, (0.88, 0.85), 1.32, 0.74,
        r"Increment $c$", r"Family $\mathcal{C}$",
        c_neutral, fill_tint=0.92,
    )
    b_chat = _draw_node(
        ax, (3.10, 0.85), 1.52, 0.74,
        r"Stored $\hat{c}$", r"$\hat{c} = \mathrm{fl}(c)$",
        c_warn, fill_tint=0.89,
    )
    b_s = _draw_node(
        ax, (6.02, 0.85), 1.92, 0.74,
        r"Shifted sum $s$", r"$s = \mathrm{fl}(y + \hat{c})$",
        c_danger, fill_tint=0.90,
    )
    b_fc = _draw_node(
        ax, (8.90, 1.66), 1.82, 0.86,
        r"Recovered $f_c(x)$", r"$\mathrm{fl}(s - y)$",
        c_secondary, fill_tint=0.89,
    )

    _draw_arrow(
        ax, (b_x[1], 2.48), (b_xhat[0], 2.48),
        label=r"$\mathrm{R}_0$: cast", label_offset=(0.0, 0.25), badge_accent=c_neutral,
    )
    _draw_arrow(
        ax, (b_xhat[1], 2.48), (b_y[0], 2.48),
        label=r"$\mathrm{R}_2$: $g(\hat{x})$", label_offset=(0.0, 0.25), badge_accent=c_primary,
    )
    _draw_arrow(
        ax, (b_c[1], 0.85), (b_chat[0], 0.85),
        label=r"$\mathrm{R}_1$: repr.", label_offset=(0.0, -0.27), badge_accent=c_warn,
    )
    _draw_arrow(
        ax, (b_chat[1], 0.85), (b_s[0], 0.85),
        label=r"$\mathrm{R}_3$: alignment", label_offset=(0.0, -0.27), badge_accent=c_danger,
    )

    _draw_arrow(
        ax, (5.52, b_y[2]), (5.82, b_s[3]),
        label=r"$\mathrm{ulp}(y)$ ref.", label_offset=(-0.62, 0.02),
    )
    _draw_arrow(
        ax, (b_y[1], 2.38), (b_fc[0], 1.86),
        label="exact reuse", label_offset=(0.05, 0.24), rad=-0.08,
    )
    _draw_arrow(
        ax, (b_s[1], 0.95), (b_fc[0], 1.44),
        label=r"$\mathrm{R}_4$: cancel", label_offset=(0.12, -0.24), badge_accent=c_secondary, rad=0.08,
    )

    ax.set_title(
        r"Deterministic Evaluation Order and Rounding Events in $f_c(x) = \mathrm{fl}(\mathrm{fl}(g(x)+c)-g(x))$",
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
    plot_rounding_pipeline_diagram(output_dir=Path("figs/00_method"), show=False)