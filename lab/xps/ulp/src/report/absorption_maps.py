from __future__ import annotations

from fractions import Fraction
from pathlib import Path
import sys

import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator, LogLocator, FuncFormatter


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
# 2. CORE EVALUATION & CLASSIFICATION
# ==============================================================================

def evaluate(x, c, dtype=np.float64, power=10, base_function=None):
    """
    Avalia:
        F_c(x) = fl(fl(g(x) + c) - g(x))
    """
    x = dtype(x)
    c = dtype(c)

    if base_function is None:
        g = dtype(x ** power)
    else:
        g = dtype(base_function(x))

    summed = dtype(g + c)
    result = dtype(summed - g)

    return result, g


def classify_result(c, u, result):
    """
    Classifica o comportamento de arredondamento usando a representação binária exata.
    """
    c_exact = Fraction.from_float(float(c))
    u_exact = Fraction.from_float(float(u))
    result_exact = Fraction.from_float(float(result))

    q = c_exact / u_exact
    k = result_exact / u_exact

    if result == c:
        return 5  # Preserved

    if q.denominator == 2:
        lower = q.numerator // 2
        upper = lower + 1

        if k == lower:
            return 1  # Tie down

        if k == upper:
            return 2  # Tie up

    if result == 0:
        return 0  # Absorbed

    if result < c:
        return 3  # Rounded down

    return 4      # Rounded up


# ==============================================================================
# 3. GRID & EDGE BUILDERS
# ==============================================================================

def _build_grid_and_edges(v_min, v_max, step, scale="linear", log_base=2.0, dtype=np.float64):
    """
    Constrói os centros das células e suas respectivas bordas (edges) para pcolormesh.
    """
    if scale == "linear":
        n = int(np.floor((v_max - v_min) / step + 1e-10)) + 1
        centers = np.asarray(v_min + np.arange(n) * step, dtype=dtype)
        edges = np.empty(n + 1, dtype=float)
        edges[0] = float(centers[0]) - step / 2.0
        edges[1:] = centers.astype(float) + step / 2.0
        return centers, edges

    if scale == "log":
        if v_min <= 0 or v_max <= 0:
            raise ValueError("Log scale requires strictly positive bounds.")
        exp_min = np.log(v_min) / np.log(log_base)
        exp_max = np.log(v_max) / np.log(log_base)
        n = int(np.floor((exp_max - exp_min) / step + 1e-10)) + 1
        exps = exp_min + np.arange(n) * step
        centers = np.asarray(log_base ** exps, dtype=dtype)

        edge_exps = np.empty(n + 1, dtype=float)
        edge_exps[0] = exps[0] - step / 2.0
        edge_exps[1:] = exps + step / 2.0
        edges = log_base ** edge_exps
        return centers, edges

    raise ValueError(f"Unsupported scale '{scale}'. Use 'linear' or 'log'.")


def _edges_from_arbitrary_centers(centers: np.ndarray, scale: str = "linear", log_base: float = 2.0) -> np.ndarray:
    """Calcula bordas de células para qualquer vetor 1D crescente de centros."""
    c = np.asarray(centers, dtype=float)
    if c.ndim != 1 or c.size == 0:
        raise ValueError("centers must be a non-empty 1D array.")
    if c.size == 1:
        val = c[0]
        if scale == "log":
            return np.array([val / (log_base ** 0.5), val * (log_base ** 0.5)], dtype=float)
        delta = 0.5 if val == 0 else abs(val) * 0.1
        return np.array([val - delta, val + delta], dtype=float)

    if scale == "log":
        if np.any(c <= 0):
            raise ValueError("Log scale requires strictly positive centers.")
        exps = np.log(c) / np.log(log_base)
        mids = 0.5 * (exps[:-1] + exps[1:])
        first = exps[0] - (mids[0] - exps[0])
        last = exps[-1] + (exps[-1] - mids[-1])
        return log_base ** np.concatenate(([first], mids, [last]))

    mids = 0.5 * (c[:-1] + c[1:])
    first = c[0] - (mids[0] - c[0])
    last = c[-1] + (c[-1] - mids[-1])
    return np.concatenate(([first], mids, [last]))


# ==============================================================================
# 4. ROUNDING MAP VISUALIZATION
# ==============================================================================

def plot_rounding_map(
    c_min=2**-20,
    c_max=2**-1,
    c_step=2**-1,
    c_scale="linear",

    x_min=2,
    x_max=40,
    x_step=0.01,
    x_scale="linear",

    c_values=None,
    c_labels=None,
    family_label: str | None = None,

    power=10,
    base_function=None,
    dtype=np.float64,

    # Scale configuration
    log_base=2.0,

    # Mathematical overlay
    overlay_curve=None,
    overlay_curve_label=None,
    continuous_overlay_curve=True,
    overlay_curve_points=1500,

    # Visual configuration
    show_grid=True,
    grid_alpha=0.22,
    figsize=ps.FIG_SIZES["heatmap"],

    # Output
    output_dir=None,
    output_name="rounding_map",
    save=True,
):
    """
    Generate a publication-grade rounding-behavior map for:

        F_c(x) = fl(fl(g(x) + c) - g(x))
    """
    if x_step <= 0:
        raise ValueError("x_step must be positive.")
    if x_max < x_min:
        raise ValueError("Require x_max >= x_min.")

    if c_values is not None:
        raw_c = np.asarray(c_values, dtype=float)
        if raw_c.size == 0:
            raise ValueError("c_values cannot be empty.")
        order = np.argsort(raw_c)
        cs = np.asarray(c_values, dtype=dtype)[order]
        c_edges = _edges_from_arbitrary_centers(cs, scale=c_scale, log_base=log_base)
        ordered_c_labels = [c_labels[i] for i in order] if c_labels is not None else None
    else:
        if c_step <= 0:
            raise ValueError("c_step must be positive.")
        if c_min <= 0 or c_max < c_min:
            raise ValueError("Require 0 < c_min <= c_max.")
        cs, c_edges = _build_grid_and_edges(
            c_min, c_max, c_step, scale=c_scale, log_base=log_base, dtype=dtype
        )
        ordered_c_labels = None

    xs, x_edges = _build_grid_and_edges(
        x_min, x_max, x_step, scale=x_scale, log_base=log_base, dtype=dtype
    )

    state = np.zeros((len(cs), len(xs)), dtype=np.int8)
    counts = np.zeros(len(ps.STATE_LABELS), dtype=int)

    for i, c in enumerate(cs):
        for j, x in enumerate(xs):
            result, y = evaluate(
                x=x, c=c, dtype=dtype, power=power, base_function=base_function
            )
            if not np.isfinite(y) or y <= 0:
                raise ValueError(f"Invalid g(x)={y} at x={x}.")
            if not np.isfinite(result):
                raise ValueError(f"Invalid result={result} at x={x}, c={c}.")

            u = dtype(np.spacing(y))
            category = classify_result(c, u, result)
            state[i, j] = category
            counts[category] += 1

    fig, ax = plt.subplots(figsize=figsize)

    ax.pcolormesh(
        x_edges,
        c_edges,
        state,
        cmap=ps.STATE_CMAP,
        norm=ps.STATE_NORM,
        shading="flat",
        edgecolors="none",
        rasterized=True,
        zorder=1,
    )

    for spine in ("top", "right", "bottom", "left"):
        ax.spines[spine].set_visible(True)
        ax.spines[spine].set_color(ps.PALETTE["muted"])
        ax.spines[spine].set_linewidth(0.75)

    # Overlay curve c = h(x)
    extra_handles = []
    if overlay_curve is not None:
        x_dense = (
            np.geomspace(x_min, x_max, overlay_curve_points)
            if x_scale == "log"
            else np.linspace(x_min, x_max, overlay_curve_points)
        )

        c_curve = np.asarray(overlay_curve(dtype(x_dense)), dtype=float)
        if c_curve.ndim == 0:
            c_curve = np.full_like(x_dense, float(c_curve), dtype=float)

        if continuous_overlay_curve:
            valid_mask = np.isfinite(c_curve) & (c_curve > 0) if c_scale == "log" else np.isfinite(c_curve)
        else:
            valid_mask = np.isfinite(c_curve) & (c_curve >= c_edges[0])

        c_plot = np.where(valid_mask, c_curve, np.nan)
        curve_label = overlay_curve_label or r"$c = h(x)$"

        ax.plot(
            x_dense,
            c_plot,
            color=ps.PALETTE["accent"],
            linewidth=1.1,
            linestyle="-",
            zorder=5,
        )
        extra_handles.append(
            Line2D([0], [0], color=ps.PALETTE["accent"], lw=1.1, ls="-", label=curve_label)
        )

    # Scales & ticks
    ax.set_xscale("log", base=log_base) if x_scale == "log" else ax.set_xscale("linear")
    ax.set_yscale("log", base=log_base) if c_scale == "log" else ax.set_yscale("linear")

    ax.set_xlim(x_edges[0], x_edges[-1])
    ax.set_ylim(c_edges[0], c_edges[-1])

    if x_scale == "linear":
        ax.xaxis.set_major_locator(MaxNLocator(nbins=10, steps=[1, 2, 2.5, 5, 10]))
    else:
        ax.xaxis.set_major_locator(LogLocator(base=log_base, numticks=10))
        if log_base == 2.0:
            ax.xaxis.set_major_formatter(
                FuncFormatter(lambda val, _: rf"$2^{{{int(round(np.log2(val)))}}}$" if val > 0 else "")
            )

    if ordered_c_labels is not None and len(cs) <= 15:
        ax.set_yticks(cs.astype(float))
        ax.set_yticklabels([rf"${lbl}$" for lbl in ordered_c_labels])
    elif c_scale == "linear":
        ax.yaxis.set_major_locator(MaxNLocator(nbins=8, steps=[1, 2, 2.5, 5, 10]))
    else:
        ax.yaxis.set_major_locator(LogLocator(base=log_base, numticks=10))
        if log_base == 2.0:
            ax.yaxis.set_major_formatter(
                FuncFormatter(lambda val, _: rf"$2^{{{int(round(np.log2(val)))}}}$" if val > 0 else "")
            )

    if show_grid:
        ax.set_axisbelow(False)
        ax.grid(
            True,
            which="major",
            axis="both",
            color=ps.PALETTE["white"],
            linewidth=0.55,
            alpha=grid_alpha,
            zorder=2,
        )

    ax.set_xlabel(r"Input value $x$", labelpad=7)
    ax.set_ylabel(r"Increment $c$", labelpad=7)

    g_expr = rf"x^{{{power}}}" if base_function is None else r"g(x)"
    full_formula = rf"$F_c(x)=\mathrm{{fl}}\!\left(\mathrm{{fl}}({g_expr}+c)-{g_expr}\right)$"

    handles = [
        Patch(facecolor=ps.STATE_COLORS[i], edgecolor="none", label=ps.STATE_LABELS[i])
        for i in range(len(ps.STATE_LABELS))
    ] + extra_handles

    n_cols = 4 if len(handles) > 6 else 6
    n_rows = int(np.ceil(len(handles) / n_cols))

    leg = ax.legend(
        handles=handles,
        title=family_label,
        loc="lower left",
        bbox_to_anchor=(0.0, 1.025),
        ncol=n_cols,
        handlelength=1.35,
        handleheight=0.85,
        handletextpad=0.45,
        columnspacing=1.5,
        borderaxespad=0.0,
    )
    if family_label:
        leg._legend_box.align = "left"
        title_pad = 48 if n_rows >= 2 else 34
    else:
        title_pad = 36 if n_rows >= 2 else 22

    ax.set_title(
        f"Rounding behavior of {full_formula}",
        loc="left",
        pad=title_pad,
        fontsize=mpl.rcParams["axes.titlesize"],
        color=ps.PALETTE["ink"],
    )

    fig.tight_layout()

    if save:
        target_dir = Path(output_dir) if output_dir is not None else (Path.cwd().resolve() / "figs")
        out_path = ps.save_figure(fig, target_dir, output_name)
        print(f"Figures saved in: {out_path.resolve()}")

    plt.show()
    plt.close(fig)

    print("Observed counts:")
    for label, count in zip(ps.STATE_LABELS, counts):
        print(f"{label:15s}: {count}")

    return state, counts, cs, xs


__all__ = [
    "evaluate",
    "classify_result",
    "plot_rounding_map",
]