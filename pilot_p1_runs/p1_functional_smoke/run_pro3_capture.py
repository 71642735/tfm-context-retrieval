"""Evaluacion funcional de las 16 condiciones restantes (19 aplicables - 3 ya evaluadas). Uso (raiz, entorno original):
    $env:PYTHONUTF8='1'; python pilot_p1_runs/p1_functional_smoke/run_remaining16.py
Mismos diff.patch; salidas en remaining16/ (las de las 3 primeras condiciones no se tocan). Un error de infraestructura se registra y se continua.
Se puede relanzar: salta las condiciones que ya tienen su .json."""
import json, os, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
from p1_official_adapter import OfficialAdapter
from pilot_p1 import functional as F
from pilot_p1.orchestrator import default_task_info

OUT = ROOT / "pilot_p1_runs" / "p1_functional_smoke" / "pro3_capture"
OUT.mkdir(exist_ok=True)
RUN = ROOT / "pilot_p1_runs" / "p1_run_search_replace_final"
ONLY = ['c10-8858e7df-bm25-E1', 'c11-26723e00-bm25-E1', 'c11-26723e00-semantic-E1']
DONE = set()
run_id = json.loads((RUN / "RUN_MANIFEST.json").read_text(encoding="utf-8"))["run_id"]
conds = []
for d in sorted((RUN / "conditions").iterdir()):
    a = json.loads((d / "applicability.json").read_bytes())
    if d.name in ONLY:
        conds.append(d.name)
print("PYTHONUTF8 =", os.environ.get("PYTHONUTF8"), "| utf8_mode =", sys.flags.utf8_mode, "| condiciones:", len(conds), flush=True)
current = {}


def podman_ok():
    try:
        return subprocess.run(["podman", "info"], capture_output=True, timeout=90).returncode == 0
    except Exception:
        return False


def disk_free_gb():
    import shutil
    return round(shutil.disk_usage("C:/").free / 2**30, 2)


def free_gb():
    import ctypes
    class M(ctypes.Structure):
        _fields_ = [("l", ctypes.c_ulong), ("p", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("t", "a", "pt", "pa", "vt", "va", "x")]
    m = M(); m.l = ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return round(m.a / 2**30, 1)


def capturing_run(cmd, **kw):
    p = subprocess.run(cmd, **kw)
    (OUT / f"runner_{current['cond']}.txt").write_text(
        f"cmd: {cmd}\nreturncode: {p.returncode}\n--- stdout ---\n{p.stdout}\n--- stderr ---\n{p.stderr}\n", encoding="utf-8")
    return p


adapter = OfficialAdapter(OUT / "logs", subprocess_run=capturing_run, container_log_runner=__import__("p1_official_adapter").podman_cli)
for cond in conds:
    if (OUT / f"{cond}.json").exists():
        continue
    if disk_free_gb() < 3.0:
        print("DISCO < 3 GB antes de", cond, "->", disk_free_gb(), "GB DETENIDO", flush=True)
        break
    print("antes de", cond, "| disco libre", disk_free_gb(), "GB | RAM libre", free_gb(), "GB", flush=True)
    if not podman_ok():
        print("PODMAN CAIDO antes de", cond, "-> DETENIDO", flush=True)
        break
    current["cond"] = cond
    d = RUN / "conditions" / cond
    app = json.loads((d / "applicability.json").read_bytes())
    gen = json.loads((d / "generation.json").read_bytes())
    task = gen["task_id"]
    info = default_task_info(task)
    req = F.EvalRequest(cond, cond.rsplit("-", 2)[0], task, gen["method"], gen["arm"], str(d / app["input_artifact"]),
                        app["patch_sha256"], f"{run_id}-{cond}-rc3", info.get("repo"), info.get("base_commit"))
    rec = {"cond_id": cond, "task_id": task, "method": gen["method"], "run_label": req.run_label}
    t0 = time.time()
    try:
        resp = adapter.evaluate(req)
        cls = F.classify_response(resp, req.patch_sha256)
        rec.update(outcome_reported=resp.outcome, classified=cls.outcome, apply_status=cls.apply_status,
                   evidence_sufficient=cls.evidence_sufficient, reasons=cls.reasons, notes=cls.notes,
                   apply_evidence=F.sanitize_apply_evidence(resp.apply_evidence), evidence=resp.evidence)
    except F.EvaluatorInfraError as exc:
        rec.update(infrastructure_error=str(exc))
    except Exception as exc:
        rec.update(unexpected_error=f"{type(exc).__name__}: {exc}")
    rec["seconds"] = round(time.time() - t0, 1)
    rec["ram_free_gb_after"] = free_gb()
    rec["disk_free_gb_after"] = disk_free_gb()
    (OUT / f"{cond}.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(cond, {k: rec.get(k) for k in ("outcome_reported", "classified", "apply_status", "infrastructure_error", "unexpected_error", "seconds")}, flush=True)
else:
    print("FIN", flush=True)
