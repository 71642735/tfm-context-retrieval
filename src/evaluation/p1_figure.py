"""Figura de la evaluación complementaria P1 (SEARCH/REPLACE): aplicabilidad local, aplicación efectiva y resolución por estrategia.

Lee reproducibility/pilot-p1/extension-pooled-results.csv (150 condiciones, 50 por estrategia) y reutiliza el estilo de
src/evaluation/final_analysis.py (matplotlib por defecto, dpi 200, PNG). No sobrescribe figuras existentes.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from src.evaluation.final_analysis import FIGURES_DIR, METHOD_LABELS

CSV_PATH = Path("reproducibility/pilot-p1/extension-pooled-results.csv")
OUTPUT_PATH = FIGURES_DIR / "p1-applicability-resolution-by-method.png"
METHODS = ("bm25", "semantic", "hybrid")
EXPECTED = {  # % sobre 50 condiciones por estrategia
    "Aplicabilidad local": (56, 44, 46),
    "Aplicación efectiva": (54, 42, 42),
    "Resolución funcional": (20, 16, 10),
}


def compute(df: pd.DataFrame) -> dict[str, tuple[float, ...]]:
    masks = {
        "Aplicabilidad local": df["applicability_G"] == "applicable",
        "Aplicación efectiva": df["apply_status"] == "applied",
        "Resolución funcional": df["outcome"] == "resolved",
    }
    return {
        name: tuple(100 * int(mask[df["strategy"] == m].sum()) / 50 for m in METHODS)
        for name, mask in masks.items()
    }


def main() -> Path:
    df = pd.read_csv(CSV_PATH)
    if len(df) != 150 or not (df["strategy"].value_counts() == 50).all():
        raise RuntimeError("Se esperaban 150 condiciones, 50 por estrategia")
    values = compute(df)
    if values != {k: tuple(float(x) for x in v) for k, v in EXPECTED.items()}:
        raise RuntimeError(f"Los valores del CSV no coinciden con los esperados: {values}")
    if OUTPUT_PATH.exists():
        raise FileExistsError(f"{OUTPUT_PATH} ya existe; no se sobrescribe")

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 5.5))
    width = 0.26
    x = range(len(METHODS))
    for i, (name, vals) in enumerate(values.items()):
        bars = ax.bar([p + (i - 1) * width for p in x], vals, width, label=name)
        for bar, v in zip(bars, vals):
            ax.text(bar.get_x() + bar.get_width() / 2, v + 1, f"{v:.0f} %", ha="center", va="bottom")
    ax.set_title("Evaluación complementaria P1 por estrategia de recuperación")
    ax.set_xlabel("Estrategia")
    ax.set_ylabel("Porcentaje de condiciones (n = 50 por estrategia)")
    ax.set_xticks(list(x), [METHOD_LABELS[m] for m in METHODS])
    ax.set_ylim(0, 100)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f} %")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUTPUT_PATH, dpi=200)
    plt.close(fig)
    return OUTPUT_PATH


if __name__ == "__main__":
    print(main())
