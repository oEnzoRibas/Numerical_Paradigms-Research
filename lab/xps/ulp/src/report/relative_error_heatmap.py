from __future__ import annotations

from pathlib import Path
import sys
from typing import Callable, Sequence

import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, LogLocator, MaxNLocator

from .absorption_maps import _build_grid_and_edges, _edges_from_arbitrary_centers, evaluate
from .transition_windows import compute_transition_window, resolve_dtype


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
# 2. RELATIVE ERROR & ABSORPTION BOUNDARY HEATMAP
# ==============================================================================

def _step_coords_on_cell_edges(x_bounds: np.ndarray, edges: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Build exact axis-aligned staircase vertices spanning [edges[i], edges[i+1]] at x = x_bounds[i]."""
    x_poly = np.repeat(x_bounds, 2)
    y_poly = np.repeat(edges, 2)[1:-1]
    return x_poly, y_poly


def plot_relative_error_heatmap(
    c_values: Sequence[float] | None = None,
    c_labels: Sequence[str] | None = None,
    c_min: float = 1.0,
    c_max: float = 255.0,
    c_step: float = 2.0,
    c_scale: str = "linear",
    x_range: tuple[float, float] | None = None,
    x_points: int = 1800,
    power: int = 10,
    base_function: Callable | None = None,
    dtype=np.float64,
    family_label: str | None = None,
    cmap_name: str = "magma_r",
    vmin: float = 1e-3,
    vmax: float = 1.0,
    opaque_legend: bool = True,
    figsize: tuple[float, float] = ps.FIG_SIZES["double"],
    output_dir: str | Path | None = None,
    filename: str = "relative_error_heatmap",
    show: bool = True,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Plot a 2D logarithmic heatmap of relative error |F_c(x) - c| / c across
    (x, c), masking exact preservation (err == 0) in white and overlaying the
    theoretical preservation boundary x1(c) and absorption boundary x2(c).
    """
    np_dtype, _, canonical = resolve_dtype(dtype)

    if c_values is not None:
        raw_c = np.asarray(c_values, dtype=float)
        if raw_c.size == 0:
            raise ValueError("c_values cannot be empty.")
        order = np.argsort(raw_c)
        cs = np.asarray(c_values, dtype=np_dtype)[order]
        c_edges = _edges_from_arbitrary_centers(cs, scale=c_scale, log_base=2.0)
        ordered_labels = [c_labels[i] for i in order] if c_labels is not None else None
    else:
        cs, c_edges = _build_grid_and_edges(
            c_min, c_max, c_step, scale=c_scale, log_base=2.0, dtype=np_dtype
        )
        ordered_labels = None

    windows = [compute_transition_window(float(c), dtype=np_dtype, power=power) for c in cs]
    x1_vals = np.asarray([w.x1 for w in windows], dtype=float)
    x2_vals = np.asarray([w.x2 for w in windows], dtype=float)

    if x_range is None:
        x_lo = max(1e-6, float(np.min(x1_vals)) * 0.90)
        x_hi = float(np.max(x2_vals)) * 1.15
    else:
        x_lo, x_hi = float(x_range[0]), float(x_range[1])

    if x_hi <= x_lo:
        raise ValueError("Require x_max > x_min.")

    xs = np.linspace(x_lo, x_hi, x_points, dtype=np_dtype)
    dx = float(xs[1] - xs[0]) if len(xs) > 1 else 1e-3
    x_edges = np.empty(len(xs) + 1, dtype=float)
    x_edges[0] = float(xs[0]) - 0.5 * dx
    x_edges[1:] = xs.astype(float) + 0.5 * dx

    err = np.empty((len(cs), len(xs)), dtype=float)
    for i, c_val in enumerate(cs):
        r, y = evaluate(x=xs, c=c_val, dtype=np_dtype, power=power, base_function=base_function)
        if np.any(~np.isfinite(y)) or np.any(y <= 0):
            raise ValueError(f"Invalid g(x) encountered in x_range=[{x_lo}, {x_hi}].")
        err[i] = np.abs(r.astype(np.float64) - float(c_val)) / float(c_val)

    masked_err = np.ma.masked_where(err == 0.0, err)

    fig, ax = plt.subplots(figsize=figsize)

    cmap = plt.get_cmap(cmap_name).copy()
    cmap.set_bad(ps.PALETTE["white"])

    mesh = ax.pcolormesh(
        x_edges,
        c_edges,
        masked_err,
        cmap=cmap,
        norm=LogNorm(vmin=vmin, vmax=vmax),
        shading="flat",
        edgecolors="none",
        rasterized=True,
        zorder=1,
    )

    for spine in ("top", "right", "bottom", "left"):
        ax.spines[spine].set_visible(True)
        ax.spines[spine].set_color(ps.PALETTE["muted"])
        ax.spines[spine].set_linewidth(0.75)

    # Overlay theoretical x1(c) and x2(c) boundaries aligned to cell edges
    legend_handles = []
    if np.allclose(x1_vals, x1_vals[0], rtol=0.0, atol=1e-11):
        ax.axvline(
            float(x1_vals[0]),
            color=ps.PALETTE["info"],
            linestyle="--",
            linewidth=1.35,
            zorder=4,
        )
        legend_handles.append(
            Line2D(
                [0], [0], color=ps.PALETTE["info"], linestyle="--", linewidth=1.35,
                label=rf"Common $x_1 = {x1_vals[0]:.2f}$",
            )
        )
    else:
        x1_poly, y1_poly = _step_coords_on_cell_edges(x1_vals, c_edges)
        ax.plot(
            x1_poly,
            y1_poly,
            color=ps.PALETTE["info"],
            linestyle="--",
            linewidth=1.35,
            zorder=4,
        )
        legend_handles.append(
            Line2D(
                [0], [0], color=ps.PALETTE["info"], linestyle="--", linewidth=1.35,
                label=r"Predicted $x_1(c)$",
            )
        )

    x2_poly, y2_poly = _step_coords_on_cell_edges(x2_vals, c_edges)
    ax.plot(
        x2_poly,
        y2_poly,
        color=ps.PALETTE["primary"],
        linestyle="-",
        linewidth=1.65,
        zorder=5,
    )
    legend_handles.append(
        Line2D(
            [0], [0], color=ps.PALETTE["primary"], linestyle="-", linewidth=1.65,
            label=r"Predicted $x_2(c)$",
        )
    )

    if c_scale == "log":
        ax.set_yscale("log", base=2.0)

    ax.set_xlim(x_edges[0], x_edges[-1])
    ax.set_ylim(c_edges[0], c_edges[-1])

    cs_float = cs.astype(float)
    if ordered_labels is not None and len(cs) <= 15:
        ax.set_yticks(cs_float)
        ax.set_yticklabels([rf"${lbl}$" if not lbl.startswith("$") else lbl for lbl in ordered_labels])
    elif c_scale == "linear":
        ax.yaxis.set_major_locator(MaxNLocator(nbins=8, steps=[1, 2, 2.5, 5, 10]))
    else:
        ax.yaxis.set_major_locator(LogLocator(base=2.0, numticks=10))
        ax.yaxis.set_major_formatter(
            FuncFormatter(lambda val, _: rf"$2^{{{int(round(np.log2(val)))}}}$" if val > 0 else "")
        )

    ax.grid(
        True,
        which="major",
        axis="both",
        color=ps.PALETTE["grid"],
        linewidth=0.55,
        alpha=0.45,
        zorder=2,
    )

    g_expr = rf"x^{{{power}}}" if base_function is None else r"g(x)"
    ax.set_xlabel(r"Input value $x$")
    ax.set_ylabel(r"Increment $c$")

    cbar = fig.colorbar(mesh, ax=ax, pad=0.018)
    cbar.set_label(r"$|F_c(x) - c| / c$  (white = exact)")
    cbar.outline.set_edgecolor(ps.PALETTE["muted"])
    cbar.outline.set_linewidth(0.75)

    leg = ax.legend(
        handles=legend_handles,
        title=family_label,
        loc="lower left",
        bbox_to_anchor=(0.0, 1.02),
        ncol=2,
        frameon=opaque_legend,
        handlelength=1.5,
        columnspacing=1.3,
        borderaxespad=0.0,
    )
    if family_label:
        leg._legend_box.align = "left"
    leg.set_zorder(10)
    if opaque_legend:
        frame = leg.get_frame()
        frame.set_facecolor(ps.PALETTE["white"])
        frame.set_edgecolor(ps.PALETTE["muted"])
        frame.set_linewidth(0.75)
        frame.set_alpha(1.0)

    title_pad = 36 if family_label else 22
    ax.set_title(
        rf"Relative rounding error and absorption boundary ({canonical}, $g(x)={g_expr}$)",
        loc="left",
        pad=title_pad,
        fontsize=mpl.rcParams["axes.titlesize"],
        color=ps.PALETTE["ink"],
    )

    fig.tight_layout()

    if output_dir is not None:
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        ps.save_figure(fig, out_path, filename)

    if show:
        plt.show()
    plt.close(fig)

    return err, cs, xs


__all__ = [
    "plot_relative_error_heatmap",
]