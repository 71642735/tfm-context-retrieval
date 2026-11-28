"""Reevaluación aislada de pytest-dev__pytest-5809 / BM25 con el parche definitivo conservado (auditoría 2026-11-28).

Uso, desde la raíz del proyecto y con el intérprete ``.venv``:
  python -B -X utf8 reproducibility/original-audit/scripts/reeval_pytest5809.py

Reutiliza ``OfficialAdapter._run_verified`` del piloto P1 (SWE-bench Verified con los logs redirigidos a la carpeta nueva). No escribe en
``logs/`` ni en ``results/``; exige que la carpeta de salida (creada por ``manifest_originales.py``) exista. Sin llamadas a Gemini; la imagen
debe estar ya descargada. Reconstrucción equivalente (rutas relativas) del script que se ejecutó desde un directorio temporal.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))

from p1_official_adapter import OfficialAdapter  # noqa: E402

OUT = ROOT / "pilot_p1_runs" / "original_recheck_pytest5809"
PATCH = ROOT / "logs" / "downstream" / "pytest-dev__pytest-5809" / "bm25" / "patch.diff"


def main() -> None:
    if not OUT.is_dir():
        sys.exit(f"falta {OUT}: ejecuta antes manifest_originales.py")
    patch = PATCH.read_text(encoding="utf-8")
    adapter = OfficialAdapter(OUT)
    req = SimpleNamespace(task_id="pytest-dev__pytest-5809", run_label="recheck-pytest5809-bm25")
    t0 = time.time()
    resolved, applied = adapter._run_verified(req, patch)
    result = {
        "task_id": req.task_id,
        "patch_path": str(PATCH),
        "patch_sha256_disk": hashlib.sha256(PATCH.read_bytes()).hexdigest(),
        "patch_sha256_read_text_LF": hashlib.sha256(patch.encode()).hexdigest(),
        "resolved": resolved,
        "patch_successfully_applied": applied,
        "seconds": round(time.time() - t0, 1),
    }
    (OUT / "resultado_recheck.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
