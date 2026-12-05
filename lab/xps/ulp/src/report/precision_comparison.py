from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D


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


def _stored_bounds(c_val: float, dtype: np.dtype, power: int = 10) -> tuple[float, float, int]:
    """Compute exact (x1, x2, L) from the stored representation c_hat = fl(c)."""
    p = 24 if dtype == np.float32 else 53
    c_hat = float(dtype(c_val))
    if c_hat == 0.0:
        return (0.0, 0.0, 0)

    mant, exp = np.frexp(c_hat)
    m_int = int(round(mant * (2 ** p)))
    nu = exp - p
    while m_int != 0 and (m_int & 1) == 0:
        m_int >>= 1
        nu += 1

    lam = exp - 1
    width_L = lam - nu + 1
    x1 = 2.0 ** ((nu + p) / power)
    x2 = 2.0 ** ((lam + p + 1) / power)
    return (x1, x2, width_L)


def plot_precision_windows_comparison(
    output_dir: str | Path | None = None,
    output_name: str = "precision_windows_comparison",
    power: int = 10,
    show: bool = True,
) -> plt.Figure:
    """
    Generate two-panel comparison of active quantization windows [x1(c_hat), x2(c_hat)]
    between binary32 (p=24) and binary64 (p=53), styled with paper_style.py.
    """
    exact_items = [
        (r"$c = 2^{-4}$ ($\mathcal{C}_2$)", 2.0 ** -4),
        (r"$c = 5/16$ ($\mathcal{C}_{\mathrm{dyadic}}$)", 5.0 / 16.0),
        (r"$c = 3/4$ ($\mathcal{C}_{\mathrm{dyadic}}$)", 3.0 / 4.0),
        (r"$c = 1$ ($\mathcal{C}_{\mathrm{odd}}$)", 1.0),
        (r"$c = 6$ ($\mathcal{C}_{\mathrm{even}} \cap \mathcal{C}_3$)", 6.0),
        (r"$c = 21$ ($\mathcal{C}_{\mathrm{odd}}$)", 21.0),
        (r"$c = 101$ ($\mathcal{C}_{\mathrm{odd}}$)", 101.0),
    ]

    nondyadic_items = [
        (r"$c = 0.1$ (decimal)", 0.1),
        (r"$c = 1/3$ (rational)", 1.0 / 3.0),
        (r"$c = \pi / 10$ (transc.)", np.pi / 10.0),
        (r"$c = e^{-1}$ (transc.)", np.exp(-1.0)),
    ]

    fig, (ax_top, ax_bot) = plt.subplots(
        2,
        1,
        figsize=(ps.WIDTH_DOUBLE_COL, 4.45),
        gridspec_kw={"height_ratios": [len(exact_items), len(nondyadic_items)], "hspace": 0.44},
        sharex=True,
    )

    c32 = ps.PALETTE.get("warning", "#D97706")
    c64 = ps.PALETTE["primary"]
    base_fs = float(mpl.rcParams.get("font.size", 8.5))

    def _render_panel(ax: plt.Axes, items: list[tuple[str, float]], subtitle: str) -> None:
        y_positions = np.arange(len(items))
        bar_h = 0.30

        for idx, (_, c_val) in enumerate(items):
            x1_32, x2_32, l_32 = _stored_bounds(c_val, np.float32, power=power)
            x1_64, x2_64, l_64 = _stored_bounds(c_val, np.float64, power=power)

            # With inverted Y-axis, negative offset places binary32 cleanly on top
            y32 = idx - bar_h * 0.56
            y64 = idx + bar_h * 0.56

            ax.barh(
                y32,
                x2_32 - x1_32,
                left=x1_32,
                height=bar_h,
                color=c32,
                edgecolor=ps.PALETTE["ink"],
                linewidth=0.6,
                zorder=3,
            )
            ax.text(
                x2_32 * 1.05,
                y32,
                f"$L={l_32}$",
                va="center",
                ha="left",
                fontsize=base_fs * 0.68,
                color=ps.PALETTE["ink"],
            )

            ax.barh(
                y64,
                x2_64 - x1_64,
                left=x1_64,
                height=bar_h,
                color=c64,
                edgecolor=ps.PALETTE["ink"],
                linewidth=0.6,
                zorder=3,
            )
            ax.text(
                x2_64 * 1.05,
                y64,
                f"$L={l_64}$",
                va="center",
                ha="left",
                fontsize=base_fs * 0.68,
                color=ps.PALETTE["ink"],
            )

        ax.set_yticks(y_positions)
        ax.set_yticklabels([lbl for lbl, _ in items], fontsize=base_fs * 0.78)
        ax.invert_yaxis()
        ax.set_xscale("log")
        ax.grid(True, which="major", axis="x", linestyle="--", linewidth=0.6, color=ps.PALETTE["grid"], alpha=0.8)
        ax.set_title(subtitle, loc="left", fontsize=base_fs * 0.85, fontweight="bold", color=ps.PALETTE["ink"], pad=5)

    _render_panel(
        ax_top,
        exact_items,
        r"(a) Exact Shared Increments: Rigid $29$-Binade Shift with Invariant Window Width $L$",
    )
    _render_panel(
        ax_bot,
        nondyadic_items,
        r"(b) Non-Dyadic Literals: Significand Truncation Contracts $L$ from $52\text{--}53$ to $24$ Binades",
    )

    ax_bot.set_xlim(0.55, 135.0)
    ax_bot.set_xticks([1, 2, 5, 10, 20, 40, 80])
    ax_bot.get_xaxis().set_major_formatter(mpl.ticker.ScalarFormatter())
    ax_bot.set_xlabel(r"Input magnitude $x$ (log scale, $g(x) = x^{10}$)", fontsize=base_fs * 0.85)

    # Top-left area in Panel (a) is completely empty (x < 3.5 has no bars)
    legend_handles = [
        Line2D([0], [0], color=c32, lw=6, label=r"$\mathtt{binary32}$ ($p = 24$)"),
        Line2D([0], [0], color=c64, lw=6, label=r"$\mathtt{binary64}$ ($p = 53$)"),
    ]
    ax_top.legend(
        handles=legend_handles,
        loc="upper left",
        frameon=True,
        facecolor=ps.PALETTE["white"],
        edgecolor=ps.PALETTE["grid"],
        fontsize=base_fs * 0.76,
    )

    fig.tight_layout()

    if output_dir is not None:
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        ps.save_figure(fig, out_path, output_name)

    if show:
        try:
            from IPython import get_ipython
            from IPython.display import display
            if get_ipython() is not None:
                display(fig)
            else:
                plt.show()
        except Exception:
            plt.show()
    plt.close(fig)
    return fig


if __name__ == "__main__":
    plot_precision_windows_comparison(output_dir=Path("figs/precision_comparison"), show=False)