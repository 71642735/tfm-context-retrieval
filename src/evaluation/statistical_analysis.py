"""Análisis estadístico pareado del F1 de recuperación (BM25, UniXcoder, RRF).

Complemento exploratorio de la evaluación de recuperación: no repite ningún
experimento y solo lee ``results/final_retrieval_results.csv``.

Para cada nivel (file, line), cada K (5, 10, 20) y cada pareja de estrategias
(18 contrastes) se calcula, sobre las diferencias de F1 por tarea:

- diferencia media e IC 95 % por bootstrap pareado (percentil);
- prueba de Wilcoxon de rangos con signo, bilateral;
- corrección de Holm sobre la familia completa de 18 contrastes.

Ejecución desde la raíz del proyecto:

    python -m src.evaluation.statistical_analysis
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
from scipy import stats

RETRIEVAL_RESULTS_PATH = Path("results/final_retrieval_results.csv")
OUTPUT_DIR = Path("results/tables")
TESTS_FILENAME = "retrieval-paired-tests.csv"
META_FILENAME = "retrieval-paired-tests-meta.json"

SEED = 42
N_BOOTSTRAP = 10_000
ALPHA = 0.05
# Las diferencias se redondean para que el ruido de coma flotante no cree
# falsos no-empates (ni ceros que no lo son) en Wilcoxon y en el recuento.
DIFF_DECIMALS = 12

LEVELS = ("file", "line")
KS = (5, 10, 20)
# (A, B): la diferencia se define como F1(A) - F1(B).
PAIRS = (("bm25", "semantic"), ("bm25", "hybrid"), ("hybrid", "semantic"))
METHOD_LABELS = {"bm25": "BM25", "semantic": "UniXcoder", "hybrid": "RRF"}
KEYS = ["task_id", "method", "k", "level"]
EXPECTED_TASKS = 50
EXPECTED_COMPARISONS = len(LEVELS) * len(KS) * len(PAIRS)


def load_f1(path: Path = RETRIEVAL_RESULTS_PATH) -> pd.DataFrame:
    """Carga el CSV y devuelve el F1 en formato ancho (tarea x configuración)."""
    df = pd.read_csv(path)
    missing = sorted(set(KEYS + ["f1"]) - set(df.columns))
    if missing:
        raise ValueError(f"Columnas ausentes en {path}: {missing}")
    if df[KEYS + ["f1"]].isna().any().any():
        raise ValueError("Valores ausentes en identificadores o F1")
    if df.duplicated(KEYS).any():
        raise ValueError("Combinaciones (task_id, method, k, level) duplicadas")
    wide = df.pivot(index="task_id", columns=["level", "k", "method"], values="f1")
    expected = {
        (level, k, method)
        for level in LEVELS
        for k in KS
        for method in METHOD_LABELS
    }
    if set(wide.columns) != expected:
        raise ValueError("Configuraciones (nivel, K, método) distintas de las esperadas")
    if wide.isna().any().any():
        raise ValueError("Observaciones no emparejadas: hay tareas sin alguna configuración")
    if len(wide) != EXPECTED_TASKS:
        raise ValueError(f"Se esperan {EXPECTED_TASKS} tareas y hay {len(wide)}")
    return wide


def holm_adjust(p_values: list[float]) -> list[float]:
    """Corrección de Holm-Bonferroni (p-valores ajustados, en el orden de entrada)."""
    m = len(p_values)
    order = sorted(range(m), key=lambda i: p_values[i])
    adjusted = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p_values[i]))
        adjusted[i] = running
    return adjusted


def bootstrap_indices(n_tasks: int, n_boot: int = N_BOOTSTRAP, seed: int = SEED) -> np.ndarray:
    """Índices de remuestreo de tareas; se generan una vez y se reutilizan."""
    rng = np.random.default_rng(seed)
    return rng.integers(0, n_tasks, size=(n_boot, n_tasks))


def bootstrap_ci(diff: np.ndarray, indices: np.ndarray) -> tuple[float, float]:
    """IC 95 % percentil de la diferencia media, remuestreando tareas pareadas."""
    means = diff[indices].mean(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return float(low), float(high)


def wilcoxon_test(diff: np.ndarray) -> tuple[float, float, str]:
    """Wilcoxon bilateral con zero_method='wilcox' y method='auto'.

    Devuelve (estadístico, p-valor, método efectivo). Con n=50, 'auto' usa la
    distribución exacta solo si no hay diferencias nulas ni empates en |d|;
    en caso contrario recurre a la aproximación normal con corrección de la
    varianza por empates, pero SIN corrección de continuidad (``correction``
    toma su valor por defecto en SciPy, False; no se pasa explícitamente).
    Se comprueba que el método deducido coincide
    con el resultado de forzarlo explícitamente. La deducción es válida para
    n > 13 (con n <= 13 y ceros/empates SciPy usaría una prueba de permutación
    y la comprobación fallaría); aquí n = 50.
    """
    nonzero = diff[diff != 0]
    if nonzero.size == 0:
        raise ValueError("Todas las diferencias son nulas: Wilcoxon no definido")
    has_zeros = nonzero.size < diff.size
    has_ties = np.unique(np.abs(nonzero)).size < nonzero.size
    effective = "asymptotic" if (has_zeros or has_ties) else "exact"
    result = stats.wilcoxon(
        diff, zero_method="wilcox", alternative="two-sided", method="auto"
    )
    forced = stats.wilcoxon(
        diff, zero_method="wilcox", alternative="two-sided", method=effective
    )
    if not np.isclose(result.pvalue, forced.pvalue, rtol=0, atol=1e-15):
        raise RuntimeError("El método efectivo de Wilcoxon deducido no coincide con 'auto'")
    return float(result.statistic), float(result.pvalue), effective


def run_comparisons(wide: pd.DataFrame) -> pd.DataFrame:
    """Calcula los 18 contrastes pareados y aplica Holm."""
    indices = bootstrap_indices(len(wide))
    rows = []
    for level in LEVELS:
        for k in KS:
            for a, b in PAIRS:
                f1_a = wide[(level, k, a)].to_numpy()
                f1_b = wide[(level, k, b)].to_numpy()
                diff = np.round(f1_a - f1_b, DIFF_DECIMALS)
                low, high = bootstrap_ci(diff, indices)
                statistic, p_raw, method = wilcoxon_test(diff)
                rows.append(
                    {
                        "level": level,
                        "k": k,
                        "method_a": METHOD_LABELS[a],
                        "method_b": METHOD_LABELS[b],
                        "n_tasks": len(diff),
                        "mean_f1_a": float(f1_a.mean()),
                        "mean_f1_b": float(f1_b.mean()),
                        "mean_diff": float(diff.mean()),
                        "ci95_low": low,
                        "ci95_high": high,
                        "wins_a": int((diff > 0).sum()),
                        "wins_b": int((diff < 0).sum()),
                        "ties": int((diff == 0).sum()),
                        "n_nonzero": int((diff != 0).sum()),
                        "wilcoxon_statistic": statistic,
                        "wilcoxon_method": method,
                        "p_raw": p_raw,
                    }
                )
    table = pd.DataFrame(rows)
    if len(table) != EXPECTED_COMPARISONS:
        raise RuntimeError("Número de contrastes inesperado")
    table["p_holm"] = holm_adjust(table["p_raw"].tolist())
    table["significant_holm"] = table["p_holm"] < ALPHA
    return table


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_metadata(input_path: Path) -> dict:
    return {
        "description": (
            "Análisis exploratorio pareado del F1 de recuperación. "
            "No prerregistrado: se consultaron p-valores exploratorios antes de fijar el diseño."
        ),
        "input_file": input_path.as_posix(),
        "input_sha256": sha256_of(input_path),
        "metric": "f1",
        "difference": "F1(method_a) - F1(method_b), por tarea",
        "comparisons": EXPECTED_COMPARISONS,
        "pairs": [[METHOD_LABELS[a], METHOD_LABELS[b]] for a, b in PAIRS],
        "seed": SEED,
        "n_bootstrap": N_BOOTSTRAP,
        "bootstrap": "remuestreo pareado de tareas con reemplazo; IC percentil 2,5-97,5 %; "
        "mismos índices en los 18 contrastes",
        "alpha": ALPHA,
        "wilcoxon": {
            "alternative": "two-sided",
            "zero_method": "wilcox",
            "method": "auto",
            "note": "diferencias redondeadas a 12 decimales; con ceros o empates se "
            "usa la aproximación normal (columna wilcoxon_method)",
        },
        "multiple_comparisons": f"Holm sobre la familia completa de {EXPECTED_COMPARISONS} contrastes",
        "limitations": [
            "Las 50 tareas proceden de 20 repositorios (hasta 3 por repositorio): "
            "la independencia entre tareas es aproximada y no se modela la agrupación.",
            "Análisis exploratorio, no prerregistrado; los IC no están ajustados por multiplicidad.",
            "La inferencia se limita a esta muestra de 50 tareas; no es representativa de ContextBench.",
            "Un resultado no significativo no demuestra equivalencia entre estrategias.",
        ],
        "versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
        },
    }


def main(
    input_path: Path = RETRIEVAL_RESULTS_PATH, output_dir: Path = OUTPUT_DIR
) -> pd.DataFrame:
    wide = load_f1(input_path)
    table = run_comparisons(wide)
    output_dir.mkdir(parents=True, exist_ok=True)
    table.to_csv(output_dir / TESTS_FILENAME, index=False, lineterminator="\n")
    metadata = build_metadata(input_path)
    (output_dir / META_FILENAME).write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", type=Path, default=RETRIEVAL_RESULTS_PATH)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()
    result = main(args.input, args.output_dir)
    print(result.to_string(index=False))
