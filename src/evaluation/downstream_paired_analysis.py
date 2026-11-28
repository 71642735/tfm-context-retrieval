"""Análisis pareado exploratorio de la evaluación downstream (SEARCH/REPLACE y experimento original).

Complemento del análisis pareado de recuperación (``statistical_analysis.py``, 2026-11-24), cuyas funciones y convenciones reutiliza SIN modificarlas:
50 tareas como unidad de análisis, bootstrap pareado de 10.000 remuestreos con semilla 42, IC 95 % percentil, corrección de Holm y alfa = 0,05,
con diferencias medias y victorias/derrotas/empates. La única adaptación es McNemar EXACTO en lugar de Wilcoxon, porque los resultados son binarios.

Solo lee ficheros existentes (resultados del experimento original, tabla por condición de SEARCH/REPLACE, F1 de recuperación y los ``prompt.txt``); no ejecuta
evaluaciones ni modelos y no modifica ninguna entrada. Escribe SOLO ficheros nuevos ``results/tables/downstream-*``.

Criterios (sobre las 150 condiciones generadas; la tarea es el bloque de las 3 estrategias):
- resolución (primario): ``resolved``;
- aplicabilidad local (secundario): el parche supera el filtro local;
- aplicación oficial (secundario): ``resolved`` o ``not_resolved`` (el evaluador oficial aplicó el parche).
La condición ``apply_undetermined`` cuenta como ausencia de aplicación y de resolución CONFIRMADAS (no como fallo funcional demostrado).

Ejecución desde la raíz del proyecto:

    python -m src.evaluation.downstream_paired_analysis
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import scipy
from scipy import stats

from src.evaluation import statistical_analysis as sa

ORIGINAL_PATH = Path("results/downstream_results_final.jsonl")
P1_PATH = Path("reproducibility/pilot-p1/extension-pooled-results.csv")
RETRIEVAL_PATH = sa.RETRIEVAL_RESULTS_PATH
ORIGINAL_PROMPTS = Path("logs/downstream")
P1_PROMPT_DIRS = (
    Path("pilot_p1_runs/p1_run_search_replace_final/conditions"),
    Path("reproducibility/pilot-p1-extension/generation/conditions"),
)
OUTPUT_DIR = Path("results/tables")
FILES = {
    "paired": "downstream-paired-tests.csv",
    "sens_indet": "downstream-sensitivity-indeterminate.csv",
    "procedure": "downstream-procedure-comparison.csv",
    "sens_pro": "downstream-procedure-sensitivity.csv",
    "benchmark": "downstream-by-benchmark.csv",
    "rel_groups": "downstream-retrieval-relation-groups.csv",
    "rel_strata": "downstream-retrieval-relation-strata.csv",
    "context": "downstream-context-identity.csv",
    "meta": "downstream-paired-tests-meta.json",
}
STRATS = ("bm25", "semantic", "hybrid")
CRITERIA = ("resolved", "local", "official")          # el primero es el primario
FAMILY = {"resolved": "primary", "local": "secondary", "official": "secondary"}
CRITERION_LABELS = {"resolved": "resolución", "local": "aplicabilidad local", "official": "aplicación oficial"}
EXPECTED_TASKS = sa.EXPECTED_TASKS
ORIGINAL_OFFICIAL_REJECTED = {("keras-team__keras-19201", "semantic")}   # auditoría: el evaluador oficial rechazó el parche (patch_applied=False, generation=True)
UNDETERMINED = "apply_undetermined"
SCENARIOS = {
    "principal": "ausencia de aplicación y de resolución confirmadas (aplicación = 0, resolución = 0)",
    "aplicada_no_resuelta": "aplicación = 1 y resolución = 0 (resultado comunicado por el evaluador: not_resolved)",
    "excluida": "se excluye la tarea completa (n = 49)",
    "cota_superior": "aplicación = 1 y resolución = 1 (cota superior, no observada)",
}


# ------------------------------------------------------------------------------------------------------------------ utilidades
def sha256_of(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def mcnemar_exact(wins_a: int, wins_b: int) -> float:
    """McNemar exacto bilateral: binomial sobre los pares discordantes con p = 0,5. Sin discordantes, p = 1."""
    n = wins_a + wins_b
    if n == 0:
        return 1.0
    return float(stats.binomtest(min(wins_a, wins_b), n, 0.5, alternative="two-sided").pvalue)


def p_min_exact(n_discordant: int) -> float:
    """Menor p bilateral alcanzable con ``n_discordant`` pares (todos del mismo lado): documenta la potencia."""
    return 1.0 if n_discordant == 0 else min(1.0, 2.0 * 0.5 ** n_discordant)


def holm_by_group(table: pd.DataFrame, column: str, group: str | None) -> list[float]:
    """Holm dentro de cada valor de ``group`` (o sobre todas las filas si es None), en el orden de la tabla."""
    if group is None:
        return sa.holm_adjust(table[column].tolist())
    out = [0.0] * len(table)
    for _, idx in table.groupby(group, sort=False).indices.items():
        adj = sa.holm_adjust(table[column].iloc[idx].tolist())
        for i, v in zip(idx, adj):
            out[i] = v
    return out


# ------------------------------------------------------------------------------------------------------------------ carga
def load_p1(path: Path = P1_PATH) -> pd.DataFrame:
    df = pd.read_csv(path)
    need = {"task_id", "strategy", "benchmark", "applicability_G", "outcome"}
    if need - set(df.columns):
        raise ValueError(f"Columnas ausentes en {path}: {sorted(need - set(df.columns))}")
    return df


def load_original(path: Path = ORIGINAL_PATH) -> pd.DataFrame:
    rows = [json.loads(line) for line in Path(path).read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    return pd.DataFrame(rows)[["task_id", "retrieval_method", "status"]].rename(columns={"retrieval_method": "strategy"})


def _check_blocks(df: pd.DataFrame, name: str) -> list[str]:
    if df.duplicated(["task_id", "strategy"]).any():
        raise ValueError(f"{name}: combinaciones (tarea, estrategia) duplicadas")
    if set(df["strategy"]) != set(STRATS):
        raise ValueError(f"{name}: estrategias distintas de las esperadas")
    counts = df.groupby("task_id")["strategy"].nunique()
    if (counts != len(STRATS)).any():
        raise ValueError(f"{name}: hay tareas sin alguna estrategia")
    if len(counts) != EXPECTED_TASKS:
        raise ValueError(f"{name}: se esperan {EXPECTED_TASKS} tareas y hay {len(counts)}")
    return sorted(counts.index)


def build_outcomes(original: pd.DataFrame, p1: pd.DataFrame, pro_inferred_applied: bool = True) -> dict:
    """Matrices tarea x estrategia (0/1) por procedimiento (``sr`` = SEARCH/REPLACE, ``orig`` = original) y criterio.

    ``pro_inferred_applied=False`` trata como NO aplicadas las condiciones de Pro del original cuya aplicación oficial se infiere pero no está acreditada."""
    tasks = _check_blocks(p1, "SEARCH/REPLACE")
    if _check_blocks(original, "original") != tasks:
        raise ValueError("Las tareas del experimento original y de SEARCH/REPLACE no coinciden")
    bench = p1.drop_duplicates("task_id").set_index("task_id")["benchmark"].reindex(tasks)

    def wide(df, col):
        return df.pivot(index="task_id", columns="strategy", values=col).reindex(index=tasks, columns=list(STRATS)).astype(int)

    sr = p1.assign(
        local=(p1["applicability_G"] == "applicable").astype(int),
        official=p1["outcome"].isin(["resolved", "not_resolved"]).astype(int),
        resolved=(p1["outcome"] == "resolved").astype(int),
    )
    local_o = (original["status"] != "invalid_patch").astype(int)
    official_o = original["status"].isin(["resolved", "not_resolved"]).astype(int)
    rejected = original.apply(lambda r: (r["task_id"], r["strategy"]) in ORIGINAL_OFFICIAL_REJECTED, axis=1)
    official_o = official_o.where(~rejected, 0)
    pro_inferred = original["task_id"].str.startswith("instance_") & original["status"].isin(["resolved", "not_resolved"])
    if not pro_inferred_applied:
        official_o = official_o.where(~pro_inferred, 0)
    orig = original.assign(local=local_o, official=official_o, resolved=(original["status"] == "resolved").astype(int))
    return {
        "tasks": tasks,
        "benchmark": bench,
        "sr": {c: wide(sr, c) for c in CRITERIA},
        "orig": {c: wide(orig, c) for c in CRITERIA},
        "undetermined": [(r.task_id, r.strategy) for r in p1.itertuples() if r.outcome == UNDETERMINED],
        "n_pro_inferred": int(pro_inferred.sum()),
    }


# ------------------------------------------------------------------------------------------------------------------ 1) estrategias
def _paired_row(criterion: str, a: str, b: str, va: np.ndarray, vb: np.ndarray, indices: np.ndarray) -> dict:
    diff = (va - vb).astype(float)
    low, high = sa.bootstrap_ci(diff, indices)
    wins_a, wins_b, ties = int((diff > 0).sum()), int((diff < 0).sum()), int((diff == 0).sum())
    nd = wins_a + wins_b
    return {
        "criterion": criterion, "family": FAMILY[criterion], "method_a": sa.METHOD_LABELS[a], "method_b": sa.METHOD_LABELS[b],
        "n_tasks": len(diff), "prop_a": float(va.mean()), "prop_b": float(vb.mean()), "mean_diff": float(diff.mean()),
        "ci95_low": low, "ci95_high": high, "wins_a": wins_a, "wins_b": wins_b, "ties": ties, "n_discordant": nd,
        "p_min_exact": p_min_exact(nd), "mcnemar_method": "exact", "p_raw": mcnemar_exact(wins_a, wins_b),
    }


def strategy_contrasts(mats: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """9 contrastes (3 criterios x 3 pares). Holm por familia (primaria m = 3, secundaria m = 6) y sobre los 9 (columna de comprobación)."""
    n = len(next(iter(mats.values())))
    indices = sa.bootstrap_indices(n)
    rows = []
    for c in CRITERIA:
        for a, b in sa.PAIRS:
            rows.append(_paired_row(c, a, b, mats[c][a].to_numpy(), mats[c][b].to_numpy(), indices))
    table = pd.DataFrame(rows)
    table["p_holm"] = holm_by_group(table, "p_raw", "family")
    table["p_holm_all9"] = holm_by_group(table, "p_raw", None)
    table["significant_holm"] = table["p_holm"] < sa.ALPHA
    return table


def sensitivity_indeterminate(outcomes: dict) -> pd.DataFrame:
    """Reanaliza los 9 contrastes con la condición indeterminada tratada de cuatro formas."""
    (task, strat), = outcomes["undetermined"]
    base = outcomes["sr"]
    frames = []
    for name, text in SCENARIOS.items():
        mats = {c: m.copy() for c, m in base.items()}
        if name in ("aplicada_no_resuelta", "cota_superior"):
            mats["official"].loc[task, strat] = 1
        if name == "cota_superior":
            mats["resolved"].loc[task, strat] = 1
        if name == "excluida":
            mats = {c: m.drop(index=task) for c, m in mats.items()}
        t = strategy_contrasts(mats)
        t.insert(0, "scenario", name)
        t.insert(1, "scenario_description", text)
        frames.append(t)
    out = pd.concat(frames, ignore_index=True)
    main = out[out.scenario == "principal"].set_index(["criterion", "method_a", "method_b"])
    keys = list(zip(out.criterion, out.method_a, out.method_b))
    out["same_significance_as_principal"] = [
        bool(r.significant_holm == main.loc[k, "significant_holm"]) for r, k in zip(out.itertuples(), keys)
    ]
    return out


# ------------------------------------------------------------------------------------------------------------------ 2) original frente a SEARCH/REPLACE
def _procedure_row(criterion: str, scope: str, sr: pd.DataFrame, orig: pd.DataFrame, indices: np.ndarray) -> dict:
    if scope == "global":
        diff = np.round((sr.sum(axis=1).to_numpy() - orig.sum(axis=1).to_numpy()) / len(STRATS), sa.DIFF_DECIMALS)
        test = "wilcoxon_task_level"
        nonzero = int((diff != 0).sum())
        if nonzero == 0:
            statistic, p, method = float("nan"), 1.0, "none"
        else:
            statistic, p, method = sa.wilcoxon_test(diff)
        nd, pmin = nonzero, float("nan")
        prop_sr, prop_orig = float(sr.to_numpy().mean()), float(orig.to_numpy().mean())
    else:
        diff = (sr[scope].to_numpy() - orig[scope].to_numpy()).astype(float)
        test, statistic, method = "mcnemar_exact", float("nan"), "exact"
        nd = int((diff != 0).sum())
        p, pmin = mcnemar_exact(int((diff > 0).sum()), int((diff < 0).sum())), p_min_exact(nd)
        prop_sr, prop_orig = float(sr[scope].mean()), float(orig[scope].mean())
    low, high = sa.bootstrap_ci(diff, indices)
    return {
        "criterion": criterion, "scope": scope if scope == "global" else sa.METHOD_LABELS[scope], "n_tasks": len(diff),
        "n_conditions": len(diff) * (len(STRATS) if scope == "global" else 1), "prop_search_replace": prop_sr, "prop_original": prop_orig,
        "mean_diff": float(diff.mean()), "ci95_low": low, "ci95_high": high, "wins_search_replace": int((diff > 0).sum()),
        "wins_original": int((diff < 0).sum()), "ties": int((diff == 0).sum()), "n_discordant": nd, "p_min_exact": pmin,
        "test": test, "test_method": method, "statistic": statistic, "p_raw": p,
    }


def procedure_comparison(sr: dict, orig: dict) -> pd.DataFrame:
    """Original frente a SEARCH/REPLACE: 3 criterios x (3 estrategias con McNemar exacto + 1 contraste global por tarea). Una familia de 12 para Holm."""
    n = len(next(iter(sr.values())))
    indices = sa.bootstrap_indices(n)
    rows = [_procedure_row(c, s, sr[c], orig[c], indices) for c in CRITERIA for s in (*STRATS, "global")]
    table = pd.DataFrame(rows)
    table["p_holm"] = sa.holm_adjust(table["p_raw"].tolist())
    table["significant_holm"] = table["p_holm"] < sa.ALPHA
    return table


def procedure_sensitivity_pro(original: pd.DataFrame, p1: pd.DataFrame) -> pd.DataFrame:
    """Aplicación oficial con las condiciones de Pro del original (aplicación inferida, no acreditada) como aplicadas (principal) o como no aplicadas."""
    frames = []
    for name, flag in (("pro_inferida_aplicada (principal)", True), ("pro_inferida_no_aplicada", False)):
        o = build_outcomes(original, p1, pro_inferred_applied=flag)
        t = procedure_comparison(o["sr"], o["orig"])
        t = t[t.criterion == "official"].copy()
        t.insert(0, "scenario", name)
        frames.append(t)
    out = pd.concat(frames, ignore_index=True)
    main = out[out.scenario.str.contains("principal")].set_index("scope")
    out["same_significance_as_principal"] = [bool(r.significant_holm == main.loc[r.scope, "significant_holm"]) for r in out.itertuples()]
    return out


# ------------------------------------------------------------------------------------------------------------------ bootstrap por tareas (descriptivo)
def ratio_ci(num_t: np.ndarray, den_t: np.ndarray, seed_n: int | None = None) -> dict:
    """Razón sum(num)/sum(den) con IC percentil por bootstrap de TAREAS (cada tarea aporta sus condiciones juntas). Un IC degenerado con 0 eventos
    NO implica ausencia de incertidumbre: refleja que ningún remuestreo contiene eventos."""
    n = len(num_t)
    point = float(num_t.sum() / den_t.sum()) if den_t.sum() > 0 else float("nan")
    idx = sa.bootstrap_indices(n)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        num, den = num_t[idx].sum(axis=1), den_t[idx].sum(axis=1)
        vals = np.where(den > 0, num / np.where(den > 0, den, 1), np.nan)
    ok = vals[~np.isnan(vals)]
    if ok.size == 0:
        return {"value": point, "ci95_low": float("nan"), "ci95_high": float("nan"), "n_valid_resamples": 0, "ci_degenerate": False}
    low, high = np.percentile(ok, [2.5, 97.5])
    return {"value": point, "ci95_low": float(low), "ci95_high": float(high), "n_valid_resamples": int(ok.size),
            "ci_degenerate": bool(low == high)}


def by_benchmark(outcomes: dict) -> pd.DataFrame:
    """Descriptivo por procedimiento, benchmark y estrategia con los denominadores explícitos (generadas, locales, oficiales) e IC bootstrap por tareas."""
    rows = []
    tasks, bench = outcomes["tasks"], outcomes["benchmark"]
    for proc, label in (("sr", "SEARCH/REPLACE"), ("orig", "original")):
        mats = outcomes[proc]
        for b in ("Verified", "Poly", "Pro", "Todos"):
            sel = [t for t in tasks if b == "Todos" or bench[t] == b]
            for s in ("todas", *STRATS):
                cols = list(STRATS) if s == "todas" else [s]
                m = {c: mats[c].loc[sel, cols].to_numpy().sum(axis=1) for c in CRITERIA}
                gen = np.full(len(sel), len(cols))
                row = {"procedure": label, "benchmark": b, "strategy": "todas" if s == "todas" else sa.METHOD_LABELS[s], "n_tasks": len(sel),
                       "n_generated": int(gen.sum()), "n_local": int(m["local"].sum()), "n_official": int(m["official"].sum()), "n_resolved": int(m["resolved"].sum())}
                for name, num, den in (("local_of_generated", m["local"], gen), ("official_of_generated", m["official"], gen),
                                       ("resolved_of_generated", m["resolved"], gen), ("resolved_of_official", m["resolved"], m["official"])):
                    r = ratio_ci(num.astype(float), den.astype(float))
                    row.update({f"{name}": r["value"], f"{name}_ci95_low": r["ci95_low"], f"{name}_ci95_high": r["ci95_high"], f"{name}_ci_degenerate": r["ci_degenerate"]})
                rows.append(row)
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------------------------------ 3) recuperación y resultados (exploratorio)
def load_f1_k10(path: Path = RETRIEVAL_PATH) -> pd.DataFrame:
    df = pd.read_csv(path)
    df = df[df["k"] == 10]
    if df.duplicated(["task_id", "method", "level"]).any() or len(df) != EXPECTED_TASKS * len(STRATS) * 2:
        raise ValueError("F1 a K=10 incompleto o duplicado")
    return df.pivot(index=["task_id", "method"], columns="level", values="f1")


def _group_diff_ci(f1: np.ndarray, flag: np.ndarray, task_ids: np.ndarray, tasks: list) -> dict:
    """Media de F1 en los grupos sí/no y diferencia (sí - no) con IC bootstrap de TAREAS."""
    order = {t: i for i, t in enumerate(tasks)}
    pos = np.array([order[t] for t in task_ids])
    n = len(tasks)
    s_yes = np.bincount(pos, weights=f1 * flag, minlength=n); n_yes = np.bincount(pos, weights=flag, minlength=n)
    s_no = np.bincount(pos, weights=f1 * (1 - flag), minlength=n); n_no = np.bincount(pos, weights=(1 - flag), minlength=n)
    idx = sa.bootstrap_indices(n)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        a = s_yes[idx].sum(axis=1) / n_yes[idx].sum(axis=1)
        b = s_no[idx].sum(axis=1) / n_no[idx].sum(axis=1)
    d = a - b
    ok = d[~np.isnan(d)]
    low, high = (float(x) for x in np.percentile(ok, [2.5, 97.5])) if ok.size else (float("nan"), float("nan"))
    return {"n_yes": int(n_yes.sum()), "n_no": int(n_no.sum()),
            "mean_f1_yes": float(f1[flag == 1].mean()) if flag.sum() else float("nan"),
            "mean_f1_no": float(f1[flag == 0].mean()) if (1 - flag).sum() else float("nan"),
            "median_f1_yes": float(np.median(f1[flag == 1])) if flag.sum() else float("nan"),
            "median_f1_no": float(np.median(f1[flag == 0])) if (1 - flag).sum() else float("nan"),
            "mean_diff": float(f1[flag == 1].mean() - f1[flag == 0].mean()) if flag.sum() and (1 - flag).sum() else float("nan"),
            "ci95_low": low, "ci95_high": high, "n_valid_resamples": int(ok.size)}


def retrieval_relation(outcomes: dict, f1k10: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Relación descriptiva entre el F1 a K = 10 y los resultados. Sin contrastes de hipótesis ni p-valores."""
    tasks = outcomes["tasks"]
    groups, strata = [], []
    for proc, label in (("sr", "SEARCH/REPLACE"), ("orig", "original")):
        for s in ("todas", *STRATS):
            cols = list(STRATS) if s == "todas" else [s]
            base = pd.DataFrame([(t, c) for t in tasks for c in cols], columns=["task_id", "method"])
            for level in ("file", "line"):
                base[level] = [f1k10.loc[(t, c), level] for t, c in zip(base.task_id, base.method)]
            for crit in CRITERIA:
                base[crit] = [outcomes[proc][crit].loc[t, c] for t, c in zip(base.task_id, base.method)]
            for level in ("file", "line"):
                f1 = base[level].to_numpy(float)
                tid = base["task_id"].to_numpy()
                for crit in CRITERIA:
                    flag = base[crit].to_numpy(float)
                    groups.append({"procedure": label, "strategy": "todas" if s == "todas" else sa.METHOD_LABELS[s], "level": level,
                                   "criterion": crit, **_group_diff_ci(f1, flag, tid, tasks)})
                    for name, mask in (("F1 = 0", f1 == 0), ("F1 > 0", f1 > 0)):
                        pos = {t: i for i, t in enumerate(tasks)}
                        num = np.zeros(len(tasks)); den = np.zeros(len(tasks))
                        for t, f, m in zip(tid, flag, mask):
                            if m:
                                num[pos[t]] += f; den[pos[t]] += 1
                        r = ratio_ci(num, den)
                        strata.append({"procedure": label, "strategy": "todas" if s == "todas" else sa.METHOD_LABELS[s], "level": level, "criterion": crit,
                                       "stratum": name, "n_conditions": int(den.sum()), "n_events": int(num.sum()), "proportion": r["value"],
                                       "ci95_low": r["ci95_low"], "ci95_high": r["ci95_high"], "ci_degenerate": r["ci_degenerate"]})
    return pd.DataFrame(groups), pd.DataFrame(strata)


# ------------------------------------------------------------------------------------------------------------------ 4) identidad del contexto
_SECTIONS = ("\nISSUE:\n", "\nRETRIEVED CONTEXT:\n", "\nINSTRUCTIONS:\n")


def split_prompt(text: str) -> tuple[str, str, str, str]:
    """(preámbulo, enunciado, contexto recuperado, instrucciones). Los CRLF se normalizan a LF antes de comparar."""
    t = text.replace("\r\n", "\n")
    i, j, k = (t.index(s) for s in _SECTIONS)
    return t[:i], t[i + len(_SECTIONS[0]):j], t[j + len(_SECTIONS[1]):k], t[k:]


def context_identity(orig_dir: Path = ORIGINAL_PROMPTS, p1_dirs=P1_PROMPT_DIRS) -> pd.DataFrame:
    orig = {(p.parent.parent.name, p.parent.name): p for p in Path(orig_dir).glob("*/*/prompt.txt")}
    p1 = {}
    for d in p1_dirs:
        for cond in Path(d).iterdir():
            g, p = cond / "generation.json", cond / "prompt.txt"
            if g.is_file() and p.is_file():
                gj = json.loads(g.read_text(encoding="utf-8"))
                p1[(gj["task_id"], gj["method"])] = p
    if set(orig) != set(p1):
        raise ValueError("Los prompts del original y de SEARCH/REPLACE no cubren los mismos pares (tarea, estrategia)")
    rows = []
    chunk = re.compile(r"^--- Chunk \d+ ---$", re.M)
    for key in sorted(orig):
        a = split_prompt(orig[key].read_bytes().decode("utf-8"))
        b = split_prompt(p1[key].read_bytes().decode("utf-8"))
        rows.append({
            "task_id": key[0], "strategy": sa.METHOD_LABELS[key[1]], "n_chunks_original": len(chunk.findall(a[2])), "n_chunks_search_replace": len(chunk.findall(b[2])),
            "context_identical": a[2] == b[2], "context_sha256": hashlib.sha256(a[2].encode("utf-8")).hexdigest()[:16],
            "preamble_identical": a[0] == b[0], "issue_identical": a[1] == b[1],
            "issue_identical_ignoring_cr": a[1].replace("\r", "") == b[1].replace("\r", ""), "instructions_identical": a[3] == b[3],
        })
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------------------------------ metadatos y ejecución
def build_metadata(inputs: dict[str, Path], summary: dict) -> dict:
    return {
        "description": (
            "Análisis exploratorio pareado de la evaluación downstream (SEARCH/REPLACE y experimento original). "
            "No prerregistrado: se conocían los recuentos descriptivos antes de fijar el diseño. Mantiene la metodología del análisis de recuperación "
            "del 2026-11-24 (50 tareas, bootstrap pareado, semilla 42, Holm, alfa 0,05); la única adaptación es McNemar exacto en lugar de Wilcoxon, "
            "porque los resultados son binarios."
        ),
        "inputs": {k: {"file": v.as_posix(), "sha256": sha256_of(v)} for k, v in inputs.items()},
        "seed": sa.SEED, "n_bootstrap": sa.N_BOOTSTRAP, "alpha": sa.ALPHA,
        "criteria": {"resolved": "resolved (primario)", "local": "aplicabilidad local (secundario)",
                     "official": "aplicación oficial: resolved o not_resolved (secundario)"},
        "denominators": "150 condiciones generadas (50 tareas x 3 estrategias); 73 aplicables según el filtro local; 72 con estado de aplicación concluyente; 69 aplicadas oficialmente",
        "unit": "tarea (bloque de las 3 estrategias); cada contraste empareja 50 tareas",
        "mcnemar": "exacto bilateral (binomial sobre los pares discordantes, p = 0,5); sin pares discordantes p = 1; p_min_exact = menor p alcanzable con ese número de discordantes",
        "effect": "diferencia de proporciones (A - B) con IC percentil por bootstrap pareado de tareas; victorias/derrotas/empates = pares discordantes a favor de A, de B y concordantes",
        "holm_families": {
            "strategy_contrasts": "familia primaria: 3 contrastes de resolución (m = 3); familia secundaria: 6 contrastes de aplicabilidad local y aplicación oficial (m = 6); "
                                  "la columna p_holm_all9 aplica Holm sobre los 9 (convención de familia completa del análisis de recuperación)",
            "procedure_comparison": "una familia de 12 contrastes: 3 criterios x (3 McNemar exactos por estrategia + 1 contraste global por tarea con Wilcoxon sobre la diferencia de proporciones por tarea)",
        },
        "indeterminate_condition": "apply_undetermined cuenta como ausencia de aplicación y de resolución confirmadas, no como fallo funcional demostrado; escenarios: " + "; ".join(f"{k}: {v}" for k, v in SCENARIOS.items()),
        "original_official_application": "criterio de la auditoría: aplicadas = resolved o not_resolved salvo keras-19201/semantic (rechazada por el evaluador); la aplicación de las 2 condiciones de Pro se infiere pero no está acreditada (sensibilidad en downstream-procedure-sensitivity.csv)",
        "bootstrap_descriptive": "IC por bootstrap de tareas (las condiciones de una tarea se remuestrean juntas); con 0 eventos el IC sale degenerado [0, 0] y eso NO implica ausencia de incertidumbre",
        "context_identity": summary,
        "limitations": [
            "Las 50 tareas proceden de 20 repositorios (hasta 3 por repositorio): la independencia entre tareas es aproximada y no se modela la agrupación por repositorio.",
            "Análisis exploratorio, no prerregistrado; los IC no están ajustados por multiplicidad y un resultado no significativo no demuestra equivalencia.",
            "Potencia muy baja: pocos pares discordantes en la resolución (p_min_exact indica el menor p alcanzable) y 36 de las 50 tareas no resuelven con ninguna estrategia.",
            "Los resultados condicionados a la aplicabilidad no son muestras equivalentes entre estrategias; solo se describen, con sus denominadores.",
            "El contraste original frente a SEARCH/REPLACE mide el efecto conjunto del cambio de procedimiento (prompt, formato y conversión a diff, filtro de aplicación, fines de línea del enunciado, momento de generación y entorno); no es atribuible al formato de salida.",
            "No se puede verificar que los 10 fragmentos de cada prompt sean exactamente los 10 primeros de la clasificación usada para calcular las métricas de recuperación (las clasificaciones no se conservaron); solo se verifica que el contexto es idéntico entre ambos procedimientos.",
            "La relación entre recuperación y resultados es descriptiva y exploratoria, sin contrastes de hipótesis.",
            "Un IC bootstrap degenerado con cero eventos no implica ausencia de incertidumbre.",
        ],
        "versions": {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__, "scipy": scipy.__version__},
    }


def main(output_dir: Path = OUTPUT_DIR, original_path: Path = ORIGINAL_PATH, p1_path: Path = P1_PATH, retrieval_path: Path = RETRIEVAL_PATH) -> dict:
    original, p1 = load_original(original_path), load_p1(p1_path)
    outcomes = build_outcomes(original, p1)
    if len(outcomes["undetermined"]) != 1:
        raise ValueError("Se esperaba exactamente una condición indeterminada")
    if outcomes["n_pro_inferred"] != 2:
        raise ValueError("Se esperaban 2 condiciones de Pro con aplicación inferida en el original")
    ctx = context_identity()
    summary = {"conditions": int(len(ctx)), "context_identical": int(ctx.context_identical.sum()), "chunks_10_both": int(((ctx.n_chunks_original == 10) & (ctx.n_chunks_search_replace == 10)).sum()),
               "preamble_identical": int(ctx.preamble_identical.sum()), "issue_identical": int(ctx.issue_identical.sum()),
               "issue_identical_ignoring_cr": int(ctx.issue_identical_ignoring_cr.sum()), "instructions_identical": int(ctx.instructions_identical.sum()),
               "note": "el contexto recuperado es idéntico; el enunciado difiere solo en caracteres CR (original) en algunas condiciones; las instrucciones difieren por diseño"}
    f1k10 = load_f1_k10(retrieval_path)
    tables = {
        "paired": strategy_contrasts(outcomes["sr"]),
        "sens_indet": sensitivity_indeterminate(outcomes),
        "procedure": procedure_comparison(outcomes["sr"], outcomes["orig"]),
        "sens_pro": procedure_sensitivity_pro(original, p1),
        "benchmark": by_benchmark(outcomes),
        "context": ctx,
    }
    tables["rel_groups"], tables["rel_strata"] = retrieval_relation(outcomes, f1k10)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    for key, table in tables.items():
        table.to_csv(output_dir / FILES[key], index=False, lineterminator="\n")
    inputs = {"original_results": original_path, "search_replace_results": p1_path, "retrieval_results": retrieval_path}
    meta = build_metadata(inputs, summary)
    (output_dir / FILES["meta"]).write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return tables


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()
    res = main(args.output_dir)
    print(res["paired"].to_string(index=False))
