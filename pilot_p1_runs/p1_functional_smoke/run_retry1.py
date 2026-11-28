"""Reintento (con PYTHONUTF8=1) de las dos condiciones que fallaron por infraestructura: Verified c01 y Poly c09. Uso (raiz, entorno original):
    $env:PYTHONUTF8='1'; python pilot_p1_runs/p1_functional_smoke/run_retry1.py
Mismos diff.patch; run_label distinto (sufijo -r2); salidas en retry1/ (las del primer intento no se tocan). Guarda stdout/stderr de los runners
de Poly/Pro en retry1/runner_<cond>.txt inyectando ``subprocess_run`` (sin modificar el adaptador)."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from p1_official_adapter import OfficialAdapter
from pilot_p1 import functional as F
from pilot_p1.orchestrator import default_task_info

OUT = ROOT / "pilot_p1_runs" / "p1_functional_smoke" / "retry1"
OUT.mkdir(exist_ok=True)
RUN = ROOT / "pilot_p1_runs" / "p1_run_search_replace_final"
CONDS = ["c01-637f2a94-bm25-E1", "c09-e1c6ef43-bm25-E1"]                 # Verified, Poly
run_id = json.loads((RUN / "RUN_MANIFEST.json").read_text(encoding="utf-8"))["run_id"]
print("PYTHONUTF8 =", os.environ.get("PYTHONUTF8"), "| utf8_mode =", sys.flags.utf8_mode, flush=True)
current = {}


def capturing_run(cmd, **kw):
    p = subprocess.run(cmd, **kw)
    (OUT / f"runner_{current['cond']}.txt").write_text(
        f"cmd: {cmd}\nreturncode: {p.returncode}\n--- stdout ---\n{p.stdout}\n--- stderr ---\n{p.stderr}\n", encoding="utf-8")
    return p


adapter = OfficialAdapter(OUT / "logs", subprocess_run=capturing_run)
for cond in CONDS:
    current["cond"] = cond
    d = RUN / "conditions" / cond
    app = json.loads((d / "applicability.json").read_bytes())
    gen = json.loads((d / "generation.json").read_bytes())
    task = gen["task_id"]
    info = default_task_info(task)
    req = F.EvalRequest(cond, cond.rsplit("-", 2)[0], task, gen["method"], gen["arm"], str(d / app["input_artifact"]),
                        app["patch_sha256"], f"{run_id}-{cond}-r2", info.get("repo"), info.get("base_commit"))
    rec = {"cond_id": cond, "task_id": task, "run_label": req.run_label, "attempt": "retry1 (PYTHONUTF8=1)"}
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
    (OUT / f"{cond}.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(cond, {k: rec.get(k) for k in ("outcome_reported", "classified", "apply_status", "infrastructure_error", "unexpected_error", "seconds")}, flush=True)
    if "infrastructure_error" in rec or "unexpected_error" in rec:
        print("FALLO: se detiene el reintento", flush=True)
        break
