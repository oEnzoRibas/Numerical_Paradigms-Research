from __future__ import annotations

from fractions import Fraction
import math
from pathlib import Path
import sys
from typing import Callable, Sequence

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from .transition_windows import compute_transition_window, resolve_dtype, v2_fraction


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


def _evaluate_fc(x: np.ndarray, c, dtype, power: int, base_function: Callable | None):
    c_val = dtype(c)
    y = dtype(x ** power) if base_function is None else dtype(base_function(x))
    s = dtype(y + c_val)
    r = dtype(s - y)
    return r, y


def build_fraction_thresholds_table(
    c_values: Sequence[float] | None = None,
    c_labels: Sequence[str] | None = None,
    dtype=np.float64,
    power: int = 10,
    output_dir: str | Path | None = None,
    filename: str = "fraction_thresholds",
    save_csv: bool = True,
) -> pd.DataFrame:
    """
    Compute 2-adic valuation nu = v_2(fl(c)), binade exponent k = floor(log2(fl(c))),
    active span L = E2 - E1, and input thresholds [x1, x2] for each increment.
    """
    np_dtype, _, _ = resolve_dtype(dtype)

    if c_values is None:
        defaults = [
            (3 / 4, "3/4"),
            (5 / 16, "5/16"),
            (0.1, "0.1"),
            (1 / 3, "1/3"),
            (math.pi, r"\pi"),
        ]
        c_values = [v for v, _ in defaults]
        c_labels = [lbl for _, lbl in defaults]
    elif c_labels is None:
        c_labels = [f"{float(v):g}" for v in c_values]

    rows = []
    for c_raw, lbl in zip(c_values, c_labels):
        c_stored = np_dtype(c_raw)
        win = compute_transition_window(float(c_stored), dtype=np_dtype, power=power)
        fc = Fraction.from_float(float(c_stored))
        nu = v2_fraction(fc)
        _, exp_frexp = math.frexp(float(c_stored))
        k = exp_frexp - 1

        rows.append({
            "c_label": lbl,
            f"stored_{np_dtype.__name__}": repr(float(c_stored)),
            "nu": nu,
            "floor_log2_c": k,
            "L": win.L,
            "x1": win.x1,
            "x2": win.x2,
        })

    df = pd.DataFrame(rows)

    if output_dir is not None and save_csv:
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        df.to_csv(out_path / f"{filename}.csv", index=False)

    return df


def plot_fraction_relative_error(
    c_values: Sequence[float] | None = None,
    c_labels: Sequence[str] | None = None,
    family_label: str | None = None,
    dtype=np.float64,
    power: int = 10,
    num_points: int = 24000,
    max_panels: int = 4,
    opaque_legend: bool = True,
    output_dir: str | Path | None = None,
    filename: str = "fraction_relative_error",
    show: bool = True,
) -> None:
    """
    Plot relative error (F_c(x) - c) / c across each increment's transition
    window [x1, x2]. Automatically uses a logarithmic magnitude scale for wide
    windows (L >= 10, e.g., non-dyadic fractions) and a linear signed scale for
    narrow windows (L < 10, e.g., dyadic fractions).
    """
    np_dtype, _, canonical = resolve_dtype(dtype)

    if c_values is None:
        defaults = [(0.75, "3/4"), (5 / 16, "5/16"), (0.1, "0.1"), (1 / 3, "1/3")]
        c_values = [v for v, _ in defaults]
        c_labels = [lbl for _, lbl in defaults]
    elif c_labels is None:
        c_labels = [f"{float(v):g}" for v in c_values]

    indices = np.linspace(0, len(c_values) - 1, min(len(c_values), max_panels), dtype=int)
    selected = [(float(c_values[i]), c_labels[i]) for i in indices]

    n_panels = len(selected)
    n_cols = 2 if n_panels > 1 else 1
    n_rows = int(np.ceil(n_panels / n_cols))

    fig, axs = plt.subplots(
        n_rows,
        n_cols,
        figsize=(ps.WIDTH_DOUBLE_COL, max(3.6, 3.0 * n_rows)),
        squeeze=False,
    )
    flat_axs = axs.ravel()

    for idx_panel, (ax, (c_raw, lbl)) in enumerate(zip(flat_axs, selected)):
        c_stored = np_dtype(c_raw)
        win = compute_transition_window(float(c_stored), dtype=np_dtype, power=power)
        wide_window = win.L >= 10

        low = max(0.3, win.x1 * 0.7) if wide_window else max(0.1, win.x1 - 1.5)
        high = win.x2 + 1.5

        x = np.linspace(low, high, num_points, dtype=np_dtype)
        f, _ = _evaluate_fc(x, c_stored, np_dtype, power, base_function=None)
        err = (f.astype(np.float64) - float(c_stored)) / float(c_stored)
        x_f64 = x.astype(np.float64)

        ax.axvspan(win.x1, win.x2, color=ps.PALETTE["warning"], alpha=0.14, zorder=1)
        ax.axvline(win.x1, color=ps.PALETTE["warning"], linestyle=":", linewidth=1.1, zorder=2)
        ax.axvline(win.x2, color=ps.PALETTE["danger"], linestyle=":", linewidth=1.1, zorder=2)

        panel_leg_title = family_label if idx_panel == 0 else None

        if wide_window:
            plus = err > 0
            minus = err < 0
            ax.scatter(
                x_f64[plus],
                err[plus],
                color=ps.PALETTE["secondary"],
                s=0.9,
                rasterized=True,
                label=r"$F_c(x) > c$",
                zorder=3,
            )
            ax.scatter(
                x_f64[minus],
                -err[minus],
                color=ps.PALETTE["danger"],
                s=0.9,
                rasterized=True,
                label=r"$F_c(x) < c$ (magnitude)",
                zorder=3,
            )
            ax.set_yscale("log")
            ax.set_ylim(1e-16, 2.0)
            ax.set_ylabel(r"Abs. relative error $|F_c(x)-c|/c$")

            leg = ax.legend(
                title=panel_leg_title,
                loc="upper left",
                markerscale=4.0,
                frameon=opaque_legend,
            )
            if panel_leg_title:
                leg._legend_box.align = "left"
            leg.set_zorder(10)
            if opaque_legend:
                leg.get_frame().set_facecolor(ps.PALETTE["white"])
                leg.get_frame().set_edgecolor(ps.PALETTE["muted"])
                leg.get_frame().set_linewidth(0.75)
                leg.get_frame().set_alpha(1.0)
        else:
            ax.scatter(
                x_f64,
                err,
                color=ps.PALETTE["secondary"],
                s=0.9,
                rasterized=True,
                label=r"$(F_c(x)-c)/c$",
                zorder=3,
            )
            ax.axhline(0.0, color=ps.PALETTE["muted"], linewidth=0.85, zorder=2)
            ax.set_ylabel(r"Relative error $(F_c(x)-c)/c$")

            if panel_leg_title:
                leg = ax.legend(
                    title=panel_leg_title,
                    loc="lower left",
                    markerscale=4.0,
                    frameon=opaque_legend,
                )
                leg._legend_box.align = "left"
                leg.set_zorder(10)
                if opaque_legend:
                    leg.get_frame().set_facecolor(ps.PALETTE["white"])
                    leg.get_frame().set_edgecolor(ps.PALETTE["muted"])
                    leg.get_frame().set_linewidth(0.75)
                    leg.get_frame().set_alpha(1.0)

        clean_lbl = lbl.strip("$")
        ax.set_xlabel(r"Input value $x$")
        ax.set_title(
            rf"$c = {clean_lbl}$ | $L = {win.L}$ | $x_1 = {win.x1:.2f},\; x_2 = {win.x2:.2f}$"
        )
        ax.grid(True)

    for unused_ax in flat_axs[n_panels:]:
        unused_ax.set_visible(False)

    family_suffix = f" — {family_label}" if family_label else ""
    fig.suptitle(
        rf"Relative rounding error across transition windows ({canonical}, $g(x)=x^{{{power}}}$){family_suffix}",
        y=1.02,
    )
    fig.tight_layout()

    if output_dir is not None:
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        ps.save_figure(fig, out_path, filename)

    if show:
        plt.show()
    plt.close(fig)


def plot_computed_response_panels(
    c_values: Sequence[float] | None = None,
    c_labels: Sequence[str] | None = None,
    family_label: str | None = None,
    x_range: tuple[float, float] = (1.0, 40.0),
    num_points: int = 16000,
    dtype=np.float64,
    power: int = 10,
    max_panels: int = 4,
    opaque_legend: bool = True,
    output_dir: str | Path | None = None,
    filename: str = "fraction_computed_response",
    show: bool = True,
) -> None:
    """
    Plot raw computed output F_c(x) against reference level c across x_range
    for up to `max_panels` increments from the active family (e.g., 1/3, 1/5, 1/9, 1/15).
    """
    np_dtype, _, canonical = resolve_dtype(dtype)

    if c_values is None:
        denominators = (3, 5, 9, 15)
        c_values = [1.0 / d for d in denominators]
        c_labels = [rf"1/{d}" for d in denominators]
    elif c_labels is None:
        c_labels = [f"{float(v):g}" for v in c_values]

    indices = np.linspace(0, len(c_values) - 1, min(len(c_values), max_panels), dtype=int)
    selected = [(float(c_values[i]), c_labels[i]) for i in indices]

    n_panels = len(selected)
    n_cols = 2 if n_panels > 1 else 1
    n_rows = int(np.ceil(n_panels / n_cols))

    fig, axs = plt.subplots(
        n_rows,
        n_cols,
        figsize=(ps.WIDTH_DOUBLE_COL, max(3.4, 2.8 * n_rows)),
        squeeze=False,
    )
    flat_axs = axs.ravel()

    x = np.linspace(x_range[0], x_range[1], num_points, dtype=np_dtype)
    x_f64 = x.astype(np.float64)

    for idx_panel, (ax, (c_raw, lbl)) in enumerate(zip(flat_axs, selected)):
        c_stored = np_dtype(c_raw)
        win = compute_transition_window(float(c_stored), dtype=np_dtype, power=power)
        f, _ = _evaluate_fc(x, c_stored, np_dtype, power, base_function=None)

        ax.scatter(
            x_f64,
            f.astype(np.float64),
            color=ps.PALETTE["secondary"],
            s=0.75,
            rasterized=True,
            label=r"Computed $F_c(x)$",
            zorder=3,
        )
        ax.axhline(
            float(c_stored),
            color=ps.PALETTE["danger"],
            linestyle="--",
            linewidth=1.0,
            label=r"Stored $c$",
            zorder=4,
        )

        clean_lbl = lbl.strip("$")
        ax.set_xlim(x_range[0], x_range[1])
        ax.set_xlabel(r"Input value $x$")
        ax.set_ylabel(r"Computed $F_c(x)$")
        ax.set_title(rf"$c = {clean_lbl}$ | $L = {win.L}$")
        ax.grid(True)

        panel_leg_title = family_label if idx_panel == 0 else None
        leg = ax.legend(
            title=panel_leg_title,
            loc="upper right",
            markerscale=4.0,
            frameon=opaque_legend,
        )
        if panel_leg_title:
            leg._legend_box.align = "left"
        leg.set_zorder(10)
        if opaque_legend:
            leg.get_frame().set_facecolor(ps.PALETTE["white"])
            leg.get_frame().set_edgecolor(ps.PALETTE["muted"])
            leg.get_frame().set_linewidth(0.75)
            leg.get_frame().set_alpha(1.0)

    for unused_ax in flat_axs[n_panels:]:
        unused_ax.set_visible(False)

    family_suffix = f" — {family_label}" if family_label else ""
    fig.suptitle(
        rf"Quantized output $F_c(x)$ trajectories ({canonical}, $g(x)=x^{{{power}}}$){family_suffix}",
        y=1.02,
    )
    fig.tight_layout()

    if output_dir is not None:
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        ps.save_figure(fig, out_path, filename)

    if show:
        plt.show()
    plt.close(fig)


__all__ = [
    "build_fraction_thresholds_table",
    "plot_fraction_relative_error",
    "plot_computed_response_panels",
]