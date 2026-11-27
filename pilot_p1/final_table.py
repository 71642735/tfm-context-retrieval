"""Reconstruye la tabla definitiva del piloto P1 (SEARCH/REPLACE) a partir de los artefactos conservados. Solo lee; no ejecuta evaluaciones.

Uso (raiz del repositorio):
    python -m pilot_p1.final_table                       # muestra ORIGINAL: tabla por benchmark y estrategia (Markdown)
    python -m pilot_p1.final_table --csv reproducibility/pilot-p1/definitive-results.csv
    python -m pilot_p1.final_table --check-doc docs/experiment-log.md   # compara con la tabla de la documentacion (exit 1 si difiere)
    python -m pilot_p1.final_table --sample extension [--by-round]      # ampliacion (38 tareas nuevas), por separado
    python -m pilot_p1.final_table --sample pooled --by-round           # original + ampliacion, claramente etiquetadas

Fuentes (muestra original): ``pilot_p1_runs/p1_run_search_replace_final/conditions/*/{generation,applicability}.json`` (36 generaciones originales, filtro G
local) y los registros funcionales ``c*.json`` de ``pilot_p1_runs/p1_functional_smoke/<intento>/``. Ampliacion: ``pilot_p1_runs/p1_run_extension_50/`` y
``pilot_p1_runs/p1_extension_functional/NN_<etiqueta>/`` (carpetas de intento numeradas; el orden de los nombres es el cronologico).

Regla del resultado definitivo de cada condicion: de todos los registros funcionales de intento con clasificacion (``classified``), prevalece
el ULTIMO segun el orden de intentos (``ATTEMPT_ORDER`` para la original; orden alfabetico de las carpetas ``NN_*`` para la ampliacion). Los intentos con
error de infraestructura no tienen clasificacion y se ignoran. Los reintentos no son generaciones y ``poly_control/`` (control positivo) y
``poly_probe/`` (sonda) no se leen. Los resultados de la muestra original y de la ampliacion no se mezclan salvo en ``--sample pooled``.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Sequence

ROOT = Path(__file__).resolve().parent.parent
RUN_DIR = ROOT / "pilot_p1_runs" / "p1_run_search_replace_final"
SMOKE_DIR = ROOT / "pilot_p1_runs" / "p1_functional_smoke"
SELECTION = ROOT / "pilot_p1" / "data" / "task_selection.json"
EXTENSION = ROOT / "pilot_p1" / "data" / "extension_selection.json"
EXT_RUN_DIR = ROOT / "pilot_p1_runs" / "p1_run_extension_50"
EXT_SMOKE_DIR = ROOT / "pilot_p1_runs" / "p1_extension_functional"

# Orden cronologico de los intentos ('' = raiz de p1_functional_smoke). El ultimo registro con clasificacion prevalece.
ATTEMPT_ORDER = ["", "retry1", "remaining16_attempt0_wrong_python", "remaining16", "remaining16_retry2", "remaining12_retry3",
                 "remaining5_retry5", "remaining4_retry6", "c07_retry7", "c05_retry8", "c05_retry9", "c11hybrid_capture1",
                 "c11hybrid_capture2", "pro3_capture", "poly4_launcher"]
BENCHMARKS = ("Verified", "Poly", "Pro")
STRATEGIES = ("bm25", "hybrid", "semantic")
HEADER = ["Benchmark", "Estrategia", "Generaciones", "No aplicables (G)", "Aplicables", "`resolved` (aplicado)",
          "`not_resolved` (aplicado)", "No concluyentes"]
DOC_MARKER = "**Tabla definitiva de las 36 generaciones originales**"
ROUNDS = (20, 30, 50)


def _json(path: Path):
    return json.loads(path.read_bytes().decode("utf-8"))


def discover_attempts(smoke_dir: Path) -> List[str]:
    """Carpetas de intento de la ampliacion (``NN_<etiqueta>``) en orden alfabetico = cronologico."""
    if not smoke_dir.is_dir():
        return []
    return sorted(d.name for d in smoke_dir.iterdir() if d.is_dir() and any(d.glob("c[0-9]*.json")))


def final_records(smoke_dir: Path = SMOKE_DIR, order: Sequence[str] = ATTEMPT_ORDER) -> Dict[str, dict]:
    """cond_id -> ultimo registro funcional con clasificacion (anota la carpeta del intento en ``_attempt``)."""
    final: Dict[str, dict] = {}
    for attempt in order:
        folder = smoke_dir / attempt if attempt else smoke_dir
        for f in sorted(folder.glob("c[0-9]*.json")):
            rec = _json(f)
            if rec.get("classified"):
                rec["_attempt"] = attempt or "."
                final[rec["cond_id"]] = rec
    return final


def _sources(selection: Path) -> Dict[str, str]:
    data = _json(selection)
    items = data.get("population") or data["selected"]            # la poblacion (50) incluye las 12 originales
    return {t["id"]: t["source"] for t in items}


def build_rows(run_dir: Path = RUN_DIR, smoke_dir: Path = SMOKE_DIR, selection: Path = SELECTION,
               order: Sequence[str] = ATTEMPT_ORDER) -> List[dict]:
    """Una fila por condicion generada (36 en la muestra original)."""
    source = _sources(selection)
    final = final_records(smoke_dir, order)
    rows = []
    manifest = run_dir / "RUN_MANIFEST.json"
    task_of = {c["cond_id"]: c["task_id"] for c in _json(manifest)["conditions"]} if manifest.is_file() else {}
    for d in sorted((run_dir / "conditions").iterdir()):
        if not d.is_dir():
            continue
        # condiciones sin generacion o sin filtro G (p. ej. error de API no recuperable) se registran como no evaluables, no se omiten
        gen = _json(d / "generation.json") if (d / "generation.json").is_file() else {"task_id": task_of.get(d.name)}
        app = _json(d / "applicability.json") if (d / "applicability.json").is_file() else {"status": "not_evaluable"}
        rec = final.get(d.name) if app["status"] == "applicable" else None
        ae = (rec or {}).get("apply_evidence") or {}
        rows.append({
            "cond_id": d.name, "task_id": gen["task_id"], "benchmark": source[gen["task_id"]], "strategy": d.name.split("-")[2],
            "applicability_G": app["status"], "outcome": rec["classified"] if rec else "", "apply_status": rec["apply_status"] if rec else "",
            "evidence_source": ae.get("source", ""), "attempt": rec["_attempt"] if rec else "",
            "patch_sha256": app.get("patch_sha256", ""), "run_label": rec["run_label"] if rec else "",
        })
    return rows


def extension_round_of(extension: Path = EXTENSION) -> Dict[str, int]:
    """task_id -> ronda (20, 30 o 50) en la que entra la tarea nueva."""
    return {t["id"]: r["round"] for r in _json(extension)["rounds"] for t in r["new_tasks"]}


def build_extension_rows(run_dir: Path = EXT_RUN_DIR, smoke_dir: Path = EXT_SMOKE_DIR, selection: Path = SELECTION,
                         extension: Path = EXTENSION) -> List[dict]:
    """Filas de la ampliacion, con ``sample='extension'`` y ``round``; el orden de intentos es el de las carpetas ``NN_*``."""
    if not (run_dir / "conditions").is_dir():
        raise FileNotFoundError(f"no existe la ejecucion de la ampliacion: {run_dir}")
    rnd = extension_round_of(extension)
    rows = build_rows(run_dir, smoke_dir, selection, discover_attempts(smoke_dir))
    for r in rows:
        r.update(sample="extension", round=rnd[r["task_id"]])
    return rows


def aggregate(rows: Sequence[dict]) -> List[List[str]]:
    """Filas de la tabla por benchmark y estrategia (mas la fila de totales)."""
    out, total = [], Counter()
    for b in BENCHMARKS:
        for s in STRATEGIES:
            sub = [r for r in rows if r["benchmark"] == b and r["strategy"] == s]
            if not sub:
                continue
            c = Counter()
            for r in sub:
                c["gen"] += 1
                if r["applicability_G"] != "applicable":
                    c["no_app"] += 1
                    continue
                c["app"] += 1
                if r["apply_status"] == "applied" and r["outcome"] == "resolved":
                    c["res"] += 1
                elif r["apply_status"] == "applied" and r["outcome"] == "not_resolved":
                    c["nres"] += 1
                else:
                    c["inc"] += 1
            total.update(c)
            out.append([b, s, c["gen"], c["no_app"], c["app"], c["res"], c["nres"], c["inc"]])
    out.append(["**Total**", "", total["gen"], total["no_app"], total["app"], total["res"], total["nres"], total["inc"]])
    return [[str(x) for x in r] for r in out]


APP_HEADER = ["Generaciones", "Aplicables (G)", "No aplicables (G)", "No evaluables", "% aplicables"]


def _app_counts(rows: Sequence[dict]) -> List[str]:
    n = len(rows)
    a = sum(1 for r in rows if r["applicability_G"] == "applicable")
    na = sum(1 for r in rows if r["applicability_G"] == "not_applicable")
    ne = n - a - na                                           # sin generacion valida o sin filtro G (infraestructura)
    pct = f"{100 * a / (n - ne):.1f} %" if n - ne else "—"    # sobre las condiciones evaluables por G
    return [str(n), str(a), str(na), str(ne), pct]


def applicability_tables(rows: Sequence[dict], by_round: bool = False) -> str:
    """Aplicabilidad (filtro G local, ``git apply --check``) por benchmark x estrategia, por estrategia y por benchmark; con ``by_round`` acumulada por ronda."""
    def table(title, keyfmt, groups):
        lines = [f"**{title}**\n", "| " + " | ".join([keyfmt] + APP_HEADER) + " |", "|" + "---|" * (len(APP_HEADER) + 1)]
        for label, sub in groups:
            if sub:
                lines.append("| " + " | ".join([label] + _app_counts(sub)) + " |")
        return "\n".join(lines) + "\n"
    out = [table("Por benchmark y estrategia", "Benchmark / estrategia",
                 [(f"{b} / {s}", [r for r in rows if r["benchmark"] == b and r["strategy"] == s]) for b in BENCHMARKS for s in STRATEGIES]
                 + [("**Total**", list(rows))]),
           table("Por estrategia", "Estrategia", [(s, [r for r in rows if r["strategy"] == s]) for s in STRATEGIES]),
           table("Por benchmark", "Benchmark", [(b, [r for r in rows if r["benchmark"] == b]) for b in BENCHMARKS])]
    if by_round and rows and "round" in rows[0]:
        for s in (*STRATEGIES, None):
            groups = [(f"hasta la ronda {n}", [r for r in rows if r["round"] <= n and (s is None or r["strategy"] == s)]) for n in ROUNDS]
            out.append(table(f"Acumulada por ronda: {s or 'todas las estrategias'}", "Ronda", groups))
    return "\n".join(out)


def to_markdown(table: Sequence[Sequence[str]]) -> str:
    lines = ["| " + " | ".join(HEADER) + " |", "|" + "---|" * len(HEADER)]
    for r in table:
        cells = list(r)
        if r[0].startswith("**"):                       # fila de totales en negrita, como en la documentacion
            cells = [r[0], r[1]] + [f"**{x}**" for x in r[2:]]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def doc_table(doc_path: Path) -> Optional[List[List[str]]]:
    """Tabla definitiva de la documentacion (la ultima tras ``DOC_MARKER``), como lista de filas normalizadas."""
    text = doc_path.read_text(encoding="utf-8")
    i = text.rfind(DOC_MARKER)
    if i < 0:
        return None
    rows = []
    for line in text[i:].splitlines():
        if not line.startswith("|"):
            if rows:
                break
            continue
        if re.match(r"^\|[-| ]+\|$", line.strip()) or "Benchmark" in line:
            continue
        cells = [c.strip().replace("*", "") for c in line.strip().strip("|").split("|")]
        rows.append(cells)
    return rows


def by_round_sections(original: Sequence[dict], extension: Sequence[dict], pooled: bool) -> List[tuple]:
    """Tablas ACUMULADAS por ronda (20, 30, 50). En ``pooled`` cada ronda incluye las 12 originales; si no, solo las tareas nuevas hasta esa ronda."""
    sections = []
    for n in ROUNDS:
        rows = [r for r in extension if r["round"] <= n]
        label = f"Ronda {n} acumulada: " + (f"12 originales + {len({r['task_id'] for r in rows})} nuevas" if pooled
                                           else f"{len({r['task_id'] for r in rows})} tareas nuevas")
        sections.append((label, (list(original) if pooled else []) + rows))
    return sections


def main(argv: Sequence[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sample", choices=("original", "extension", "pooled"), default="original")
    ap.add_argument("--by-round", action="store_true", help="tablas acumuladas por ronda (20/30/50); solo extension y pooled")
    ap.add_argument("--applicability", action="store_true", help="tablas de aplicabilidad (filtro G) en lugar de las de resultado funcional")
    ap.add_argument("--csv", help="escribe una fila por condicion en este CSV")
    ap.add_argument("--check-doc", help="compara la tabla reconstruida (muestra original) con la de este Markdown")
    args = ap.parse_args(argv)
    out = sys.stdout
    if args.sample == "original":
        rows = build_rows()
        table = aggregate(rows)
        out.write(applicability_tables(rows) if args.applicability else to_markdown(table))
        csv_rows = rows
    else:
        try:
            ext = build_extension_rows()
        except FileNotFoundError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        orig = [dict(r, sample="original", round=0) for r in build_rows()]
        if args.applicability:
            if args.sample == "extension":
                out.write("## Aplicabilidad (filtro G) de la ampliacion: 38 tareas nuevas\n\n" + applicability_tables(ext, args.by_round))
                csv_rows = ext
            else:
                out.write("## Aplicabilidad de la muestra ORIGINAL cerrada (12 tareas)\n\n" + applicability_tables(orig))
                out.write("\n## Aplicabilidad de la AMPLIACION (38 tareas nuevas)\n\n" + applicability_tables(ext, args.by_round))
                out.write("\n## Aplicabilidad del CONJUNTO de 50 tareas (no sustituye a las tablas separadas)\n\n" + applicability_tables(orig + ext, args.by_round))
                csv_rows = orig + ext
            sections = []
        elif args.sample == "extension":
            out.write("## Ampliacion (38 tareas nuevas, 114 condiciones); resultados separados de la muestra original\n\n")
            out.write(to_markdown(aggregate(ext)))
            csv_rows = ext
            sections = by_round_sections(orig, ext, pooled=False)
        else:
            out.write("## Muestra ORIGINAL cerrada (12 tareas, 36 condiciones)\n\n" + to_markdown(aggregate(orig)))
            out.write("\n## AMPLIACION (38 tareas nuevas, 114 condiciones)\n\n" + to_markdown(aggregate(ext)))
            out.write("\n## AGRUPADO (50 tareas, 150 condiciones); no sustituye a las tablas separadas\n\n" + to_markdown(aggregate(orig + ext)))
            csv_rows = orig + ext
            sections = by_round_sections(orig, ext, pooled=True)
        if args.by_round:
            for label, rows in sections:
                out.write(f"\n## {label}\n\n" + to_markdown(aggregate(rows)))
        table = None
    if args.csv:
        path = Path(args.csv)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            w = csv.DictWriter(fh, fieldnames=list(csv_rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(csv_rows)
        print(f"\nCSV: {path} ({len(csv_rows)} condiciones)", file=sys.stderr)
    if args.check_doc:
        if args.sample != "original":
            print("--check-doc solo se define para la muestra original", file=sys.stderr)
            return 2
        expected = doc_table(Path(args.check_doc))
        built = [[c.replace("*", "") for c in r] for r in table]
        if expected is None or expected != built:
            print("DIFERENCIA con la tabla de la documentacion", file=sys.stderr)
            return 1
        print("OK: la tabla reconstruida coincide exactamente con la de la documentacion", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
