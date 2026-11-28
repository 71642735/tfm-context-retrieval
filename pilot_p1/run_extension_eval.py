"""Evaluacion funcional AUTONOMA y REANUDABLE de las condiciones aplicables de la ampliacion del piloto P1 (54 en total).

Reutiliza el adaptador oficial validado (``p1_official_adapter.OfficialAdapter``: SWE-bench Verified, PolyBench con el lanzador de compatibilidad de Windows y
SWE-bench Pro con captura del log del contenedor). NO llama a Gemini. Lanzar una vez; si se interrumpe, volver a lanzar el MISMO comando continua.

Orden: rondas 20 -> 30 -> 50 y, dentro de ellas, el orden predeterminado de ``pilot_p1/data/extension_selection.json`` (tareas agrupadas por repositorio);
las condiciones aplicables de cada tarea se evaluan seguidas para reutilizar su imagen. Tras CADA evaluacion se guarda el registro y el progreso; cada intento
(tambien los fallidos por infraestructura) conserva su fichero. No se repiten los resultados con clasificacion; ``apply_undetermined`` queda identificado como
INDETERMINADO (la aplicacion del parche no esta acreditada; no es un fallo funcional concluyente). Un error de infraestructura se reintenta de inmediato y, si fallan
3 intentos seguidos, se detiene el lanzador. La evaluacion termina en la fecha limite (por defecto 2026-12-01 23:59, hora local); lo no evaluado se informa como
``no evaluado por tiempo``. Ninguna tarea se omite ni se reordena en funcion de los resultados.

Espacio: hace falta >= 3 GB libres en ``C:`` para evaluar y, para descargar una imagen que no esta en Podman (tamano desconocido), 3 GB mas disponibles para datos nuevos,
contando el hueco libre dentro del disco virtual de Podman (``ext4.vhdx`` menos lo usado por dentro, reutilizable sin crecer en ``C:``) mas lo que ``C:`` tiene por
encima del margen de 3 GB. Se DETIENE (sin perder nada) si Podman no responde, si falta espacio, tras 3 errores de infraestructura seguidos o ante un error inesperado.

Imagenes: por defecto NO elimina ninguna. Con ``--remove-downloaded`` elimina SOLO las que este lanzador descargo (registradas en ``_logs/image_registry.json`` con id y
digests ANTES de borrarlas, y conservado entre reanudaciones), cuando TODAS las condiciones de las tareas de ese grupo de repositorio estan clasificadas y con su registro
guardado en disco; nunca una imagen presente al primer lanzamiento. Usa ``podman rmi`` sin ``-f``; no ejecuta ``prune`` ni toca volumenes u otros recursos.

Salidas (fuera del run de generacion): ``pilot_p1_runs/p1_extension_functional/NN_eval_auto/`` (``c*.json`` por intento, ``logs/``, ``runner_*.txt``) y ``_logs/``
(``driver.jsonl``, ``progress.json``, ``launcher_state.json``, ``image_registry.json``). ``python -m pilot_p1.final_table --sample extension --by-round`` los lee.

Uso (raiz, ``.venv``):
    python -B -X utf8 -m pilot_p1.run_extension_eval [--dry-run] [--max-tasks N] [--remove-downloaded] [--deadline 2026-12-01T23:59:00]
Salida: 0 completado; 1 error inesperado; 3 detenido por infraestructura/espacio; 5 fecha limite alcanzada.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence

os.environ.setdefault("PYTHONUTF8", "1")                     # los subprocesos (runners de Poly/Pro) heredan UTF-8

from pilot_p1 import final_table as T
from pilot_p1 import functional as F
from pilot_p1 import image_plan as IP
from pilot_p1 import orchestrator as O
from pilot_p1 import select_tasks as S

RUN_DIR = O.RUNS_ROOT / "p1_run_extension_50"
EVAL_DIR = O.RUNS_ROOT / "p1_extension_functional"
DEADLINE = "2026-12-01T23:59:00"
MAX_CONSECUTIVE_INFRA = 3
MIN_FREE_GB = 3.0                                    # margen minimo libre en C:
PULL_INCREMENT_GB = 3.0                              # espacio nuevo que se exige para descargar una imagen (tamano desconocido)
RETRY_PAUSE_S = 20
CONCLUSIVE = ("resolved", "not_resolved", "evaluator_apply_failed")


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Log:
    def __init__(self, folder: Path):
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True)

    def event(self, kind: str, **fields) -> None:
        rec = {"ts": now(), "event": kind, **fields}
        with open(self.folder / "driver.jsonl", "a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
        print(f"[{rec['ts']}] {kind} " + " ".join(f"{k}={v}" for k, v in fields.items()), flush=True)

    def write(self, name: str, obj) -> None:
        (self.folder / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8", newline="\n")

    def read(self, name: str, default):
        f = self.folder / name
        return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else default


# ------------------------------------------------------------------------------------------ plan y registros
def build_plan(run_dir: Path = RUN_DIR) -> List[dict]:
    """Tareas en el orden predeterminado, con sus condiciones APLICABLES (filtro G) en orden de condicion."""
    ext = S.load_extension()
    manifest = json.loads((run_dir / O.MANIFEST).read_bytes().decode("utf-8"))
    task_of = {c["cond_id"]: c["task_id"] for c in manifest["conditions"]}
    applicable: Dict[str, List[str]] = {}
    for cond in sorted(task_of):
        a = run_dir / "conditions" / cond / "applicability.json"
        if a.is_file() and json.loads(a.read_bytes().decode("utf-8"))["status"] == "applicable":
            applicable.setdefault(task_of[cond], []).append(cond)
    return [{"task": t["id"], "round": r["round"], "source": t["source"], "repo": t["repo"], "conds": applicable.get(t["id"], [])}
            for r in ext["rounds"] for t in r["new_tasks"]]


def history(eval_dir: Path) -> Dict[str, dict]:
    """Por condicion: ``final`` (ultimo registro con clasificacion) y numero de intentos fallidos, leidos de TODAS las carpetas de intento (en disco)."""
    out: Dict[str, dict] = {}
    for attempt in T.discover_attempts(eval_dir):
        for f in sorted((eval_dir / attempt).glob("c[0-9]*.json")):
            rec = json.loads(f.read_bytes().decode("utf-8"))
            h = out.setdefault(rec["cond_id"], {"final": None, "failures": 0})
            if rec.get("classified"):
                h["final"] = rec
            else:
                h["failures"] += 1
    return out


def next_attempt_folder(eval_dir: Path) -> str:
    return f"{len(T.discover_attempts(eval_dir)) + 1:02d}_eval_auto"


# ------------------------------------------------------------------------------------------ infraestructura
def free_gb() -> float:
    return shutil.disk_usage("C:/").free / 2 ** 30


def vm_slack_gb() -> float:
    """Hueco reutilizable dentro del disco virtual de Podman: tamano de ``ext4.vhdx`` menos los bytes usados por dentro (``df`` en la VM)."""
    vhdx = Path.home() / ".local/share/containers/podman/machine/wsl/wsldist/podman-machine-default/ext4.vhdx"
    cwd = Path(tempfile.gettempdir()) / "p1_podman_ssh"          # `podman machine ssh` crea un fichero NUL en su directorio: uno fijo, fuera del proyecto
    cwd.mkdir(exist_ok=True)
    r = subprocess.run(["podman", "machine", "ssh", "df -B1 / | tail -1"], capture_output=True, text=True, timeout=90, cwd=str(cwd))
    used = int(r.stdout.strip().splitlines()[-1].split()[2])
    return max(0.0, (vhdx.stat().st_size - used) / 2 ** 30)


def space() -> dict:
    """Espacio disponible: ``C:`` libre y hueco interno del disco virtual (0 si no se puede medir: criterio conservador)."""
    try:
        slack, ok = vm_slack_gb(), True
    except Exception:
        slack, ok = 0.0, False
    return {"host_free_gb": free_gb(), "slack_gb": slack, "slack_measured": ok}


def podman_ok() -> bool:
    try:
        return subprocess.run(["podman", "info"], capture_output=True, timeout=90).returncode == 0
    except Exception:
        return False


def podman_images() -> List[str]:
    return IP.local_images()


def inspect_image(ref: str) -> dict:
    r = subprocess.run(["podman", "image", "inspect", ref, "--format", "{{.Id}}|{{.Digest}}|{{json .RepoDigests}}"], capture_output=True, text=True,
                       encoding="utf-8", timeout=60)
    if r.returncode != 0:
        return {"id": None, "digest": None, "repo_digests": [], "error": (r.stderr or "")[:200]}
    i, d, rd = r.stdout.strip().split("|", 2)
    return {"id": i, "digest": d, "repo_digests": json.loads(rd)}


START_CHECK_IMAGE = "quay.io/podman/hello"


def container_start_check() -> tuple:
    """Arranca un contenedor minimo propio (``remove=True``) por el SDK de Docker, como hacen los evaluadores. Devuelve ``(ok, mensaje)``."""
    try:
        import docker
        docker.from_env(timeout=180).containers.run(START_CHECK_IMAGE, remove=True)
        return True, ""
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"[:300]


def podman_rmi(refs: Sequence[str]) -> int:
    return subprocess.run(["podman", "rmi", *refs], capture_output=True, timeout=600).returncode       # sin -f; nunca prune ni volumenes


# ------------------------------------------------------------------------------------------ precarga de imagenes (TI-012)
PULL_ATTEMPTS = 3                                    # intentos de descarga por imagen (con esperas PULL_WAITS entre ellos)
PULL_WAITS = (30, 90)
PULL_TIMEOUT_S = 3600
PRO_IMAGE_HELPER = Path("external/SWE-bench_Pro/helper_code/image_uri.py")
PRO_DOCKERHUB_USER = "jefzda"                        # el que pasa src/downstream/probench_runner.py al evaluador


def pro_image_ref(task: str, repo: str) -> str:
    """Referencia de la imagen de SWE-bench Pro con la MISMA funcion que usa el evaluador (``get_dockerhub_image_uri``, truncado a 128 caracteres incluido)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("p1_pro_image_uri", PRO_IMAGE_HELPER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return "docker.io/" + mod.get_dockerhub_image_uri(task, PRO_DOCKERHUB_USER, repo)


def preload_ref(task: str, source: str, repo: str) -> Optional[str]:
    """Imagen a precargar con la CLI de Podman. Verified no la necesita (el adaptador ya usa ``ensure_podman_image``); Poly y Pro la descargaba el evaluador por el SDK de Docker,
    cuyos errores de descarga se pierden (``docker-py`` consume el stream sin comprobarlo y falla despues con un 404 de ``images.get``)."""
    if source == "Poly":
        return IP.image_ref(task, source)
    if source == "Pro":
        try:
            return pro_image_ref(task, repo)
        except Exception:
            return None
    return None


def podman_pull(ref: str) -> tuple:
    """``podman pull`` por la CLI. Devuelve ``(codigo, salida completa stdout+stderr)``; un tiempo agotado devuelve el codigo 124."""
    try:
        r = subprocess.run(["podman", "pull", ref], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=PULL_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return 124, f"tiempo de espera agotado ({PULL_TIMEOUT_S} s)"
    except OSError as exc:
        return 127, f"{type(exc).__name__}: {exc}"
    return r.returncode, (r.stdout or "") + "\n" + (r.stderr or "")


# ------------------------------------------------------------------------------------------ evaluacion
def make_request(run_dir: Path, cond: str, task: str, suffix: str) -> F.EvalRequest:
    d = run_dir / "conditions" / cond
    app = json.loads((d / "applicability.json").read_bytes())
    gen = json.loads((d / "generation.json").read_bytes())
    run_id = json.loads((run_dir / O.MANIFEST).read_bytes().decode("utf-8"))["run_id"]
    info = O.default_task_info(task)
    return F.EvalRequest(cond, cond.rsplit("-", 2)[0], task, gen["method"], gen["arm"], str(d / app["input_artifact"]), app["patch_sha256"],
                         f"{run_id}-{cond}-{suffix}", info.get("repo"), info.get("base_commit"))


def evaluate_condition(adapter, req: F.EvalRequest) -> dict:
    rec = {"cond_id": req.cond_id, "task_id": req.task_id, "method": req.method, "run_label": req.run_label}
    t0 = time.time()
    try:
        resp = adapter.evaluate(req)
        cls = F.classify_response(resp, req.patch_sha256)
        rec.update(outcome_reported=resp.outcome, classified=cls.outcome, apply_status=cls.apply_status, evidence_sufficient=cls.evidence_sufficient,
                   reasons=cls.reasons, notes=cls.notes, apply_evidence=F.sanitize_apply_evidence(resp.apply_evidence), evidence=resp.evidence,
                   conclusive=cls.outcome in CONCLUSIVE)
        if cls.outcome not in CONCLUSIVE:
            rec["nota"] = ("INDETERMINADO: la aplicacion del parche por el evaluador no esta acreditada (apply_undetermined); el resultado comunicado se conserva "
                           "en outcome_reported y no es un fallo funcional concluyente")
    except F.EvaluatorInfraError as exc:
        rec["infrastructure_error"] = str(exc)
    except Exception as exc:                                    # error inesperado: se conserva, no se oculta
        rec["unexpected_error"] = f"{type(exc).__name__}: {exc}"[:300]
    rec["seconds"] = round(time.time() - t0, 1)
    return rec


RO_WAITS = (10, 30, 60)                                    # esperas (s) entre reintentos de las consultas de SOLO LECTURA a Podman
UP_WAITS = (15, 45)


def retry(fn: Callable, waits: Sequence[float] = RO_WAITS, sleep: Callable[[float], None] = time.sleep, ok: Callable = lambda r: True):
    """Ejecuta ``fn`` con reintentos limitados y espera (fallos transitorios de solo lectura); relanza el ultimo error si se agotan."""
    err: Exception = RuntimeError("sin intentos")
    for i in range(len(waits) + 1):
        try:
            r = fn()
            if ok(r):
                return r
            err = RuntimeError("resultado no valido")
        except Exception as exc:
            err = exc
        if i < len(waits):
            sleep(waits[i])
    raise err


def reconcile_registry(registry: dict, plan: Sequence[dict], present: Sequence[str], protected: set, inspect: Callable[[str], dict]) -> List[str]:
    """Registra como descargadas por el lanzador las imagenes presentes que corresponden a tareas de la ampliacion (referencia determinista de Verified/Poly),
    no estaban al primer lanzamiento (no protegidas) y no constan en el registro (p. ej. si ``podman images`` fallo justo tras evaluar la tarea)."""
    added = []
    for p in plan:
        refs = []
        ref = IP.image_ref(p["task"], p["source"])
        if ref:
            refs.append(ref)
        if p["source"] == "Poly":
            refs.append(f"docker.io/library/polybench_python_{p['task'].lower()}:latest")    # etiqueta local que crea el evaluador de PolyBench
        for r in refs:
            if r in present and r not in protected and r not in registry:
                try:
                    info = inspect(r)
                except Exception as exc:
                    info = {"id": None, "digest": None, "repo_digests": [], "error": str(exc)[:200]}
                registry[r] = {**info, "task": p["task"], "repo": p["repo"], "downloaded_at": "reconstruido al reanudar (consulta de imagenes fallida tras la tarea)",
                               "reconstructed": True, "removed_at": None}
                added.append(r)
    return added


def drive(run_dir: Path, eval_dir: Path, adapter_factory: Callable[[Path], object], *, deadline: datetime, max_tasks: Optional[int] = None,
          remove_downloaded: bool = False, dry_run: bool = False, space: Callable[[], dict] = space, free: Callable[[], float] = free_gb,
          podman: Callable[[], bool] = podman_ok,
          images: Callable[[], List[str]] = podman_images, inspect: Callable[[str], dict] = inspect_image,
          rmi: Callable[[Sequence[str]], int] = podman_rmi, clock: Callable[[], datetime] = datetime.now,
          sleep: Callable[[float], None] = time.sleep, start_check: Optional[Callable[[], tuple]] = None,
          pull: Optional[Callable[[str], tuple]] = None) -> int:
    pull = pull or podman_pull
    log = Log(eval_dir / "_logs")
    state = log.read("launcher_state.json", {})
    registry: Dict[str, dict] = log.read("image_registry.json", {})            # ref -> id, digests, tarea, descarga y eliminacion (entre reanudaciones)
    plan = build_plan(run_dir)
    hist = history(eval_dir)
    pending = [dict(p, todo=[c for c in p["conds"] if not hist.get(c, {}).get("final")]) for p in plan]    # sin clasificacion = pendiente
    pending = [p for p in pending if p["todo"]]
    log.event("start", tasks_with_pending=len(pending), conditions_pending=sum(len(p["todo"]) for p in pending), deadline=deadline.isoformat(),
              remove_downloaded=remove_downloaded, dry_run=dry_run)
    if dry_run:
        for r in (20, 30, 50):
            sub = [p for p in pending if p["round"] == r]
            print(f"ronda {r}: {len(sub)} tareas, {sum(len(p['todo']) for p in sub)} condiciones pendientes")
        sp = space()
        print(f"disco libre {sp['host_free_gb']:.2f} GB | hueco interno de la VM {sp['slack_gb']:.2f} GB (medido: {sp['slack_measured']}) | "
              f"podman {'ok' if podman() else 'NO responde'}")
        return 0
    def podman_up() -> bool:                                   # `podman info` con reintentos limitados antes de darlo por caido
        try:
            return retry(podman, UP_WAITS, sleep, ok=lambda r: r is True)
        except Exception:
            return False

    def images_r() -> List[str]:                               # `podman images` (solo lectura) con reintentos limitados
        return retry(images, RO_WAITS, sleep)

    if not podman_up():
        log.event("stopped", reason="Podman no responde (podman info)")
        return 3
    if start_check is not None:                                # UNA comprobacion al inicio: que un contenedor arranca por la ruta del SDK de Docker (la de los evaluadores)
        ok, msg = start_check()
        if not ok:
            log.event("stopped", reason=f"los contenedores no arrancan (comprobacion inicial): {msg}")
            return 3
        log.event("start_check_ok")
    try:
        state.setdefault("protected_images", images_r())       # presentes en el primer lanzamiento: nunca se eliminan
    except Exception as exc:
        log.event("stopped", reason=f"no se pudo consultar `podman images` tras varios intentos: {exc}")
        return 3
    log.write("launcher_state.json", state)
    protected = set(state["protected_images"])
    folder = eval_dir / next_attempt_folder(eval_dir)
    done_tasks, consecutive, results = 0, 0, Counter()
    group: Dict[str, List[str]] = {}                           # tareas del grupo de repositorio actual -> imagenes nuevas
    adapter = None

    def progress(**extra):
        log.write("progress.json", {"ts": now(), "attempt_folder": folder.name, "results": dict(results), "tasks_done_this_launch": done_tasks, **extra})

    def tasks_complete(tasks: Sequence[str]) -> bool:
        """Todas las condiciones aplicables de esas tareas clasificadas, con su registro guardado en disco."""
        h = history(eval_dir)
        by_task = {p["task"]: p["conds"] for p in plan}
        return all(h.get(c, {}).get("final") for t in tasks for c in by_task[t])

    def remove(refs: List[str], tasks: Sequence[str], reason: str) -> None:
        refs = [r for r in dict.fromkeys(refs) if r not in protected and r in registry and not registry[r].get("removed_at")]
        if not remove_downloaded or not refs:
            return
        if not tasks_complete(tasks):
            log.event("removal_skipped", reason="hay condiciones de esas tareas sin clasificar o sin registro guardado", tasks=list(tasks), refs=refs)
            return
        for r in refs:                                          # id y digests quedan registrados ANTES de eliminar
            registry[r].update(inspect(r), pre_removal_check=now())
        log.write("image_registry.json", registry)
        rc = rmi(refs)
        for r in refs:
            registry[r].update(removed_at=now() if rc == 0 else None, rmi_rc=rc)
        log.write("image_registry.json", registry)
        log.event("images_removed" if rc == 0 else "images_remove_failed", refs=refs, rc=rc, reason=reason)

    def preload(p: dict, ref: str, before: List[str]) -> bool:
        """Descarga ``ref`` con la CLI (hasta PULL_ATTEMPTS intentos). Cada intento conserva su salida real (``pull_*__pNN.txt``) y su evento; lo descargado se
        registra al instante (id y digests) para la eliminacion segura. ``False`` si se agotan los intentos o falta espacio (el lanzador se detiene)."""
        for n in range(1, PULL_ATTEMPTS + 1):
            if free() < MIN_FREE_GB:
                log.event("stopped", reason="espacio insuficiente en C: antes de descargar la imagen", task=p["task"], ref=ref)
                return False
            t0 = time.time()
            rc, text = pull(ref)
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"pull_{p['task'][:70]}__p{n:02d}.txt").write_text(f"ref: {ref}\nreturncode: {rc}\n--- salida ---\n{text}\n", encoding="utf-8", newline="\n")
            tail = next((ln.strip() for ln in reversed((text or "").splitlines()) if ln.strip()), "")
            log.event("image_pull", task=p["task"], ref=ref, attempt=n, rc=rc, seconds=round(time.time() - t0, 1), error=None if rc == 0 else tail[:400],
                      disk_gb=round(free(), 2))
            if rc == 0:
                try:
                    for r in [x for x in images_r() if x not in before]:
                        if r not in registry or registry[r].get("removed_at"):
                            registry[r] = {**inspect(r), "task": p["task"], "repo": p["repo"], "downloaded_at": now(), "removed_at": None}
                    log.write("image_registry.json", registry)
                except Exception as exc:                        # se registrara tras la tarea o al reanudar (reconcile_registry)
                    log.event("images_unavailable", task=p["task"], error=str(exc)[:200], message="la imagen descargada se registrara despues de evaluar la tarea")
                return True
            if n < PULL_ATTEMPTS:
                sleep(PULL_WAITS[min(n - 1, len(PULL_WAITS) - 1)])
        log.event("stopped", reason=f"no se pudo descargar la imagen tras {PULL_ATTEMPTS} intentos (salida real en pull_*__pNN.txt)", task=p["task"], ref=ref)
        return False

    try:
        repo_of = {p["task"]: p["repo"] for p in plan}
        for t, refs in state.get("downloaded", {}).items():     # migracion: imagenes descargadas por un lanzamiento anterior sin registro de digests
            for r in refs:
                if r not in registry:
                    registry[r] = {**inspect(r), "task": t, "repo": repo_of.get(t), "downloaded_at": "lanzamiento anterior", "removed_at": None}
        log.write("image_registry.json", registry)
        try:
            present = images_r()                                # restos de lanzamientos anteriores (descargados por el lanzador y ya concluidos)
        except Exception as exc:
            log.event("stopped", reason=f"no se pudo consultar `podman images` tras varios intentos: {exc}")
            return 3
        added = reconcile_registry(registry, plan, present, protected, inspect)
        if added:
            log.event("registry_reconciled", refs=added)
            log.write("image_registry.json", registry)
        leftovers: Dict[str, List[str]] = {}
        for r, x in registry.items():
            if r in present and not x.get("removed_at"):
                leftovers.setdefault(x["task"], []).append(r)
        for t, refs in leftovers.items():
            remove(refs, [t], "restos de un lanzamiento anterior")
        for i, p in enumerate(pending):
            if max_tasks is not None and done_tasks >= max_tasks:
                break
            if clock() >= deadline:
                log.event("deadline", message="fecha limite alcanzada: lo no evaluado se informa como no evaluado por tiempo")
                progress(state="deadline")
                return 5
            if not podman_up():
                log.event("stopped", reason="Podman no responde", task=p["task"])
                progress(state="stopped")
                return 3
            try:
                before = images_r()
            except Exception as exc:
                log.event("stopped", reason=f"no se pudo consultar `podman images` tras varios intentos: {exc}", task=p["task"])
                progress(state="stopped")
                return 3
            local = IP.present(p["task"], p["source"], before)
            sp = space()
            available_new = sp["slack_gb"] + sp["host_free_gb"] - MIN_FREE_GB
            if sp["host_free_gb"] < MIN_FREE_GB or (not local and available_new < PULL_INCREMENT_GB):
                log.event("stopped", reason=f"espacio insuficiente: C: {sp['host_free_gb']:.2f} GB libres, hueco interno de la VM {sp['slack_gb']:.2f} GB; "
                                            f"{'se necesitan >= 3 GB libres' if local else 'se necesitan >= 3 GB nuevos disponibles para descargar la imagen'}; "
                                            "liberar espacio o autorizar mas eliminacion de imagenes", task=p["task"], image_local=local)
                progress(state="stopped")
                return 3
            adapter = adapter or adapter_factory(folder)
            log.event("task_start", task=p["task"], round=p["round"], source=p["source"], conditions=p["todo"], image_local=local,
                      host_free_gb=round(sp["host_free_gb"], 2), vm_slack_gb=round(sp["slack_gb"], 2))
            ref = None if local else preload_ref(p["task"], p["source"], p["repo"])
            if ref and not preload(p, ref, before):             # precarga por la CLI de Podman (Poly y Pro); el espacio ya se comprobo arriba
                progress(state="stopped")
                return 3
            for cond in p["todo"]:
                while True:                                     # un error de infraestructura se reintenta de inmediato (cada intento conserva su fichero)
                    if clock() >= deadline:
                        log.event("deadline", message="fecha limite alcanzada durante la tarea")
                        progress(state="deadline")
                        return 5
                    if free() < MIN_FREE_GB:
                        log.event("stopped", reason="espacio insuficiente en C:", task=p["task"])
                        progress(state="stopped")
                        return 3
                    attempt_no = hist.get(cond, {}).get("failures", 0) + 1
                    rec = evaluate_condition(adapter, make_request(run_dir, cond, p["task"], f"x{attempt_no:02d}"))
                    rec.update(round=p["round"], attempt_no=attempt_no, disk_free_gb_after=round(free(), 2))
                    failed = "classified" not in rec
                    folder.mkdir(parents=True, exist_ok=True)
                    name = f"{cond}__intento{attempt_no:02d}_fallido.json" if failed else f"{cond}.json"
                    (folder / name).write_text(json.dumps(rec, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8", newline="\n")
                    label = "infraestructura" if failed else ("indeterminado" if not rec["conclusive"] else rec["classified"])
                    results[label] += 1
                    log.event("condition", cond=cond, result=label, apply_status=rec.get("apply_status"), file=name,
                              error=rec.get("infrastructure_error") or rec.get("unexpected_error"), seconds=rec["seconds"], disk_gb=rec["disk_free_gb_after"])
                    progress(state="running", last=cond)
                    consecutive = consecutive + 1 if failed else 0
                    if failed:
                        hist.setdefault(cond, {"final": None, "failures": 0})["failures"] += 1
                    if consecutive >= MAX_CONSECUTIVE_INFRA or (failed and not podman_up()):
                        log.event("stopped", reason="errores de infraestructura seguidos o Podman no responde", task=p["task"], cond=cond)
                        progress(state="stopped")
                        return 3
                    if not failed:
                        break
                    sleep(RETRY_PAUSE_S)
            try:
                new = [r for r in images_r() if r not in before]
            except Exception as exc:                            # el resultado ya esta guardado; la imagen se registrara al reanudar (reconcile_registry)
                new = []
                log.event("images_unavailable", task=p["task"], error=str(exc)[:200],
                          message="el resultado esta guardado; las imagenes descargadas se registraran al reanudar")
            for r in new:                                       # registro de lo descargado por el lanzador (id y digests), conservado entre reanudaciones
                if r not in registry or registry[r].get("removed_at"):          # una imagen ya registrada por la precarga conserva su fecha de descarga
                    registry[r] = {**inspect(r), "task": p["task"], "repo": p["repo"], "downloaded_at": now(), "removed_at": None}
            if new:
                log.write("image_registry.json", registry)
            group[p["task"]] = new
            done_tasks += 1
            nxt = pending[i + 1]["repo"] if i + 1 < len(pending) else None
            if nxt != p["repo"]:                                # fin del grupo de un repositorio: sus imagenes ya no se reutilizaran
                remove([r for refs in group.values() for r in refs], list(group), f"fin del grupo {p['repo']}")
                group.clear()
        log.event("done" if max_tasks is None else "paused", tasks_done=done_tasks, results=dict(results))
        progress(state="done" if max_tasks is None else "paused")
        return 0
    except Exception as exc:
        log.event("error", error=f"{type(exc).__name__}: {exc}"[:300], trace=traceback.format_exc()[-800:])
        progress(state="error")
        return 1


def real_adapter_factory(folder: Path):
    import p1_official_adapter as A
    om = json.loads(S.MANIFEST_PATH.read_bytes().decode("utf-8"))
    sources = {r["id"]: r["source"] for r in om["population"]}
    cur = {"cond": None, "suffix": "x00"}

    def capturing(cmd, **kw):                                   # conserva stdout/stderr de los runners de Poly y Pro
        p = subprocess.run(cmd, **kw)
        text = f"cmd: {cmd}\nreturncode: {p.returncode}\n--- stdout ---\n{p.stdout}\n--- stderr ---\n{p.stderr}\n"
        (folder / f"runner_{cur['cond']}__{cur['suffix']}.txt").write_text(text, encoding="utf-8")        # un fichero por intento (no se sobrescribe)
        return p

    adapter = A.OfficialAdapter(folder / "logs", sources=sources, subprocess_run=capturing, container_log_runner=A.podman_cli)
    orig = adapter.evaluate

    def evaluate(req):
        cur["cond"], cur["suffix"] = req.cond_id, req.run_label.rsplit("-", 1)[-1]
        folder.mkdir(parents=True, exist_ok=True)
        return orig(req)
    adapter.evaluate = evaluate
    return adapter


def main(argv: Sequence[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max-tasks", type=int, default=None)
    ap.add_argument("--remove-downloaded", action="store_true", help="elimina (podman rmi, sin -f) solo las imagenes descargadas por este lanzador")
    ap.add_argument("--deadline", default=DEADLINE, help="fecha limite local ISO (por defecto 2026-12-01T23:59:00)")
    args = ap.parse_args(argv)
    return drive(RUN_DIR, EVAL_DIR, real_adapter_factory, deadline=datetime.fromisoformat(args.deadline), max_tasks=args.max_tasks,
                 remove_downloaded=args.remove_downloaded, dry_run=args.dry_run, start_check=container_start_check)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
