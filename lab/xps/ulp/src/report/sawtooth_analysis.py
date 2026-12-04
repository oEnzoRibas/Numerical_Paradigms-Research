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


def _evaluate_vector(x: np.ndarray, c, dtype, power: int, base_function: Callable | None):
    c_val = dtype(c)
    y = dtype(x ** power) if base_function is None else dtype(base_function(x))
    s = dtype(y + c_val)
    r = dtype(s - y)
    return r, y


def analyze_ulp_sawtooth(
    family_groups: dict[str, Sequence[float]] | None = None,
    c_values: Sequence[float] | None = None,
    family_name: str = "Selected family",
    family_label: str | None = None,
    dtype=np.float64,
    power: int = 10,
    base_function: Callable | None = None,
    x_range: tuple[float, float] | None = None,
    samples_per_binade: int = 350,
    seed: int = 2026,
    # Legend configuration
    legend_loc: str = "lower left",
    legend_bbox_to_anchor: tuple[float, float] | None = (0.0, 1.02),
    legend_ncol: int | None = None,
    opaque_legend: bool = True,
    legend_framealpha: float = 1.0,
    # Output
    output_dir: str | Path | None = None,
    filename: str = "ulp_sawtooth_error",
    save_csv: bool = True,
    show: bool = True,
) -> pd.DataFrame:
    """
    Measure normalized ULP rounding error epsilon = (F_c(x) - c) / u(y) against
    fractional increment ratio {q} = (c / u(y)) mod 1, comparing against the
    theoretical nearest-grid sawtooth rule.

    Parameters
    ----------
    family_label : str or None
        Optional legend title identifying the active experimental family.
    legend_loc : str
        Matplotlib legend location anchor (default "lower left" above axes when
        paired with `legend_bbox_to_anchor=(0.0, 1.02)`).
    legend_bbox_to_anchor : tuple[float, float] or None
        Coordinates for placing the legend outside the plot box. Set to `None`
        to place the legend inside the axes using `legend_loc` (e.g., "lower left").
    legend_ncol : int or None
        Number of columns in the legend. Auto-computed if None.
    opaque_legend : bool
        If True, renders the legend box with an opaque background and border
        so underlying gridlines or scatter points never bleed through.
    legend_framealpha : float
        Background opacity when `opaque_legend=True` (default 1.0).
    """
    np_dtype, p, canonical = resolve_dtype(dtype)
    rng = np.random.default_rng(seed)

    if family_groups is None:
        if c_values is not None:
            family_groups = {family_name: c_values}
        else:
            family_groups = {
                "Odd integers": [3, 5, 101, 173],
                "Dyadic fractions": [0.75, 5 / 16, 7 / 8],
                "Stored non-dyadic values": [0.1, 1 / 3, math.pi, math.e],
            }

    observations: list[dict] = []

    for group_label, cs in family_groups.items():
        for c_raw in cs:
            c_stored = np_dtype(c_raw)
            if not np.isfinite(c_stored) or c_stored <= 0:
                continue

            if x_range is not None and base_function is not None:
                x = np.linspace(x_range[0], x_range[1], samples_per_binade * 8, dtype=np_dtype)
                r, y = _evaluate_vector(x, c_stored, np_dtype, power, base_function)
                valid_y = np.isfinite(y) & (y > 0) & np.isfinite(r)
                y_v = y[valid_y]
                r_v = r[valid_y]
                _, exps = np.frexp(y_v)
                binades = exps - 1
                for E in np.unique(binades):
                    mask_e = binades == E
                    u = math.ldexp(1.0, int(E) - p + 1)
                    q = float(c_stored) / u
                    for obs_r in np.unique(r_v[mask_e]):
                        eps = (float(obs_r) - float(c_stored)) / u
                        observations.append({
                            "family": group_label,
                            "c": float(c_stored),
                            "E": int(E),
                            "u": u,
                            "q": q,
                            "fractional_q": q % 1.0,
                            "epsilon": eps,
                        })
            else:
                win = compute_transition_window(float(c_stored), dtype=np_dtype, power=power)
                E_start, E_end = win.E1, win.E2
                if x_range is not None:
                    e_min_user = int(math.floor(power * math.log2(x_range[0])))
                    e_max_user = int(math.floor(power * math.log2(x_range[1])))
                    E_start = max(E_start, e_min_user)
                    E_end = min(E_end, e_max_user)

                for E in range(E_start, E_end + 1):
                    lo_x = (2.0 ** E) ** (1.0 / power)
                    hi_x = (2.0 ** (E + 1)) ** (1.0 / power)
                    if x_range is not None:
                        lo_x = max(lo_x, float(x_range[0]))
                        hi_x = min(hi_x, float(x_range[1]))
                    if hi_x <= lo_x:
                        continue

                    x = rng.uniform(lo_x, hi_x, size=samples_per_binade).astype(np_dtype)
                    r, y = _evaluate_vector(x, c_stored, np_dtype, power, base_function=None)

                    _, exps_y = np.frexp(y)
                    _, exps_sum = np.frexp(np_dtype(y + c_stored))
                    same_binade = ((exps_y - 1) == E) & ((exps_sum - 1) == E)

                    if not np.any(same_binade):
                        continue

                    u = math.ldexp(1.0, E - p + 1)
                    q = float(c_stored) / u
                    for obs_r in np.unique(r[same_binade]):
                        eps = (float(obs_r) - float(c_stored)) / u
                        observations.append({
                            "family": group_label,
                            "c": float(c_stored),
                            "E": int(E),
                            "u": u,
                            "q": q,
                            "fractional_q": q % 1.0,
                            "epsilon": eps,
                        })

    obs_df = pd.DataFrame(observations)
    if obs_df.empty:
        raise ValueError(
            "No valid same-binade observations generated. Check `c_values` and `x_range`."
        )

    out_path = Path(output_dir) if output_dir is not None else None
    if out_path is not None:
        out_path.mkdir(parents=True, exist_ok=True)
        if save_csv:
            obs_df.to_csv(out_path / f"{filename}.csv", index=False)

    fig, ax = plt.subplots(figsize=ps.FIG_SIZES["double"])

    q_grid = np.linspace(0.0, 1.0, 4000)
    ax.plot(
        q_grid,
        np.where(q_grid < 0.5, -q_grid, 1.0 - q_grid),
        color=ps.PALETTE["accent"],
        linewidth=1.4,
        label="Nearest-grid rule",
        zorder=2,
    )
    ax.plot([0.5, 0.5], [-0.5, 0.5], color=ps.PALETTE["accent"], linestyle=":", linewidth=1.0)

    palette_cycle = [
        ps.PALETTE["secondary"],
        ps.PALETTE["primary"],
        ps.PALETTE["danger"],
        ps.PALETTE["warning"],
        ps.PALETTE["info"],
    ]
    markers = ["o", "s", "^", "D", "v"]

    for idx, (group_label, part) in enumerate(obs_df.groupby("family", sort=False)):
        color = palette_cycle[idx % len(palette_cycle)]
        marker = markers[idx % len(markers)]
        ax.scatter(
            part["fractional_q"],
            part["epsilon"],
            color=color,
            marker=marker,
            s=22,
            alpha=0.72,
            edgecolor=ps.PALETTE["ink"],
            linewidth=0.3,
            label=f"{group_label} ({len(part)} pts)",
            zorder=3,
        )

    ax.axhline(0.5, color=ps.PALETTE["warning"], linestyle="--", linewidth=0.85)
    ax.axhline(-0.5, color=ps.PALETTE["warning"], linestyle="--", linewidth=0.85)

    g_expr = rf"x^{{{power}}}" if base_function is None else r"g(x)"
    ax.set_xlim(-0.025, 1.025)
    ax.set_ylim(-0.60, 0.60)
    ax.set_xlabel(r"Fractional increment ratio, $\{q\} = (c / u(y)) \;\mathrm{mod}\; 1$")
    ax.set_ylabel(r"Normalized ULP error, $\varepsilon = (F_c(x) - c) / u(y)$")
    ax.grid(True)

    handles, _ = ax.get_legend_handles_labels()
    n_cols = legend_ncol if legend_ncol is not None else (
        min(len(handles), 3) if legend_bbox_to_anchor is not None else 1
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
            title_pad = 46 if n_rows >= 2 else 34
        else:
            title_pad = 34 if n_rows >= 2 else 22
    else:
        title_pad = 10

    ax.set_title(
        rf"Measured ULP sawtooth error ($g(x)={g_expr}$, {canonical})",
        loc="left",
        pad=title_pad,
    )

    fig.tight_layout()

    if out_path is not None:
        ps.save_figure(fig, out_path, filename)
    if show:
        plt.show()
    plt.close(fig)

    print(
        f"[{canonical}] Measured sawtooth points: {len(obs_df)} | "
        f"Max |epsilon|: {obs_df['epsilon'].abs().max():.6f}"
    )
    return obs_df


__all__ = [
    "analyze_ulp_sawtooth",
]