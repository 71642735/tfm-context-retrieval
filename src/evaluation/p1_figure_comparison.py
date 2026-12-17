"""Figura comparativa global: procedimiento original vs SEARCH/REPLACE (150 condiciones por procedimiento).

Lee results/tables/downstream-procedure-comparison.csv (filas scope == global) y reutiliza estilo y dimensiones de
src/evaluation/p1_figure.py. No sobrescribe figuras existentes.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from src.evaluation.final_analysis import FIGURES_DIR

CSV_PATH = Path("results/tables/downstream-procedure-comparison.csv")
OUTPUT_PATH = FIGURES_DIR / "procedure-comparison-original-vs-search-replace.png"
CRITERIA = (("local", "Aplicabilidad local"), ("official", "Aplicación efectiva"), ("resolved", "Resolución funcional"))
EXPECTED = {"local": (6.0, 48.7), "official": (5.3, 46.0), "resolved": (1.3, 15.3)}  # (original, SEARCH/REPLACE)


def pct(v: float) -> str:
    return f"{v:.1f} %".replace(".", ",")


def main() -> Path:
    df = pd.read_csv(CSV_PATH)
    g = df[df["scope"] == "global"].set_index("criterion")
    if not (g.loc[[c for c, _ in CRITERIA], "n_conditions"] == 150).all():
        raise RuntimeError("Se esperaban 150 condiciones por procedimiento")
    vals = {c: (100 * g.loc[c, "prop_original"], 100 * g.loc[c, "prop_search_replace"]) for c, _ in CRITERIA}
    for c, exp in EXPECTED.items():
        if tuple(round(v, 1) for v in vals[c]) != exp:
            raise RuntimeError(f"Valores no coinciden en {c}: {vals[c]} vs {exp}")
    if OUTPUT_PATH.exists():
        raise FileExistsError(f"{OUTPUT_PATH} ya existe; no se sobrescribe")

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 5.5))
    width = 0.36
    x = range(len(CRITERIA))
    for i, label in enumerate(("Original", "SEARCH/REPLACE")):
        v = [vals[c][i] for c, _ in CRITERIA]
        bars = ax.bar([p + (i - 0.5) * width for p in x], v, width, label=label)
        for bar, val in zip(bars, v):
            ax.text(bar.get_x() + bar.get_width() / 2, val + 1, pct(val), ha="center", va="bottom")
    ax.set_title("Comparación entre procedimientos de evaluación")
    ax.set_xlabel("Criterio")
    ax.set_ylabel("Porcentaje de condiciones (n = 150 por procedimiento)")
    ax.set_xticks(list(x), [n for _, n in CRITERIA])
    ax.set_ylim(0, 100)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f} %")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUTPUT_PATH, dpi=200)
    plt.close(fig)
    return OUTPUT_PATH


if __name__ == "__main__":
    print(main())
