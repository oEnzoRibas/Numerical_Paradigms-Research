from __future__ import annotations

from fractions import Fraction
from pathlib import Path
import math
import sys
from typing import Callable, Iterable, Sequence

import numpy as np
import matplotlib.pyplot as plt


# =============================================================================
# 1. PROJECT PATH AND VISUAL STYLE
# =============================================================================

def _load_paper_style():
    """
    Locate src/paper_style.py relative to this module and import it.

    Expected project layout:
        lab/xps/ulp/
            src/
                paper_style.py
                report/
                    tie_breaking.py
    """
    module_path = Path(__file__).resolve()
    src_dir = next(
        (parent for parent in module_path.parents
         if (parent / "paper_style.py").is_file()),
        None,
    )

    if src_dir is None:
        raise ImportError(
            "Could not locate paper_style.py. Expected it in the src/ "
            "directory above report/tie_breaking.py."
        )

    src_string = str(src_dir)
    if src_string not in sys.path:
        sys.path.insert(0, src_string)

    import paper_style as ps
    return ps


ps = _load_paper_style()


# =============================================================================
# 2. PRECISION & GRID HELPERS
# =============================================================================

_PRECISIONS = {
    "float32": (np.float32, 24),
    "binary32": (np.float32, 24),
    "single": (np.float32, 24),
    "float64": (np.float64, 53),
    "binary64": (np.float64, 53),
    "double": (np.float64, 53),
}


def _resolve_precision(precision: str | np.dtype | type):
    """Return (NumPy scalar type, significand precision, canonical name)."""
    if precision in (np.float32, np.dtype("float32")):
        return np.float32, 24, "float32"
    if precision in (np.float64, np.dtype("float64")):
        return np.float64, 53, "float64"

    key = str(precision).lower()
    if key not in _PRECISIONS:
        raise ValueError(
            "precision must be one of 'float32', 'binary32', "
            "'float64', or 'binary64'."
        )

    dtype, p = _PRECISIONS[key]
    canonical = "float32" if p == 24 else "float64"
    return dtype, p, canonical


def _as_fraction(value) -> Fraction:
    """Convert a finite binary floating-point value to its exact fraction."""
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("Tie analysis requires finite floating-point values.")
    return Fraction.from_float(value)


def _fraction_is_integer(value: Fraction) -> bool:
    return value.denominator == 1


def _fraction_to_float(value: Fraction, dtype):
    """Convert a rational value to the requested NumPy floating-point type."""
    return dtype(float(value))


def _resolve_axis_samples(
    values: Sequence[float] | np.ndarray | None,
    val_range: tuple[float, float] | None,
    step: float | None,
    scale: str = "linear",
    log_base: float = 2.0,
    dtype=np.float64,
    name: str = "x",
) -> np.ndarray:
    """
    Build a 1D NumPy array of samples in `dtype` from either explicit `values`
    or `(val_range, step)` in linear or logarithmic scale.
    """
    if values is not None:
        arr = np.asarray([dtype(v) for v in values], dtype=dtype)
        if arr.size == 0:
            raise ValueError(f"{name}_values cannot be empty.")
        return arr

    if val_range is None or step is None:
        raise ValueError(
            f"Provide either {name}_values or both {name}_range and {name}_step."
        )

    v_min, v_max = val_range
    if step <= 0:
        raise ValueError(f"{name}_step must be positive.")
    if v_max < v_min:
        raise ValueError(f"Require {name}_max >= {name}_min.")

    if scale == "linear":
        n = int(np.floor((v_max - v_min) / step + 1e-10)) + 1
        return np.asarray([dtype(v_min + k * step) for k in range(n)], dtype=dtype)

    if scale == "log":
        if v_min <= 0 or v_max <= 0:
            raise ValueError(f"Log scale requires strictly positive bounds for {name}.")
        exp_min = math.log(v_min) / math.log(log_base)
        exp_max = math.log(v_max) / math.log(log_base)
        n = int(np.floor((exp_max - exp_min) / step + 1e-10)) + 1
        return np.asarray(
            [dtype(log_base ** (exp_min + k * step)) for k in range(n)],
            dtype=dtype,
        )

    raise ValueError(f"Unsupported scale '{scale}' for {name}. Use 'linear' or 'log'.")


def _format_function_latex(power: int, base_function: Callable | None) -> str:
    g_expr = rf"x^{{{power}}}" if base_function is None else r"g(x)"
    return rf"F_c(x)=\mathrm{{fl}}\!\left(\mathrm{{fl}}({g_expr}+c)-{g_expr}\right)"


def _style_legend(
    ax_or_fig,
    family_label: str | None = None,
    opaque_legend: bool = True,
    align: str = "left",
    **legend_kwargs,
):
    leg = ax_or_fig.legend(
        title=family_label,
        frameon=opaque_legend,
        **legend_kwargs,
    )
    if family_label:
        leg._legend_box.align = align
    leg.set_zorder(10)
    if opaque_legend:
        frame = leg.get_frame()
        frame.set_facecolor(ps.PALETTE["white"])
        frame.set_edgecolor(ps.PALETTE["muted"])
        frame.set_linewidth(0.75)
        frame.set_alpha(1.0)
    return leg


# =============================================================================
# 3. EXACT TIE-CASE GENERATION (SYNTHETIC BINADE & ARBITRARY FUNCTIONAL DOMAIN)
# =============================================================================

def generate_tie_cases(
    precision: str | np.dtype | type = "float64",
    exponent: int = 10,
    significand_offsets: Sequence[int] = (0, 1),
    n_values: Sequence[int] = (0, 1, 2, 3, 4),
) -> list[dict]:
    """
    Construct exact midpoint cases on a binary floating-point grid [2**E, 2**(E+1)).
    """
    dtype, p, canonical = _resolve_precision(precision)

    if not isinstance(exponent, (int, np.integer)):
        raise TypeError("exponent must be an integer.")

    offsets = tuple(int(v) for v in significand_offsets)
    ns = tuple(int(v) for v in n_values)

    if not offsets:
        raise ValueError("significand_offsets cannot be empty.")
    if not ns:
        raise ValueError("n_values cannot be empty.")
    if any(v < 0 for v in offsets):
        raise ValueError("significand_offsets must be nonnegative.")
    if any(v < 0 for v in ns):
        raise ValueError("n_values must be nonnegative.")

    min_m = 2 ** (p - 1)
    max_m = 2 ** p - 1
    u_fraction = Fraction(2) ** (exponent - p + 1)

    cases: list[dict] = []

    for offset in offsets:
        M = min_m + offset
        if M > max_m:
            raise ValueError(
                f"Significand M={M} is outside the {canonical} binade."
            )

        for n in ns:
            lower_index = M + n
            upper_index = M + n + 1

            if upper_index >= 2 ** p:
                continue

            y_exact = M * u_fraction
            c_exact = Fraction(2 * n + 1, 2) * u_fraction
            lower_exact = lower_index * u_fraction
            upper_exact = upper_index * u_fraction
            midpoint_exact = y_exact + c_exact

            y = _fraction_to_float(y_exact, dtype)
            c = _fraction_to_float(c_exact, dtype)
            lower = _fraction_to_float(lower_exact, dtype)
            upper = _fraction_to_float(upper_exact, dtype)

            if not all(np.isfinite(v) for v in (y, c, lower, upper)):
                continue

            if (_as_fraction(y) != y_exact
                    or _as_fraction(c) != c_exact
                    or _as_fraction(lower) != lower_exact
                    or _as_fraction(upper) != upper_exact):
                continue

            if midpoint_exact != (lower_exact + upper_exact) / 2:
                raise ArithmeticError("Internal error: generated value is not a midpoint.")

            lower_even = (lower_index % 2 == 0)
            expected = lower if lower_even else upper
            expected_direction = "down" if lower_even else "up"

            cases.append({
                "source": "synthetic_binade",
                "x": float(y),
                "precision": canonical,
                "p": p,
                "E": int(exponent),
                "u": float(u_fraction),
                "M": int(M),
                "M_parity": "even" if M % 2 == 0 else "odd",
                "n": int(n),
                "q": float(Fraction(2 * n + 1, 2)),
                "y": y,
                "c": c,
                "lower": lower,
                "upper": upper,
                "lower_index": int(lower_index),
                "upper_index": int(upper_index),
                "lower_parity": "even" if lower_index % 2 == 0 else "odd",
                "upper_parity": "even" if upper_index % 2 == 0 else "odd",
                "expected": expected,
                "expected_direction": expected_direction,
                "midpoint_exact": midpoint_exact,
                "y_exact": y_exact,
                "c_exact": c_exact,
                "lower_exact": lower_exact,
                "upper_exact": upper_exact,
            })

    if not cases:
        raise ValueError(
            "No valid tie cases were generated. Check exponent, significand "
            "offsets, and n_values."
        )

    return cases


def evaluate_functional_grid(
    x_values: Sequence[float] | np.ndarray | None = None,
    x_range: tuple[float, float] | None = (2.0, 64.0),
    x_step: float | None = 1.0,
    x_scale: str = "linear",
    c_values: Sequence[float] | np.ndarray | None = None,
    c_range: tuple[float, float] | None = (2**-20, 2**4),
    c_step: float | None = 1.0,
    c_scale: str = "log",
    log_base: float = 2.0,
    power: int = 10,
    base_function: Callable | None = None,
    precision: str | np.dtype | type = "float64",
    ties_only: bool = False,
) -> list[dict]:
    """
    Evaluate F_c(x) = fl(fl(g(x) + c) - g(x)) over user-defined intervals of
    x and c, for any exponent `power` or custom `base_function` g(x).

    When `ties_only=True`, filters only exact half-ULP midpoint cases
    encountered in the domain (q = c / u has denominator 2).
    """
    dtype, p, canonical = _resolve_precision(precision)

    xs = _resolve_axis_samples(
        values=x_values,
        val_range=x_range,
        step=x_step,
        scale=x_scale,
        log_base=log_base,
        dtype=dtype,
        name="x",
    )
    cs = _resolve_axis_samples(
        values=c_values,
        val_range=c_range,
        step=c_step,
        scale=c_scale,
        log_base=log_base,
        dtype=dtype,
        name="c",
    )

    records: list[dict] = []

    for x in xs:
        y = dtype(x ** power) if base_function is None else dtype(base_function(x))
        if not np.isfinite(y) or y <= 0:
            raise ValueError(
                f"Invalid g(x)={y} at x={x}. Requires positive finite g(x)."
            )

        u = dtype(np.spacing(y))
        fy = _as_fraction(y)
        fu = _as_fraction(u)
        M_exact = fy / fu
        M_int = int(M_exact) if _fraction_is_integer(M_exact) else int(math.floor(float(M_exact)))
        _, exp_frexp = math.frexp(float(y))
        exponent = exp_frexp - 1

        for c in cs:
            fc = _as_fraction(c)
            q_exact = fc / fu
            is_tie = (q_exact.denominator == 2)

            if ties_only and not is_tie:
                continue

            rounded_sum = dtype(dtype(y) + dtype(c))
            result = dtype(rounded_sum - dtype(y))
            fr = _as_fraction(result)

            n_floor = q_exact.numerator // q_exact.denominator
            lower_index = M_int + n_floor
            upper_index = lower_index + 1

            lower_exact = lower_index * fu
            upper_exact = upper_index * fu
            lower = _fraction_to_float(lower_exact, dtype)
            upper = _fraction_to_float(upper_exact, dtype)

            if is_tie:
                lower_even = (lower_index % 2 == 0)
                expected = lower if lower_even else upper
                expected_direction = "down" if lower_even else "up"
            else:
                dist_low = abs((fy + fc) - lower_exact)
                dist_high = abs(upper_exact - (fy + fc))
                expected = lower if dist_low < dist_high else upper
                expected_direction = "down" if dist_low < dist_high else "up"

            if result == dtype(c):
                state_name = "preserved"
            elif is_tie and fr == (lower_exact - fy):
                state_name = "tie_down"
            elif is_tie and fr == (upper_exact - fy):
                state_name = "tie_up"
            elif result == dtype(0):
                state_name = "absorbed"
            elif result < dtype(c):
                state_name = "rounded_down"
            else:
                state_name = "rounded_up"

            if fr == (lower_exact - fy):
                actual_direction = "down"
            elif fr == (upper_exact - fy):
                actual_direction = "up"
            else:
                actual_direction = "other"

            error = float(result) - float(c)

            records.append({
                "source": "functional_domain",
                "x": float(x),
                "power": int(power) if base_function is None else None,
                "precision": canonical,
                "p": p,
                "E": int(exponent),
                "u": float(u),
                "M": int(M_int),
                "M_parity": "even" if M_int % 2 == 0 else "odd",
                "n": int(n_floor),
                "q": float(q_exact),
                "y": y,
                "c": c,
                "lower": lower,
                "upper": upper,
                "lower_index": int(lower_index),
                "upper_index": int(upper_index),
                "lower_parity": "even" if lower_index % 2 == 0 else "odd",
                "upper_parity": "even" if upper_index % 2 == 0 else "odd",
                "rounded_sum": rounded_sum,
                "result": result,
                "state": state_name,
                "expected": expected,
                "expected_direction": expected_direction,
                "actual_direction": actual_direction,
                "is_exact_tie": is_tie,
                "is_ties_to_even": (actual_direction == expected_direction) if is_tie else None,
                "absolute_error": error,
                "relative_error": error / float(c) if float(c) != 0.0 else np.nan,
                "ulp_error": error / float(u),
                "computed_increment_in_ulp": float(result) / float(u),
            })

    if ties_only and not records:
        raise ValueError(
            "No exact tie cases (q = n + 1/2) were found in the supplied x and c ranges. "
            "Try sampling c on powers of two (c_scale='log', log_base=2) or half-ULP multiples."
        )

    return records


# =============================================================================
# 4. TIE CLASSIFICATION AND NUMERICAL EVALUATION
# =============================================================================

def classify_tie_result(
    y,
    c,
    result,
    lower,
    upper,
) -> dict:
    """
    Classify a computed result for an exact midpoint between lower and upper.
    """
    fy = _as_fraction(y)
    fc = _as_fraction(c)
    flo = _as_fraction(lower)
    fhi = _as_fraction(upper)
    fr = _as_fraction(result)

    exact_sum = fy + fc
    exact_midpoint = (flo + fhi) / 2

    is_exact_tie = exact_sum == exact_midpoint
    if not is_exact_tie:
        raise ValueError(
            "The supplied y and c do not form an exact midpoint between "
            "the supplied lower and upper values."
        )

    rounded_sum_exact = fy + fr

    if rounded_sum_exact == flo:
        direction = "down"
    elif rounded_sum_exact == fhi:
        direction = "up"
    else:
        direction = "other"

    spacing = fhi - flo
    lower_index = flo / spacing
    if not _fraction_is_integer(lower_index):
        lower_even = (int(lower_index) % 2 == 0)
    else:
        lower_even = (lower_index.numerator % 2 == 0)

    expected_direction = "down" if lower_even else "up"

    return {
        "is_exact_tie": True,
        "direction": direction,
        "expected_direction": expected_direction,
        "is_ties_to_even": direction == expected_direction,
        "selected_lower": direction == "down",
        "selected_upper": direction == "up",
    }


def evaluate_tie_cases(cases: Iterable[dict]) -> list[dict]:
    """
    Execute fl(fl(y+c)-y) for generated cases and append classifications.
    """
    results: list[dict] = []

    for case in cases:
        dtype, _, canonical = _resolve_precision(case["precision"])

        y = dtype(case["y"])
        c = dtype(case["c"])

        rounded_sum = dtype(dtype(y) + dtype(c))
        result = dtype(rounded_sum - dtype(y))

        classification = classify_tie_result(
            y=y,
            c=c,
            result=result,
            lower=case["lower"],
            upper=case["upper"],
        )

        u = float(case["u"])
        error = float(result) - float(c)

        row = dict(case)
        row.update({
            "rounded_sum": rounded_sum,
            "result": result,
            "actual_direction": classification["direction"],
            "is_exact_tie": classification["is_exact_tie"],
            "is_ties_to_even": classification["is_ties_to_even"],
            "expected_direction_check": (
                classification["direction"] == case["expected_direction"]
            ),
            "absolute_error": error,
            "relative_error": error / float(c) if float(c) != 0.0 else np.nan,
            "ulp_error": error / u,
            "computed_increment_in_ulp": float(result) / u,
            "precision": canonical,
        })
        results.append(row)

    return results


# =============================================================================
# 5. INTERNAL PLOTTING HELPERS
# =============================================================================

def _prepare_output(output_dir: str | Path | None):
    if output_dir is None:
        return None
    path = Path(output_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _finish_figure(fig, output_dir, filename, show):
    if output_dir is not None:
        ps.save_figure(fig, output_dir, filename)
    if show:
        plt.show()
    plt.close(fig)
    return fig


def _validate_results(results: Sequence[dict]):
    if not results:
        raise ValueError("results cannot be empty.")
    required = {
        "M_parity", "q", "expected_direction", "actual_direction",
        "ulp_error", "precision", "result", "u",
    }
    missing = required.difference(results[0].keys())
    if missing:
        raise ValueError(f"Results are missing required fields: {sorted(missing)}")


# =============================================================================
# 6. FIGURE: PARITY COMPARISON
# =============================================================================

def plot_parity_comparison(
    results: Sequence[dict],
    x_axis: str = "q",
    family_label: str | None = None,
    opaque_legend: bool = True,
    output_dir: str | Path | None = None,
    filename: str = "tie_parity_comparison",
    show: bool = False,
):
    """
    Compare outcomes for even and odd starting significands M.

    Parameters
    ----------
    x_axis : {"q", "x", "c"}
        Horizontal axis variable:
        - "q": normalized increment ratio q = c/u
        - "x": input domain variable x
        - "c": increment c
    """
    _validate_results(results)
    if x_axis not in {"q", "x", "c"}:
        raise ValueError("x_axis must be 'q', 'x', or 'c'.")

    output_dir = _prepare_output(output_dir)
    fig, ax = plt.subplots(figsize=ps.FIG_SIZES["double"])

    styles = {
        "even": {
            "color": ps.PALETTE["tie_down"],
            "marker": "o",
            "label": "Even starting significand ($M$ even)",
        },
        "odd": {
            "color": ps.PALETTE["tie_up"],
            "marker": "s",
            "label": "Odd starting significand ($M$ odd)",
        },
    }

    for parity, style in styles.items():
        subset = [r for r in results if r["M_parity"] == parity]
        if not subset:
            continue

        x = np.asarray([r[x_axis] for r in subset], dtype=float)
        y = np.asarray([float(r["result"]) / r["u"] for r in subset], dtype=float)

        order = np.argsort(x)
        ax.plot(
            x[order], y[order],
            color=style["color"],
            marker=style["marker"],
            linestyle="-",
            linewidth=1.5,
            markersize=5,
            label=style["label"],
        )

    axis_labels = {
        "q": r"Exact increment ratio, $q = c / u$",
        "x": r"Input value, $x$",
        "c": r"Increment, $c$",
    }
    ax.set_xlabel(axis_labels[x_axis])
    ax.set_ylabel(r"Computed increment, $F_c(x) / u$")
    ax.set_title("Tie-breaking and significand parity")
    ax.grid(True, axis="both")

    _style_legend(ax, family_label=family_label, opaque_legend=opaque_legend, loc="best")

    unique_x = sorted({r[x_axis] for r in results})
    if len(unique_x) <= 15:
        ax.set_xticks(unique_x)

    fig.tight_layout()
    return _finish_figure(fig, output_dir, filename, show)


# =============================================================================
# 7. FIGURE: TIE-BREAKING STAIRCASE
# =============================================================================

def plot_tie_breaking_staircase(
    M_parity: str = "even",
    q_min: float = 0.0,
    q_max: float = 6.0,
    samples: int = 1201,
    family_label: str | None = None,
    opaque_legend: bool = True,
    output_dir: str | Path | None = None,
    filename: str | None = None,
    show: bool = False,
):
    """
    Plot the nearest-integer staircase and highlight half-integer ties.
    """
    parity = M_parity.lower()
    if parity not in {"even", "odd"}:
        raise ValueError("M_parity must be 'even' or 'odd'.")
    if q_max <= q_min:
        raise ValueError("q_max must be greater than q_min.")
    if samples < 2:
        raise ValueError("samples must be at least 2.")

    output_dir = _prepare_output(output_dir)
    if filename is None:
        filename = f"tie_staircase_{parity}_M"

    q = np.linspace(q_min, q_max, samples)

    shifted = q if parity == "even" else q + 1.0
    k = np.rint(shifted)
    if parity == "odd":
        k = k - 1.0

    fig, ax = plt.subplots(figsize=ps.FIG_SIZES["double"])

    ax.step(
        q, k,
        where="mid",
        color=ps.PALETTE["secondary"],
        linewidth=1.7,
        label="Selected grid increment",
    )

    first_n = math.floor(q_min - 0.5) - 1
    last_n = math.ceil(q_max - 0.5) + 1
    tie_q = np.asarray(
        [n + 0.5 for n in range(first_n, last_n + 1)
         if q_min <= n + 0.5 <= q_max],
        dtype=float,
    )

    tie_k = np.rint(tie_q if parity == "even" else tie_q + 1.0)
    if parity == "odd":
        tie_k -= 1.0

    if tie_q.size:
        ax.scatter(
            tie_q, tie_k,
            color=ps.PALETTE["tie_down"] if parity == "even"
                  else ps.PALETTE["tie_up"],
            edgecolor=ps.PALETTE["ink"],
            linewidth=0.45,
            s=42,
            zorder=4,
            label="Half-integer tie",
        )

    ax.set_xlabel(r"Exact increment ratio, $q = c / u$")
    ax.set_ylabel(r"Selected integer increment, $k$")
    ax.set_title(
        "Ties-to-even staircase "
        + f"(starting significand {parity})"
    )
    ax.grid(True)

    _style_legend(ax, family_label=family_label, opaque_legend=opaque_legend, loc="upper left")

    fig.tight_layout()
    return _finish_figure(fig, output_dir, filename, show)


# =============================================================================
# 8. FIGURE: ULP-SCALED TIE ERROR
# =============================================================================

def plot_tie_error(
    results: Sequence[dict],
    x_axis: str = "q",
    family_label: str | None = None,
    opaque_legend: bool = True,
    output_dir: str | Path | None = None,
    filename: str = "tie_ulp_error",
    show: bool = False,
):
    """
    Plot ULP-scaled error (F_c(x) - c) / u against `x_axis` ("q", "x", or "c").
    """
    _validate_results(results)
    if x_axis not in {"q", "x", "c"}:
        raise ValueError("x_axis must be 'q', 'x', or 'c'.")

    output_dir = _prepare_output(output_dir)
    fig, ax = plt.subplots(figsize=ps.FIG_SIZES["double"])

    parity_styles = {
        "even": (ps.PALETTE["tie_down"], "o", "Even $M$"),
        "odd": (ps.PALETTE["tie_up"], "s", "Odd $M$"),
    }

    for parity, (color, marker, label) in parity_styles.items():
        subset = [r for r in results if r["M_parity"] == parity]
        if not subset:
            continue

        x = np.asarray([r[x_axis] for r in subset], dtype=float)
        y = np.asarray([r["ulp_error"] for r in subset], dtype=float)
        order = np.argsort(x)

        ax.scatter(
            x[order], y[order],
            color=color,
            marker=marker,
            s=34,
            edgecolor=ps.PALETTE["ink"],
            linewidth=0.35,
            label=label,
            zorder=3,
        )

    ax.axhline(
        0.0,
        color=ps.PALETTE["muted"],
        linewidth=0.9,
        linestyle="--",
    )

    axis_labels = {
        "q": r"Exact increment ratio, $q = c / u$",
        "x": r"Input value, $x$",
        "c": r"Increment, $c$",
    }
    ax.set_xlabel(axis_labels[x_axis])
    ax.set_ylabel(r"ULP-scaled error, $(F_c(x) - c) / u$")
    ax.set_title("Tie-breaking error")
    ax.grid(True)

    _style_legend(ax, family_label=family_label, opaque_legend=opaque_legend, loc="best")

    fig.tight_layout()
    return _finish_figure(fig, output_dir, filename, show)


# =============================================================================
# 9. FIGURE: PRECISION COMPARISON (BINADE OR ARBITRARY FUNCTION)
# =============================================================================

def plot_precision_comparison(
    exponent: int = 10,
    significand_offsets: Sequence[int] = (0, 1),
    n_values: Sequence[int] = (0, 1, 2, 3, 4, 5),
    # Optional functional overrides: when provided, compares float32 vs float64 on F_c(x)
    x_values: Sequence[float] | np.ndarray | None = None,
    x_range: tuple[float, float] | None = None,
    x_step: float | None = None,
    x_scale: str = "linear",
    c_values: Sequence[float] | np.ndarray | None = None,
    c_range: tuple[float, float] | None = None,
    c_step: float | None = None,
    c_scale: str = "log",
    log_base: float = 2.0,
    power: int = 10,
    base_function: Callable | None = None,
    ties_only: bool = True,
    x_axis: str = "q",
    family_label: str | None = None,
    opaque_legend: bool = True,
    output_dir: str | Path | None = None,
    filename: str = "tie_precision_comparison",
    show: bool = False,
):
    """
    Compare normalized outcomes in binary32 and binary64, either on exact
    binade midpoints or across a custom functional domain (x, c, power, g(x)).
    """
    output_dir = _prepare_output(output_dir)
    use_functional = any(
        param is not None for param in (x_values, x_range, c_values, c_range, base_function)
    )

    results_by_precision = {}
    for precision in ("float32", "float64"):
        if use_functional:
            results_by_precision[precision] = evaluate_functional_grid(
                x_values=x_values,
                x_range=x_range or (2.0, 40.0),
                x_step=x_step or 1.0,
                x_scale=x_scale,
                c_values=c_values,
                c_range=c_range or (2**-20, 2**-1),
                c_step=c_step or 1.0,
                c_scale=c_scale,
                log_base=log_base,
                power=power,
                base_function=base_function,
                precision=precision,
                ties_only=ties_only,
            )
        else:
            cases = generate_tie_cases(
                precision=precision,
                exponent=exponent,
                significand_offsets=significand_offsets,
                n_values=n_values,
            )
            results_by_precision[precision] = evaluate_tie_cases(cases)

    fig, axes = plt.subplots(
        1, 2,
        figsize=ps.FIG_SIZES["double"],
        sharex=True,
        sharey=True,
    )

    for ax, precision in zip(axes, ("float32", "float64")):
        results = results_by_precision[precision]

        for parity, color, marker, label in (
            ("even", ps.PALETTE["tie_down"], "o", "Even $M$"),
            ("odd", ps.PALETTE["tie_up"], "s", "Odd $M$"),
        ):
            subset = [r for r in results if r["M_parity"] == parity]
            if not subset:
                continue

            x = np.asarray([r[x_axis] for r in subset], dtype=float)
            y = np.asarray([float(r["result"]) / r["u"] for r in subset], dtype=float)

            order = np.argsort(x)
            ax.plot(
                x[order], y[order],
                color=color,
                marker=marker,
                linestyle="-",
                linewidth=1.4,
                markersize=4.5,
                label=label,
            )

        ax.set_title(precision)
        ax.set_xlabel(rf"${x_axis}$" if x_axis != "q" else r"$q = c / u$")
        ax.grid(True)

    axes[0].set_ylabel(r"Computed increment, $F_c(x) / u$")
    handles, labels = axes[0].get_legend_handles_labels()
    _style_legend(
        fig,
        family_label=family_label,
        opaque_legend=opaque_legend,
        align="center",
        handles=handles,
        labels=labels,
        loc="upper center",
        ncol=2,
        bbox_to_anchor=(0.5, 1.03),
    )

    subtitle = _format_function_latex(power, base_function) if use_functional else "binade midpoints"
    top_y = 1.15 if family_label else 1.10
    fig.suptitle(
        rf"Tie-breaking across precisions (${subtitle}$)" if use_functional
        else "Tie-breaking across floating-point precisions",
        y=top_y,
    )
    fig.tight_layout()

    _finish_figure(fig, output_dir, filename, show)
    return fig, results_by_precision


# =============================================================================
# 10. CONVENIENCE WORKFLOW (SYNTHETIC OR CUSTOM FUNCTION DOMAIN)
# =============================================================================

def run_tie_breaking_analysis(
    precision: str = "float64",
    # Synthetic binade parameters
    exponent: int = 10,
    significand_offsets: Sequence[int] = (0, 1),
    n_values: Sequence[int] = (0, 1, 2, 3, 4),
    # Custom functional domain parameters
    x_values: Sequence[float] | np.ndarray | None = None,
    x_range: tuple[float, float] | None = None,
    x_step: float | None = None,
    x_scale: str = "linear",
    c_values: Sequence[float] | np.ndarray | None = None,
    c_range: tuple[float, float] | None = None,
    c_step: float | None = None,
    c_scale: str = "log",
    log_base: float = 2.0,
    power: int = 10,
    base_function: Callable | None = None,
    ties_only: bool = True,
    x_axis: str = "q",
    family_label: str | None = None,
    opaque_legend: bool = True,
    output_dir: str | Path | None = None,
    show: bool = False,
) -> list[dict]:
    """
    Generate, evaluate, and plot tie-breaking experiments.

    Supports both:
    1. Synthetic binade midpoints (`exponent`, `significand_offsets`, `n_values`)
    2. Arbitrary function domains (`x_range`/`x_values`, `c_range`/`c_values`,
       `power`, `base_function`).
    """
    use_functional = any(
        param is not None for param in (x_values, x_range, c_values, c_range, base_function)
    )

    if use_functional:
        results = evaluate_functional_grid(
            x_values=x_values,
            x_range=x_range or (2.0, 40.0),
            x_step=x_step or 1.0,
            x_scale=x_scale,
            c_values=c_values,
            c_range=c_range or (2**-20, 2**-1),
            c_step=c_step or 1.0,
            c_scale=c_scale,
            log_base=log_base,
            power=power,
            base_function=base_function,
            precision=precision,
            ties_only=ties_only,
        )
    else:
        cases = generate_tie_cases(
            precision=precision,
            exponent=exponent,
            significand_offsets=significand_offsets,
            n_values=n_values,
        )
        results = evaluate_tie_cases(cases)

    tie_rows = [r for r in results if r["is_exact_tie"]]
    if tie_rows and not all(r["is_ties_to_even"] for r in tie_rows):
        failed = [r for r in tie_rows if not r["is_ties_to_even"]]
        raise AssertionError(
            f"{len(failed)} tie cases failed ties-to-even validation."
        )

    plot_parity_comparison(
        results,
        x_axis=x_axis,
        family_label=family_label,
        opaque_legend=opaque_legend,
        output_dir=output_dir,
        show=show,
    )
    plot_tie_breaking_staircase(
        M_parity="even",
        family_label=family_label,
        opaque_legend=opaque_legend,
        output_dir=output_dir,
        show=show,
    )
    plot_tie_breaking_staircase(
        M_parity="odd",
        family_label=family_label,
        opaque_legend=opaque_legend,
        output_dir=output_dir,
        show=show,
    )
    plot_tie_error(
        results,
        x_axis=x_axis,
        family_label=family_label,
        opaque_legend=opaque_legend,
        output_dir=output_dir,
        show=show,
    )

    return results


__all__ = [
    "generate_tie_cases",
    "evaluate_functional_grid",
    "classify_tie_result",
    "evaluate_tie_cases",
    "plot_parity_comparison",
    "plot_tie_breaking_staircase",
    "plot_tie_error",
    "plot_precision_comparison",
    "run_tie_breaking_analysis",
]