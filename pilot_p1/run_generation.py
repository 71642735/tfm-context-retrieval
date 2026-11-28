"""Lanzador de generacion y aplicabilidad del piloto P1 (SEARCH/REPLACE v2). RECONSTRUIDO, NO historico.

**Procedencia.** El script con el que se lanzaron las 36 generaciones del 2026-11-13 (run ``p1-real-20261113T114428Z-3dc279d3``) no consta en
el repositorio ni se ha podido recuperar. Este lanzador usa la API publica de ``pilot_p1.orchestrator`` con la configuracion registrada en el
``RUN_MANIFEST.json`` de esa ejecucion (modelo, ``max_output_tokens``, ``thinking_level``, reintentos, seleccion y prompt v2). Su modo
``check`` demuestra, sin API ni escrituras, que esa configuracion reproduce exactamente el manifiesto conservado (``manifest_core_sha256``,
que incluye el sha256 de los 36 prompts). La conversion y el filtro G se han validado ademas por reproduccion sobre las 36 respuestas
conservadas (``pilot_p1.replay_validation``). La generacion con LLM (``generate``) no se ha ejecutado y no es determinista.

Muestras (``--sample``): ``original`` (por defecto; 12 tareas, 36 condiciones; protegida) y ``extension`` (las 38 tareas NUEVAS hasta las 50 del
experimento original = 114 condiciones, en el orden de ``pilot_p1/data/extension_selection.json``; run SEPARADO ``p1_run_extension_*``).

Modos (raiz del repositorio, ``.venv``):
    python -m pilot_p1.run_generation check [--sample extension]       # solo lectura, sin API
    python -m pilot_p1.run_generation expected-core --sample extension [--write]   # huella esperada del manifiesto de la ampliacion
    python -m pilot_p1.run_generation generate --sample extension --out-dir pilot_p1_runs/p1_run_extension_50 [--max-new N]   # API real
    python -m pilot_p1.run_generation gate --sample extension --out-dir pilot_p1_runs/p1_run_extension_50   # filtro G; requiere repos/

API de Gemini: ``google.genai.Client()`` toma la clave del entorno (``GEMINI_API_KEY`` o ``GOOGLE_API_KEY``). No se guarda en ningun fichero.
``generate`` y ``gate`` se niegan a escribir en la ejecucion conservada ``p1_run_search_replace_final``.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import List, Optional, Sequence

from pilot_p1 import orchestrator as O
from pilot_p1 import select_tasks as S

PROTECTED = O.RUNS_ROOT / "p1_run_search_replace_final"
DEFAULT_OUT = {"original": "pilot_p1_runs/p1_run_search_replace_final", "extension": "pilot_p1_runs/p1_run_extension_50"}
EXTENSION_PREFIX = "p1_run_extension_"
KEY_VARS = ("GEMINI_API_KEY", "GOOGLE_API_KEY")


class _NoClient:
    """Cliente nulo para ``check``/``gate``: nunca se llama a la API."""
    is_synthetic = False

    def generate(self, *a, **k):                        # pragma: no cover - no debe llamarse
        raise RuntimeError("este modo no llama a la API")


def _abs(p: str) -> Path:
    path = Path(p)
    return path if path.is_absolute() else (O.PROJECT_ROOT / path)


def _task_ids(sample: str) -> Optional[List[str]]:
    """``None`` = seleccion de la muestra original (por defecto del orquestador); ampliacion: las 38 tareas nuevas, verificadas."""
    if sample == "original":
        return None
    return S.verify_extension(S.load_extension())


def _orchestrator(out: Path, client, sample: str = "original") -> O.Orchestrator:
    return O.Orchestrator(out, client, synthetic=False, require_synthetic=False, prompt_version="v2", task_ids=_task_ids(sample))


def _core(out: Path, sample: str) -> dict:
    return _orchestrator(out, _NoClient(), sample)._prepare()


def check(out: Path, sample: str = "original") -> int:
    """Reconstruye manifiesto y prompts (sin escribir) y los compara con ``RUN_MANIFEST.json`` de ``out`` o, si no existe y la muestra es la
    ampliacion, con la huella esperada guardada en ``extension_selection.json``."""
    manifest_path = out / O.MANIFEST
    core = _core(out, sample)
    if manifest_path.is_file():
        existing = json.loads(manifest_path.read_bytes().decode("utf-8"))
        expected = {k: v for k, v in existing.items() if k not in ("run_id", "created_utc", "manifest_core_sha256")}
        same = O.Orchestrator._core_sha(core) == existing.get("manifest_core_sha256") and core == expected
        label = f"{manifest_path.name} (run {existing['run_id']})"
        sha = existing.get("manifest_core_sha256", "")
    elif sample == "extension":
        sha_expected = S.load_extension().get("expected_manifest_core_sha256")
        if not sha_expected:
            print("la ampliacion no tiene huella esperada: ejecute `expected-core --sample extension --write`", file=sys.stderr)
            return 1
        same = O.Orchestrator._core_sha(core) == sha_expected
        label = "la huella esperada de extension_selection.json (aun no hay run de la ampliacion)"
        sha, expected = sha_expected, {}
    else:
        print(f"no existe {manifest_path}", file=sys.stderr)
        return 1
    if same:
        print(f"OK: la configuracion actual reproduce {label}: {core['n_conditions']} condiciones, modelo {core['model']}, "
              f"thinking {core['thinking_level']}, max_output_tokens {core['max_output_tokens']}, prompt {core['prompt_version']}, "
              f"manifest_core_sha256 {sha[:16]}...")
        return 0
    diff = sorted(k for k in set(core) | set(expected) if core.get(k) != expected.get(k)) if expected else ["manifest_core_sha256"]
    print(f"DIFERENCIA con {label}: campos distintos: {diff}", file=sys.stderr)
    return 1


def expected_core(sample: str, write: bool) -> int:
    if sample != "extension":
        print("expected-core solo se define para la ampliacion", file=sys.stderr)
        return 2
    core = _core(O.RUNS_ROOT / (EXTENSION_PREFIX + "50"), sample)
    sha = O.Orchestrator._core_sha(core)
    print(f"manifest_core_sha256 esperado de la ampliacion: {sha} ({core['n_conditions']} condiciones, {len(core['tasks'])} tareas)")
    if write:
        data = S.load_extension()
        if data.get("expected_manifest_core_sha256") not in (None, sha):
            print("el fichero ya tiene otra huella; no se sobrescribe", file=sys.stderr)
            return 1
        data["expected_manifest_core_sha256"] = sha
        data["expected_manifest_core_info"] = {"model": core["model"], "thinking_level": core["thinking_level"],
                                               "max_output_tokens": core["max_output_tokens"], "prompt_version": core["prompt_version"],
                                               "protocol_version": core["protocol_version"], "selection_hash": core["selection_hash"]}
        S.EXTENSION_PATH.write_bytes((json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        print("guardada en", S.EXTENSION_PATH.name)
    return 0


def _guard(out: Path, sample: str) -> Optional[str]:
    if out.resolve() == PROTECTED.resolve():
        return "se niega a escribir en la ejecucion conservada p1_run_search_replace_final"
    if sample == "extension" and not out.name.startswith(EXTENSION_PREFIX):
        return f"el directorio de la ampliacion debe llamarse {EXTENSION_PREFIX}*"
    return None


def generate(out: Path, sample: str, max_new: Optional[int] = None) -> int:
    msg = _guard(out, sample)
    if msg:
        print(msg, file=sys.stderr)
        return 2
    if not any(os.environ.get(v) for v in KEY_VARS):
        print(f"falta la clave de la API en el entorno ({' o '.join(KEY_VARS)})", file=sys.stderr)
        return 2
    if check(out, sample) != 0:                         # la configuracion debe coincidir con la huella esperada
        return 2
    from pilot_p1.gemini_client import GeminiClient     # importa google.genai solo aqui
    o = _orchestrator(out, GeminiClient(), sample)
    print("generacion:", o.run(max_new))
    print("filtro G:", o.apply_gate())
    return 0


def gate(out: Path, sample: str) -> int:
    msg = _guard(out, sample)
    if msg:
        print(msg, file=sys.stderr)
        return 2
    o = _orchestrator(out, _NoClient(), sample)
    print("filtro G:", o.apply_gate())             # exige una ejecucion existente (RUN_MANIFEST.json) y verifica su integridad
    return 0


def main(argv: Sequence[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode", nargs="?", default="check", choices=("check", "generate", "gate", "expected-core"))
    ap.add_argument("--sample", default="original", choices=("original", "extension"))
    ap.add_argument("--out-dir", default=None, help="por defecto: la ejecucion de la muestra (solo check)")
    ap.add_argument("--max-new", type=int, default=None, help="limita las generaciones nuevas (generate)")
    ap.add_argument("--write", action="store_true", help="expected-core: guarda la huella en extension_selection.json")
    args = ap.parse_args(argv)
    if args.mode in ("generate", "gate") and not args.out_dir:
        ap.error("generate y gate exigen --out-dir (carpeta pilot_p1_runs/p1_run_*)")
    out = _abs(args.out_dir or DEFAULT_OUT[args.sample])
    if args.mode == "check":
        return check(out, args.sample)
    if args.mode == "expected-core":
        return expected_core(args.sample, args.write)
    if args.mode == "generate":
        return generate(out, args.sample, args.max_new)
    return gate(out, args.sample)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
