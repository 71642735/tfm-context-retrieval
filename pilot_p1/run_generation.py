"""Lanzador de generacion y aplicabilidad del piloto P1 (SEARCH/REPLACE v2). RECONSTRUIDO, NO historico.

**Procedencia.** El script con el que se lanzaron las 36 generaciones del 2026-11-13 (run ``p1-real-20261113T114428Z-3dc279d3``) no consta en
el repositorio ni se ha podido recuperar. Este lanzador usa la API publica de ``pilot_p1.orchestrator`` con la configuracion registrada en el
``RUN_MANIFEST.json`` de esa ejecucion (modelo, ``max_output_tokens``, ``thinking_level``, reintentos, seleccion y prompt v2). Su modo
``check`` demuestra, sin API ni escrituras, que esa configuracion reproduce exactamente el manifiesto conservado (``manifest_core_sha256``,
que incluye el sha256 de los 36 prompts). Los modos ``generate`` y ``gate`` NO se han ejecutado al incorporarlo y no pueden demostrarse
equivalentes al procedimiento historico (la generacion con LLM tampoco es determinista).

Modos (raiz del repositorio, ``.venv``):
    python -m pilot_p1.run_generation check                         # por defecto; solo lectura, sin API
    python -m pilot_p1.run_generation generate --out-dir pilot_p1_runs/p1_run_<nombre>   # API real; carpeta NUEVA
    python -m pilot_p1.run_generation gate --out-dir pilot_p1_runs/p1_run_<nombre>       # filtro G (git apply --check); requiere repos/

API de Gemini: ``google.genai.Client()`` toma la clave del entorno (``GEMINI_API_KEY`` o ``GOOGLE_API_KEY``). No se guarda en ningun fichero.
``generate`` y ``gate`` se niegan a escribir en la ejecucion conservada ``p1_run_search_replace_final``.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Optional, Sequence

from pilot_p1 import orchestrator as O

PROTECTED = O.RUNS_ROOT / "p1_run_search_replace_final"
DEFAULT_OUT = "pilot_p1_runs/p1_run_search_replace_final"
KEY_VARS = ("GEMINI_API_KEY", "GOOGLE_API_KEY")


class _NoClient:
    """Cliente nulo para ``check``: nunca se llama a la API."""
    is_synthetic = False

    def generate(self, *a, **k):                        # pragma: no cover - no debe llamarse
        raise RuntimeError("el modo check no llama a la API")


def _abs(p: str) -> Path:
    path = Path(p)
    return path if path.is_absolute() else (O.PROJECT_ROOT / path)


def _orchestrator(out: Path, client) -> O.Orchestrator:
    return O.Orchestrator(out, client, synthetic=False, require_synthetic=False, prompt_version="v2")


def check(out: Path) -> int:
    """Reconstruye manifiesto y prompts (sin escribir) y los compara con ``RUN_MANIFEST.json`` de ``out``."""
    manifest_path = out / O.MANIFEST
    existing = json.loads(manifest_path.read_bytes().decode("utf-8"))
    core = _orchestrator(out, _NoClient())._prepare()
    expected = {k: v for k, v in existing.items() if k not in ("run_id", "created_utc", "manifest_core_sha256")}
    same = O.Orchestrator._core_sha(core) == existing.get("manifest_core_sha256") and core == expected
    if same:
        print(f"OK: la configuracion actual reproduce {manifest_path.name} (run {existing['run_id']}): "
              f"{core['n_conditions']} condiciones, modelo {core['model']}, thinking {core['thinking_level']}, "
              f"max_output_tokens {core['max_output_tokens']}, prompt {core['prompt_version']}, manifest_core_sha256 {existing['manifest_core_sha256'][:16]}...")
        return 0
    diff = sorted(k for k in set(core) | set(expected) if core.get(k) != expected.get(k))
    print(f"DIFERENCIA con {manifest_path}: campos distintos: {diff}", file=sys.stderr)
    return 1


def _guard(out: Path) -> Optional[str]:
    if out.resolve() == PROTECTED.resolve():
        return "se niega a escribir en la ejecucion conservada p1_run_search_replace_final"
    return None


def generate(out: Path) -> int:
    msg = _guard(out)
    if msg:
        print(msg, file=sys.stderr)
        return 2
    if not any(os.environ.get(v) for v in KEY_VARS):
        print(f"falta la clave de la API en el entorno ({' o '.join(KEY_VARS)})", file=sys.stderr)
        return 2
    from pilot_p1.gemini_client import GeminiClient     # importa google.genai solo aqui
    o = _orchestrator(out, GeminiClient())
    print("generacion:", o.run())
    print("filtro G:", o.apply_gate())
    return 0


def gate(out: Path) -> int:
    msg = _guard(out)
    if msg:
        print(msg, file=sys.stderr)
        return 2
    o = _orchestrator(out, _NoClient())
    print("filtro G:", o.apply_gate())             # exige una ejecucion existente (RUN_MANIFEST.json) y verifica su integridad
    return 0


def main(argv: Sequence[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode", nargs="?", default="check", choices=("check", "generate", "gate"))
    ap.add_argument("--out-dir", default=None, help=f"por defecto {DEFAULT_OUT} (solo check)")
    args = ap.parse_args(argv)
    if args.mode != "check" and not args.out_dir:
        ap.error("generate y gate exigen --out-dir (carpeta pilot_p1_runs/p1_run_*)")
    out = _abs(args.out_dir or DEFAULT_OUT)
    return {"check": check, "generate": generate, "gate": gate}[args.mode](out)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
