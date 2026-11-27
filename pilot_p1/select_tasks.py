"""Seleccion determinista de las 12 tareas del piloto P1 (protocolo: docs/downstream-patch-diagnostics.md, 15.4).

Regla (no se modifica): de las 50 tareas de ``results/final_tasks.csv`` (Verified 29, Poly 12, Pro 9) se toman
7 / 3 / 2; dentro de cada fuente se ordenan por ``sha256("42:<original_inst_id>")`` y se cogen las primeras *n*.
El identificador de la lista es ``sha256("\\n".join(ids))[:16]`` con ids completos, en el orden Verified, Poly, Pro.
Hash esperado por el protocolo: ``6dbd0c9f9365690c``. Si no coincide se lanza ``SelectionHashMismatch``: nunca se
sustituye la seleccion en silencio.

Metadatos minimos para reproducir (``data/task_selection.json``): las 50 tareas con su fuente, la regla y el hash.
Calcular la seleccion no necesita red ni el dataset. Solo ``--write`` lee la fuente (Verified/Poly/Pro) del dataset
local en cache (``HF_DATASETS_OFFLINE=1``), y no escribe nada si el hash no coincide.
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path
from typing import Dict, List, Sequence

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = Path(__file__).resolve().parent / "data" / "task_selection.json"
TASKS_CSV = ROOT / "results" / "final_tasks.csv"

SEED = "42"
QUOTAS = (("Verified", 7), ("Poly", 3), ("Pro", 2))
EXPECTED_HASH = "6dbd0c9f9365690c"
METHODS = ("bm25", "semantic", "hybrid")


class SelectionError(RuntimeError):
    pass


class SelectionHashMismatch(SelectionError):
    pass


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def order_key(task_id: str) -> str:
    return _sha(f"{SEED}:{task_id}")


def select(population: Dict[str, str]) -> List[str]:
    """``population``: {original_inst_id: fuente}. Devuelve los 12 ids en el orden Verified, Poly, Pro."""
    out: List[str] = []
    for source, n in QUOTAS:
        ids = sorted((i for i, s in population.items() if s == source), key=order_key)
        if len(ids) < n:
            raise SelectionError(f"fuente {source}: hay {len(ids)} tareas y se piden {n}")
        out.extend(ids[:n])
    return out


def selection_hash(ids: Sequence[str]) -> str:
    return _sha("\n".join(ids))[:16]


def check_selection(ids: Sequence[str]) -> str:
    h = selection_hash(ids)
    if h != EXPECTED_HASH:
        raise SelectionHashMismatch(f"hash de seleccion {h} != {EXPECTED_HASH} (protocolo); no se sustituye la seleccion")
    return h


def conditions(ids: Sequence[str]) -> List[tuple]:
    """36 condiciones = tarea x estrategia, en orden estable."""
    return [(i, m) for i in ids for m in METHODS]


def build_manifest(population: Dict[str, str]) -> dict:
    ids = select(population)
    h = check_selection(ids)
    return {
        "protocol": "docs/downstream-patch-diagnostics.md, seccion 15.4 (P1, borrador no aprobado)",
        "seed": SEED,
        "quotas": {s: n for s, n in QUOTAS},
        "ordering_rule": 'sha256("42:<original_inst_id>") ascendente dentro de cada fuente; se toman las primeras n',
        "hash_rule": 'sha256("\\n".join(ids))[:16], ids completos, orden Verified, Poly, Pro',
        "expected_hash": EXPECTED_HASH,
        "selection_hash": h,
        "population_source": "results/final_tasks.csv; campo `source` de Contextbench/ContextBench (cache local, offline)",
        "population": [{"id": i, "source": population[i]} for i in sorted(population)],
        "selected": [{"id": i, "source": population[i]} for i in ids],
        "methods": list(METHODS),
        "n_conditions": len(ids) * len(METHODS),
    }


def load_manifest(path: Path = MANIFEST_PATH) -> dict:
    return json.loads(Path(path).read_bytes().decode("utf-8"))


def verify_manifest(manifest: dict, tasks_csv: Path = TASKS_CSV) -> List[str]:
    """Recalcula la seleccion desde la poblacion del manifiesto y la contrasta con el protocolo y con final_tasks.csv."""
    pop = {r["id"]: r["source"] for r in manifest["population"]}
    with Path(tasks_csv).open(encoding="utf-8", newline="") as fh:
        csv_ids = [r["original_inst_id"] for r in csv.DictReader(fh)]
    if sorted(csv_ids) != sorted(pop):
        raise SelectionError("la poblacion del manifiesto no coincide con results/final_tasks.csv")
    ids = select(pop)
    check_selection(ids)
    if [r["id"] for r in manifest["selected"]] != ids or manifest["selection_hash"] != EXPECTED_HASH:
        raise SelectionError("el manifiesto guardado no coincide con la seleccion recalculada")
    return ids


def _source_from_dataset(ids: Sequence[str]) -> Dict[str, str]:
    import os
    os.environ.setdefault("HF_DATASETS_OFFLINE", "1")
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from datasets import load_dataset
    ds = {r["original_inst_id"]: r["source"] for r in load_dataset("Contextbench/ContextBench")["train"]}
    return {i: ds[i] for i in ids}


# ---------------------------------------------------------------------------- ampliacion a las 50 tareas
# La muestra ORIGINAL (12 tareas, ``select``, ``EXPECTED_HASH``, ``data/task_selection.json``) no se modifica. La ampliacion usa la misma regla
# (semilla 42, orden por sha256 dentro de cada fuente, primeras n) con cuotas mayores, de modo que cada ronda contiene a la anterior y la
# primera contiene a las 12 originales. Protocolo: docs/extension-pilot-p1.md.
EXTENSION_PATH = Path(__file__).resolve().parent / "data" / "extension_selection.json"
SOURCES = ("Verified", "Poly", "Pro")
EXTENSION_ROUNDS = (
    (20, {"Verified": 12, "Poly": 5, "Pro": 3}, "f26b2f78935c9658"),
    (30, {"Verified": 17, "Poly": 7, "Pro": 6}, "85df31f3b0c7ff78"),
    (50, {"Verified": 29, "Poly": 12, "Pro": 9}, "d4bc70c4adb5fed1"),
)
EXTENSION_EXPECTED_HASH = "297a9294d6c79ad5"   # hash de las 38 tareas nuevas en orden de generacion/evaluacion (ver ``extension_plan``)


def select_quotas(population: Dict[str, str], quotas: Dict[str, int]) -> List[str]:
    """Como ``select`` pero con cuotas arbitrarias; mismo orden de salida (Verified, Poly, Pro)."""
    out: List[str] = []
    for source in SOURCES:
        ids = sorted((i for i, s in population.items() if s == source), key=order_key)
        if len(ids) < quotas[source]:
            raise SelectionError(f"fuente {source}: hay {len(ids)} tareas y se piden {quotas[source]}")
        out.extend(ids[: quotas[source]])
    return out


def _grouped(ids: Sequence[str], repo_of: Dict[str, str]) -> List[str]:
    """Orden predeterminado (independiente de los resultados) de generacion/evaluacion de las tareas NUEVAS de una fuente en una ronda:
    agrupadas por repositorio para reutilizar capas de imagen; los grupos van en el orden de su primera tarea segun el orden hash y,
    dentro del grupo, por orden hash."""
    first: Dict[str, int] = {}
    for pos, i in enumerate(ids):
        first.setdefault(repo_of[i], pos)
    return sorted(ids, key=lambda i: (first[repo_of[i]], ids.index(i)))


def extension_plan(population: Dict[str, str], repo_of: Dict[str, str]) -> dict:
    """Rondas anidadas 20/30/50 y tareas nuevas (respecto a la ronda anterior; la primera, respecto a las 12 originales)."""
    original = select(population)
    seen, rounds, order = set(original), [], []
    previous: List[str] = []
    for n, quotas, expected in EXTENSION_ROUNDS:
        ids = select_quotas(population, quotas)
        h = selection_hash(ids)
        if h != expected:
            raise SelectionHashMismatch(f"ronda {n}: hash {h} != {expected}; no se sustituye la seleccion")
        if not set(previous or original) <= set(ids):
            raise SelectionError(f"ronda {n}: no contiene a la anterior (la seleccion no es anidada)")
        new = [i for i in ids if i not in seen]
        ordered: List[str] = []
        for source in SOURCES:
            ordered.extend(_grouped([i for i in new if population[i] == source], repo_of))
        rounds.append({"round": n, "quotas": quotas, "selection_hash": h, "n_tasks": len(ids), "tasks": ids,
                       "new_tasks": [{"id": i, "source": population[i], "repo": repo_of[i]} for i in ordered]})
        order.extend(ordered)
        seen |= set(ids)
        previous = ids
    return {"original_selection_hash": selection_hash(original), "rounds": rounds, "generation_order": order,
            "extension_hash": selection_hash(order), "n_new_tasks": len(order), "n_conditions": len(order) * len(METHODS)}


def repo_map(tasks_csv: Path = TASKS_CSV) -> Dict[str, str]:
    with Path(tasks_csv).open(encoding="utf-8", newline="") as fh:
        return {r["original_inst_id"]: r["repo"] for r in csv.DictReader(fh)}


def build_extension_manifest(population: Dict[str, str], repo_of: Dict[str, str]) -> dict:
    plan = extension_plan(population, repo_of)
    if plan["extension_hash"] != EXTENSION_EXPECTED_HASH:
        raise SelectionHashMismatch(f"hash de las tareas nuevas {plan['extension_hash']} != {EXTENSION_EXPECTED_HASH}")
    return {
        "protocol": "docs/extension-pilot-p1.md (ampliacion exploratoria del piloto P1; la muestra original de 12 tareas permanece cerrada)",
        "seed": SEED,
        "ordering_rule": 'sha256("42:<original_inst_id>") ascendente dentro de cada fuente; se toman las primeras n de cada cuota (rondas anidadas)',
        "evaluation_order_rule": ("por fuente (Verified, Poly, Pro); dentro de cada fuente agrupadas por repositorio en el orden de su primera tarea "
                                  "segun el orden hash y, dentro del grupo, por orden hash; independiente de los resultados"),
        "population_source": "pilot_p1/data/task_selection.json (50 tareas) y results/final_tasks.csv (repositorios)",
        "methods": list(METHODS), "prompt_version": "v2",
        **plan,
    }


def load_extension(path: Path = EXTENSION_PATH) -> dict:
    return json.loads(Path(path).read_bytes().decode("utf-8"))


def verify_extension(manifest: dict, original_manifest: dict | None = None, tasks_csv: Path = TASKS_CSV) -> List[str]:
    """Recalcula las rondas desde la poblacion y los repositorios y las contrasta con el fichero guardado. Devuelve el orden de generacion."""
    om = original_manifest or load_manifest()
    pop = {r["id"]: r["source"] for r in om["population"]}
    plan = extension_plan(pop, repo_map(tasks_csv))
    for key in ("original_selection_hash", "rounds", "generation_order", "extension_hash", "n_new_tasks", "n_conditions"):
        if manifest.get(key) != plan[key]:
            raise SelectionError(f"el fichero de la ampliacion no coincide con la seleccion recalculada ({key})")
    if manifest["extension_hash"] != EXTENSION_EXPECTED_HASH:
        raise SelectionHashMismatch("hash de las tareas nuevas distinto del esperado")
    return list(plan["generation_order"])


def main(argv: Sequence[str]) -> int:
    if argv and argv[0] in ("--extension-check", "--extension-write"):
        om = load_manifest()
        pop = {r["id"]: r["source"] for r in om["population"]}
        if argv[0] == "--extension-check":
            order = verify_extension(load_extension())
            m = load_extension()
            print(f"OK: ampliacion de {len(order)} tareas nuevas ({len(order) * len(METHODS)} condiciones), hash {m['extension_hash']}")
            for r in m["rounds"]:
                print(f"  ronda {r['round']}: {r['n_tasks']} tareas (hash {r['selection_hash']}), nuevas {len(r['new_tasks'])}")
            return 0
        manifest = build_extension_manifest(pop, repo_map())
        if EXTENSION_PATH.exists():
            print("el fichero de la ampliacion ya existe; no se sobrescribe")
            return 1
        EXTENSION_PATH.write_bytes((json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        print("ampliacion escrita:", EXTENSION_PATH)
        return 0
    if not argv or argv[0] not in ("--check", "--write"):
        print("uso: python -m pilot_p1.select_tasks --check | --write | --extension-check | --extension-write")
        return 2
    if argv[0] == "--check":
        ids = verify_manifest(load_manifest())
        print(f"OK: {len(ids)} tareas, hash {selection_hash(ids)}")
        for i in ids:
            print(" ", i)
        return 0
    with TASKS_CSV.open(encoding="utf-8", newline="") as fh:
        csv_ids = [r["original_inst_id"] for r in csv.DictReader(fh)]
    manifest = build_manifest(_source_from_dataset(csv_ids))        # lanza si el hash no coincide
    if MANIFEST_PATH.exists():
        print("el manifiesto ya existe; no se sobrescribe")
        return 1
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_bytes((json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    print("manifiesto escrito:", MANIFEST_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
