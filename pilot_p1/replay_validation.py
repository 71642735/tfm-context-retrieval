"""Validacion SIN API del lanzador reconstruido: rehace la conversion y el filtro G sobre las respuestas conservadas del piloto.

Un cliente de reproduccion (``ReplayClient``) devuelve, para cada prompt, la respuesta GUARDADA de la ejecucion original (se localiza por el sha256 del
prompt serializado); el orquestador real hace el resto (prompts v2, formato, conversion SEARCH/REPLACE -> diff y filtro G con ``git apply --check`` sobre
copias temporales) en un directorio NUEVO e independiente. Despues se compara, condicion a condicion y byte a byte, con los artefactos historicos. No
llama a ninguna API, no escribe en la ejecucion original ni en ``repos/``.

Uso (raiz, ``.venv``):
    python -m pilot_p1.replay_validation --out-dir pilot_p1_runs/p1_run_validation_replay [--report <json>]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from pilot_p1 import orchestrator as O
from pilot_p1 import prompts as P
from pilot_p1.client import ClientResponse

SOURCE_RUN = O.RUNS_ROOT / "p1_run_search_replace_final"
COMPARED = ("prompt.txt", "response.txt", "format_metrics.json", "conversion.json", "diff.patch", "applicability.json")


class UnknownPrompt(RuntimeError):
    pass


class ReplayClient:
    """Devuelve la respuesta guardada de la ejecucion original para cada prompt. ``is_synthetic = False`` (no es un simulacro: son las respuestas reales)."""
    is_synthetic = False

    def __init__(self, source_run: Path = SOURCE_RUN):
        self.by_prompt: Dict[str, Path] = {}
        for d in sorted((source_run / "conditions").iterdir()):
            if (d / "generation.json").is_file():
                self.by_prompt[O.sha256_bytes((d / "prompt.txt").read_bytes())] = d
        self.calls: List[str] = []

    def generate(self, prompt: str, *, model: str, max_output_tokens: int, thinking_level: str) -> ClientResponse:
        key = O.sha256_bytes(P.serialize_prompt(prompt))
        d = self.by_prompt.get(key)
        if d is None:
            raise UnknownPrompt(f"no hay respuesta guardada para el prompt {key[:12]}...")
        g = json.loads((d / "generation.json").read_bytes().decode("utf-8"))
        u = g.get("usage") or {}
        self.calls.append(d.name)
        return ClientResponse(text=(d / "response.txt").read_bytes().decode("utf-8"), input_tokens=u.get("input", 0), output_tokens=u.get("output", 0),
                              thinking_tokens=u.get("thinking", 0), total_tokens=u.get("total", 0), model_version=g.get("model_version"),
                              finish_reason=g.get("finish_reason"))


def _without_timing(raw: bytes):
    """Objeto JSON sin las duraciones medidas (``attempts[].duration_s``): unico campo no determinista de los artefactos derivados."""
    obj = json.loads(raw.decode("utf-8"))
    for att in obj.get("attempts", []) if isinstance(obj, dict) else []:
        if isinstance(att, dict):
            att.pop("duration_s", None)
    return obj


def _diff_keys(a: bytes, b: bytes) -> List[str]:
    try:
        ja, jb = json.loads(a.decode("utf-8")), json.loads(b.decode("utf-8"))
        return sorted(k for k in set(ja) | set(jb) if ja.get(k) != jb.get(k))
    except Exception:
        return ["(contenido no JSON)"]


def compare(source_run: Path, replay_run: Path, names: Sequence[str] = COMPARED) -> dict:
    """Comparacion byte a byte de los artefactos deterministas de cada condicion."""
    per_file = {n: {"identical": 0, "identical_except_timing": 0, "different": 0, "missing_in_replay": 0, "missing_in_source": 0} for n in names}
    details: List[dict] = []
    conds = sorted(d.name for d in (source_run / "conditions").iterdir() if d.is_dir())
    for c in conds:
        for n in names:
            a, b = source_run / "conditions" / c / n, replay_run / "conditions" / c / n
            if not a.is_file() and not b.is_file():
                per_file[n]["identical"] += 1                            # p. ej. diff.patch no existe si no hubo parche en ninguno
            elif not b.is_file():
                per_file[n]["missing_in_replay"] += 1
                details.append({"cond_id": c, "file": n, "problem": "falta en la reproduccion"})
            elif not a.is_file():
                per_file[n]["missing_in_source"] += 1
                details.append({"cond_id": c, "file": n, "problem": "falta en el original"})
            elif a.read_bytes() == b.read_bytes():
                per_file[n]["identical"] += 1
            elif n.endswith(".json") and _without_timing(a.read_bytes()) == _without_timing(b.read_bytes()):
                per_file[n]["identical_except_timing"] += 1                 # solo difiere la duracion medida del filtro G
            else:
                per_file[n]["different"] += 1
                details.append({"cond_id": c, "file": n, "problem": "distinto", "campos": _diff_keys(a.read_bytes(), b.read_bytes())})
    status = {}
    for c in conds:
        for label, run in (("source", source_run), ("replay", replay_run)):
            p = run / "conditions" / c / "applicability.json"
            status.setdefault(c, {})[label] = json.loads(p.read_bytes().decode("utf-8"))["status"] if p.is_file() else None
    mismatched = sorted(c for c, s in status.items() if s["source"] != s["replay"])
    applicable = sorted(c for c, s in status.items() if s["source"] == "applicable")
    return {"conditions": len(conds), "files": per_file, "applicability_status_mismatches": mismatched,
            "applicable_in_source": len(applicable), "applicable_in_replay": sum(1 for s in status.values() if s["replay"] == "applicable"),
            "identical_everywhere": not details and not mismatched, "details": details}


def replay(out_dir: Path, source_run: Path = SOURCE_RUN) -> dict:
    out = Path(out_dir)
    if out.resolve() == source_run.resolve():
        raise ValueError("el directorio de reproduccion no puede ser la ejecucion original")
    if out.exists() and any(out.iterdir()):
        raise ValueError(f"el directorio de reproduccion debe estar vacio o no existir: {out}")
    client = ReplayClient(source_run)
    o = O.Orchestrator(out, client, synthetic=False, require_synthetic=False, prompt_version="v2")
    stats = o.run()
    gate = o.apply_gate()
    report = compare(source_run, O.validate_output_dir(out, synthetic=False))
    report.update(replay_run=str(out.name), source_run=str(source_run.name), generation_stats=stats, gate_stats=gate,
                  replayed_calls=len(client.calls), api_calls=0)
    return report


def main(argv: Sequence[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out-dir", required=True, help="directorio NUEVO pilot_p1_runs/p1_run_<nombre>")
    ap.add_argument("--report", help="escribe el informe JSON en esta ruta")
    args = ap.parse_args(argv)
    out = Path(args.out_dir)
    out = out if out.is_absolute() else O.PROJECT_ROOT / out
    rep = replay(out)
    if args.report:
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(json.dumps(rep, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in rep.items() if k != "details"}, indent=2, ensure_ascii=False))
    for d in rep["details"][:20]:
        print("  ", d)
    return 0 if rep["identical_everywhere"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
