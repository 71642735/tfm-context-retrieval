"""Plan de imagenes de la ampliacion del piloto P1 (solo lectura: no descarga, no elimina, no ejecuta contenedores).

Lista, en el orden predeterminado de evaluacion (``pilot_p1/data/extension_selection.json``), la imagen que necesita cada tarea nueva y, con ``--local``,
si ya esta en Podman (``podman images``, solo lectura). Las referencias de Verified y de PolyBench son deterministas; las de SWE-bench Pro se forman con el
dataset (``repo_name``) en la ejecucion, asi que aqui solo se reconocen si ya estan descargadas.

Gestion secuencial (protocolo en ``docs/extension-pilot-p1.md``): de una en una, en este orden; solo se descarga la imagen de una tarea que tenga al menos una
condicion aplicable (filtro G, no un resultado funcional); se evaluan sus condiciones aplicables; se elimina la imagen si no pertenece a la lista
protegida (imagenes del piloto original) y no la necesita la tarea siguiente; antes de cada descarga se comprueban 3 GB libres en ``C:``.

Uso (raiz, ``.venv``):  python -m pilot_p1.image_plan [--round 20|30|50|all] [--local]
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from typing import Dict, List, Optional, Sequence

from pilot_p1 import select_tasks as S


def image_ref(task_id: str, source: str) -> Optional[str]:
    """Referencia de la imagen (``None`` si no es determinista: SWE-bench Pro)."""
    if source == "Verified":
        return "docker.io/swebench/sweb.eval.x86_64." + task_id.replace("__", "_1776_") + ":latest"
    if source == "Poly":
        return "ghcr.io/timesler/swe-polybench.eval.x86_64." + task_id.lower() + ":latest"
    return None


def local_images() -> List[str]:
    out = subprocess.run(["podman", "images", "--format", "{{.Repository}}:{{.Tag}}"], capture_output=True, text=True, encoding="utf-8")
    if out.returncode != 0:
        raise RuntimeError("podman no responde (solo lectura: podman images)")
    return out.stdout.splitlines()


def present(task_id: str, source: str, local: Sequence[str]) -> bool:
    ref = image_ref(task_id, source)
    if ref is not None:
        return ref in local
    return any(task_id.replace("instance_", "")[:60] in x for x in local)       # Pro: se reconoce por el identificador de la instancia


def plan(rounds: Sequence[int] = (20, 30, 50), local: Optional[Sequence[str]] = None) -> List[dict]:
    ext = S.load_extension()
    rows, order = [], 0
    for r in ext["rounds"]:
        for t in r["new_tasks"]:
            order += 1
            if r["round"] not in rounds:
                continue
            rows.append({"order": order, "round": r["round"], "task_id": t["id"], "source": t["source"], "repo": t["repo"],
                         "image": image_ref(t["id"], t["source"]) or "(se forma con el dataset de Pro)",
                         "local": None if local is None else present(t["id"], t["source"], local)})
    return rows


def summary(rows: Sequence[dict]) -> Dict[str, dict]:
    out: Dict[str, dict] = {}
    for r in rows:
        k = f"ronda {r['round']}"
        d = out.setdefault(k, {"tareas": 0, "locales": 0, "por_descargar": 0, "por_fuente": {}})
        d["tareas"] += 1
        if r["local"] is True:
            d["locales"] += 1
        elif r["local"] is False:
            d["por_descargar"] += 1
            d["por_fuente"][r["source"]] = d["por_fuente"].get(r["source"], 0) + 1
    return out


def main(argv: Sequence[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--round", default="all", choices=("20", "30", "50", "all"))
    ap.add_argument("--local", action="store_true", help="comprueba con `podman images` (solo lectura) si la imagen ya esta")
    args = ap.parse_args(argv)
    rounds = (20, 30, 50) if args.round == "all" else (int(args.round),)
    rows = plan(rounds, local_images() if args.local else None)
    print("| # | Ronda | Fuente | Repositorio | Tarea | Imagen | En Podman |\n|---|---|---|---|---|---|---|")
    for r in rows:
        loc = "—" if r["local"] is None else ("sí" if r["local"] else "no")
        print(f"| {r['order']} | {r['round']} | {r['source']} | {r['repo']} | `{r['task_id'][:60]}` | `{r['image'][-70:]}` | {loc} |")
    if args.local:
        print("\nResumen:", summary(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
