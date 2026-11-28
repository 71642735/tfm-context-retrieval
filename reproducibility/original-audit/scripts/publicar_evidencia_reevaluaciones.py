"""Copia publicable y anonimizada de la evidencia de las dos reevaluaciones aisladas de la auditoria (2026-11-28).

Uso, desde la raiz del proyecto (con ``pilot_p1_runs/original_recheck_*`` ya generadas por la reevaluacion):
  python -B -X utf8 reproducibility/original-audit/scripts/publicar_evidencia_reevaluaciones.py <usuario_windows> [<forma_corta_8.3>]

Solo LEE los originales; escribe en ``reproducibility/original-audit/{keras-19201-semantic,pytest-5809-bm25}`` y en ``ANONIMIZACION_SHA256.txt``.
Sustituye el usuario de Windows por ``<usuario>`` en los ficheros de texto; parches (``*.diff``) y ``predictions.jsonl`` se copian tal cual;
``dataset.csv`` (datos del benchmark) no se publica y solo consta su hash. Se niega a sobrescribir una copia existente.
Reconstruccion equivalente (rutas relativas) del script temporal con el que se creo la copia actual; no se ha vuelto a ejecutar en esta forma.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

K = Path("pilot_p1_runs/original_recheck_keras19201")
P = Path("pilot_p1_runs/original_recheck_pytest5809")
PR = P / "run_evaluation/recheck-pytest5809-bm25/gemini-3.5-flash-lite/pytest-dev__pytest-5809"
DEST = Path("reproducibility/original-audit")
ITEMS = {
    K / "manifest_originales_antes.json": "manifest-originales-antes.json",
    K / "work/results/keras-team__keras-19201_result.json": "keras-19201-semantic/result.json",
    K / "work/results/keras-team__keras-19201_metrics.json": "keras-19201-semantic/metrics.json",
    K / "work/predictions.jsonl": "keras-19201-semantic/predictions.jsonl",
    K / "runner_stdout.txt": "keras-19201-semantic/runner_stdout.txt",
    K / "runner_stderr.txt": "keras-19201-semantic/runner_stderr.txt",
    K / "work/dataset.csv": None,
    P / "resultado_recheck.json": "pytest-5809-bm25/resultado_recheck.json",
    P / "runner_stdout.txt": "pytest-5809-bm25/runner_stdout.txt",
    P / "runner_stderr.txt": "pytest-5809-bm25/runner_stderr.txt",
    PR / "patch.diff": "pytest-5809-bm25/patch_retenido_por_swebench.diff",
    PR / "report.json": "pytest-5809-bm25/report.json",
    PR / "run_instance.log": "pytest-5809-bm25/run_instance.log",
    PR / "test_output.txt": "pytest-5809-bm25/test_output.txt",
    PR / "eval.sh": "pytest-5809-bm25/eval.sh",
    Path("logs/downstream/keras-team__keras-19201/semantic/patch.diff"): "keras-19201-semantic/patch_original.diff",
    Path("logs/downstream/pytest-dev__pytest-5809/bm25/patch.diff"): "pytest-5809-bm25/patch_definitivo.diff",
    Path("logs/run_evaluation/downstream-bm25/gemini-3.5-flash-lite/pytest-dev__pytest-5809/patch.diff"): "pytest-5809-bm25/patch_evaluado_2026-10-15.diff",
    Path("logs/polybench/keras-team__keras-19201/semantic/results/keras-team__keras-19201_result.json"): "keras-19201-semantic/result_original_2026-10.json",
}


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main(argv) -> int:
    if not argv:
        sys.exit("falta el nombre de usuario de Windows a sustituir")
    if (DEST / "keras-19201-semantic").exists() or (DEST / "pytest-5809-bm25").exists():
        sys.exit("la copia ya existe: no se sobrescribe")
    lines = []
    for src, rel in ITEMS.items():
        data = src.read_bytes()
        if rel is None:
            lines.append(f"{sha(data)}  (no publicado: datos del benchmark)  {src.as_posix()}")
            continue
        if rel.endswith((".diff", "predictions.jsonl")):
            if any(n.encode().lower() in data.lower() for n in argv):
                sys.exit(f"{src} contiene el identificador y debe copiarse tal cual")
            out = data
        else:
            text = data.decode("utf-8")
            for n in argv:
                text = text.replace(n, "<usuario>")
            out = text.encode("utf-8")
        target = DEST / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(out)
        lines.append(f"{sha(data)}  {'=' if out == data else sha(out)}  {rel}  <-  {src.as_posix()}")
    (DEST / "ANONIMIZACION_SHA256.txt").write_text(
        "sha256_original  sha256_publicado(= sin cambios)  fichero  <-  origen\n" + "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    for f in DEST.rglob("*.json"):
        json.loads(f.read_text(encoding="utf-8"))
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
