from __future__ import annotations

import math
from pathlib import Path
import sys
from typing import Callable, Sequence

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from .transition_windows import compute_transition_window, resolve_dtype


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


def _evaluate_g(x, dtype, power: int, base_function: Callable | None):
    if base_function is None:
        return dtype(x ** power)
    return dtype(base_function(x))


def _evaluate_fc(x, c, dtype, power: int, base_function: Callable | None):
    c_val = dtype(c)
    y = _evaluate_g(x, dtype, power, base_function)
    s = dtype(y + c_val)
    r = dtype(s - y)
    return r, y


def inspect_precision_thresholds(
    c_reference: float = 1.0,
    power: int = 10,
    sample_x_by_dtype: dict[str, float] | None = None,
) -> pd.DataFrame:
    defaults = {"float64": 40.0, "float32": 6.0}
    if sample_x_by_dtype:
        defaults.update(sample_x_by_dtype)

    rows = []
    for dt in (np.float64, np.float32):
        np_dtype, p, canonical = resolve_dtype(dt)
        win = compute_transition_window(c_reference, dtype=np_dtype, power=power)
        x_sample = np_dtype(defaults[np_dtype.__name__])
        r, y = _evaluate_fc(x_sample, c_reference, np_dtype, power, base_function=None)
        u_val = float(np.spacing(y))

        print(
            f"{np_dtype.__name__:>7} | p={p} | x1(c={c_reference:g}) = {win.x1:.9f} | "
            f"x={float(x_sample):g} -> y={float(y):.6g}, ULP(y)={u_val:.6g}, F_c(x)={float(r):.6g}"
        )

        rows.append({
            "precision": np_dtype.__name__,
            "label": canonical,
            "p": p,
            "c_reference": float(np_dtype(c_reference)),
            "x1_threshold": win.x1,
            "x2_threshold": win.x2,
            "sample_x": float(x_sample),
            "sample_y": float(y),
            "sample_ulp": u_val,
            "sample_result": float(r),
        })

    return pd.DataFrame(rows)


def build_binade_table(
    e_range: tuple[int, int] = (46, 59),
    power: int = 10,
    dtype=np.float64,
    output_dir: str | Path | None = None,
    filename: str = "ulp_binade_table",
    save_csv: bool = True,
) -> pd.DataFrame:
    np_dtype, p, _ = resolve_dtype(dtype)
    e_min, e_max = e_range
    if e_max < e_min:
        raise ValueError("Require e_max >= e_min.")

    rows = []
    for E in range(e_min, e_max + 1):
        u_val = math.ldexp(1.0, E - p + 1)
        rows.append({
            "E": E,
            "x_start": 2.0 ** (E / power),
            "x_end": 2.0 ** ((E + 1) / power),
            f"ULP_{np_dtype.__name__}": u_val,
            f"log2_ULP_{np_dtype.__name__}": E - p + 1,
        })

    df = pd.DataFrame(rows)

    if output_dir is not None and save_csv:
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        df.to_csv(out_path / f"{filename}.csv", index=False)

    return df


def plot_ulp_staircase(
    x_range: tuple[float, float] = (12.0, 65.0),
    num_points: int = 8000,
    power: int = 10,
    base_function: Callable | None = None,
    dtype=np.float64,
    c_values: Sequence[float] | None = None,
    c_labels: Sequence[str] | None = None,
    family_label: str | None = None,
    max_threshold_lines: int = 6,
    show_unit_ulp_line: bool = True,
    # Legend configuration
    legend_loc: str = "lower left",
    legend_bbox_to_anchor: tuple[float, float] | None = (0.0, 1.02),
    legend_ncol: int | None = None,
    opaque_legend: bool = True,
    legend_framealpha: float = 1.0,
    # Output
    output_dir: str | Path | None = None,
    filename: str = "ulp_staircase",
    show: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Plot log2(ULP(g(x))) as a staircase over `x_range` and optionally overlay
    exact preservation-loss thresholds x1(c) from the active increment family.

    Parameters
    ----------
    family_label : str or None
        Optional legend title identifying the active experimental family.
    legend_loc : str
        Matplotlib legend location anchor (default "lower left" above axes when
        paired with `legend_bbox_to_anchor=(0.0, 1.02)`).
    legend_bbox_to_anchor : tuple[float, float] or None
        Coordinates for placing the legend outside the plot box. Set to `None`
        to place the legend inside the axes using `legend_loc` (e.g., "lower right").
    legend_ncol : int or None
        Number of columns in the legend. Auto-computed if None.
    opaque_legend : bool
        If True, renders the legend box with an opaque background and border
        so underlying gridlines, step curves, or threshold lines never bleed through.
    legend_framealpha : float
        Background opacity when `opaque_legend=True` (default 1.0).
    """
    np_dtype, p, canonical = resolve_dtype(dtype)
    x_min, x_max = x_range
    if x_max <= x_min:
        raise ValueError("Require x_max > x_min.")

    x = np.linspace(x_min, x_max, num_points, dtype=np_dtype)
    y = _evaluate_g(x, np_dtype, power, base_function)
    if np.any(~np.isfinite(y)) or np.any(y <= 0):
        raise ValueError("g(x) must be strictly positive and finite across x_range.")

    u = np.spacing(y)
    log2_u = np.log2(u.astype(np.float64))

    fig, ax = plt.subplots(figsize=ps.FIG_SIZES["double"])

    ax.step(
        x.astype(np.float64),
        log2_u,
        where="post",
        color=ps.PALETTE["secondary"],
        linewidth=1.65,
        label=r"$\log_2(\mathrm{ULP}(g(x)))$",
        zorder=3,
    )

    if show_unit_ulp_line:
        ax.axhline(
            0.0,
            color=ps.PALETTE["danger"],
            linestyle="--",
            linewidth=1.0,
            label=r"$\mathrm{ULP} = 1$ ($\log_2 \mathrm{ULP} = 0$)",
            zorder=2,
        )

    if base_function is None and c_values is not None:
        if c_labels is None:
            c_labels = [f"{float(v):g}" for v in c_values]

        indices = np.linspace(0, len(c_values) - 1, min(len(c_values), max_threshold_lines), dtype=int)
        seen_x1 = set()
        line_colors = [
            ps.PALETTE["warning"],
            ps.PALETTE["primary"],
            ps.PALETTE["info"],
            ps.PALETTE["ink"],
            ps.PALETTE["danger"],
            ps.PALETTE["muted"],
        ]

        plotted_idx = 0
        for idx in indices:
            c_val = float(c_values[idx])
            lbl = c_labels[idx]
            win = compute_transition_window(c_val, dtype=np_dtype, power=power)
            key = round(win.x1, 9)
            if key in seen_x1 or not (x_min <= win.x1 <= x_max):
                continue
            seen_x1.add(key)

            color = line_colors[plotted_idx % len(line_colors)]
            ax.axvline(
                win.x1,
                color=color,
                linestyle=":",
                linewidth=1.35,
                label=rf"$x_1(c={lbl}) = {win.x1:.2f}$",
                zorder=4,
            )
            plotted_idx += 1

    g_expr = rf"x^{{{power}}}" if base_function is None else r"g(x)"
    ax.set_xlim(x_min, x_max)
    ax.set_xlabel(r"Input value $x$")
    ax.set_ylabel(rf"$\log_2(\mathrm{{ULP}}({g_expr}))$")
    ax.grid(True)

    handles, _ = ax.get_legend_handles_labels()
    n_cols = legend_ncol if legend_ncol is not None else (
        (4 if len(handles) > 4 else len(handles)) if legend_bbox_to_anchor is not None else 1
    )
    n_rows = int(np.ceil(len(handles) / max(1, n_cols)))

    legend_kwargs = dict(
        title=family_label,
        loc=legend_loc,
        ncol=n_cols,
        handlelength=1.4,
        columnspacing=1.2,
        frameon=opaque_legend,
    )
    if legend_bbox_to_anchor is not None:
        legend_kwargs["bbox_to_anchor"] = legend_bbox_to_anchor
        legend_kwargs["borderaxespad"] = 0.0

    leg = ax.legend(**legend_kwargs)
    if family_label:
        leg._legend_box.align = "left"
    leg.set_zorder(10)
    if opaque_legend:
        frame = leg.get_frame()
        frame.set_facecolor(ps.PALETTE["white"])
        frame.set_edgecolor(ps.PALETTE["muted"])
        frame.set_linewidth(0.75)
        frame.set_alpha(legend_framealpha)

    if legend_bbox_to_anchor is not None:
        if family_label:
            title_pad = 50 if n_rows >= 2 else 36
        else:
            title_pad = 38 if n_rows >= 2 else 24
    else:
        title_pad = 10

    ax.set_title(
        rf"ULP staircase across binade boundaries ({canonical}, $g(x)={g_expr}$)",
        loc="left",
        pad=title_pad,
    )

    fig.tight_layout()

    if output_dir is not None:
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        ps.save_figure(fig, out_path, filename)

    if show:
        plt.show()
    plt.close(fig)

    return x, u


__all__ = [
    "inspect_precision_thresholds",
    "build_binade_table",
    "plot_ulp_staircase",
]