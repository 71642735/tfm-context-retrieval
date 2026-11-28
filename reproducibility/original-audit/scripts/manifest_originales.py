"""Manifiesto SHA-256 de los originales del experimento downstream antes/después de las reevaluaciones (auditoría 2026-11-28).

Uso, desde la raíz del proyecto:
  python -B -X utf8 reproducibility/original-audit/scripts/manifest_originales.py              # crea las dos carpetas nuevas y su manifiesto
  python -B -X utf8 reproducibility/original-audit/scripts/manifest_originales.py --verificar  # comprueba que los originales no cambiaron

Solo lee los originales. Reconstrucción equivalente (rutas relativas) del script que se ejecutó desde un directorio temporal.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import sys
from pathlib import Path

BASE = Path("pilot_p1_runs")
DIRS = [BASE / "original_recheck_keras19201", BASE / "original_recheck_pytest5809"]
ROOTS = [
    "logs/polybench/keras-team__keras-19201",
    "logs/downstream/keras-team__keras-19201/semantic",
    "logs/downstream/pytest-dev__pytest-5809/bm25",
    "logs/run_evaluation/downstream-bm25/gemini-3.5-flash-lite/pytest-dev__pytest-5809",
    "logs/run_evaluation/pilot-bm25/gemini-3.5-flash-lite/pytest-dev__pytest-5809",
]
MANIFEST = "manifest_originales_antes.json"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collect() -> dict:
    files = ["results/downstream_results_final.jsonl"]
    files += [p.as_posix() for r in ROOTS for p in sorted(Path(r).rglob("*")) if p.is_file()]
    return {f: {"sha256": sha(Path(f)), "bytes": Path(f).stat().st_size} for f in files}


def crear() -> None:
    for d in DIRS:
        if d.exists():
            sys.exit(f"ya existe {d}: no se sobrescribe")
    pk = Path("logs/downstream/keras-team__keras-19201/semantic/patch.diff")
    pp = Path("logs/downstream/pytest-dev__pytest-5809/bm25/patch.diff")
    ev = Path(ROOTS[3]) / "patch.diff"
    doc = {
        "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "patches": {
            "keras_19201_semantic": {"path": pk.as_posix(), "sha256_disk": sha(pk),
                                     "sha256_read_text_LF": hashlib.sha256(pk.read_text(encoding="utf-8").encode()).hexdigest()},
            "pytest_5809_bm25_definitive": {"path": pp.as_posix(), "sha256_disk": sha(pp),
                                            "sha256_read_text_LF": hashlib.sha256(pp.read_text(encoding="utf-8").encode()).hexdigest()},
            "pytest_5809_bm25_evaluated_originally": {"path": ev.as_posix(), "sha256_disk": sha(ev)},
        },
        "files": collect(),
    }
    for d in DIRS:
        d.mkdir(parents=True)
        (d / MANIFEST).write_text(json.dumps(doc, indent=1), encoding="utf-8")
    print("ficheros en el manifiesto:", len(doc["files"]))


def verificar() -> None:
    man = json.loads((DIRS[0] / MANIFEST).read_text(encoding="utf-8"))["files"]
    cambiados = [f for f, v in man.items() if not Path(f).is_file() or sha(Path(f)) != v["sha256"]]
    print(f"originales verificados: {len(man)} | modificados: {cambiados}")
    sys.exit(1 if cambiados else 0)


if __name__ == "__main__":
    verificar() if "--verificar" in sys.argv else crear()
