from __future__ import annotations

from pathlib import Path
import sys
from typing import Callable, Sequence

import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource, Normalize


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


def _display_static_figure(fig: plt.Figure) -> None:
    """Force inline display in Jupyter/VS Code notebooks regardless of active backend."""
    try:
        from IPython import get_ipython
        from IPython.display import display

        if get_ipython() is not None:
            display(fig)
            return
    except Exception:
        pass
    plt.show()


# ==============================================================================
# 2. SHARED NUMERICAL KERNEL
# ==============================================================================

def _build_x_grid(
    x_min: float | None,
    x_max: float | None,
    x_step: float | None,
    x_range: tuple[float, float] | None,
    n_x: int,
    dt: np.dtype,
) -> np.ndarray:
    if x_min is not None and x_max is not None:
        lo, hi = float(x_min), float(x_max)
    elif x_range is not None:
        lo, hi = float(x_range[0]), float(x_range[1])
    else:
        lo, hi = 10.0, 70.0

    if hi <= lo:
        raise ValueError(f"Expected x_max > x_min, got [{lo}, {hi}].")

    if x_step is not None and x_step > 0:
        n_pts = max(2, int(round((hi - lo) / float(x_step))) + 1)
        return np.linspace(lo, hi, n_pts, dtype=dt)
    return np.linspace(lo, hi, int(n_x), dtype=dt)


def _subsample_y_ticks(
    y_coord: np.ndarray,
    c_labels: Sequence[str] | None,
    max_ticks: int = 12,
    latex: bool = False,
) -> tuple[np.ndarray, list[str]] | None:
    if c_labels is None or len(c_labels) != len(y_coord):
        return None

    n = len(y_coord)
    idx = np.linspace(0, n - 1, min(n, max_ticks), dtype=int)
    vals = y_coord[idx]
    texts = []
    for i in idx:
        lbl = str(c_labels[i])
        if latex:
            texts.append(f"${lbl}$" if not lbl.startswith("$") else lbl)
        else:
            texts.append(lbl.replace("$", "").replace("\\", ""))
    return vals, texts


def compute_relative_error_grid(
    c_values: Sequence[float],
    x_min: float | None = None,
    x_max: float | None = None,
    x_step: float | None = None,
    x_range: tuple[float, float] | None = None,
    n_x: int = 240,
    power: int = 10,
    base_function: Callable[[np.ndarray], np.ndarray] | None = None,
    dtype: np.dtype | type = np.float64,
    floor_log10: float | None = None,
) -> dict[str, np.ndarray]:
    """Evaluate exact F_c(x) = fl(fl(g(x) + c) - g(x)) and relative error on (c, x)."""
    dt = np.dtype(dtype)
    xs = _build_x_grid(x_min, x_max, x_step, x_range, n_x, dt)
    cs = np.asarray(list(c_values), dtype=dt)
    if cs.size < 2:
        raise ValueError("Provide at least 2 values in `c_values` to form a 3D surface.")

    if base_function is None:
        gx = np.power(xs, power, dtype=dt)
    else:
        gx = np.asarray(base_function(xs), dtype=dt)

    ulp_y = np.spacing(gx).astype(np.float64)
    gx_2d = gx[None, :]
    c_2d = cs[:, None]

    fc = np.subtract(np.add(gx_2d, c_2d, dtype=dt), gx_2d, dtype=dt).astype(np.float64)
    c_f64 = c_2d.astype(np.float64)

    with np.errstate(divide="ignore", invalid="ignore"):
        rel_err = np.abs(fc - c_f64) / np.abs(c_f64)

    # Smart floor: avoid an artificial -16 vertical cliff if all non-zero errors start much higher
    if floor_log10 is None:
        positive_errs = rel_err[rel_err > 0.0]
        if positive_errs.size > 0:
            min_nz = float(np.log10(np.min(positive_errs)))
            floor_log10 = max(-16.0 if dt == np.float64 else -8.0, np.floor(min_nz) - 0.6)
        else:
            floor_log10 = -16.0 if dt == np.float64 else -8.0

    z_log = np.where(
        rel_err > 0.0,
        np.log10(np.maximum(rel_err, 10.0 ** floor_log10)),
        floor_log10,
    )
    z_log = np.clip(z_log, floor_log10, 0.25)

    return {
        "xs": xs.astype(np.float64),
        "cs": cs.astype(np.float64),
        "fc": fc,
        "ulp_y": ulp_y,
        "rel_err": rel_err,
        "z_log": z_log,
        "floor_log10": np.array(floor_log10),
    }


def _select_z_representation(
    grid: dict[str, np.ndarray],
    z_scale: str,
) -> tuple[np.ndarray, float, float, tuple[float, float], str, str]:
    scale = z_scale.lower()
    if scale == "log":
        z_vals = grid["z_log"]
        vmin = float(grid["floor_log10"])
        vmax = 0.0
        z_lim = (vmin - 0.25, 0.15)
        z_label_tex = r"$\log_{10}\!\left(|F_c(x) - c|/c\right)$"
        z_label_plain = "log10(|F_c(x) - c| / c)"
    elif scale == "linear":
        z_vals = grid["rel_err"]
        vmin = 0.0
        vmax = max(1.0, float(np.nanmax(z_vals)))
        z_lim = (-0.02 * vmax, vmax * 1.05)
        z_label_tex = r"$|F_c(x) - c|/c$"
        z_label_plain = "|F_c(x) - c| / c"
    else:
        raise ValueError("z_scale must be 'log' or 'linear'.")

    return z_vals, vmin, vmax, z_lim, z_label_tex, z_label_plain


# ==============================================================================
# 3. INTERACTIVE PLOTLY 3D SURFACE (ROTATABLE, BALANCED ASPECT RATIO)
# ==============================================================================

def plot_relative_error_3d_interactive(
    c_values: Sequence[float],
    c_labels: Sequence[str] | None = None,
    c_scale: str = "linear",
    z_scale: str = "log",  # "log" | "linear"
    x_min: float | None = None,
    x_max: float | None = None,
    x_step: float | None = None,
    x_range: tuple[float, float] | None = None,
    n_x: int = 240,
    power: int = 10,
    base_function: Callable[[np.ndarray], np.ndarray] | None = None,
    dtype: np.dtype | type = np.float64,
    family_label: str = "Custom increments",
    floor_log10: float | None = None,
    aspect_ratio: tuple[float, float, float] = (1.45, 1.35, 0.68),
    output_dir: str | Path | None = None,
    output_name: str = "rel_error_3d_interactive",
    show: bool = True,
):
    """Render a rotatable WebGL 3D surface with balanced panoramic proportions."""
    import plotly.graph_objects as go

    dt = np.dtype(dtype)
    grid = compute_relative_error_grid(
        c_values=c_values,
        x_min=x_min,
        x_max=x_max,
        x_step=x_step,
        x_range=x_range,
        n_x=n_x,
        power=power,
        base_function=base_function,
        dtype=dt,
        floor_log10=floor_log10,
    )

    xs = grid["xs"]
    cs = grid["cs"]
    fc = grid["fc"]
    ulp_y = grid["ulp_y"]
    rel_err = grid["rel_err"]
    z_log = grid["z_log"]

    z_vals, vmin, vmax, z_lim, _, z_label_plain = _select_z_representation(grid, z_scale)
    y_coord = np.log10(cs) if c_scale == "log" else cs
    c_2d = cs[:, None]

    customdata = np.stack(
        [
            np.broadcast_to(c_2d, fc.shape),
            fc,
            np.broadcast_to(ulp_y[None, :], fc.shape),
            rel_err,
            z_log,
        ],
        axis=-1,
    )

    fig = go.Figure(
        data=[
            go.Surface(
                x=xs,
                y=y_coord,
                z=z_vals,
                colorscale="Viridis",
                cmin=vmin,
                cmax=vmax,
                customdata=customdata,
                colorbar=dict(title=z_label_plain, len=0.72),
                hovertemplate=(
                    "<b>x</b>: %{x:.4f}<br>"
                    "<b>c</b>: %{customdata[0]:g}<br>"
                    "<b>F_c(x)</b>: %{customdata[1]:g}<br>"
                    "<b>ULP(g(x))</b>: %{customdata[2]:.3e}<br>"
                    "<b>Rel. Error</b>: %{customdata[3]:.3e}<br>"
                    "<b>log10(Err)</b>: %{customdata[4]:.2f}<extra></extra>"
                ),
                contours=dict(
                    z=dict(show=True, usecolormap=True, project_z=True)
                ),
            )
        ]
    )

    yaxis_cfg: dict = dict(
        title="log10(c)" if c_scale == "log" else "Increment c",
        range=[float(y_coord.min()), float(y_coord.max())],
    )
    ticks = _subsample_y_ticks(y_coord, c_labels, max_ticks=12, latex=False)
    if ticks is not None:
        yaxis_cfg.update(tickvals=ticks[0], ticktext=ticks[1])

    prec_name = "binary64" if dt == np.float64 else "binary32"
    fig.update_layout(
        title=f"3D Relative Error Landscape of F_c(x) ({prec_name} — {family_label})",
        template="plotly_white",
        width=980,
        height=640,
        margin=dict(l=10, r=10, t=55, b=10),
        scene=dict(
            aspectmode="manual",
            aspectratio=dict(x=aspect_ratio[0], y=aspect_ratio[1], z=aspect_ratio[2]),
            xaxis=dict(title="Input value x", range=[float(xs.min()), float(xs.max())]),
            yaxis=yaxis_cfg,
            zaxis=dict(title=z_label_plain, range=list(z_lim)),
            camera=dict(eye=dict(x=-1.55, y=-1.65, z=0.95)),
        ),
    )

    if output_dir is not None:
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        fig.write_html(str(out_path / f"{output_name}.html"), include_plotlyjs="cdn")

    if show:
        fig.show()

    return fig


# ==============================================================================
# 4. STATIC PUBLICATION MATPLOTLIB 3D SURFACE
# ==============================================================================

def plot_relative_error_3d(
    c_values: Sequence[float],
    c_labels: Sequence[str] | None = None,
    c_scale: str = "linear",
    z_scale: str = "log",  # "log" | "linear"
    x_min: float | None = None,
    x_max: float | None = None,
    x_step: float | None = None,
    x_range: tuple[float, float] | None = None,
    n_x: int = 240,
    power: int = 10,
    base_function: Callable[[np.ndarray], np.ndarray] | None = None,
    dtype: np.dtype | type = np.float64,
    family_label: str = "Custom increments",
    floor_log10: float | None = None,
    aspect_ratio: tuple[float, float, float] = (1.45, 1.35, 0.68),
    elev: float = 26.0,
    azim: float = -132.0,
    cmap_name: str = "viridis",
    figsize: tuple[float, float] = (ps.WIDTH_DOUBLE_COL, 4.3),
    output_dir: str | Path | None = None,
    output_name: str = "rel_error_3d",
    show: bool = True,
):
    """Render and display static publication-quality Matplotlib 3D relative error surface."""
    dt = np.dtype(dtype)
    grid = compute_relative_error_grid(
        c_values=c_values,
        x_min=x_min,
        x_max=x_max,
        x_step=x_step,
        x_range=x_range,
        n_x=n_x,
        power=power,
        base_function=base_function,
        dtype=dt,
        floor_log10=floor_log10,
    )

    xs = grid["xs"]
    cs = grid["cs"]
    z_vals, vmin, vmax, z_lim, z_label_tex, _ = _select_z_representation(grid, z_scale)

    y_coord = np.log10(cs) if c_scale == "log" else cs
    X, Y = np.meshgrid(xs, y_coord)

    fig = plt.figure(figsize=figsize)
    ax = fig.add_subplot(111, projection="3d")
    ax.set_box_aspect(aspect_ratio)

    cmap = plt.get_cmap(cmap_name)
    norm = Normalize(vmin=vmin, vmax=vmax)
    ls = LightSource(azdeg=315, altdeg=42)
    rgb = ls.shade(z_vals, cmap=cmap, norm=norm, vert_exag=0.35, blend_mode="soft")

    ax.plot_surface(
        X,
        Y,
        z_vals,
        facecolors=rgb,
        rstride=1,
        cstride=1,
        linewidth=0.12,
        edgecolor=(1.0, 1.0, 1.0, 0.14),
        antialiased=True,
        shade=False,
    )

    z_floor = z_lim[0] - (0.25 if z_scale == "log" else 0.02 * vmax)
    levels = np.linspace(vmin + 0.06 * (vmax - vmin), vmax, 7)
    ax.contour(
        X,
        Y,
        z_vals,
        levels=levels,
        zdir="z",
        offset=z_floor,
        cmap=cmap_name,
        norm=norm,
        linewidths=0.85,
        alpha=0.85,
    )

    ax.set_xlim(float(xs.min()), float(xs.max()))
    ax.set_ylim(float(y_coord.min()), float(y_coord.max()))
    ax.set_zlim(z_floor, z_lim[1])
    ax.view_init(elev=elev, azim=azim)

    ticks = _subsample_y_ticks(y_coord, c_labels, max_ticks=10, latex=True)
    if ticks is not None:
        ax.set_yticks(ticks[0])
        ax.set_yticklabels(ticks[1], fontsize=7)

    for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
        axis.pane.fill = True
        axis.pane.set_facecolor((0.97, 0.98, 0.99, 0.65))
        axis.pane.set_edgecolor(ps.PALETTE["grid"])
        axis._axinfo["grid"]["color"] = ps.PALETTE["grid"]
        axis._axinfo["grid"]["linewidth"] = 0.45
        axis._axinfo["grid"]["linestyle"] = ":"

    ax.set_xlabel(r"Input value $x$", labelpad=8)
    ax.set_ylabel(r"$\log_{10}(c)$" if c_scale == "log" else r"Increment $c$", labelpad=9)
    ax.set_zlabel(z_label_tex, labelpad=8)

    mappable = mpl.cm.ScalarMappable(norm=norm, cmap=cmap)
    mappable.set_array([])
    cbar = fig.colorbar(mappable, ax=ax, shrink=0.66, aspect=18, pad=0.08)
    cbar.set_label(
        r"$\log_{10}$ relative error" if z_scale == "log" else r"Relative error",
        fontsize=8.5,
    )
    cbar.outline.set_edgecolor(ps.PALETTE["muted"])
    cbar.outline.set_linewidth(0.75)

    prec_lbl = r"\texttt{binary64}" if dt == np.float64 else r"\texttt{binary32}"
    ax.set_title(
        rf"3D Relative Error Landscape of $F_c(x)$ ({prec_lbl} — {family_label})",
        loc="left",
        pad=10,
        fontsize=mpl.rcParams["axes.titlesize"],
        color=ps.PALETTE["ink"],
    )

    fig.tight_layout()

    if output_dir is not None:
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        ps.save_figure(fig, out_path, output_name)

    if show:
        _display_static_figure(fig)
    plt.close(fig)

    return X, Y, z_vals


__all__ = [
    "compute_relative_error_grid",
    "plot_relative_error_3d_interactive",
    "plot_relative_error_3d",
]