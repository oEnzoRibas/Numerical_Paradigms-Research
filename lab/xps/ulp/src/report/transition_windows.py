from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math
from pathlib import Path
import sys
from typing import Sequence

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Patch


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

_PRECISIONS = {
    "float32": (np.float32, 24, "binary32 (p=24)"),
    "binary32": (np.float32, 24, "binary32 (p=24)"),
    "float64": (np.float64, 53, "binary64 (p=53)"),
    "binary64": (np.float64, 53, "binary64 (p=53)"),
}


def resolve_dtype(dtype_or_name):
    if dtype_or_name in (np.float32, np.dtype("float32")):
        return np.float32, 24, "binary32 (p=24)"
    if dtype_or_name in (np.float64, np.dtype("float64")):
        return np.float64, 53, "binary64 (p=53)"
    key = str(dtype_or_name).lower()
    if key not in _PRECISIONS:
        raise ValueError(f"Unsupported dtype/precision: {dtype_or_name}")
    return _PRECISIONS[key]


def v2_fraction(frac: Fraction) -> int:
    """2-adic valuation v_2(a/b) = v_2(a) - v_2(b) for nonzero rational `frac`."""
    if frac == 0:
        raise ValueError("v_2(0) is undefined.")
    num, den = abs(frac.numerator), frac.denominator
    v_num = (num & -num).bit_length() - 1
    v_den = (den & -den).bit_length() - 1
    return v_num - v_den


@dataclass(frozen=True)
class TransitionWindow:
    c: float
    E1: int
    E2: int
    L: int
    x1: float
    x2: float
    u1: float
    u2: float


def compute_transition_window(
    c: float,
    dtype=np.float64,
    power: int = 10,
) -> TransitionWindow:
    """
    Compute exact binade bounds [E1, E2] and input transition interval [x1, x2]
    for g(x) = x^power and stored increment c_stored = dtype(c):

    - For E <= E1 (x <= x1): u(y) <= 2^{v_2(c)}, so c is exactly representable
      on the local grid (Preserved).
    - For E >= E2 (x >= x2): u(y) >= 4 * 2^{floor(log2(c))}, so c < u/2
      (Absorbed to 0).
    """
    np_dtype, p, _ = resolve_dtype(dtype)
    c_stored = np_dtype(c)
    if not np.isfinite(c_stored) or c_stored <= 0:
        raise ValueError(f"Increment c={c} must be positive and finite in {np_dtype.__name__}.")

    fc = Fraction.from_float(float(c_stored))
    v2_c = v2_fraction(fc)
    _, exp_frexp = math.frexp(float(c_stored))
    floor_log2_c = exp_frexp - 1

    E1 = v2_c + p - 1
    E2 = floor_log2_c + p + 1
    L = max(0, E2 - E1)

    x1 = (2.0 ** E1) ** (1.0 / power)
    x2 = (2.0 ** E2) ** (1.0 / power)
    u1 = math.ldexp(1.0, E1 - p + 1)
    u2 = math.ldexp(1.0, E2 - p + 1)

    return TransitionWindow(
        c=float(c_stored),
        E1=E1,
        E2=E2,
        L=L,
        x1=x1,
        x2=x2,
        u1=u1,
        u2=u2,
    )


def analyze_transition_windows(
    c_values: Sequence[float] | None = None,
    c_labels: Sequence[str] | None = None,
    family_label: str | None = None,
    power: int = 10,
    dtypes: Sequence = (np.float64, np.float32),
    opaque_legend: bool = True,
    output_dir: str | Path | None = None,
    filename: str = "transition_windows_precision",
    save_csv: bool = True,
    show: bool = True,
) -> pd.DataFrame:
    """
    Compare transition windows [x1, x2] and active binade span L across floating-point
    precisions for any increment family (`c_values`, `c_labels`) and `power`.
    """
    if c_values is None:
        default_pairs = [
            (1.0, "1"),
            (3.0, "3"),
            (101.0, "101"),
            (0.5, "1/2"),
            (0.75, "3/4"),
            (0.1, "0.1"),
            (1.0 / 3.0, "1/3"),
        ]
        c_values = [v for v, _ in default_pairs]
        c_labels = [lbl for _, lbl in default_pairs]
    elif c_labels is None:
        c_labels = [f"{float(v):g}" for v in c_values]

    rows: list[dict] = []
    for dt in dtypes:
        np_dtype, p, _ = resolve_dtype(dt)
        for c_raw, lbl in zip(c_values, c_labels):
            win = compute_transition_window(c_raw, dtype=np_dtype, power=power)
            rows.append({
                "precision": np_dtype.__name__,
                "p": p,
                "c_label": lbl,
                "stored_c": win.c,
                "E1": win.E1,
                "E2": win.E2,
                "L": win.L,
                "x1": win.x1,
                "x2": win.x2,
            })

    df = pd.DataFrame(rows)

    out_path = Path(output_dir) if output_dir is not None else None
    if out_path is not None:
        out_path.mkdir(parents=True, exist_ok=True)
        if save_csv:
            df.to_csv(out_path / f"{filename}.csv", index=False)

    n_panels = len(dtypes)
    fig, axs = plt.subplots(
        1,
        n_panels,
        figsize=(ps.WIDTH_DOUBLE_COL, max(3.4, 0.48 * len(c_values) + 1.5)),
        sharey=True,
        squeeze=False,
    )
    axs = axs[0]

    for ax, dt in zip(axs, dtypes):
        np_dtype, _, title = resolve_dtype(dt)
        sub = df[df["precision"] == np_dtype.__name__].reset_index(drop=True)

        for i, row in sub.iterrows():
            is_exact_int = (row["stored_c"] == int(row["stored_c"]))
            bar_color = ps.PALETTE["secondary"] if is_exact_int else ps.PALETTE["warning"]
            width = max(row["x2"] - row["x1"], row["x1"] * 1e-3)

            ax.barh(
                i,
                width,
                left=row["x1"],
                height=0.55,
                color=bar_color,
                alpha=0.80,
                edgecolor=ps.PALETTE["ink"],
                linewidth=0.4,
            )
            ax.plot([row["x1"], row["x2"]], [i, i], "|", color=ps.PALETTE["ink"], ms=7)
            ax.text(
                row["x2"] * 1.06,
                i,
                f"L={int(row['L'])}",
                va="center",
                fontsize=8,
                color=ps.PALETTE["ink"],
            )

        ax.set_xscale("log")
        x_min_val = float(sub["x1"].min())
        x_max_val = float(sub["x2"].max())
        ax.set_xlim(x_min_val * 0.85, x_max_val * 1.55)
        ax.set_xlabel(rf"Input $x$ for $g(x)=x^{{{power}}}$ (log scale)")
        ax.set_title(title)
        ax.grid(True, axis="x")
        ax.grid(False, axis="y")
        ax.invert_yaxis()

    axs[0].set_yticks(range(len(c_labels)))
    axs[0].set_yticklabels([rf"${lbl}$" if not lbl.startswith("$") else lbl for lbl in c_labels])
    axs[0].set_ylabel(r"Increment $c$")

    legend_handles = [
        Patch(
            facecolor=ps.PALETTE["secondary"],
            edgecolor=ps.PALETTE["ink"],
            linewidth=0.4,
            alpha=0.80,
            label="Integer stored value",
        ),
        Patch(
            facecolor=ps.PALETTE["warning"],
            edgecolor=ps.PALETTE["ink"],
            linewidth=0.4,
            alpha=0.80,
            label="Fractional stored value",
        ),
    ]

    leg = fig.legend(
        handles=legend_handles,
        title=family_label,
        loc="upper center",
        bbox_to_anchor=(0.5, 1.02),
        ncol=2,
        frameon=opaque_legend,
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

    top_y = 1.14 if family_label else 1.08
    fig.suptitle(
        rf"Active rounding transition windows $[x_1, x_2]$ ($g(x)=x^{{{power}}}$)",
        y=top_y,
    )
    fig.tight_layout()

    if out_path is not None:
        ps.save_figure(fig, out_path, filename)
    if show:
        plt.show()
    plt.close(fig)

    return df


__all__ = [
    "TransitionWindow",
    "resolve_dtype",
    "v2_fraction",
    "compute_transition_window",
    "analyze_transition_windows",
]