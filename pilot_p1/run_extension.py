"""Ejecucion AUTONOMA y REANUDABLE de las 114 generaciones de la ampliacion del piloto P1 (38 tareas nuevas) y de su conversion y filtro G.

No hace falta supervisarla: lanzar una vez; si se interrumpe, volver a lanzar el MISMO comando continua donde quedo (no regenera nada ya generado).
Usa el orquestador real con la configuracion del protocolo (modelo, parametros, prompt v2, contextos K = 10; huella comprobada con ``run_generation check``).

Fases: (1) comprobaciones previas; (2) prueba de funcionamiento con las 3 primeras condiciones (si son tecnicamente validas se conservan como parte de las
114 y se continua solas); (3) el resto en bloques, vigilando tras cada bloque; (4) filtro G; (5) tablas de aplicabilidad.

Se DETIENE solo ante: clave de API ausente o rechazada (401/403), version del modelo devuelta distinta de la del piloto original, consumo anomalo de API
(tokens acumulados por encima de ``--token-limit``, entrada por encima de lo que permite la longitud del prompt, salida por encima del maximo o razonamiento
inesperado), 5 condiciones consecutivas sin generar por error de API, un error tecnico inesperado, o una tasa de generaciones vacias o sin STOP superior al 40 % a
partir de 10 condiciones (control de consumo y de posible deriva del modelo; NO excluye resultados). Una respuesta vacia, con function_call o MAX_TOKENS es un
resultado legitimo (model_output_error, como en el piloto) y se conserva; la prueba inicial solo valida lo tecnico. No repite generaciones por obtener parches no aplicables.
Una llamada interrumpida sin respuesta guardada se reintenta (decision registrada); un bloqueo de proceso muerto se limpia (registrado).

Registro: ``pilot_p1_runs/p1_extension_logs/`` (``driver.jsonl``, ``status.json``, ``summary.json``, ``applicability_tables.md``), fuera del run para no alterar su
integridad. La clave se toma del entorno (``GEMINI_API_KEY`` o ``GOOGLE_API_KEY``); no se muestra ni se guarda.

Uso (raiz, ``.venv``, con la clave definida en la sesion):
    python -B -X utf8 -m pilot_p1.run_extension [--out-dir pilot_p1_runs/p1_run_extension_50] [--smoke 3] [--chunk 5] [--token-limit 1830000]
Salida: 0 completado; 1 error tecnico; 2 configuracion (clave/huella/directorio); 3 detenido por una vigilancia; 4 otra ejecucion en curso.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import traceback
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence

from pilot_p1 import final_table as T
from pilot_p1 import orchestrator as O
from pilot_p1 import run_generation as R

LOG_DIR = O.RUNS_ROOT / "p1_extension_logs"
ESTIMATED_TOTAL_TOKENS = 913_000                     # 114 generaciones x ~8.0k tokens (medido en las 36 originales)
TOKEN_LIMIT = 2 * 1_000_000 - 170_000                # 1.83 M = 2 x la estimacion
MIN_CHARS_PER_TOKEN = 1.5                            # real en el piloto: 3.38; por debajo de 1.5 la entrada seria anomala
MAX_THINKING = 1000                                  # en el piloto fue 0 (thinking_level=minimal)
MAX_CONSECUTIVE_FAILURES = 5
AUTH_CODES = (401, 403)
RATE_THRESHOLD = 0.40                                # >40 % de generaciones vacias / sin STOP...
RATE_MIN_CONDITIONS = 10                             # ...a partir de 10 condiciones generadas (en el piloto original fue 1/36 = 2.8 %)


# ------------------------------------------------------------------------------------------------ registro
def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(kind: str, **fields) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    rec = {"ts": now(), "event": kind, **fields}
    with open(LOG_DIR / "driver.jsonl", "a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"[{rec['ts']}] {kind} " + " ".join(f"{k}={v}" for k, v in fields.items()), flush=True)


def status(state: str, **fields) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    (LOG_DIR / "status.json").write_text(json.dumps({"ts": now(), "state": state, **fields}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


# ------------------------------------------------------------------------------------------------ lectura del run
def baseline_versions(source: Path = R.PROTECTED) -> set:
    """``model_version`` devueltos por la API en las 36 generaciones del piloto original."""
    out = set()
    for d in (source / "conditions").iterdir():
        g = d / "generation.json"
        if g.is_file():
            out.add(json.loads(g.read_bytes().decode("utf-8")).get("model_version"))
    return out


def scan(out: Path) -> dict:
    """Lee las generaciones y los fallos de generacion del run (solo lectura)."""
    gens, fails = [], []
    for d in sorted((out / "conditions").iterdir()) if (out / "conditions").is_dir() else []:
        gj, fj, pj = d / "generation.json", d / "generation_failed.json", d / "prompt.txt"
        chars = len(pj.read_bytes().decode("utf-8")) if pj.is_file() else 0
        if gj.is_file():
            g = json.loads(gj.read_bytes().decode("utf-8"))
            gens.append({"cond_id": d.name, "status": g.get("status"), "finish_reason": g.get("finish_reason"), "model": g.get("model"),
                         "model_version": g.get("model_version"), "usage": g.get("usage") or {}, "attempts": g.get("attempts") or [],
                         "prompt_chars": chars, "prompt_sha256": g.get("prompt_sha256"), "response_bytes": g.get("response_bytes", 0),
                         "has_parts": g.get("response_parts") is not None})
        elif fj.is_file():
            f = json.loads(fj.read_bytes().decode("utf-8"))
            fails.append({"cond_id": d.name, "codes": [a.get("code") for a in f.get("attempts", [])]})
    return {"gens": gens, "fails": fails}


def n_done(out: Path) -> int:
    s = scan(out)
    return len(s["gens"]) + len(s["fails"])


# ------------------------------------------------------------------------------------------------ vigilancias
def violations(s: dict, baseline: set, token_limit: int = TOKEN_LIMIT, max_output: int = O.MAX_OUTPUT_TOKENS) -> List[str]:
    """Motivos de parada (lista vacia = todo normal)."""
    v: List[str] = []
    for g in s["gens"]:
        if g["model_version"] not in baseline or g["model"] != O.MODEL:
            v.append(f"version del modelo distinta de la del piloto en {g['cond_id']}: {g['model_version']!r} (piloto: {sorted(map(str, baseline))})")
        u = g["usage"]
        if u.get("input", 0) > g["prompt_chars"] / MIN_CHARS_PER_TOKEN + 2000:
            v.append(f"entrada anomala en {g['cond_id']}: {u.get('input')} tokens para {g['prompt_chars']} caracteres")
        if u.get("output", 0) > max_output:
            v.append(f"salida anomala en {g['cond_id']}: {u.get('output')} tokens (maximo {max_output})")
        if u.get("thinking", 0) > MAX_THINKING:
            v.append(f"razonamiento inesperado en {g['cond_id']}: {u.get('thinking')} tokens")
    total = sum(g["usage"].get("total", 0) for g in s["gens"])
    if total > token_limit:
        v.append(f"consumo acumulado anomalo: {total} tokens > {token_limit}")
    n = len(s["gens"])                                  # control de consumo y de posible deriva del modelo; NO es un criterio de exclusion de resultados
    if n >= RATE_MIN_CONDITIONS:
        bad = sum(1 for g in s["gens"] if g["status"] != "ok" or g["finish_reason"] != "STOP")
        if bad / n > RATE_THRESHOLD:
            v.append(f"tasa de respuestas no textuales/vacias/MAX_TOKENS {bad}/{n} = {100 * bad / n:.0f} % > {100 * RATE_THRESHOLD:.0f} % tras {RATE_MIN_CONDITIONS} "
                     "condiciones (control de consumo y deriva; todas las condiciones se conservan)")
    for f in s["fails"]:
        if any(c in AUTH_CODES for c in f["codes"]):
            v.append(f"clave de API rechazada (codigos {f['codes']}) en {f['cond_id']}")
    run = 0
    for c in sorted([g["cond_id"] for g in s["gens"]] + [f["cond_id"] for f in s["fails"]]):
        run = run + 1 if c in {f["cond_id"] for f in s["fails"]} else 0
        if run >= MAX_CONSECUTIVE_FAILURES:
            v.append(f"{MAX_CONSECUTIVE_FAILURES} condiciones consecutivas sin generar por error de API (hasta {c})")
            break
    return v


def smoke_problems(s: dict, n: int, prompt_hashes: Dict[str, str], baseline: set) -> List[str]:
    """Validez tecnica de las primeras ``n`` generaciones (no se juzga si el parche es aplicable)."""
    first = s["gens"][:n]
    if len(first) < n:
        return [f"solo hay {len(first)} generaciones de las {n} de la prueba (fallos: {s['fails']})"]
    p: List[str] = []
    for g in first:                                    # solo validez TECNICA: una respuesta vacia o MAX_TOKENS es un resultado legitimo (model_output_error)
        c = g["cond_id"]
        if not g["usage"].get("input", 0) > 0:
            p.append(f"{c}: uso de tokens no registrado {g['usage']}")
        if len(g["attempts"]) > O.MAX_API_ATTEMPTS:
            p.append(f"{c}: demasiados intentos")
        if g["prompt_sha256"] != prompt_hashes.get(c):
            p.append(f"{c}: el prompt enviado no coincide con el del manifiesto")
        if g["model_version"] not in baseline:
            p.append(f"{c}: version del modelo {g['model_version']!r} distinta de la del piloto")
    return p


# ------------------------------------------------------------------------------------------------ bloqueo de proceso
def _alive(pid: int) -> bool:
    r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH", "/FO", "CSV"], capture_output=True, text=True)
    return f'"{pid}"' in r.stdout


def clear_stale_lock(out: Path, alive: Callable[[int], bool] = _alive) -> Optional[str]:
    """Si queda un bloqueo de un proceso que ya no existe, lo elimina (registrado). Devuelve ``'busy'`` si el proceso sigue vivo."""
    lock = out / O.LOCK
    if not lock.is_file():
        return None
    try:
        pid = int(lock.read_text().split("=")[1].split()[0])
    except Exception:
        return "unreadable"
    if alive(pid):
        return "busy"
    lock.unlink()
    log("stale_lock_removed", pid=pid)
    return "removed"


# ------------------------------------------------------------------------------------------------ ejecucion
def drive(out: Path, make: Callable[[str], object], *, smoke: int = 3, chunk: int = 5, token_limit: int = TOKEN_LIMIT,
          baseline: Optional[set] = None, total: int = 114, alive: Callable[[int], bool] = _alive) -> int:
    baseline = baseline if baseline is not None else baseline_versions()
    lock = clear_stale_lock(out, alive)
    if lock in ("busy", "unreadable"):
        log("blocked", reason=f"bloqueo del run: {lock}")
        return 4
    o = make("stop")

    def step(limit: int) -> dict:
        nonlocal o
        try:
            return o.run(limit)
        except O.InterruptedConditionError as exc:             # llamada iniciada sin respuesta guardada: se reintenta (no hay generacion que repetir)
            log("interrupted_call_retry", detail=str(exc)[:200])
            o = make("retry")
            return o.run(limit)

    try:
        done = n_done(out)
        if done < smoke:
            status("smoke", done=done)
            log("smoke_start", pending=smoke - done)
            step(smoke - done)
        if n_done(out) >= smoke:                                  # la prueba se valida SIEMPRE antes de continuar (tambien al reanudar)
            s = scan(out)
            hashes = {c["cond_id"]: c["prompt_sha256"] for c in json.loads((out / O.MANIFEST).read_bytes().decode("utf-8"))["conditions"]}
            problems = violations(s, baseline, token_limit) + smoke_problems(s, smoke, hashes, baseline)
            if problems:
                log("stopped", phase="smoke", problems=problems)
                status("stopped", phase="smoke", problems=problems)
                return 3
            if done < smoke:
                log("smoke_ok", conditions=[g["cond_id"] for g in s["gens"][:smoke]], model_version=s["gens"][0]["model_version"],
                    tokens=sum(g["usage"].get("total", 0) for g in s["gens"]))
        else:
            log("stopped", phase="smoke", problems=["la prueba no genero las condiciones previstas"])
            return 3
        while True:
            s = scan(out)
            problems = violations(s, baseline, token_limit)
            if problems:
                log("stopped", phase="generation", problems=problems)
                status("stopped", phase="generation", problems=problems, done=n_done(out))
                return 3
            before = n_done(out)
            if before >= total:
                break
            status("generation", done=before, total=total, tokens=sum(g["usage"].get("total", 0) for g in s["gens"]))
            stats = step(chunk)
            after = n_done(out)
            log("chunk", done=after, total=total, stats=stats)
            if after == before:
                log("stopped", phase="generation", problems=["sin progreso tras un bloque"])
                status("stopped", phase="generation", problems=["sin progreso"], done=after)
                return 1
        status("gate", done=n_done(out))
        log("gate_start")
        gate_stats = o.apply_gate()
        log("gate_done", stats=gate_stats)
        s = scan(out)
        problems = violations(s, baseline, token_limit)
        summary = summarize(out, s, baseline, gate_stats)
        if problems:
            log("stopped", phase="final", problems=problems)
            status("stopped", phase="final", problems=problems)
            return 3
        status("done", **{k: summary[k] for k in ("generations", "failed", "tokens")})
        log("done", **{k: summary[k] for k in ("generations", "failed", "tokens", "applicable", "model_versions")})
        return 0
    except Exception as exc:
        log("error", error=f"{type(exc).__name__}: {exc}"[:300], trace=traceback.format_exc()[-800:])
        status("error", error=f"{type(exc).__name__}: {exc}"[:300])
        return 1


def summarize(out: Path, s: dict, baseline: set, gate_stats: dict) -> dict:
    """Resumen, comparacion de versiones del modelo y tablas de aplicabilidad (extension y conjunto de 50)."""
    versions = Counter(str(g["model_version"]) for g in s["gens"])
    summary = {"generations": len(s["gens"]), "failed": len(s["fails"]), "tokens": sum(g["usage"].get("total", 0) for g in s["gens"]),
               "input_tokens": sum(g["usage"].get("input", 0) for g in s["gens"]), "output_tokens": sum(g["usage"].get("output", 0) for g in s["gens"]),
               "status": dict(Counter(g["status"] for g in s["gens"])), "finish_reason": dict(Counter(g["finish_reason"] for g in s["gens"])),
               "non_answers": sum(1 for g in s["gens"] if g["status"] != "ok" or g["finish_reason"] != "STOP"),
               "response_parts_recorded": sum(1 for g in s["gens"] if g.get("has_parts")),
               "model_versions": dict(versions), "pilot_model_versions": sorted(map(str, baseline)),
               "model_version_matches_pilot": set(versions) <= {str(b) for b in baseline}, "gate": gate_stats}
    ext = T.build_extension_rows(run_dir=out)
    orig = [dict(r, sample="original", round=0) for r in T.build_rows()]
    summary["applicable"] = sum(1 for r in ext if r["applicability_G"] == "applicable")
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    tables = ("# Aplicabilidad (filtro G local) de la ampliacion y del conjunto de 50 tareas\n\n"
              "## AMPLIACION (38 tareas nuevas, 114 condiciones)\n\n" + T.applicability_tables(ext, by_round=True) +
              "\n## CONJUNTO de 50 tareas (12 originales + 38 nuevas; la muestra original permanece cerrada y se informa aparte)\n\n" +
              T.applicability_tables(orig + ext, by_round=True))
    (LOG_DIR / "applicability_tables.md").write_text(tables, encoding="utf-8", newline="\n")
    (LOG_DIR / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return summary


def real_factory(out: Path) -> Callable[[str], O.Orchestrator]:
    from pilot_p1.gemini_client import GeminiClient          # importa google.genai solo aqui
    client = GeminiClient()
    task_ids = R._task_ids("extension")

    def make(on_interrupted: str = "stop") -> O.Orchestrator:
        return O.Orchestrator(out, client, synthetic=False, require_synthetic=False, prompt_version="v2", task_ids=task_ids,
                              on_interrupted=on_interrupted)
    return make


def main(argv: Sequence[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out-dir", default=R.DEFAULT_OUT["extension"])
    ap.add_argument("--smoke", type=int, default=3)
    ap.add_argument("--chunk", type=int, default=5)
    ap.add_argument("--token-limit", type=int, default=TOKEN_LIMIT)
    args = ap.parse_args(argv)
    out = R._abs(args.out_dir)
    msg = R._guard(out, "extension")
    if msg:
        log("config_error", reason=msg)
        return 2
    if not any(os.environ.get(v) for v in R.KEY_VARS):          # solo se comprueba la presencia; el valor nunca se muestra
        log("config_error", reason=f"falta la clave de la API en el entorno ({' o '.join(R.KEY_VARS)})")
        return 2
    if R.check(out, "extension") != 0:
        log("config_error", reason="la configuracion no reproduce la huella esperada")
        return 2
    if shutil.disk_usage(str(out.anchor or "C:\\")).free < 1 << 30:
        log("config_error", reason="menos de 1 GB libre en disco")
        return 2
    log("start", out=out.name, smoke=args.smoke, chunk=args.chunk, token_limit=args.token_limit, pilot_model_versions=sorted(map(str, baseline_versions())))
    return drive(out, real_factory(out), smoke=args.smoke, chunk=args.chunk, token_limit=args.token_limit)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
