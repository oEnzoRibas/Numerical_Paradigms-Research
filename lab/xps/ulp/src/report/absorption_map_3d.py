from __future__ import annotations

from pathlib import Path
import sys
from typing import Callable, Sequence

import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Patch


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
# 2. 6-STATE DISCRETE ROUNDING CLASSIFIER & AXIS HELPERS
# ==============================================================================

REGIME_LABELS_SHORT = [
    "Preserved",
    "Rounded up",
    "Rounded down",
    "Tie up",
    "Tie down",
    "Absorbed",
]

REGIME_LABELS_FULL = [
    r"Preserved ($F_c = c$)",
    r"Rounded up ($F_c > c$)",
    r"Rounded down ($0 < F_c < c$)",
    r"Tie up ($q = n + \frac{1}{2}, F_c > c$)",
    r"Tie down ($q = n + \frac{1}{2}, F_c < c$)",
    r"Absorbed ($F_c = 0$)",
]


def _get_regime_colors() -> list[str]:
    """Match exact 6-state color semantics from 2D absorption_maps.py."""
    return [
        ps.PALETTE.get("primary", "#0F8B8D"),    # 0: Preserved (teal)
        ps.PALETTE.get("info", "#7FB3FF"),       # 1: Rounded up (light blue)
        ps.PALETTE.get("secondary", "#3B38B8"),  # 2: Rounded down (indigo/blue)
        ps.PALETTE.get("accent", "#F59E0B"),     # 3: Tie up (amber/yellow)
        ps.PALETTE.get("warning", "#EA580C"),    # 4: Tie down (orange-red)
        ps.PALETTE.get("danger", "#C81E3A"),     # 5: Absorbed (crimson)
    ]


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


def _transform_z_states(state: np.ndarray, z_scale: str) -> tuple[np.ndarray, np.ndarray, tuple[float, float]]:
    """Map discrete state indices 0..5 to linear or log10(state + 1) elevation."""
    scale = z_scale.lower()
    if scale == "linear":
        z_vals = state.astype(np.float64)
        z_ticks = np.arange(6, dtype=np.float64)
        z_lim = (-0.2, 5.25)
    elif scale == "log":
        z_vals = np.log10(state.astype(np.float64) + 1.0)
        z_ticks = np.log10(np.arange(6, dtype=np.float64) + 1.0)
        z_lim = (-0.03, float(np.log10(6.0)) + 0.05)
    else:
        raise ValueError("z_scale must be 'linear' or 'log'.")
    return z_vals, z_ticks, z_lim


def compute_absorption_state_grid(
    c_values: Sequence[float],
    x_min: float | None = None,
    x_max: float | None = None,
    x_step: float | None = None,
    x_range: tuple[float, float] | None = None,
    n_x: int = 240,
    power: int = 10,
    base_function: Callable[[np.ndarray], np.ndarray] | None = None,
    dtype: np.dtype | type = np.float64,
) -> dict[str, np.ndarray]:
    """
    Classify each (c, x) cell into the 6 exact IEEE-754 rounding regimes:
      0: Preserved       (F_c(x) == c)
      1: Rounded up      (F_c(x) > c, non-tie)
      2: Rounded down    (0 < F_c(x) < c, non-tie)
      3: Tie up          (q == n + 0.5 and F_c(x) > c)
      4: Tie down        (q == n + 0.5 and F_c(x) < c)
      5: Absorbed        (F_c(x) == 0)
    """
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
    c_2d = cs[:, None].astype(np.float64)
    ulp_2d = ulp_y[None, :]

    fc = np.subtract(np.add(gx[None, :], cs[:, None], dtype=dt), gx[None, :], dtype=dt).astype(np.float64)

    q = c_2d / ulp_2d
    is_tie = np.isclose(np.abs(q - np.floor(q) - 0.5), 0.0, atol=1e-12)
    is_preserved = np.isclose(fc, c_2d, rtol=0.0, atol=0.0)
    is_absorbed = (fc == 0.0)

    state = np.zeros_like(fc, dtype=np.float64)

    # Non-tie quantized states
    state[(~is_preserved) & (~is_absorbed) & (~is_tie) & (fc > c_2d)] = 1.0  # Rounded up
    state[(~is_preserved) & (~is_absorbed) & (~is_tie) & (fc < c_2d)] = 2.0  # Rounded down

    # Half-ULP tie-breaking states
    state[(~is_preserved) & (~is_absorbed) & is_tie & (fc > c_2d)] = 3.0     # Tie up
    state[(~is_preserved) & (~is_absorbed) & is_tie & (fc < c_2d)] = 4.0     # Tie down

    # Preserved & Absorbed
    state[is_preserved] = 0.0
    state[is_absorbed] = 5.0

    return {
        "xs": xs.astype(np.float64),
        "cs": cs.astype(np.float64),
        "fc": fc,
        "ulp_y": ulp_y,
        "q": q,
        "state": state,
    }


# ==============================================================================
# 3. INTERACTIVE PLOTLY 3D TOPOGRAPHY (ROTATABLE, BALANCED ASPECT RATIO)
# ==============================================================================

def plot_absorption_map_3d_interactive(
    c_values: Sequence[float],
    c_labels: Sequence[str] | None = None,
    c_scale: str = "linear",
    z_scale: str = "linear",  # "linear" | "log"
    x_min: float | None = None,
    x_max: float | None = None,
    x_step: float | None = None,
    x_range: tuple[float, float] | None = None,
    n_x: int = 240,
    power: int = 10,
    base_function: Callable[[np.ndarray], np.ndarray] | None = None,
    dtype: np.dtype | type = np.float64,
    family_label: str = "Custom increments",
    aspect_ratio: tuple[float, float, float] = (1.45, 1.35, 0.62),
    output_dir: str | Path | None = None,
    output_name: str = "absorption_map_3d_interactive",
    show: bool = True,
):
    """
    Render a rotatable WebGL 3D stepped topography of all 6 discrete IEEE-754
    rounding regimes using Plotly with balanced panoramic proportions.
    """
    import plotly.graph_objects as go

    dt = np.dtype(dtype)
    grid = compute_absorption_state_grid(
        c_values=c_values,
        x_min=x_min,
        x_max=x_max,
        x_step=x_step,
        x_range=x_range,
        n_x=n_x,
        power=power,
        base_function=base_function,
        dtype=dt,
    )

    xs = grid["xs"]
    cs = grid["cs"]
    fc = grid["fc"]
    q = grid["q"]
    state = grid["state"]

    z_vals, z_ticks, z_lim = _transform_z_states(state, z_scale)
    y_coord = np.log10(cs) if c_scale == "log" else cs
    c_2d = cs[:, None]

    regime_names = np.select(
        [state == float(i) for i in range(6)],
        [f"{lbl} ({i})" for i, lbl in enumerate(REGIME_LABELS_SHORT)],
        default="Preserved (0)",
    )

    customdata = np.stack(
        [
            np.broadcast_to(c_2d, fc.shape),
            fc,
            q,
            regime_names,
        ],
        axis=-1,
    )

    colors = _get_regime_colors()
    discrete_cs = []
    for i, hex_col in enumerate(colors):
        discrete_cs.append([i / 6.0, hex_col])
        discrete_cs.append([(i + 1) / 6.0, hex_col])

    fig = go.Figure(
        data=[
            go.Surface(
                x=xs,
                y=y_coord,
                z=z_vals,
                surfacecolor=state,
                colorscale=discrete_cs,
                cmin=-0.5,
                cmax=5.5,
                customdata=customdata,
                colorbar=dict(
                    title="Rounding Regime",
                    len=0.75,
                    tickvals=[0, 1, 2, 3, 4, 5],
                    ticktext=[f"{lbl} ({i})" for i, lbl in enumerate(REGIME_LABELS_SHORT)],
                ),
                hovertemplate=(
                    "<b>x</b>: %{x:.4f}<br>"
                    "<b>c</b>: %{customdata[0]:g}<br>"
                    "<b>F_c(x)</b>: %{customdata[1]:g}<br>"
                    "<b>q = c / ULP</b>: %{customdata[2]:.4f}<br>"
                    "<b>Regime</b>: %{customdata[3]}<extra></extra>"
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

    z_title = "Rounding regime (log10 scale)" if z_scale == "log" else "Rounding regime"
    prec_name = "binary64" if dt == np.float64 else "binary32"
    fig.update_layout(
        title=f"3D Absorption Topography of F_c(x) ({prec_name} — {family_label})",
        template="plotly_white",
        width=980,
        height=640,
        margin=dict(l=10, r=10, t=55, b=10),
        scene=dict(
            aspectmode="manual",
            aspectratio=dict(x=aspect_ratio[0], y=aspect_ratio[1], z=aspect_ratio[2]),
            xaxis=dict(title="Input value x", range=[float(xs.min()), float(xs.max())]),
            yaxis=yaxis_cfg,
            zaxis=dict(
                title=z_title,
                tickvals=z_ticks,
                ticktext=REGIME_LABELS_SHORT,
                range=list(z_lim),
            ),
            camera=dict(eye=dict(x=-1.55, y=-1.65, z=0.98)),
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
# 4. STATIC PUBLICATION MATPLOTLIB 3D TOPOGRAPHY (6 STATES)
# ==============================================================================

def plot_absorption_map_3d(
    c_values: Sequence[float],
    c_labels: Sequence[str] | None = None,
    c_scale: str = "linear",
    z_scale: str = "linear",  # "linear" | "log"
    x_min: float | None = None,
    x_max: float | None = None,
    x_step: float | None = None,
    x_range: tuple[float, float] | None = None,
    n_x: int = 240,
    power: int = 10,
    base_function: Callable[[np.ndarray], np.ndarray] | None = None,
    dtype: np.dtype | type = np.float64,
    family_label: str = "Custom increments",
    aspect_ratio: tuple[float, float, float] = (1.45, 1.35, 0.62),
    elev: float = 28.0,
    azim: float = -132.0,
    figsize: tuple[float, float] = (ps.WIDTH_DOUBLE_COL, 4.4),
    output_dir: str | Path | None = None,
    output_name: str = "absorption_map_3d",
    show: bool = True,
):
    """Render and display static publication-quality Matplotlib 3D absorption topography."""
    dt = np.dtype(dtype)
    grid = compute_absorption_state_grid(
        c_values=c_values,
        x_min=x_min,
        x_max=x_max,
        x_step=x_step,
        x_range=x_range,
        n_x=n_x,
        power=power,
        base_function=base_function,
        dtype=dt,
    )

    xs = grid["xs"]
    cs = grid["cs"]
    state = grid["state"]

    z_vals, z_ticks, z_lim = _transform_z_states(state, z_scale)
    y_coord = np.log10(cs) if c_scale == "log" else cs
    X, Y = np.meshgrid(xs, y_coord)

    colors = _get_regime_colors()
    cmap = ListedColormap(colors)
    norm = BoundaryNorm([-0.5, 0.5, 1.5, 2.5, 3.5, 4.5, 5.5], cmap.N)

    facecolors = cmap(norm(state[:-1, :-1]))

    fig = plt.figure(figsize=figsize)
    ax = fig.add_subplot(111, projection="3d")
    ax.set_box_aspect(aspect_ratio)

    ax.plot_surface(
        X,
        Y,
        z_vals,
        facecolors=facecolors,
        rstride=1,
        cstride=1,
        linewidth=0.16,
        edgecolor=(1.0, 1.0, 1.0, 0.22),
        antialiased=True,
        shade=False,
    )

    ax.set_xlim(float(xs.min()), float(xs.max()))
    ax.set_ylim(float(y_coord.min()), float(y_coord.max()))
    ax.set_zlim(*z_lim)
    ax.set_zticks(z_ticks)
    ax.set_zticklabels(REGIME_LABELS_SHORT, fontsize=6.8)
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
    ax.set_zlabel(
        r"Rounding regime ($\log_{10}$)" if z_scale == "log" else r"Rounding regime",
        labelpad=14,
    )

    legend_handles = [
        Patch(facecolor=colors[i], edgecolor=ps.PALETTE["ink"], linewidth=0.5, label=REGIME_LABELS_FULL[i])
        for i in range(6)
    ]
    leg = ax.legend(
        handles=legend_handles,
        title=family_label,
        loc="upper left",
        bbox_to_anchor=(0.0, 1.02),
        ncol=3,
        fontsize=6.8,
        title_fontsize=7.5,
        frameon=True,
    )
    leg._legend_box.align = "left"
    frame = leg.get_frame()
    frame.set_facecolor(ps.PALETTE["white"])
    frame.set_edgecolor(ps.PALETTE["muted"])
    frame.set_linewidth(0.75)
    frame.set_alpha(0.95)

    prec_lbl = r"\texttt{binary64}" if dt == np.float64 else r"\texttt{binary32}"
    ax.set_title(
        rf"3D Absorption Topography of $F_c(x)$ ({prec_lbl})",
        loc="left",
        pad=14,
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
    "compute_absorption_state_grid",
    "plot_absorption_map_3d_interactive",
    "plot_absorption_map_3d",
]