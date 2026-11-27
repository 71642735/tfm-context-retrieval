"""Reconstruye la tabla definitiva del piloto P1 (SEARCH/REPLACE) a partir de los artefactos conservados. Solo lee; no ejecuta evaluaciones.

Uso (raiz del repositorio):
    python -m pilot_p1.final_table                       # tabla por benchmark y estrategia (Markdown)
    python -m pilot_p1.final_table --csv reproducibility/pilot-p1/definitive-results.csv
    python -m pilot_p1.final_table --check-doc docs/experiment-log.md   # compara con la tabla de la documentacion (exit 1 si difiere)

Fuentes: ``pilot_p1_runs/p1_run_search_replace_final/conditions/*/{generation,applicability}.json`` (36 generaciones originales, filtro G
local) y los registros funcionales ``c*.json`` de ``pilot_p1_runs/p1_functional_smoke/<intento>/``.

Regla del resultado definitivo de cada condicion: de todos los registros funcionales de intento con clasificacion (``classified``), prevalece
el ULTIMO segun ``ATTEMPT_ORDER`` (orden cronologico de los intentos). Los intentos con error de infraestructura no tienen clasificacion y se
ignoran. Los reintentos no son generaciones y ``poly_control/`` (control positivo) y ``poly_probe/`` (sonda) no se leen.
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

# Orden cronologico de los intentos ('' = raiz de p1_functional_smoke). El ultimo registro con clasificacion prevalece.
ATTEMPT_ORDER = ["", "retry1", "remaining16_attempt0_wrong_python", "remaining16", "remaining16_retry2", "remaining12_retry3",
                 "remaining5_retry5", "remaining4_retry6", "c07_retry7", "c05_retry8", "c05_retry9", "c11hybrid_capture1",
                 "c11hybrid_capture2", "pro3_capture", "poly4_launcher"]
BENCHMARKS = ("Verified", "Poly", "Pro")
STRATEGIES = ("bm25", "hybrid", "semantic")
HEADER = ["Benchmark", "Estrategia", "Generaciones", "No aplicables (G)", "Aplicables", "`resolved` (aplicado)",
          "`not_resolved` (aplicado)", "No concluyentes"]
DOC_MARKER = "**Tabla definitiva de las 36 generaciones originales**"


def _json(path: Path):
    return json.loads(path.read_bytes().decode("utf-8"))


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


def build_rows(run_dir: Path = RUN_DIR, smoke_dir: Path = SMOKE_DIR, selection: Path = SELECTION,
               order: Sequence[str] = ATTEMPT_ORDER) -> List[dict]:
    """Una fila por condicion original (36)."""
    source = {t["id"]: t["source"] for t in _json(selection)["selected"]}
    final = final_records(smoke_dir, order)
    rows = []
    for d in sorted((run_dir / "conditions").iterdir()):
        if not d.is_dir():
            continue
        gen, app = _json(d / "generation.json"), _json(d / "applicability.json")
        rec = final.get(d.name) if app["status"] == "applicable" else None
        ae = (rec or {}).get("apply_evidence") or {}
        rows.append({
            "cond_id": d.name, "task_id": gen["task_id"], "benchmark": source[gen["task_id"]], "strategy": d.name.split("-")[2],
            "applicability_G": app["status"], "outcome": rec["classified"] if rec else "", "apply_status": rec["apply_status"] if rec else "",
            "evidence_source": ae.get("source", ""), "attempt": rec["_attempt"] if rec else "",
            "patch_sha256": app.get("patch_sha256", ""), "run_label": rec["run_label"] if rec else "",
        })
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


def main(argv: Sequence[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--csv", help="escribe una fila por condicion (36) en este CSV")
    ap.add_argument("--check-doc", help="compara la tabla reconstruida con la de este Markdown")
    args = ap.parse_args(argv)
    rows = build_rows()
    table = aggregate(rows)
    sys.stdout.write(to_markdown(table))
    if args.csv:
        path = Path(args.csv)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        print(f"\nCSV: {path} ({len(rows)} condiciones)", file=sys.stderr)
    if args.check_doc:
        expected = doc_table(Path(args.check_doc))
        built = [[c.replace("*", "") for c in r] for r in table]
        if expected is None or expected != built:
            print("DIFERENCIA con la tabla de la documentacion", file=sys.stderr)
            return 1
        print("OK: la tabla reconstruida coincide exactamente con la de la documentacion", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
