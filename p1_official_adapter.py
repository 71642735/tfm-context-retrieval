"""Adaptador del evaluador funcional OFICIAL para el piloto P1 (fase 3B.2). Vive fuera de ``pilot_p1/`` para no romper su aislamiento.

Reutiliza, sin modificarlos, los runners existentes: SWE-bench (``swe_run`` + ``src.downstream.evaluation``) para Verified y
``polybench_runner.py`` / ``probench_runner.py`` para Poly y Pro. No usa ``prepare_repository`` ni ``evaluate_patch`` (``git fetch`` /
``checkout --force`` sobre ``repos/``, ``run_id`` fijo, escritura en ``logs/``).

* ``run_label`` (prefijo ``p1-``) es el unico run_id; logs y resultados solo bajo ``logs_dir`` (directorio del piloto).
* ``git apply --check`` local (``gate_check``, parche exacto y commit base, en temporales aislados) es solo una PRECOMPROBACION de
  aplicabilidad: se guarda en ``evidence["local_apply_check"]`` y NO es evidencia de aplicacion efectiva (``classify_response`` la
  rechaza: ``F.LOCAL_PRECHECK_SOURCE``). Un rechazo local no sustituye al evaluador: la ejecucion oficial se hace siempre.
* Evidencia de aplicacion del evaluador oficial: solo el campo ``patch_successfully_applied`` del informe SWE-bench (Verified,
  ``operation=evaluator_report_field``) y ``patch_applied`` + ``generation`` del informe PolyBench (``True`` = aplicado; ``False`` con
  ``generation=True`` = rechazo efectivo; ``False`` con ``generation=False`` = desconocido). Pro no lo expone: ``apply_status=unknown`` y su
  resultado comunicado se conserva en ``outcome_reported`` (clasificacion final ``apply_undetermined``).
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import threading
import time
from collections import Counter
from pathlib import Path
from typing import Callable, Optional

from pilot_p1 import functional as F
from pilot_p1 import gate as G

ROOT = Path(__file__).resolve().parent
SELECTION = ROOT / "pilot_p1" / "data" / "task_selection.json"
LOCAL_SOURCE = F.LOCAL_PRECHECK_SOURCE
REPORT_SOURCE = "swebench_harness_report"
POLY_SOURCE = "swe_polybench_report"
PRO_LOG_SOURCE = "p1_pro_container_log"
# Solo PolyBench del piloto: ejecuta el runner original de PolyBench tras corregir en proceso el borrado del temporal de
# ``DockerManager.copy_file_to_container`` en Windows (TI-007). Verified y Pro no lo usan.
POLY_LAUNCHER = Path("p1_polybench_launcher.py")
TIMEOUT_S = 1800
_APPLY_ERRORS = re.compile(r"^error: (patch failed: |.+: patch does not apply|.+ already exists in working directory|"
                           r".+: does not exist in index|.+: No such file or directory|.+ does not match index)", re.M)


def _selection_sources() -> dict:
    return {t["id"]: t["source"] for t in json.loads(SELECTION.read_text(encoding="utf-8"))["selected"]}


def parse_git_apply_log(log: str, patch_text: str) -> dict:
    """``git apply -v`` del entryscript de Pro leido del log del contenedor. ``applied``: True solo si TODAS las secciones del parche constan
    como ``Applied patch <fichero> cleanly.`` y no hay ninguna linea ``error:``; False solo si hay un error de ``git apply`` y ninguna
    seccion aplicada (``git apply`` es atomico); en cualquier otro caso None (ambiguo). Las pruebas escriben a ficheros, no a este log."""
    expected = Counter(re.findall(r"^diff --git a/\S+ b/(\S+)", patch_text, re.M))      # fichero -> numero de secciones del parche
    applied_lines = re.findall(r"^Applied patch (.+) cleanly\.$", log, re.M)
    observed = Counter(a.split(" => ")[-1] for a in applied_lines)                       # fichero -> secciones aplicadas
    errors = [ln for ln in log.splitlines() if ln.startswith("error:")]
    git_errors = _APPLY_ERRORS.findall(log)
    n_sections = len(re.findall(r"^diff --git ", patch_text, re.M))
    if expected and observed == expected and sum(expected.values()) == n_sections and not errors:  # mismos ficheros y multiplicidad
        applied, why = True, "todas las secciones del parche constan como aplicadas y sin errores"
    elif git_errors and not applied_lines:
        applied, why = False, "error de git apply y ninguna seccion aplicada"
    else:
        applied, why = None, "log incompleto o ambiguo"
    return {"applied": applied, "reason": why, "sections_expected": n_sections, "files_expected": dict(expected),
            "files_applied": dict(observed), "applied_lines": applied_lines[:50], "error_lines": errors[:20]}


class _ContainerLog(threading.Thread):
    """Lee, sin intervenir en el evaluador, el log del contenedor de ESTA condicion mientras existe (el evaluador de Pro lo lanza con
    ``detach`` y ``remove=True`` y descarta su salida). Se identifica por el montaje de ``/workspace``, cuya ruta contiene el ``run_label``."""
    daemon = True

    def __init__(self, label: str, podman: Callable, interval: float = 0.4):
        super().__init__()
        self.label, self.podman, self.interval = label, podman, interval
        self.stop_flag, self.seen = threading.Event(), set()
        self.container = self.inspect = None
        self.text = ""

    def run(self):
        while True:
            try:
                if self.container is None:
                    for cid in self.podman(["ps", "-q", "--no-trunc"]).stdout.split():
                        if cid in self.seen:
                            continue
                        self.seen.add(cid)
                        ins = self.podman(["inspect", cid, "--format", "{{json .Mounts}}|{{.Config.Image}}"]).stdout.strip()
                        if self.label in ins:
                            self.container, self.inspect = cid, ins
                if self.container is not None:
                    r = self.podman(["logs", self.container])
                    if r.returncode == 0 and (r.stdout or r.stderr):
                        self.text = (r.stdout or "") + (r.stderr or "")
            except Exception:                                         # el sondeo no debe afectar a la evaluacion
                pass
            if self.stop_flag.wait(self.interval):
                return

    def finish(self):
        self.stop_flag.set()
        self.join(10)


def podman_cli(args):
    """Ejecutor por defecto del sondeo de contenedores (CLI de Podman)."""
    return subprocess.run(["podman", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)


class OfficialAdapter:
    is_synthetic = False
    is_official_adapter = True            # lo reconoce ``check_evaluator_allowed`` (habilitacion explicita)
    name = "p1_official_adapter"
    version = "1"

    def __init__(self, logs_dir, *, source_factory: Optional[Callable] = None, sources: Optional[dict] = None,
                 verified_runner: Optional[Callable] = None, subprocess_run: Callable = subprocess.run,
                 container_log_runner: Optional[Callable] = None):
        self.container_log_runner = container_log_runner     # None = sin captura del log del contenedor de Pro
        self.logs_dir = Path(logs_dir).resolve()
        self.source_factory = source_factory
        self.sources = sources
        self.verified_runner = verified_runner or self._run_verified
        self.subprocess_run = subprocess_run

    # ---- evidencia local ---------------------------------------------------------------------
    def _local_apply(self, req: F.EvalRequest) -> dict:
        """Precomprobacion local (NO evidencia de aplicacion efectiva). Solo un parche alterado es un fallo; un fallo de git no bloquea."""
        patch = Path(req.patch_path).read_bytes()
        if hashlib.sha256(patch).hexdigest() != req.patch_sha256:
            raise F.EvaluatorInfraError("el parche en disco no coincide con patch_sha256")
        factory = self.source_factory
        if factory is None:
            from pilot_p1.orchestrator import default_source_factory as factory
        res = G.gate_check(patch, lambda: factory(req.task_id))
        last = res.attempts[-1]
        return {"source": LOCAL_SOURCE, "operation": F.OP_GIT_APPLY, "status": res.status, "exit_code": last.returncode,
                "command": " ".join(last.command[:-1]) + " <patch>", "output_excerpt": (last.stderr or last.stdout)[:500],
                "patch_sha256": req.patch_sha256, "base_commit": req.base_commit, "official_apply_observed": False,
                "scope": "local_precheck_only_not_evidence_of_effective_application"}

    # ---- runners oficiales ------------------------------------------------------------------
    def _run_verified(self, req: F.EvalRequest, patch_text: str):
        import docker
        import swebench.harness.run_evaluation as swe_run
        from src.downstream import evaluation as ev

        instance = swe_run.load_swebench_dataset(instance_ids=[req.task_id])[0]
        spec = swe_run.make_test_spec(instance)
        ev.ensure_podman_image(spec.image)
        pred = {"instance_id": req.task_id, "model_name_or_path": ev.MODEL, "model_patch": patch_text}
        client = docker.from_env()
        log_root = self.logs_dir / "run_evaluation"
        saved = swe_run.RUN_EVALUATION_LOG_DIR
        swe_run.RUN_EVALUATION_LOG_DIR = log_root                 # logs solo en el directorio del piloto (restaurado abajo)
        try:
            raw = ev.run_with_windows_podman_compatibility(test_spec=spec, pred=pred, client=client,
                                                           run_id=req.run_label, timeout=ev.EVALUATION_TIMEOUT)
            if raw is None:
                out = log_root / req.run_label / ev.MODEL.replace("/", "__") / req.task_id / "test_output.txt"
                if not out.exists() or ev.TEST_EXIT_MARKER not in out.read_text(encoding="utf-8", errors="replace"):
                    raise F.EvaluatorInfraError("SWE-bench no devolvio informe ni salida de tests completa")
                raw = ev.recover_report_from_test_output(test_spec=spec, pred=pred, client=client, run_id=req.run_label)
        finally:
            swe_run.RUN_EVALUATION_LOG_DIR = saved
        if raw is None or raw[0] != req.task_id:
            raise F.EvaluatorInfraError("informe SWE-bench ausente o con instance_id inesperado")
        rep = raw[1][req.task_id]
        return bool(rep["resolved"]), rep.get("patch_successfully_applied")

    def _run_runner(self, req: F.EvalRequest, source: str):
        from src.downstream import evaluation as ev
        if source == "Poly":
            py, runner, prefix, extra = ev.POLYBENCH_PYTHON, POLY_LAUNCHER, ev.POLYBENCH_RESULT_PREFIX, []   # lanzador de compatibilidad (TI-007)
        else:
            py, runner, prefix = Path(".venv/Scripts/python.exe"), ev.PROBENCH_RUNNER, ev.PROBENCH_RESULT_PREFIX
            extra = ["--probench-root", str((ROOT / ev.PROBENCH_ROOT).resolve())]
        work = self.logs_dir / source.lower() / req.run_label
        t0 = time.time()
        cmd = [str(ROOT / py), "-X", "utf8", str(ROOT / runner), "--instance-id", req.task_id,
               "--patch-path", str(Path(req.patch_path).resolve()), "--work-dir", str(work.resolve()), *extra]
        sidecar = _ContainerLog(req.run_label, self.container_log_runner) if (source == "Pro" and self.container_log_runner) else None
        if sidecar:
            sidecar.start()
        try:
            p = self.subprocess_run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                    timeout=TIMEOUT_S, cwd=str(ROOT))
        except subprocess.TimeoutExpired:
            raise F.EvaluatorInfraError(f"{source}: tiempo de espera agotado") from None
        except OSError as exc:
            raise F.EvaluatorInfraError(f"{source}: no se pudo ejecutar el runner: {exc}") from None
        finally:
            if sidecar:
                sidecar.finish()
        if p.returncode != 0:
            tail = next((ln.strip() for ln in reversed((p.stderr or "").splitlines()) if ln.strip()), "")      # ultima linea de stderr: la excepcion del runner
            raise F.EvaluatorInfraError(f"{source}: runner con codigo de salida {p.returncode}" + (f": {tail[:240]}" if tail else ""))
        line = next((ln[len(prefix):] for ln in p.stdout.splitlines() if ln.startswith(prefix)), None)
        if line is None:
            raise F.EvaluatorInfraError(f"{source}: el runner no devolvio marcador de resultado")
        try:
            payload = json.loads(line)
            resolved = bool(payload["resolved"])
        except (ValueError, KeyError, TypeError) as exc:
            raise F.EvaluatorInfraError(f"{source}: resultado no valido: {exc}") from None
        if source != "Poly":
            if sidecar is None:
                return resolved, None                                # Pro no informa de la aplicacion
            return (resolved, *self._pro_applied(req, work, sidecar))
        return (resolved, *self._poly_applied(req, work, payload, resolved, t0))

    @staticmethod
    def _pro_applied(req: F.EvalRequest, work: Path, sidecar: "_ContainerLog"):
        """Aplicacion del parche COMPLETO leida del log del contenedor de esta condicion; ambiguo o incompleto -> None (unknown)."""
        log_file = work / "container_log.txt"
        log_file.write_text(f"# run_label: {req.run_label}\n# container_id: {sidecar.container}\n# inspect: {sidecar.inspect}\n# ---\n"
                            f"{sidecar.text}", encoding="utf-8")
        info = {"container_id": sidecar.container, "container_log_file": str(log_file)}
        sent_file = work / "results" / req.task_id / "workspace" / "patch.diff"   # fichero montado en /workspace (el que lee git apply)
        try:
            sent, orig = sent_file.read_bytes(), Path(req.patch_path).read_bytes()
        except OSError:
            return None, {**info, "apply_observation": {"applied": None, "reason": "no se pudo leer el parche enviado al contenedor"}}
        same = sent == orig
        obs = parse_git_apply_log(sidecar.text, sent.decode("utf-8", errors="replace")) if sidecar.container and sidecar.text else \
            {"applied": None, "reason": "sin log del contenedor de esta condicion"}
        info.update(container_patch_sha256=hashlib.sha256(sent).hexdigest(), container_patch_identical_to_original=same, apply_observation=obs)
        return (obs["applied"] if same else None), info

    @staticmethod
    def _poly_applied(req: F.EvalRequest, work: Path, payload: dict, resolved: bool, t0: float):
        """``patch_applied``/``generation`` del informe oficial de ESTA condicion (no de una ejecucion anterior)."""
        expected = (work / "results" / f"{req.task_id}_result.json").resolve()
        try:
            rf = Path(payload["result_file"]).resolve()
            fresh = rf.stat().st_mtime >= t0 - 2                     # escrito durante esta llamada (el directorio es de esta condicion)
            rep = json.loads(rf.read_text(encoding="utf-8"))
        except (KeyError, TypeError, OSError, ValueError) as exc:
            raise F.EvaluatorInfraError(f"Poly: informe oficial ilegible: {exc}") from None
        if rf != expected or not fresh or rep.get("instance_id") != req.task_id or bool(rep.get("resolved")) != resolved:
            raise F.EvaluatorInfraError("Poly: el informe no corresponde a esta condicion o es anterior a la ejecucion")
        pa, gen = rep.get("patch_applied"), rep.get("generation")
        applied = True if pa is True else False if (pa is False and gen is True) else None    # False sin generacion: desconocido
        return applied, {"patch_applied": pa, "generation": gen, "result_file": str(rf)}

    # ---- interfaz FunctionalEvaluator -------------------------------------------------------
    def evaluate(self, req: F.EvalRequest) -> F.EvalResponse:
        if not req.run_label.startswith("p1-"):
            raise F.EvaluatorInfraError("run_label sin prefijo p1-")
        sources = self.sources if self.sources is not None else _selection_sources()
        source = sources.get(req.task_id)
        if source not in ("Verified", "Poly", "Pro"):
            raise F.EvaluatorInfraError(f"fuente desconocida para {req.task_id}: {source!r}")
        local = self._local_apply(req)
        try:
            if source == "Verified":
                out = self.verified_runner(req, Path(req.patch_path).read_text(encoding="utf-8"))
            else:
                out = self._run_runner(req, source)
            resolved, applied, report = out[0], out[1], (out[2] if len(out) > 2 else None)
        except F.EvaluatorInfraError:
            raise
        except Exception as exc:                                 # fallo del entorno (docker, red, datos...), no del modelo
            raise F.EvaluatorInfraError(f"{source}: {type(exc).__name__}: {exc}"[:300]) from None
        status, official = F.UNKNOWN, None
        if isinstance(applied, bool):                            # unica observacion de aplicacion del evaluador oficial
            status = F.APPLIED if applied else F.NOT_APPLIED
            poly, pro = source == "Poly", source == "Pro"
            official = {"source": POLY_SOURCE if poly else PRO_LOG_SOURCE if pro else REPORT_SOURCE, "evaluator": f"swebench:{source}",
                        "evaluator_version": self.version, "operation": F.OP_REPORT_FIELD, "result_field": applied,
                        "command": ("result.json: patch_applied (generation=true)" if poly else
                                    "salida de `git apply -v` del entryscript oficial (log del contenedor)" if pro else
                                    "report.patch_successfully_applied"),
                        "patch_sha256": req.patch_sha256, **(report or {})}
        return F.EvalResponse(F.RESOLVED if resolved else F.NOT_RESOLVED,
                              {"source": source, "official_run": True, "run_label": req.run_label, "local_apply_check": local,
                               **({"official_report": report} if report else {})},
                              "", status, official)
