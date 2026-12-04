from __future__ import annotations

from fractions import Fraction
import numpy as np
import pandas as pd

# Definição exata das 6 famílias do paper
_RAW_FAMILIES: dict[str, dict] = {
    "powers_of_two": {
        "title": "Potências de dois",
        "title_en": "Powers of two",
        "slug": "powers_of_two",
        "c_scale": "log",
        "rationals": [Fraction(2) ** nu for nu in range(-5, 6)],
        "labels": [rf"2^{{{nu}}}" for nu in range(-5, 6)],
    },
    "odds": {
        "title": "Ímpares",
        "title_en": "Odd integers",
        "slug": "odds",
        "c_scale": "linear",
        "rationals": [Fraction(v) for v in (3, 5, 7, 9, 11, 13, 15, 17)],
        "labels": [str(v) for v in (3, 5, 7, 9, 11, 13, 15, 17)],
    },
    "evens_non_pow2": {
        "title": "Pares não potências de dois",
        "title_en": "Non-power-of-two evens",
        "slug": "evens_non_pow2",
        "c_scale": "linear",
        "rationals": [Fraction(v) for v in (6, 10, 12, 14, 18, 20, 24, 28)],
        "labels": [str(v) for v in (6, 10, 12, 14, 18, 20, 24, 28)],
    },
    "dyadic": {
        "title": "Diádicas",
        "title_en": "Dyadic fractions",
        "slug": "dyadic",
        "c_scale": "linear",
        "rationals": [
            Fraction(3, 8), Fraction(5, 8), Fraction(7, 8),
            Fraction(3, 16), Fraction(5, 16), Fraction(7, 16),
        ],
        "labels": [r"3/8", r"5/8", r"7/8", r"3/16", r"5/16", r"7/16"],
    },
    "non_dyadic": {
        "title": "Não diádicas",
        "title_en": "Non-dyadic fractions",
        "slug": "non_dyadic",
        "c_scale": "linear",
        "rationals": [
            Fraction(1, 3), Fraction(1, 5), Fraction(2, 3),
            Fraction(1, 10), Fraction(3, 10), Fraction(1, 7),
        ],
        "labels": [r"1/3", r"1/5", r"2/3", r"1/10", r"3/10", r"1/7"],
    },
    "multiples_of_three": {
        "title": "Múltiplos de três",
        "title_en": "Multiples of three",
        "slug": "multiples_of_three",
        "c_scale": "linear",
        "rationals": [Fraction(v) for v in (3, 6, 9, 12, 15, 18, 21, 24)],
        "labels": [str(v) for v in (3, 6, 9, 12, 15, 18, 21, 24)],
    },
}


def get_increment_family(name: str, dtype=np.float64, sort_values: bool = True) -> dict:
    """
    Retorna os valores convertidos para `dtype`, rótulos LaTeX, escala recomendada
    e um DataFrame resumo para qualquer uma das 6 famílias experimentais.
    """
    if name not in _RAW_FAMILIES:
        valid = ", ".join(_RAW_FAMILIES.keys())
        raise ValueError(f"Família '{name}' desconhecida. Opções: {valid}")

    spec = _RAW_FAMILIES[name]
    items = list(zip(spec["rationals"], spec["labels"]))
    if sort_values:
        items.sort(key=lambda pair: pair[0])

    rationals = [r for r, _ in items]
    labels = [lbl for _, lbl in items]
    c_values = np.asarray([dtype(float(r)) for r in rationals], dtype=dtype)

    df = pd.DataFrame({
        "Symbolic (c)": labels,
        "Exact Rational": [str(r) for r in rationals],
        f"Stored ({np.dtype(dtype).name})": c_values,
        "Exact in binary": [
            Fraction.from_float(float(v)) == r for v, r in zip(c_values, rationals)
        ],
    })

    return {
        "name": name,
        "title": spec["title"],
        "title_en": spec["title_en"],
        "slug": spec["slug"],
        "c_scale": spec["c_scale"],
        "rationals": rationals,
        "labels": labels,
        "c_values": c_values,
        "dataframe": df,
    }


__all__ = [
    "get_increment_family",
]