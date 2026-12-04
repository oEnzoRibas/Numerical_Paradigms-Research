from __future__ import annotations

from fractions import Fraction
from pathlib import Path
import sys

import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D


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
# 2. EXACT IEEE-LIKE FLOATING-POINT GRID GENERATOR
# ==============================================================================

def _format_exact_number(val: float, style: str = "auto") -> str:
    """Format exact floating-point value cleanly as decimal or reduced dyadic fraction."""
    if val == 0.0:
        return "0"
    frac = Fraction(val)
    if style == "fraction" and frac.denominator != 1:
        return rf"\frac{{{frac.numerator}}}{{{frac.denominator}}}"
    if style == "decimal" or frac.denominator == 1:
        return f"{val:g}"
    dec_str = f"{val:.10f}".rstrip("0").rstrip(".")
    if len(dec_str.split(".")[-1]) <= 4:
        return dec_str
    return f"{frac.numerator}/{frac.denominator}"


def generate_exact_float_grid(
    min_exp: int = -3,
    max_exp: int = 2,
    precision_bits: int = 3,
    x_range: tuple[float, float] | None = None,
    include_zero: bool = True,
    include_subnormals: bool = True,
    symmetric: bool = False,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Generate exact representable floating-point numbers for a toy IEEE-754
    format with `precision_bits` significand bits (2^(p-1) steps per binade)
    and exponent range [min_exp, max_exp], optionally clipped to `x_range`.
    """
    if precision_bits < 1:
        raise ValueError("precision_bits must be >= 1.")
    if max_exp < min_exp:
        raise ValueError("max_exp must be >= min_exp.")

    steps_per_binade = 1 << (precision_bits - 1)
    entries: dict[float, bool] = {}

    if include_zero:
        entries[0.0] = False

    if include_subnormals:
        sub_ulp = (2.0 ** min_exp) / steps_per_binade
        for m in range(1, steps_per_binade):
            v = m * sub_ulp
            entries[v] = False
            if symmetric:
                entries[-v] = False

    for exp in range(min_exp, max_exp + 1):
        start = 2.0 ** exp
        ulp = start / steps_per_binade
        for i in range(steps_per_binade):
            v = start + i * ulp
            is_edge = (i == 0)
            entries[v] = is_edge
            if symmetric:
                entries[-v] = is_edge

    upper_edge = 2.0 ** (max_exp + 1)
    entries[upper_edge] = True
    if symmetric:
        entries[-upper_edge] = True

    sorted_items = sorted(entries.items(), key=lambda kv: kv[0])
    pts = np.array([k for k, _ in sorted_items], dtype=np.float64)
    edges = np.array([v for _, v in sorted_items], dtype=bool)

    if x_range is not None:
        lo, hi = float(x_range[0]), float(x_range[1])
        mask = (pts >= lo) & (pts <= hi)
        pts = pts[mask]
        edges = edges[mask]

    return pts, edges


# ==============================================================================
# 3. CLEAN PUBLICATION-QUALITY DENSITY PLOT
# ==============================================================================

def plot_float_density(
    min_exp: int = -3,
    max_exp: int = 2,
    precision_bits: int = 3,
    x_range: tuple[float, float] | None = None,
    zoom_range: tuple[float, float] | None = None,
    label_mode: str = "binade_edges",        # "binade_edges" | "all" | "none"
    number_format: str = "auto",             # "auto" | "decimal" | "fraction"
    include_subnormals: bool = True,
    symmetric: bool = False,
    legend_loc: str = "lower left",
    legend_bbox_to_anchor: tuple[float, float] | None = None,
    legend_ncol: int = 3,
    opaque_legend: bool = True,
    figsize: tuple[float, float] = (ps.WIDTH_DOUBLE_COL, 3.1),
    output_dir: str | Path | None = None,
    filename: str = "float_density_number_line",
    show: bool = True,
) -> np.ndarray:
    """
    Plot a clean IEEE-754 floating-point number line (positive half-line by
    default) illustrating non-uniform ULP spacing across binades, with exact
    numeric labels, customizable legend placement, and an optional zoom panel.
    """
    pts, is_edge = generate_exact_float_grid(
        min_exp=min_exp,
        max_exp=max_exp,
        precision_bits=precision_bits,
        x_range=x_range,
        include_zero=True,
        include_subnormals=include_subnormals,
        symmetric=symmetric,
    )
    if pts.size == 0:
        raise ValueError("No representable points fall inside the requested x_range.")

    if zoom_range is None and min_exp < max_exp:
        z_hi = 2.0 ** (min(min_exp + 2, max_exp))
        z_lo = -z_hi if symmetric else 0.0
        zoom_range = (z_lo, z_hi)

    use_two_panels = zoom_range is not None
    if use_two_panels:
        fig, (ax_top, ax_bot) = plt.subplots(
            2, 1, figsize=figsize, gridspec_kw={"height_ratios": [1.0, 1.0]}
        )
        axes_cfg = [
            (ax_top, (float(pts.min()), float(pts.max())), "Full domain (global spacing)"),
            (ax_bot, (float(zoom_range[0]), float(zoom_range[1])), "Zoom near zero (sub-unit ULP refinement)"),
        ]
    else:
        fig, ax_single = plt.subplots(1, 1, figsize=(figsize[0], 1.95))
        axes_cfg = [
            (ax_single, (float(pts.min()), float(pts.max())), None),
        ]

    steps_per_binade = 1 << (precision_bits - 1)
    binade_shade = ps.PALETTE.get("light", ps.PALETTE["grid"])

    for ax, (lo, hi), subtitle in axes_cfg:
        span = hi - lo if hi > lo else 1.0
        pad_l = 0.025 * span
        pad_r = 0.035 * span
        ax.set_xlim(lo - pad_l, hi + pad_r)
        ax.set_ylim(-0.55, 0.68)

        # Subtle alternating binade shading
        for exp in range(min_exp, max_exp + 1):
            b0, b1 = 2.0 ** exp, 2.0 ** (exp + 1)
            if exp % 2 == 0:
                if b1 >= lo and b0 <= hi:
                    ax.axvspan(max(b0, lo), min(b1, hi), color=binade_shade, alpha=0.22, zorder=0)
                if symmetric and -b0 >= lo and -b1 <= hi:
                    ax.axvspan(max(-b1, lo), min(-b0, hi), color=binade_shade, alpha=0.22, zorder=0)

        # Clean vertical grid only
        ax.set_axisbelow(True)
        ax.grid(True, which="major", axis="x", color=ps.PALETTE["grid"], linewidth=0.55, alpha=0.65, zorder=1)

        # Main number line
        ax.hlines(0.0, lo, hi, color=ps.PALETTE["ink"], linewidth=1.0, zorder=2)

        vis = (pts >= lo - 1e-12) & (pts <= hi + 1e-12)
        p_vis = pts[vis]
        e_vis = is_edge[vis]
        z_vis = np.isclose(p_vis, 0.0)
        reg_vis = (~e_vis) & (~z_vis)

        # Ticks
        ax.vlines(p_vis[reg_vis], -0.12, 0.12, color=ps.PALETTE["secondary"], linewidth=0.95, alpha=0.9, zorder=3)
        ax.vlines(p_vis[e_vis], -0.22, 0.22, color=ps.PALETTE["primary"], linewidth=1.5, zorder=4)
        if np.any(z_vis):
            ax.vlines(p_vis[z_vis], -0.25, 0.25, color=ps.PALETTE["danger"], linewidth=1.6, zorder=5)

        # Non-overlapping exact value annotations
        if label_mode != "none":
            lbl_mask = np.ones_like(p_vis, dtype=bool) if label_mode == "all" else (e_vis | z_vis)
            lbl_pts = p_vis[lbl_mask]

            min_sep = 0.052 * span
            last_x_by_tier = [-np.inf, -np.inf]
            for idx_lbl, val in enumerate(lbl_pts):
                tier = idx_lbl % 2 if label_mode == "all" else 0
                if val - last_x_by_tier[tier] < min_sep:
                    continue
                last_x_by_tier[tier] = val

                txt = _format_exact_number(val, style=number_format)
                y_pos = 0.28 if tier == 0 else 0.46
                is_zero = np.isclose(val, 0.0)
                ax.text(
                    val,
                    y_pos,
                    txt,
                    ha="center",
                    va="bottom",
                    fontsize=6.8,
                    color=ps.PALETTE["danger"] if is_zero else ps.PALETTE["ink"],
                    fontweight="bold" if (is_zero or label_mode == "binade_edges") else "normal",
                    zorder=6,
                )

        # Annotate local ULP width on the rightmost complete binade
        candidate_exps = [
            e for e in range(min_exp, max_exp + 1)
            if (2.0 ** e >= lo) and (2.0 ** (e + 1) <= hi)
        ]
        if candidate_exps:
            e_ref = candidate_exps[-1]
            x_u0 = 2.0 ** e_ref
            u_local = x_u0 / steps_per_binade
            x_u1 = x_u0 + u_local
            ax.annotate(
                "",
                xy=(x_u0, -0.30),
                xytext=(x_u1, -0.30),
                arrowprops=dict(arrowstyle="<->", color=ps.PALETTE["accent"], lw=1.0),
                zorder=6,
            )
            ax.text(
                0.5 * (x_u0 + x_u1),
                -0.37,
                rf"$\mathrm{{ULP}} = {_format_exact_number(u_local, number_format)}$",
                ha="center",
                va="top",
                fontsize=6.8,
                color=ps.PALETTE["accent"],
            )

        ax.set_yticks([])
        for spine in ("top", "right", "left"):
            ax.spines[spine].set_visible(False)
        ax.spines["bottom"].set_color(ps.PALETTE["muted"])
        ax.spines["bottom"].set_linewidth(0.75)

        if subtitle:
            ax.text(
                0.0, 1.03, subtitle, transform=ax.transAxes,
                ha="left", va="bottom", fontsize=7.8, color=ps.PALETTE["muted"], style="italic"
            )

    axes_cfg[-1][0].set_xlabel(r"Representable floating-point value $x$")

    # Compact legend with configurable placement
    edge_lbl = r"Binade edge ($\pm 2^e$)" if symmetric else r"Binade edge ($2^e$)"
    legend_handles = [
        Line2D([0], [0], color=ps.PALETTE["danger"], linewidth=1.6, label=r"Zero ($0$)"),
        Line2D([0], [0], color=ps.PALETTE["primary"], linewidth=1.5, label=edge_lbl),
        Line2D([0], [0], color=ps.PALETTE["secondary"], linewidth=1.0, label=r"Grid point"),
    ]

    # Default anchor sits cleanly above the top axes unless overridden
    if legend_bbox_to_anchor is None:
        if legend_loc == "lower left":
            resolved_anchor = (0.0, 1.18 if use_two_panels else 1.06)
        elif legend_loc == "lower right":
            resolved_anchor = (1.0, 1.18 if use_two_panels else 1.06)
        elif legend_loc == "lower center":
            resolved_anchor = (0.5, 1.18 if use_two_panels else 1.06)
        else:
            resolved_anchor = None
    else:
        resolved_anchor = legend_bbox_to_anchor

    legend_kwargs = dict(
        handles=legend_handles,
        title=rf"Toy IEEE-754 ($p={precision_bits}$, $e \in [{min_exp}, {max_exp}]$)",
        loc=legend_loc,
        ncol=legend_ncol,
        fontsize=7.5,
        title_fontsize=7.8,
        frameon=opaque_legend,
        handlelength=1.3,
        columnspacing=1.1,
        borderaxespad=0.0 if resolved_anchor is not None else 0.4,
    )
    if resolved_anchor is not None:
        legend_kwargs["bbox_to_anchor"] = resolved_anchor

    leg = axes_cfg[0][0].legend(**legend_kwargs)
    leg._legend_box.align = "left"
    leg.set_zorder(10)
    if opaque_legend:
        frame = leg.get_frame()
        frame.set_facecolor(ps.PALETTE["white"])
        frame.set_edgecolor(ps.PALETTE["muted"])
        frame.set_linewidth(0.75)
        frame.set_alpha(1.0)

    # Adjust title padding automatically when legend is placed outside above vs inside
    legend_above = resolved_anchor is not None and resolved_anchor[1] >= 1.0
    if legend_above:
        title_pad = 44 if use_two_panels else 34
    else:
        title_pad = 22 if use_two_panels else 12

    axes_cfg[0][0].set_title(
        r"Non-uniform density and ULP scaling in binary floating-point arithmetic",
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

    return pts


__all__ = [
    "generate_exact_float_grid",
    "plot_float_density",
]