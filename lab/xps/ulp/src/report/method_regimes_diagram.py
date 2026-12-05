from __future__ import annotations

from pathlib import Path
import sys

import matplotlib as mpl
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch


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


def _contrast_text_color(hex_color: str) -> str:
    """Return high-contrast ink or white based on W3C relative luminance."""
    r, g, b = mcolors.to_rgb(hex_color)
    lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return ps.PALETTE["ink"] if lum > 0.45 else ps.PALETTE["white"]


def plot_six_regimes_schema(
    output_dir: str | Path | None = None,
    output_name: str = "six_regimes_schema",
    show: bool = True,
) -> plt.Figure:
    """
    Generate Figure 3.2: Geometric classification of the six IEEE-754 RNE rounding
    regimes on the local ULP grid q = c_hat / ulp(y), styled with paper_style.py.
    """
    fig, ax = plt.subplots(figsize=(ps.WIDTH_DOUBLE_COL, 3.10))
    base_fs = float(mpl.rcParams.get("font.size", 8.5))

    regimes = [
        {
            "y": 5.0,
            "name": "Preserved",
            "cond": r"$f_c(x) = \hat{c}\quad (q \in \mathbb{N})$",
            "q_pos": 1.00,
            "rounded_to": 1.00,
            "color": ps.PALETTE["primary"],
            "note": "Exact grid alignment",
        },
        {
            "y": 4.0,
            "name": "Rounded up",
            "cond": r"$q - \lfloor q \rfloor \in (\frac{1}{2}, 1)$",
            "q_pos": 0.74,
            "rounded_to": 1.00,
            "color": ps.PALETTE["info"],
            "note": r"Snaps upward to $\lceil q \rceil \cdot \mathrm{ulp}(y)$",
        },
        {
            "y": 3.0,
            "name": "Rounded down",
            "cond": r"$q - \lfloor q \rfloor \in (0, \frac{1}{2}),\; q > \frac{1}{2}$",
            "q_pos": 1.26,
            "rounded_to": 1.00,
            "color": ps.PALETTE.get("secondary", "#3730A3"),
            "note": r"Snaps downward to $\lfloor q \rfloor \cdot \mathrm{ulp}(y)$",
        },
        {
            "y": 2.0,
            "name": "Tie up",
            "cond": r"$q = n + \frac{1}{2}$ (odd significand)",
            "q_pos": 0.50,
            "rounded_to": 1.00,
            "color": ps.PALETTE.get("warning", "#D97706"),
            "note": "RNE breaks midpoint tie upward",
        },
        {
            "y": 1.0,
            "name": "Tie down",
            "cond": r"$q = n + \frac{1}{2}$ (even significand)",
            "q_pos": 0.50,
            "rounded_to": 0.00,
            "color": ps.PALETTE.get("accent", "#EA580C"),
            "note": "RNE breaks midpoint tie downward",
        },
        {
            "y": 0.0,
            "name": "Absorbed",
            "cond": r"$0 < q < \frac{1}{2}$ (or $q = \frac{1}{2}$, even)",
            "q_pos": 0.24,
            "rounded_to": 0.00,
            "color": ps.PALETTE["danger"],
            "note": r"Complete loss: $f_c(x) = 0$",
        },
    ]

    # Reference vertical grid lines in ULP units
    for gx, ls, col, lbl in [
        (0.0, "-", ps.PALETTE["ink"], r"$0$"),
        (0.5, "--", ps.PALETTE["muted"], r"$\frac{1}{2}\,\mathrm{ulp}(y)$"),
        (1.0, "-", ps.PALETTE["ink"], r"$1\,\mathrm{ulp}(y)$"),
        (1.5, "--", ps.PALETTE["muted"], r"$\frac{3}{2}\,\mathrm{ulp}(y)$"),
    ]:
        ax.plot([gx, gx], [-0.35, 5.45], linestyle=ls, color=col, linewidth=0.85, alpha=0.65, zorder=1)
        ax.text(gx, 5.56, lbl, ha="center", va="bottom", fontsize=base_fs * 0.84, color=col)

    for r in regimes:
        y = r["y"]
        col = r["color"]

        # Solid horizontal track using paper_style grid color
        ax.plot([0.0, 1.55], [y, y], linestyle="-", color=ps.PALETTE["grid"], linewidth=1.45, zorder=1)

        # Representable grid nodes at 0 and 1 ULP
        ax.scatter(
            [0.0, 1.0],
            [y, y],
            s=28,
            facecolor=ps.PALETTE["white"],
            edgecolor=ps.PALETTE["ink"],
            linewidth=0.95,
            zorder=3,
        )

        # Clean proportional arrow from exact q_pos to rounded grid point
        if abs(r["q_pos"] - r["rounded_to"]) > 1e-6:
            direction = 1.0 if r["rounded_to"] > r["q_pos"] else -1.0
            arr = FancyArrowPatch(
                (r["q_pos"], y),
                (r["rounded_to"] - direction * 0.035, y),
                arrowstyle="-|>",
                mutation_scale=9.0,
                linewidth=1.55,
                color=col,
                zorder=4,
            )
            ax.add_patch(arr)

        # Exact q position marker
        ax.scatter(
            [r["q_pos"]],
            [y],
            s=46,
            facecolor=col,
            edgecolor=ps.PALETTE["ink"],
            linewidth=0.8,
            zorder=5,
        )

        # Left regime badge with luminance-aware text color
        badge = FancyBboxPatch(
            (-0.82, y - 0.25),
            0.70,
            0.50,
            boxstyle="round,pad=0.01,rounding_size=0.06",
            facecolor=col,
            edgecolor=ps.PALETTE["ink"],
            linewidth=0.65,
            zorder=3,
        )
        ax.add_patch(badge)
        ax.text(
            -0.47,
            y,
            r["name"],
            ha="center",
            va="center",
            fontsize=base_fs * 0.82,
            fontweight="bold",
            color=_contrast_text_color(col),
            zorder=4,
        )

        # Right condition and geometric description
        ax.text(
            1.64,
            y + 0.11,
            r["cond"],
            ha="left",
            va="center",
            fontsize=base_fs * 0.84,
            color=ps.PALETTE["ink"],
        )
        ax.text(
            1.64,
            y - 0.16,
            r["note"],
            ha="left",
            va="center",
            fontsize=base_fs * 0.74,
            color=ps.PALETTE["muted"],
        )

    ax.set_xlim(-0.88, 3.18)
    ax.set_ylim(-0.48, 5.95)
    ax.axis("off")

    ax.set_title(
        r"Six-State Rounding Partition on the Local Grid $q = \hat{c}/\mathrm{ulp}(y)$",
        loc="left",
        pad=6,
        fontsize=mpl.rcParams["axes.titlesize"],
        color=ps.PALETTE["ink"],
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
    plot_six_regimes_schema(output_dir=Path("figs/00_method"), show=False)