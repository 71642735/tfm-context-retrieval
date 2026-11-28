"""Dossiers compactos por tarea para la revisión individual de las 46 condiciones de SEARCH/REPLACE aplicadas y no resueltas (solo lectura).

Reutiliza ``search_replace_diagnosis`` (referencias, rutas, banderas ya calculadas en ``p1-diagnosis-conditions.csv``) y no recalcula nada: solo reúne, por tarea, lo necesario para
revisar cada condición (enunciado resumido, parche de referencia y test patch, fragmentos del contexto, parche del modelo, resultado de los tests y líneas de error). La información
común de la tarea se escribe una sola vez. Las tareas con alguna condición ``indeterminada`` se revisan con más detalle; las que solo tienen condiciones ``plausible`` (verificación de la
interpretación existente) usan un presupuesto de texto menor.

Exploratorio, post hoc y no prerregistrado. La revisión cualitativa la hace un asistente de IA, sin validación independiente ni acuerdo entre revisores. Los dossiers se escriben en un
directorio indicado (por defecto temporal, no versionado) y son regenerables.

    python -m src.evaluation.review_dossiers --out <directorio>
"""
from __future__ import annotations

import argparse
import glob
import re
import tempfile
from pathlib import Path

import pandas as pd

from src.evaluation import downstream_paired_analysis as da
from src.evaluation import search_replace_diagnosis as D

CONDITIONS_PATH = D.OUTPUT_DIR / D.FILES["conditions"]
# Vocabulario de la revisión, fijado ANTES de anotar.
LOCALIZACION = ("correcta", "parcial", "otra_zona_posible_alternativa", "indeterminada")
TIPO = ("logica_incorrecta", "incompleta", "alternativa_que_no_resuelve", "ajena_al_problema", "evidencia_insuficiente")
CONTEXTO = ("aparentemente_suficiente", "insuficiente_para_la_zona", "indeterminado")
FLAGS = ("regresion_p2p", "senal_entorno_o_protocolo", "test_espera_simbolo_nuevo", "eliminacion_masiva", "sin_resultados_por_test")
CONFIANZA = ("alta", "media", "baja")
CONSISTENCIA = ("consistente", "matiza", "discrepa", "no_aplica")
NIVEL = ("plausible", "indeterminada")
REVIEW_COLUMNS = ["cond_id", "task_id", "strategy", "benchmark", "auto_hint_level", "localizacion", "tipo_solucion", "contexto", "flags", "confianza", "hechos_observables",
                  "interpretacion", "nivel_interpretacion", "consistencia_con_hint_automatico", "evidencia"]
FULL = {"issue": 250, "ref": 900, "test": 150, "patch": 800, "err": 4}
LITE = {"issue": 150, "ref": 500, "test": 100, "patch": 400, "err": 3}


def compact_diff(diff: str, cap: int) -> str:
    """Solo cabeceras de fichero y de hunk y las líneas cambiadas (sin contexto); en ficheros nuevos solo las primeras líneas; truncado a ``cap`` caracteres."""
    out, new_file, kept = [], False, 0
    for ln in diff.replace("\r\n", "\n").split("\n"):
        if ln.startswith("+++ "):
            out.append("FILE " + (ln[4:].strip()[2:] if ln[4:].startswith("b/") else ln[4:].strip()))
        elif ln.startswith("@@"):
            new_file, kept = ln.startswith("@@ -0,0"), 0
            out.append(ln.split("@@")[1].strip().join(["@@ ", ""]) if ln.count("@@") >= 2 else ln)
        elif (ln.startswith("+") or ln.startswith("-")) and not ln.startswith(("+++", "---")):
            kept += 1
            if new_file and kept > 8:
                if kept == 9:
                    out.append("… (fichero nuevo: resto de líneas omitido)")
                continue
            out.append(ln[:140])
    text = "\n".join(out)
    return text if len(text) <= cap else text[:cap] + f"\n… (+{len(text) - cap} caracteres)"


def errors_excerpt(log: str, n: int) -> str:
    """Primeras líneas de error distintas (`E   ...`) y primeros tests fallidos de un log de pytest."""
    seen, errs = set(), []
    for ln in log.splitlines():
        if ln.startswith("E ") and ln.strip() not in seen:
            seen.add(ln.strip())
            errs.append(ln.strip()[:170])
            if len(errs) >= n:
                break
    failed = [ln.strip()[:150] for ln in log.splitlines() if re.match(r"^(FAILED|ERROR) ", ln)][:3]
    summary = [ln.strip("= ").strip() for ln in log.splitlines() if re.search(r"=+ .*(passed|failed|error|no tests ran).* in [\d\.]+s", ln)][-1:]
    return "\n".join(errs + failed + summary) or "(sin líneas de error en el log)"


def log_text(benchmark: str, func: Path, run_label: str) -> str:
    base = func / "logs" / {"Verified": "run_evaluation", "Poly": "poly", "Pro": "pro"}[benchmark] / run_label
    pattern = {"Verified": "*/*/test_output.txt", "Pro": "results/*/tfm_stdout.log"}.get(benchmark)
    files = glob.glob(str(base / pattern)) if pattern else []
    return Path(files[0]).read_text(encoding="utf-8", errors="replace") if files else ""


def dossier(task_id: str, benchmark: str, conds: pd.DataFrame, rows: pd.DataFrame, refs: D.References) -> str:
    lite = bool((conds.hint_level == "plausible").all())
    cap = LITE if lite else FULL
    first = rows.loc[conds.iloc[0].cond_id]
    p0 = D.paths_of(first)
    kind = {"Verified": "run_evaluation", "Poly": "poly", "Pro": "pro"}[benchmark]
    ref = refs.get(task_id, benchmark, p0["func"] / "logs" / kind / str(first.run_label) / "dataset.csv")
    prompt = (p0["gen"] / "prompt.txt").read_bytes().decode("utf-8")
    parts = da.split_prompt(prompt)
    issue = re.sub(r"\s+", " ", parts[1].replace("\r", "")).strip()[:cap["issue"]]
    out = [f"# {task_id} ({benchmark}){' [verificación breve]' if lite else ''}",
           f"F2P={len(ref['f2p']) if ref else '?'} P2P={len(ref['p2p']) if ref else '?'}"
           + (" | ficheros de la referencia: " + ", ".join(sorted(D.touched_old_lines(ref["patch"]))) if ref else ""),
           f"## Enunciado\n{issue}"]
    if ref:
        out.append("## Parche de referencia (solo líneas cambiadas)\n" + compact_diff(ref["patch"], cap["ref"]))
        out.append("## Test patch (resumen)\n" + compact_diff(ref["test_patch"], cap["test"]))
    out.append("## Contexto del prompt (fichero:líneas símbolo) — comunes salvo diferencias entre estrategias")
    for c in conds.itertuples():
        p = D.paths_of(rows.loc[c.cond_id])
        chunks = D.parse_chunks(da.split_prompt((p["gen"] / "prompt.txt").read_bytes().decode("utf-8"))[2])
        listing = "; ".join(f"{k['file'].split('/')[-1]}:{k['start']}-{k['end']}" for k in chunks)
        out.append(f"- {c.strategy}: " + listing[:170])
    for c in conds.itertuples():
        row = rows.loc[c.cond_id]
        p = D.paths_of(row)
        diff = (p["gen"] / "diff.patch").read_text(encoding="utf-8")
        f = lambda v: "NA" if pd.isna(v) else (f"{v:.2f}" if isinstance(v, float) else str(v))
        out.append(f"## {c.cond_id} [{c.strategy}] auto={c.hint_level}: {c.hint}\n"
                   f"tests={c.test_outcome} F2P_pasan={f(c.n_f2p_pass)}/{f(c.n_f2p)} P2P_regresion={f(c.p2p_regression)} F1_fichero/linea={f(c.f1_file_k10)}/{f(c.f1_line_k10)} "
                   f"toca_fichero_ref={f(c.touches_ref_file)} solo_otros={f(c.touches_only_other_files)} solapa_lineas_ref={f(c.edit_overlaps_ref_lines)} "
                   f"dist_min={f(c.min_line_distance)} contexto_tiene_fichero_ref={f(c.context_has_ref_file)} lineas_ref_en_contexto={f(c.ref_lines_in_context_frac)}\n"
                   f"### Parche del modelo (ficheros: {', '.join(sorted(D.touched_old_lines(diff)))})\n{compact_diff(diff, cap['patch'])}\n### Errores/resumen del log\n"
                   + (errors_excerpt(log_text(benchmark, p['func'], str(row.run_label)), cap['err']) if benchmark != "Poly"
                      else "(Poly: sin log de tests; F2P fallidos: " + ", ".join(sorted(set(ref['f2p']))[:3]) + ")"))
    return "\n\n".join(out) + "\n"


def build(out_dir: Path, conditions_path: Path = CONDITIONS_PATH) -> list[str]:
    d = pd.read_csv(conditions_path)
    au = d[d.stage == "aplicada_no_resuelta"]
    rows = D.load_conditions().set_index("cond_id", drop=False)
    refs = D.References()
    order = au.groupby("task_id").hint_level.apply(lambda s: (s == "plausible").all()).sort_values(kind="stable")      # primero las tareas con alguna indeterminada
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for i, task in enumerate(order.index, 1):
        conds = au[au.task_id == task]
        name = f"{i:02d}_{conds.iloc[0].benchmark}__{task.replace('instance_', '')[:60]}.md"
        (out_dir / name).write_text(dossier(task, conds.iloc[0].benchmark, conds, rows, refs), encoding="utf-8", newline="\n")
        written.append(name)
    return written


def validate_review(review: pd.DataFrame, conditions_path: Path = CONDITIONS_PATH) -> None:
    """Comprueba que la tabla de anotaciones cubre exactamente las 46 condiciones y usa solo el vocabulario fijado."""
    au = pd.read_csv(conditions_path).query("stage == 'aplicada_no_resuelta'")
    if list(review.columns) != REVIEW_COLUMNS:
        raise ValueError("columnas de la revisión distintas de las esperadas")
    if review.cond_id.duplicated().any() or set(review.cond_id) != set(au.cond_id):
        raise ValueError("la revisión no cubre exactamente las 46 condiciones")
    for col, vocab in (("localizacion", LOCALIZACION), ("tipo_solucion", TIPO), ("contexto", CONTEXTO), ("confianza", CONFIANZA),
                       ("consistencia_con_hint_automatico", CONSISTENCIA), ("nivel_interpretacion", NIVEL)):
        bad = set(review[col]) - set(vocab)
        if bad:
            raise ValueError(f"{col}: valores fuera del vocabulario {sorted(bad)}")
    for cell in review["flags"].fillna(""):
        bad = {x for x in str(cell).split(";") if x} - set(FLAGS)
        if bad:
            raise ValueError(f"flags fuera del vocabulario {sorted(bad)}")
    if review[["hechos_observables", "interpretacion", "evidencia"]].isna().any().any():
        raise ValueError("faltan hechos, interpretación o evidencia")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=Path(tempfile.gettempdir()) / "p1_review_dossiers")
    args = parser.parse_args()
    names = build(args.out)
    print(f"{len(names)} dossiers en {args.out}")
