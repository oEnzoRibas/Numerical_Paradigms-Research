from __future__ import annotations

from fractions import Fraction
import math
from pathlib import Path
import sys
from typing import Sequence

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch


# ==============================================================================
# 1. PROJECT PATH AND VISUAL STYLE
# ==============================================================================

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


# ==============================================================================
# 2. EXACT ROUND-TO-NEAREST-EVEN GRID HELPER
# ==============================================================================

def _round_to_nearest_even(q: Fraction) -> int:
    """Exact IEEE 754 roundTiesToEven on rational grid ratio q = c / u."""
    floor_q = q.numerator // q.denominator
    rem = q - floor_q
    half = Fraction(1, 2)
    if rem < half:
        return floor_q
    if rem > half:
        return floor_q + 1
    return floor_q if (floor_q % 2 == 0) else (floor_q + 1)


def suggest_representative_u(c_values: Sequence[float], dtype=np.float64) -> float:
    """
    Choose a power-of-two grid spacing `u` near the median increment of `c_values`
    so that q = c / u lands in the visible grid range [0, 6].
    """
    c_med = float(np.median(np.asarray(c_values, dtype=dtype)))
    _, exp_frexp = math.frexp(c_med)
    # Place c_med around q ~ 1..2 on the local grid
    return math.ldexp(1.0, exp_frexp - 1)


# ==============================================================================
# 3. LOCAL FLOATING-POINT GRID SCHEMATIC
# ==============================================================================

def plot_local_grid(
    c_values: Sequence[float] = (1, 3, 5),
    c_labels: Sequence[str] | None = None,
    family_label: str | None = None,
    u: float | None = 2.0,
    dtype=np.float64,
    max_panels: int = 3,
    opaque_legend: bool = True,
    output_dir: str | Path | None = None,
    filename: str = "nearest_grid_ties",
    show: bool = True,
) -> None:
    """
    Generate a schematic diagram of the local floating-point grid {y + k*u}
    illustrating round-to-nearest-even resolution for increments `c_values`
    at local spacing `u`. If `u` is None, automatically picks a power-of-two
    spacing commensurate with `c_values`.
    """
    selected_c = list(c_values[:max_panels])
    if not selected_c:
        raise ValueError("`c_values` must contain at least one increment.")

    selected_labels = (
        list(c_labels[:max_panels])
        if c_labels is not None
        else [f"{float(v):g}" for v in selected_c]
    )

    if u is None:
        u = suggest_representative_u(selected_c, dtype=dtype)
    if u <= 0:
        raise ValueError("Grid spacing `u` must be strictly positive.")

    u_frac = Fraction.from_float(float(dtype(u)))
    cases: list[tuple[str, float, float, int, float]] = []
    max_idx_needed = 4

    for c_raw, lbl in zip(selected_c, selected_labels):
        c_stored = float(dtype(c_raw))
        c_frac = Fraction.from_float(c_stored)
        q_frac = c_frac / u_frac
        k_int = _round_to_nearest_even(q_frac)
        q_float = float(q_frac)
        f_float = float(u_frac * k_int)
        cases.append((lbl, c_stored, q_float, k_int, f_float))
        max_idx_needed = max(max_idx_needed, int(np.ceil(q_float)) + 1, k_int + 1)

    grid = np.arange(max_idx_needed + 1)

    c_grid_line = ps.PALETTE["grid"]
    c_even_node = ps.PALETTE["ink"]
    c_odd_node = ps.PALETTE["muted"]
    c_exact = ps.PALETTE["danger"]
    c_rounded = ps.PALETTE["secondary"]
    c_text = ps.PALETTE["ink"]
    c_subtext = ps.PALETTE["muted"]

    n_panels = len(cases)
    figsize = (
        ps.FIG_SIZES["grid_3x1"]
        if n_panels == 3
        else (ps.WIDTH_DOUBLE_COL, max(2.4, 1.65 * n_panels + 0.6))
    )

    fig, axes = plt.subplots(
        n_panels,
        1,
        figsize=figsize,
        sharex=True,
        gridspec_kw={"hspace": 0.28},
        squeeze=False,
    )
    axes = axes[:, 0]

    for i, (ax, (lbl, c_val, q, k, f)) in enumerate(zip(axes, cases)):
        ax.axhline(0.0, color=c_grid_line, linewidth=1.4, zorder=1)

        for idx in grid:
            is_even = (idx % 2 == 0)
            ax.scatter(
                idx,
                0.0,
                s=75 if is_even else 55,
                facecolor=ps.PALETTE["white"],
                edgecolor=c_even_node if is_even else c_odd_node,
                linewidth=1.6 if is_even else 1.1,
                zorder=3,
            )

        if not np.isclose(q, k, atol=1e-12):
            rad = -0.38 if k > q else 0.38
            arrow = FancyArrowPatch(
                (q, 0.04),
                (k, 0.04),
                connectionstyle=f"arc3,rad={rad}",
                arrowstyle="-|>,head_length=5,head_width=3",
                color=c_rounded,
                linewidth=1.5,
                linestyle="--",
                zorder=4,
            )
            ax.add_patch(arrow)

        ax.scatter(
            q,
            0.0,
            s=95,
            marker="D",
            facecolor=c_exact,
            edgecolor=ps.PALETTE["white"],
            linewidth=1.2,
            zorder=5,
        )
        ax.annotate(
            rf"$q = {q:.3g}$",
            xy=(q, 0.0),
            xytext=(0, -18),
            textcoords="offset points",
            ha="center",
            va="top",
            fontsize=8.5,
            color=c_exact,
            fontweight="bold",
        )

        ax.scatter(
            k,
            0.0,
            s=115,
            marker="o",
            facecolor=c_rounded,
            edgecolor=ps.PALETTE["white"],
            linewidth=1.4,
            zorder=6,
        )
        ax.annotate(
            rf"$k = {k}$",
            xy=(k, 0.0),
            xytext=(0, -31 if np.isclose(q, k, atol=1e-12) else -18),
            textcoords="offset points",
            ha="center",
            va="top",
            fontsize=8.5,
            color=c_rounded,
            fontweight="bold",
        )

        ax.text(
            0.0,
            0.88,
            rf"$\mathbf{{({chr(97 + i)})}}$",
            transform=ax.transAxes,
            ha="left",
            va="center",
            fontsize=9.5,
            color=c_text,
        )

        clean_lbl = lbl.strip("$")
        specs = [
            (0.06, rf"$c = {clean_lbl}$"),
            (0.22, rf"$q = \frac{{c}}{{u}} = {q:.4g}$"),
            (0.45, rf"$k = {k}$"),
            (0.58, rf"$f = uk = {f:.4g}$"),
        ]
        for x_pos, label_str in specs:
            ax.text(
                x_pos,
                0.88,
                label_str,
                transform=ax.transAxes,
                ha="left",
                va="center",
                fontsize=9.0,
                color=c_text,
            )

        ax.set_xlim(-0.35, max_idx_needed + 0.35)
        ax.set_ylim(-0.52, 0.58)
        ax.set_yticks([])
        ax.set_xticks(grid)
        ax.grid(axis="x", linestyle=":", linewidth=0.8, color=c_grid_line, zorder=0)

        for side in ("left", "right", "top", "bottom"):
            ax.spines[side].set_visible(False)

        ax.tick_params(axis="x", length=0, pad=6, colors=c_subtext)

    tick_labels = [r"$y$"] + [
        r"$y+u$" if j == 1 else rf"$y+{j}u$" for j in range(1, max_idx_needed + 1)
    ]
    axes[-1].set_xticklabels(tick_labels, fontsize=9.5, color=c_text)

    fig.text(
        0.06,
        0.96,
        rf"Nearest-grid rounding: local grid resolution ($u = {u:g}$)",
        fontsize=11.0,
        fontweight="bold",
        color=c_text,
        ha="left",
    )
    fig.text(
        0.06,
        0.922,
        "Grid projections resolve to the nearest neighbor (ties break to even $k$)",
        fontsize=8.8,
        color=c_subtext,
        ha="left",
    )

    fig.supxlabel(
        "Position on the local floating-point grid",
        fontsize=9.5,
        color=c_text,
        y=0.015,
    )

    legend_handles = [
        Line2D(
            [0], [0], marker="o", linestyle="None", markerfacecolor=ps.PALETTE["white"],
            markeredgecolor=c_even_node, markeredgewidth=1.6, markersize=7.0,
            label="Even grid point (tie target)",
        ),
        Line2D(
            [0], [0], marker="o", linestyle="None", markerfacecolor=ps.PALETTE["white"],
            markeredgecolor=c_odd_node, markeredgewidth=1.1, markersize=6.0,
            label="Odd grid point",
        ),
        Line2D(
            [0], [0], marker="D", linestyle="None", markerfacecolor=c_exact,
            markeredgecolor=ps.PALETTE["white"], markersize=7.0,
            label="Exact sum ($q$)",
        ),
        Line2D(
            [0], [0], marker="o", linestyle="None", markerfacecolor=c_rounded,
            markeredgecolor=ps.PALETTE["white"], markersize=7.5,
            label="Rounded result ($k$)",
        ),
    ]

    leg = fig.legend(
        handles=legend_handles,
        title=family_label,
        loc="lower center",
        ncol=4,
        frameon=opaque_legend,
        fontsize=8.2,
        columnspacing=1.3,
        handletextpad=0.4,
        bbox_to_anchor=(0.5, 0.055),
    )
    if family_label:
        leg._legend_box.align = "center"
    leg.set_zorder(10)
    if opaque_legend:
        frame = leg.get_frame()
        frame.set_facecolor(ps.PALETTE["white"])
        frame.set_edgecolor(ps.PALETTE["muted"])
        frame.set_linewidth(0.75)
        frame.set_alpha(1.0)

    bottom_margin = 0.21 if family_label else 0.17
    fig.subplots_adjust(left=0.06, right=0.96, top=0.87, bottom=bottom_margin)

    if output_dir is not None:
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        ps.save_figure(fig, out_path, filename)

    if show:
        plt.show()
    plt.close(fig)


__all__ = [
    "suggest_representative_u",
    "plot_local_grid",
]