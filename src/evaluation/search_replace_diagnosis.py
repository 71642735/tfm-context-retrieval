"""Diagnóstico descriptivo de SEARCH/REPLACE: condiciones no aplicables, aplicadas sin resolver y casos especiales (solo lectura).

Lee evidencias existentes (tabla por condición de SEARCH/REPLACE, prompts, respuestas, conversiones, parches, informes de los evaluadores y referencias de los
benchmarks); no ejecuta evaluaciones ni modelos, no descarga nada y solo escribe ficheros nuevos ``results/tables/p1-diagnosis-*``. NO es un análisis inferencial:
solo frecuencias con denominadores y ejemplos respaldados por ficheros. Es un análisis **exploratorio posterior a los resultados (post hoc), no prerregistrado y ajeno al diseño
experimental original**: las categorías se fijaron tras inspeccionar la estructura de la evidencia y antes de cuantificarlas.

Definiciones que conviene no confundir: una **respuesta vacía** es la que no tiene texto (``response.txt`` vacío), aunque el modelo devolviera una parte de otro tipo (p. ej. una
``function_call``; la petición a Gemini no declara ninguna herramienta, de modo que esa parte no fue solicitada); la ausencia del texto SEARCH puede ser **en el contexto del prompt**
y/o **en el fichero del repositorio** (comprobaciones distintas); y ``model_output_error`` / ``model_fault`` son etiquetas del protocolo P1, no una causa demostrada.

Niveles de evidencia de cada afirmación (columnas ``*_level`` y documentación): ``verificada`` (se lee directamente de un fichero), ``plausible`` (se deduce de la
combinación de señales, sin demostrarla) e ``indeterminada`` (las evidencias no permiten decidir). Que algunos tests pasen, o que el parche edite otra zona que la
referencia, es un resultado OBSERVABLE; su interpretación (solución parcial, contexto insuficiente, alternativa válida...) es siempre una hipótesis.

Dos referencias distintas, que no deben confundirse: las **anotaciones de contexto de ContextBench** (con las que se calcula el F1 de recuperación) y las **líneas
modificadas por el parche de referencia del benchmark** (que se usan aquí para localizar la edición). Un F1 bajo o nulo NO implica por sí solo fallo de recuperación.

Ejecución desde la raíz del proyecto:

    python -m src.evaluation.search_replace_diagnosis
"""
from __future__ import annotations

import argparse
import ast
import glob
import hashlib
import json
import platform
import re
import subprocess
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from pilot_p1 import edit_format as EF
from src.evaluation import downstream_paired_analysis as da
from src.evaluation import statistical_analysis as sa

P1_PATH = Path("reproducibility/pilot-p1/extension-pooled-results.csv")
RETRIEVAL_PATH = sa.RETRIEVAL_RESULTS_PATH
GEN_ROOTS = {"original": Path("pilot_p1_runs/p1_run_search_replace_final"), "extension": Path("reproducibility/pilot-p1-extension/generation")}
FUNC_ROOTS = {"original": Path("pilot_p1_runs/p1_functional_smoke"), "extension": Path("reproducibility/pilot-p1-extension/functional")}
VERIFIED_GLOB = "~/.cache/huggingface/hub/datasets--SWE-bench--SWE-bench_Verified/snapshots/*/data/*.parquet"
OUTPUT_DIR = Path("results/tables")
FILES = {
    "conditions": "p1-diagnosis-conditions.csv",
    "non_applicable": "p1-diagnosis-non-applicable-summary.csv",
    "applied_unresolved": "p1-diagnosis-applied-unresolved-summary.csv",
    "special": "p1-diagnosis-special-cases.csv",
    "meta": "p1-diagnosis-meta.json",
}
F1_LINE_HIGH = 0.3          # umbral OPERATIVO para seleccionar casos de revisión manual; no está validado científicamente
STAGES = ("no_aplicable", "resuelta", "aplicada_no_resuelta", "rechazada_evaluador", "indeterminada")
EXPECTED_STAGE_COUNTS = {"no_aplicable": 77, "resuelta": 23, "aplicada_no_resuelta": 46, "rechazada_evaluador": 3, "indeterminada": 1}
ERROR_CLASSES = ("SyntaxError", "IndentationError", "NameError", "ImportError", "ModuleNotFoundError", "AttributeError", "TypeError", "AssertionError")


# ------------------------------------------------------------------------------------------------------------------ utilidades
def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha256_of(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def parse_list(value) -> list:
    """Lista de tests de un CSV (repr de Python) o de un array de Parquet."""
    if isinstance(value, (list, tuple, np.ndarray)):
        return [str(x) for x in value]
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return []
    text = str(value)
    try:
        return [str(x) for x in ast.literal_eval(text)]
    except (ValueError, SyntaxError):
        return [str(x) for x in json.loads(text)]


_CHUNK = re.compile(r"^--- Chunk (\d+) ---\nFile: (.*)\nLines: (\d+)-(\d+)\nSymbol: (.*)\n", re.M)


def parse_chunks(context: str) -> list[dict]:
    """Fragmentos del bloque RETRIEVED CONTEXT: fichero, líneas (coordenadas del fichero base) y texto."""
    matches = list(_CHUNK.finditer(context))
    out = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(context)
        out.append({"file": m.group(2).strip(), "start": int(m.group(3)), "end": int(m.group(4)), "symbol": m.group(5).strip(),
                    "body": context[m.end():end].lstrip("\n").rstrip("\n")})
    return out


def touched_old_lines(diff: str) -> dict[str, set[int]]:
    """Líneas del fichero BASE que toca un diff: las eliminadas y, para cada inserción, las dos líneas contiguas. Un fichero nuevo no aporta líneas."""
    files: dict[str, set[int]] = {}
    cur, cur_old, old, in_hunk, removed_run = None, None, 0, False, False
    for line in diff.replace("\r\n", "\n").split("\n"):
        if line.startswith("--- "):
            cur_old, in_hunk = line[4:].split("\t")[0].strip(), False
            continue
        if line.startswith("+++ "):
            new = line[4:].split("\t")[0].strip()
            path = new[2:] if new.startswith("b/") else new
            if path == "/dev/null":
                path = cur_old[2:] if cur_old and cur_old.startswith("a/") else (cur_old or "")
            cur = path
            files.setdefault(cur, set())
            continue
        m = re.match(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line)
        if m:
            old, in_hunk, removed_run = int(m.group(1)), True, False
            continue
        if not in_hunk or cur is None or cur_old == "/dev/null":
            continue
        if line.startswith("-"):
            files[cur].add(old)
            old += 1
            removed_run = True
        elif line.startswith("+"):
            if not removed_run:                                   # inserción pura; si sigue a líneas eliminadas es un reemplazo y ya está cubierto
                files[cur].update({max(old - 1, 1), max(old, 1)})
        elif line.startswith("\\"):
            continue
        else:
            old += 1
            removed_run = False
    return files


def added_lines(diff: str) -> dict[str, set[str]]:
    """Líneas añadidas (sin el signo) por fichero, para comparar con otro diff."""
    out: dict[str, set[str]] = {}
    cur = None
    for line in diff.replace("\r\n", "\n").split("\n"):
        if line.startswith("+++ "):
            p = line[4:].split("\t")[0].strip()
            cur = p[2:] if p.startswith("b/") else p
            out.setdefault(cur, set())
        elif line.startswith("+") and cur is not None:
            out[cur].add(line[1:].strip())
    return out


def edit_vs_reference(model: dict[str, set[int]], ref: dict[str, set[int]]) -> dict:
    """Relación entre las líneas que edita el parche del modelo y las del parche de referencia (coordenadas del fichero base)."""
    common = sorted(set(model) & set(ref))
    overlap = sum(len(model[f] & ref[f]) for f in common)
    dist = None
    for f in common:
        if model[f] and ref[f]:
            a, b = np.array(sorted(model[f])), np.array(sorted(ref[f]))
            d = int(np.abs(a[:, None] - b[None, :]).min())
            dist = d if dist is None else min(dist, d)
    return {"model_files": len(model), "ref_files": len(ref), "touches_ref_file": bool(common), "touches_all_ref_files": bool(ref) and set(ref) <= set(model),
            "touches_only_other_files": bool(model) and not common, "edit_overlaps_ref_lines": overlap > 0, "overlap_lines": overlap, "min_line_distance": dist}


def context_vs_reference(chunks: list[dict], ref: dict[str, set[int]]) -> dict:
    """Presencia en el contexto del prompt de los ficheros y líneas del parche de referencia (no son las anotaciones de ContextBench)."""
    files = {c["file"] for c in chunks}
    total = sum(len(v) for v in ref.values())
    covered = 0
    for f, lines in ref.items():
        ranges = [(c["start"], c["end"]) for c in chunks if c["file"] == f]
        covered += sum(1 for ln in lines if any(a <= ln <= b for a, b in ranges))
    frac = covered / total if total else float("nan")
    return {"context_has_ref_file": bool(files & set(ref)), "ref_lines_total": total, "ref_lines_in_context": covered,
            "ref_lines_in_context_frac": frac, "context_covers_any_ref_line": covered > 0, "context_covers_all_ref_lines": bool(total) and covered == total}


def log_signature(text: str) -> dict:
    """Firmas OBSERVABLES en un log de tests (no implican causa): clases de excepción, error de recolección y última línea de resumen."""
    classes = Counter(m.group(1).split(".")[-1] for m in re.finditer(r"^E\s+([\w\.]+(?:Error|Exception))", text, re.M))
    summary = [ln.strip("= ").strip() for ln in text.splitlines() if re.search(r"=+ .*(passed|failed|error|no tests ran).* in [\d\.]+s", ln)]
    return {"log_error_classes": "|".join(f"{k}:{v}" for k, v in classes.most_common(3)),
            "log_has_syntax_or_import_error": any(k in classes for k in ("SyntaxError", "IndentationError", "ImportError", "ModuleNotFoundError")),
            "log_collection_error": bool(re.search(r"ERROR collecting|error(s)? during collection|^ERROR [\w/\.\-]+\.py", text, re.M)),
            "log_summary": summary[-1][:120] if summary else ""}


# ------------------------------------------------------------------------------------------------------------------ referencias de los benchmarks
class References:
    """Parche, test patch y listas F2P/P2P de referencia: Verified desde la caché local de Hugging Face; Poly y Pro desde el ``dataset.csv`` de cada evaluación."""

    def __init__(self, verified_glob: str = VERIFIED_GLOB):
        files = sorted(glob.glob(str(Path(verified_glob).expanduser())))
        self._verified = pd.read_parquet(files[0]).set_index("instance_id") if files else None

    def get(self, task_id: str, benchmark: str, dataset_csv: Path | None) -> dict | None:
        if benchmark == "Verified":
            if self._verified is None or task_id not in self._verified.index:
                return None
            r = self._verified.loc[task_id]
            return {"patch": r["patch"], "test_patch": r["test_patch"], "f2p": parse_list(r["FAIL_TO_PASS"]), "p2p": parse_list(r["PASS_TO_PASS"])}
        if dataset_csv is None or not Path(dataset_csv).is_file():
            return None
        r = pd.read_csv(dataset_csv).iloc[0]
        f2p, p2p = ("F2P", "P2P") if benchmark == "Poly" else ("fail_to_pass", "pass_to_pass")
        return {"patch": r["patch"], "test_patch": r["test_patch"], "f2p": parse_list(r[f2p]), "p2p": parse_list(r[p2p])}


class RepoReader:
    """Contenido de un fichero en el commit base (``git show``, solo lectura) para comprobar de forma independiente si un texto SEARCH existe en el código original.

    Necesita ``results/final_tasks.csv`` y los repositorios locales de ``repos/`` (no versionados); sin ellos devuelve ``unavailable`` y las columnas quedan vacías."""

    def __init__(self, tasks_csv: Path = Path("results/final_tasks.csv"), repos_dir: Path = Path("repos")):
        self.tasks = pd.read_csv(tasks_csv).set_index("original_inst_id") if Path(tasks_csv).is_file() else None
        self.repos_dir = Path(repos_dir)

    def text(self, task_id: str, path: str) -> tuple[str, str | None]:
        if self.tasks is None or task_id not in self.tasks.index:
            return "unavailable", None
        t = self.tasks.loc[task_id]
        d = self.repos_dir / str(t["repo"]).replace("/", "__")
        if not d.is_dir():
            return "unavailable", None
        g = subprocess.run(["git", "-C", str(d), "show", f"{t['base_commit']}:{path}"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if g.returncode == 0:
            return "ok", g.stdout.replace("\r\n", "\n")
        err = g.stderr.lower()
        return ("no_file" if ("does not exist" in err or "exists on disk, but not in" in err) else "unavailable"), None


# ------------------------------------------------------------------------------------------------------------------ evidencias por condición
def paths_of(row, gen_roots=GEN_ROOTS, func_roots=FUNC_ROOTS) -> dict:
    gen = Path(gen_roots[row["sample"]]) / "conditions" / row["cond_id"]
    func = Path(func_roots[row["sample"]]) / str(row["attempt"])
    return {"gen": gen, "func": func}


def diagnose_non_applicable(gen: Path, task_id: str | None = None, repo: RepoReader | None = None) -> dict:
    """Causa registrada de la no aplicabilidad. Todas las no aplicables fallan en la conversión; ninguna llega a ``git apply``.

    Una ausencia del texto SEARCH puede ser **en el contexto proporcionado al modelo** (comprobación propia sobre el prompt) y/o **en el fichero del repositorio sobre el que se
    intenta aplicar** (resultado del conversor, que aquí se contrasta de forma independiente con ``git show`` cuando ``repo`` está disponible). Son comprobaciones distintas."""
    app, conv, genj = read_json(gen / "applicability.json"), read_json(gen / "conversion.json"), read_json(gen / "generation.json")
    fmt = read_json(gen / "format_metrics.json")
    response = (gen / "response.txt").read_text(encoding="utf-8")
    prompt = (gen / "prompt.txt").read_bytes().decode("utf-8")
    chunks = parse_chunks(da.split_prompt(prompt)[2])
    context = "\n".join(c["body"] for c in chunks).replace("\r\n", "\n")
    status = conv["status"]
    detail = conv.get("detail") or ""
    parts = (genj.get("response_parts") or {}).get("parts") or []
    kinds = sorted({k for p in parts for k in p.get("kinds", [])})
    out = {"stage_failed": "conversion" if str(app["reason"]).startswith("conversion:") and not app.get("attempts") else "git_apply",
           "conversion_status": status, "conversion_detail": detail[:160], "finish_reason": genj.get("finish_reason"), "generation_status": genj.get("status"),
           "response_chars": len(response), "response_kinds": "|".join(kinds), "external_fences": bool(fmt.get("external_fences_present")),
           "n_blocks_parsed": len(conv.get("blocks") or [])}
    empty = not response.strip()
    if status == "parse_error":
        if empty:
            sub = "respuesta_vacia"
        elif genj.get("finish_reason") == "MAX_TOKENS":
            sub = "truncada_por_max_tokens"
        elif "texto fuera de un bloque" in detail:
            sub = "prosa_fuera_de_bloque"
        else:
            sub = "otro_formato"
        out["parse_subtype"] = sub
        if empty:
            rp = genj.get("response_parts")
            out["empty_response_kind"] = ("function_call" if ("function_call" in kinds or any("function_call" in p for p in parts)) else
                                          "sin_registro_de_partes" if rp is None else "sin_partes" if not parts else "otras_partes")
    if status in ("search_not_found", "ambiguous_match"):
        m = re.search(r"bloque (\d+) \((.+?)\)", detail)
        idx = int(m.group(1)) if m else 0
        try:
            blocks = EF.parse_edits(response)
            b = blocks[idx]
            search = "\n".join(b.search).replace("\r\n", "\n")
            collapse = lambda t: re.sub(r"\s+", " ", t).strip()
            ctx_lines = {collapse(ln) for ln in context.splitlines() if ln.strip()}
            s_lines = [collapse(ln) for ln in b.search if ln.strip()]
            out.update({"block_index": idx, "block_path": b.path, "path_in_context": b.path in {c["file"] for c in chunks}, "search_lines": len(b.search),
                        "search_exact_in_context": bool(search) and search in context, "search_ws_in_context": bool(search) and collapse(search) in collapse(context),
                        "search_line_frac_in_context": (sum(1 for ln in s_lines if ln in ctx_lines) / len(s_lines)) if s_lines else float("nan")})
            if repo is not None and task_id is not None:
                st, text = repo.text(task_id, b.path)
                out["file_exists_in_repo"] = True if st == "ok" else False if st == "no_file" else None
                if text is not None and search:
                    out["search_in_repo_exact"] = search in text
                    out["search_in_repo_ws"] = collapse(search) in collapse(text)
            if status == "search_not_found":
                out["search_context_category"] = ("literal_en_contexto" if out["search_exact_in_context"] else
                                                  "en_contexto_con_formato_distinto" if out["search_ws_in_context"] else "texto_no_en_contexto")
            else:
                mm = re.search(r"(\d+) coincidencias", detail)
                out["ambiguous_matches"] = int(mm.group(1)) if mm else None
        except Exception:                                                     # pragma: no cover - el parser ya lo aceptó en la conversión
            out["search_context_category"] = "indeterminada"
    if status == "empty_diff":
        try:
            blocks = EF.parse_edits(response)
            out["search_equals_replace"] = all(tuple(b.search) == tuple(b.replace) for b in blocks)
        except Exception:                                                     # pragma: no cover
            out["search_equals_replace"] = None
    return out


def edit_text_vs_context(response: str, chunks: list[dict]) -> dict:
    """Relación entre el texto SEARCH de las ediciones del modelo y el contexto del prompt (ficheros editados visibles en el contexto y líneas SEARCH presentes en él)."""
    collapse = lambda t: re.sub(r"\s+", " ", t).strip()
    ctx_lines = {collapse(ln) for c in chunks for ln in c["body"].splitlines() if ln.strip()}
    ctx_files = {c["file"] for c in chunks}
    try:
        blocks = EF.parse_edits(response)
    except Exception:                                                        # pragma: no cover - las condiciones aplicables ya se convirtieron
        return {"edited_files_not_in_context": None, "search_line_frac_in_context": float("nan")}
    lines = [collapse(ln) for b in blocks for ln in b.search if ln.strip()]
    edited = {b.path for b in blocks}
    return {"edited_files_not_in_context": len(edited - ctx_files), "edited_files": len(edited),
            "search_line_frac_in_context": (sum(1 for ln in lines if ln in ctx_lines) / len(lines)) if lines else float("nan")}


def test_level(benchmark: str, func: Path, run_label: str, refs: dict | None, task_id: str) -> dict:
    """Resultado OBSERVABLE de los tests de una condición aplicada (sin interpretarlo) y firmas del log."""
    out = {"tests_ran": False, "n_f2p": None, "n_f2p_pass": None, "n_p2p": None, "n_p2p_fail": None, "p2p_regression": None, "test_outcome": "sin_datos_de_tests"}
    log_text = ""
    if benchmark == "Verified":
        base = func / "logs" / "run_evaluation" / run_label
        reports = glob.glob(str(base / "*" / "*" / "report.json"))
        if reports:
            rep = read_json(Path(reports[0]))[task_id]["tests_status"]
            f2p_ok, f2p_bad = len(rep["FAIL_TO_PASS"]["success"]), len(rep["FAIL_TO_PASS"]["failure"])
            p2p_bad = len(rep["PASS_TO_PASS"]["failure"])
            out.update(tests_ran=(f2p_ok + f2p_bad + p2p_bad + len(rep["PASS_TO_PASS"]["success"])) > 0, n_f2p=f2p_ok + f2p_bad, n_f2p_pass=f2p_ok,
                       n_p2p=p2p_bad + len(rep["PASS_TO_PASS"]["success"]), n_p2p_fail=p2p_bad, p2p_regression=p2p_bad > 0)
            for t in glob.glob(str(base / "*" / "*" / "test_output.txt")):
                log_text = Path(t).read_text(encoding="utf-8", errors="replace")
    elif benchmark == "Poly":
        res = glob.glob(str(func / "logs" / "poly" / run_label / "results" / "*_result.json"))
        if res and refs:
            j = read_json(Path(res[0]))
            passed, failed = set(j.get("passed_tests", [])), set(j.get("failed_tests", []))
            n_pass = len(set(refs["f2p"]) & passed)
            out.update(tests_ran=bool(passed or failed), n_f2p=len(refs["f2p"]), n_f2p_pass=n_pass, n_p2p=len(refs["p2p"]),
                       n_p2p_fail=len(set(refs["p2p"]) - passed), p2p_regression=not bool(j.get("no_p2p_failed", True)))
    elif benchmark == "Pro":
        outs = glob.glob(str(func / "logs" / "pro" / run_label / "results" / "*" / "tfm_output.json"))
        if outs and refs:
            tests = read_json(Path(outs[0])).get("tests", [])
            status = {t["name"]: t["status"] for t in tests}
            n_pass = sum(1 for n in refs["f2p"] if status.get(n) == "PASSED")
            out.update(tests_ran=bool(tests), n_f2p=len(refs["f2p"]), n_f2p_pass=n_pass, n_p2p=len(refs["p2p"]),
                       n_p2p_fail=sum(1 for n in refs["p2p"] if status.get(n) != "PASSED"), p2p_regression=any(status.get(n) in ("FAILED", "ERROR") for n in refs["p2p"]))
            for t in glob.glob(str(func / "logs" / "pro" / run_label / "results" / "*" / "tfm_stdout.log")):
                log_text = Path(t).read_text(encoding="utf-8", errors="replace")
    if out["tests_ran"]:
        out["test_outcome"] = ("ningun_f2p_pasa" if out["n_f2p_pass"] == 0 else "algunos_f2p_pasan" if out["n_f2p_pass"] < out["n_f2p"] else "todos_f2p_pasan")
    out.update(log_signature(log_text) if log_text else {"log_error_classes": "", "log_has_syntax_or_import_error": None, "log_collection_error": None, "log_summary": ""})
    return out


def hint(row: dict) -> tuple[str, str]:
    """Interpretación (nunca verificada) a partir de las señales observables. Devuelve (nivel, texto)."""
    if row.get("test_outcome") == "sin_datos_de_tests":
        return "indeterminada", "sin salida de tests utilizable"
    if row.get("ref_lines_total") in (None, 0) or row.get("model_files") in (None, 0):
        return "indeterminada", "sin parche de referencia o sin ediciones comparables"
    if not row["context_has_ref_file"] and not row["context_covers_any_ref_line"]:
        return "plausible", "el contexto no contiene la zona que edita el parche de referencia (compatible con contexto insuficiente para esa zona; no demostrado)"
    if row["touches_only_other_files"]:
        return "indeterminada", "el parche edita ficheros distintos de la referencia (puede ser una alternativa válida o incorrecta; no se puede decidir)"
    if row["edit_overlaps_ref_lines"]:
        return "plausible", "edita las mismas líneas que la referencia y los tests no pasan (compatible con lógica incorrecta o incompleta; no demostrado)"
    return "indeterminada", "edita una zona próxima o distinta de la referencia dentro de los mismos ficheros; no se puede decidir"


def stage_of(row) -> str:
    if row["applicability_G"] != "applicable":
        return "no_aplicable"
    return {"resolved": "resuelta", "not_resolved": "aplicada_no_resuelta", "evaluator_apply_failed": "rechazada_evaluador", "apply_undetermined": "indeterminada"}[row["outcome"]]


def load_conditions(p1_path: Path = P1_PATH, retrieval_path: Path = RETRIEVAL_PATH) -> pd.DataFrame:
    p1 = pd.read_csv(p1_path, keep_default_na=False)
    if len(p1) != 150 or p1.duplicated(["task_id", "strategy"]).any():
        raise ValueError("Se esperan 150 condiciones únicas")
    f1 = da.load_f1_k10(retrieval_path).reset_index().rename(columns={"method": "strategy", "file": "f1_file_k10", "line": "f1_line_k10"})
    df = p1.merge(f1, on=["task_id", "strategy"], how="left", validate="one_to_one")
    df["stage"] = df.apply(stage_of, axis=1)
    return df


def diagnose(df: pd.DataFrame, refs: References, gen_roots=GEN_ROOTS, func_roots=FUNC_ROOTS, repo: RepoReader | None = None) -> pd.DataFrame:
    rows = []
    for _, r in df.iterrows():
        p = paths_of(r, gen_roots, func_roots)
        rec = {k: r[k] for k in ("cond_id", "task_id", "strategy", "benchmark", "sample", "stage", "outcome", "f1_file_k10", "f1_line_k10")}
        prompt = (p["gen"] / "prompt.txt").read_bytes().decode("utf-8")
        chunks = parse_chunks(da.split_prompt(prompt)[2])
        rec["n_context_chunks"] = len(chunks)
        if r["stage"] == "no_aplicable":
            rec.update(diagnose_non_applicable(p["gen"], r["task_id"], repo))
        else:
            kind = {"Verified": "run_evaluation", "Poly": "poly", "Pro": "pro"}[r["benchmark"]]
            ds = p["func"] / "logs" / kind / str(r["run_label"]) / "dataset.csv"
            ref = refs.get(r["task_id"], r["benchmark"], ds)
            diff = (p["gen"] / "diff.patch").read_text(encoding="utf-8") if (p["gen"] / "diff.patch").is_file() else ""
            model = touched_old_lines(diff)
            rec.update(edit_text_vs_context((p["gen"] / "response.txt").read_text(encoding="utf-8"), chunks))
            if ref is not None:
                gold = touched_old_lines(ref["patch"])
                rec.update(edit_vs_reference(model, gold))
                rec.update(context_vs_reference(chunks, gold))
            if r["stage"] in ("aplicada_no_resuelta", "resuelta", "indeterminada"):
                rec.update(test_level(r["benchmark"], p["func"], str(r["run_label"]), ref, r["task_id"]))
            if r["stage"] == "rechazada_evaluador" and ref is not None:
                tp = touched_old_lines(ref["test_patch"])
                a_model, a_test = added_lines(diff), added_lines(ref["test_patch"])
                common = set(model) & set(tp)
                rec.update({"touches_test_patch_file": bool(common), "edit_overlaps_test_patch_lines": any(model[f] & tp[f] for f in common),
                            "model_added_lines_in_test_patch_frac": (lambda a, b: (len(a & b) / len(a)) if a else float("nan"))(
                                set().union(*[a_model.get(f, set()) for f in common]) if common else set(), set().union(*[a_test.get(f, set()) for f in common]) if common else set())})
            if r["stage"] == "aplicada_no_resuelta":
                rec["hint_level"], rec["hint"] = hint(rec)
        rows.append(rec)
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------------------------------ resúmenes
def _rows(section, dimension, series, denominator, exclusive, level="verificada"):
    c = Counter(series)
    return [{"section": section, "dimension": dimension, "category": str(k), "n": int(v), "denominator": denominator, "proportion": v / denominator if denominator else float("nan"),
             "exclusive": exclusive, "evidence_level": level} for k, v in sorted(c.items(), key=lambda kv: (-kv[1], str(kv[0])))]


def summarize_non_applicable(d: pd.DataFrame) -> pd.DataFrame:
    na = d[d.stage == "no_aplicable"]
    n = len(na)
    rows = []
    rows += _rows("77 no aplicables", "etapa en la que falla (todas en la conversión, ninguna en git apply)", na.stage_failed, n, True)
    rows += _rows("77 no aplicables", "causa registrada en la conversión", na.conversion_status, n, True)
    pe = na[na.conversion_status == "parse_error"]
    rows += _rows("parse_error", "subtipo", pe.parse_subtype, len(pe), True)
    rows += _rows("parse_error", "respuesta vacía: qué devolvió el modelo", pe[pe.parse_subtype == "respuesta_vacia"].empty_response_kind, int((pe.parse_subtype == "respuesta_vacia").sum()), True)
    rows += _rows("parse_error", "finish_reason", pe.finish_reason, len(pe), True)
    snf = na[na.conversion_status == "search_not_found"]
    rows += _rows("search_not_found", "texto SEARCH en el CONTEXTO proporcionado al modelo (no es lo mismo que en el fichero del repositorio)", snf.search_context_category, len(snf), True)
    rows += _rows("search_not_found", "la ruta del bloque aparece en los ficheros del contexto (frente a ruta ajena al contexto)", snf.path_in_context, len(snf), False)
    frac = snf.search_line_frac_in_context
    rows += _rows("search_not_found", "líneas del SEARCH presentes en el contexto: ninguna / algunas / todas (no excluye que el bloque no coincida por otra razón)",
                  np.where(frac == 0, "ninguna", np.where(frac < 1, "algunas", "todas")), len(snf), True)
    if "search_in_repo_exact" in snf.columns and snf.search_in_repo_exact.notna().any():
        chk = snf[snf.search_in_repo_exact.notna()]
        rows += _rows("search_not_found", "el fichero del bloque existe en el repositorio (commit base)", snf.file_exists_in_repo.fillna("no comprobable"), len(snf), True)
        rows += _rows("search_not_found", "texto SEARCH en el fichero del repositorio (comprobación independiente de la del conversor)",
                      np.where(chk.search_in_repo_exact, "aparece literalmente", np.where(chk.search_in_repo_ws, "aparece solo normalizando espacios", "no aparece ni normalizando espacios")),
                      len(chk), True)
        rows += _rows("search_not_found", "contexto del prompt x repositorio (cruce de las dos ausencias)",
                      np.where(chk.search_in_repo_exact | chk.search_in_repo_ws, "ausente del contexto, presente en el fichero salvo espacios", "ausente del contexto y ausente del fichero"),
                      len(chk), True)
    emp = na[na.conversion_status == "empty_diff"]
    rows += _rows("empty_diff", "SEARCH idéntico a REPLACE en todos los bloques", emp.search_equals_replace, len(emp), True)
    for dim, col in (("estrategia", "strategy"), ("benchmark", "benchmark"), ("muestra", "sample")):
        rows += _rows("77 no aplicables", f"por {dim}", na[col], n, True)
        rows += [{"section": "77 no aplicables", "dimension": f"parse_error/search_not_found/empty_diff/ambiguous por {dim}", "category": f"{k}: {s}", "n": int(v), "denominator": int(len(na[na[col] == k])),
                  "proportion": v / len(na[na[col] == k]), "exclusive": True, "evidence_level": "verificada"}
                 for (k, s), v in sorted(na.groupby([col, "conversion_status"]).size().items())]
    return pd.DataFrame(rows)


def summarize_applied_unresolved(d: pd.DataFrame) -> pd.DataFrame:
    au = d[d.stage == "aplicada_no_resuelta"]
    n = len(au)
    rows = []
    rows += _rows("46 aplicadas no resueltas", "muestra (original / ampliación)", au["sample"], n, True)
    rows += _rows("46 aplicadas no resueltas", "benchmark", au.benchmark, n, True)
    rows += _rows("46 aplicadas no resueltas", "resultado observable de los tests (excluyente; no es una causa)", au.test_outcome, n, True)
    flags = (("regresión P2P observada (independiente de los F2P)", "p2p_regression"), ("el parche toca algún fichero del parche de referencia", "touches_ref_file"),
             ("el parche solo toca ficheros distintos de la referencia", "touches_only_other_files"), ("el parche edita las mismas líneas que la referencia", "edit_overlaps_ref_lines"),
             ("el contexto contiene algún fichero del parche de referencia", "context_has_ref_file"), ("el contexto cubre alguna línea del parche de referencia", "context_covers_any_ref_line"),
             ("el contexto cubre todas las líneas del parche de referencia", "context_covers_all_ref_lines"),
             ("firma de SyntaxError/ImportError en el log (no implica causa)", "log_has_syntax_or_import_error"), ("error de recolección de tests en el log", "log_collection_error"))
    for text, col in flags:
        have = au[col].dropna()
        rows.append({"section": "46 aplicadas no resueltas", "dimension": "bandera (no excluyente)", "category": text, "n": int(have.astype(bool).sum()), "denominator": int(len(have)),
                     "proportion": float(have.astype(bool).mean()) if len(have) else float("nan"), "exclusive": False, "evidence_level": "verificada"})
    rows += _rows("46 aplicadas no resueltas", "interpretación del diagnóstico (nivel: plausible o indeterminada)", au.hint_level, n, True, "ver columna hint")
    rows += _rows("46 aplicadas no resueltas", "interpretación (texto)", au.hint, n, True, "plausible/indeterminada")
    for (b, o), v in sorted(au.groupby(["benchmark", "test_outcome"]).size().items()):
        rows.append({"section": "46 aplicadas no resueltas", "dimension": "benchmark x resultado observable", "category": f"{b}: {o}", "n": int(v), "denominator": int((au.benchmark == b).sum()),
                     "proportion": v / int((au.benchmark == b).sum()), "exclusive": True, "evidence_level": "verificada"})
    return pd.DataFrame(rows)


SPECIAL_COLS = ["case", "cond_id", "task_id", "strategy", "benchmark", "sample", "stage", "f1_file_k10", "f1_line_k10", "test_outcome", "n_f2p", "n_f2p_pass", "p2p_regression",
                "touches_ref_file", "edit_overlaps_ref_lines", "context_has_ref_file", "ref_lines_in_context_frac", "touches_test_patch_file", "edit_overlaps_test_patch_lines",
                "model_added_lines_in_test_patch_frac", "log_error_classes", "log_summary"]


def special_cases(d: pd.DataFrame) -> pd.DataFrame:
    sel = [("rechazada_por_el_evaluador (3)", d.stage == "rechazada_evaluador"), ("aplicacion_indeterminada (1)", d.stage == "indeterminada"),
           ("resuelta_con_F1_linea_0", (d.stage == "resuelta") & (d.f1_line_k10 == 0)),
           (f"aplicada_no_resuelta_con_F1_linea>={F1_LINE_HIGH} (umbral operativo)", (d.stage == "aplicada_no_resuelta") & (d.f1_line_k10 >= F1_LINE_HIGH)),
           ("Pro_aplicable (16; 0 resueltas)", (d.benchmark == "Pro") & (d.stage != "no_aplicable"))]
    frames = []
    for name, mask in sel:
        part = d[mask].copy()
        part.insert(0, "case", name)
        frames.append(part)
    out = pd.concat(frames, ignore_index=True)
    for c in SPECIAL_COLS:
        if c not in out.columns:
            out[c] = np.nan
    return out[SPECIAL_COLS]


# ------------------------------------------------------------------------------------------------------------------ metadatos y ejecución
def build_metadata(inputs: dict[str, Path]) -> dict:
    return {
        "description": "Diagnóstico descriptivo de SEARCH/REPLACE sobre evidencias existentes. Exploratorio, posterior a los resultados (post hoc), no prerregistrado y ajeno al diseño experimental original; sin inferencia estadística, sin evaluaciones ni modelos.",
        "inputs": {k: {"file": v.as_posix(), "sha256": sha256_of(v)} for k, v in inputs.items()},
        "evidence_levels": {"verificada": "se lee directamente de un fichero de evidencia", "plausible": "deducción a partir de varias señales, sin demostrarla",
                            "indeterminada": "las evidencias no permiten decidir"},
        "categories": {
            "no_aplicables (77)": "causa registrada en la conversión (excluyente): parse_error, search_not_found, empty_diff, ambiguous_match; parse_error se subdivide (excluyente) en "
                                  "respuesta_vacia, truncada_por_max_tokens, prosa_fuera_de_bloque y otro_formato; search_not_found se relaciona con el contexto del prompt (excluyente)",
            "aplicadas_no_resueltas (46)": "resultado observable de los tests (excluyente): sin_datos_de_tests, ningun_f2p_pasa, algunos_f2p_pasan, todos_f2p_pasan; banderas NO excluyentes: "
                                           "regresión P2P (independiente de los F2P), ficheros y líneas del parche frente al parche de referencia, contexto frente al parche de referencia, "
                                           "firmas de error en el log",
            "interpretacion": "columna hint (plausible o indeterminada); nunca verificada; 'contexto insuficiente' solo se anota como plausible cuando el contexto no contiene la zona del parche de referencia",
        },
        "references": "las anotaciones de contexto de ContextBench (F1 de recuperación) y las líneas del parche de referencia del benchmark (localización de la edición) son referencias distintas; "
                      "modificar ficheros o líneas distintos de los de la referencia no implica que la solución sea incorrecta",
        "operational_choices": {"f1_line_high_threshold": F1_LINE_HIGH, "note": "umbral operativo para seleccionar casos de revisión manual; no está validado científicamente",
                                "diff_coordinates": "líneas del fichero base; cada inserción cuenta como las dos líneas contiguas; las líneas del contexto del prompt son las de la cabecera 'Lines:'"},
        "expected_stage_counts": EXPECTED_STAGE_COUNTS,
        "limitations": [
            "Poly no conserva el log de tests: solo listas de tests y banderas; la firma de error en el log no está disponible.",
            "Algunas condiciones de Pro no tienen salida de tests (colección fallida o sin ejecución); su resultado observable es sin_datos_de_tests.",
            "El conflicto de las 3 condiciones rechazadas con el test patch es una hipótesis respaldada por la coincidencia textual, no una causa demostrada.",
            "Los fragmentos del prompt no se pueden vincular a la clasificación usada para el F1 de recuperación.",
            "Las columnas de comprobación contra el repositorio (file_exists_in_repo, search_in_repo_*) necesitan results/final_tasks.csv y repos/ (no versionados); sin ellos quedan vacías.",
            "n_p2p_fail no tiene el mismo significado en los tres benchmarks (Verified: lista de fallos; Poly: no pasados; Pro: no PASSED); la bandera p2p_regression usa la señal propia de cada evaluador.",
            "Las etiquetas model_output_error y model_fault de la conversión son convención del protocolo P1: este diagnóstico no demuestra por sí mismo que la causa sea del modelo, del prompt, del recuperador o del conversor.",
            "Es un diagnóstico descriptivo: no se atribuyen causalmente los resultados a las restricciones del diseño (modelo ligero, K = 10, una generación, sin exploración, sin recuperación iterativa, sin autocorrección).",
        ],
        "versions": {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__},
    }


def main(output_dir: Path = OUTPUT_DIR, p1_path: Path = P1_PATH, retrieval_path: Path = RETRIEVAL_PATH) -> dict:
    df = load_conditions(p1_path, retrieval_path)
    counts = df.stage.value_counts().to_dict()
    if counts != EXPECTED_STAGE_COUNTS:
        raise ValueError(f"Reparto de condiciones inesperado: {counts}")
    d = diagnose(df, References(), repo=RepoReader())
    tables = {"conditions": d, "non_applicable": summarize_non_applicable(d), "applied_unresolved": summarize_applied_unresolved(d), "special": special_cases(d)}
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    for key, table in tables.items():
        table.to_csv(output_dir / FILES[key], index=False, lineterminator="\n")
    meta = build_metadata({"search_replace_results": p1_path, "retrieval_results": retrieval_path})
    (output_dir / FILES["meta"]).write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return tables


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()
    res = main(args.output_dir)
    print(res["non_applicable"].head(20).to_string(index=False))
