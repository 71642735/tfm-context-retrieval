"""Evaluacion funcional real de UNA condicion por benchmark (3B.2). Uso (raiz del proyecto, entorno original):
    python pilot_p1_runs/p1_functional_smoke/run_smoke.py
Usa los diff.patch existentes y p1_official_adapter.OfficialAdapter. Escribe solo en pilot_p1_runs/p1_functional_smoke/."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import os
os.chdir(ROOT)

from p1_official_adapter import OfficialAdapter
from pilot_p1 import functional as F
from pilot_p1.orchestrator import default_task_info

OUT = ROOT / "pilot_p1_runs" / "p1_functional_smoke"
RUN = ROOT / "pilot_p1_runs" / "p1_run_search_replace_final"
CONDS = ["c01-637f2a94-bm25-E1", "c09-e1c6ef43-bm25-E1", "c11-26723e00-bm25-E1"]      # Verified, Poly, Pro
run_id = json.loads((RUN / "RUN_MANIFEST.json").read_text(encoding="utf-8"))["run_id"]
adapter = OfficialAdapter(OUT / "logs")
for cond in CONDS:
    d = RUN / "conditions" / cond
    app = json.loads((d / "applicability.json").read_bytes())
    gen = json.loads((d / "generation.json").read_bytes())
    task = gen["task_id"]
    info = default_task_info(task)
    req = F.EvalRequest(cond, cond.rsplit("-", 2)[0], task, gen["method"], gen["arm"], str(d / app["input_artifact"]),
                        app["patch_sha256"], f"{run_id}-{cond}", info.get("repo"), info.get("base_commit"))
    rec = {"cond_id": cond, "task_id": task, "source": adapter.sources if False else None, "run_label": req.run_label}
    t0 = time.time()
    try:
        resp = adapter.evaluate(req)
        cls = F.classify_response(resp, req.patch_sha256)
        rec.update(outcome_reported=resp.outcome, classified=cls.outcome, apply_status=cls.apply_status,
                   evidence_sufficient=cls.evidence_sufficient, reasons=cls.reasons, notes=cls.notes,
                   apply_evidence=F.sanitize_apply_evidence(resp.apply_evidence), evidence=resp.evidence)
    except F.EvaluatorInfraError as exc:
        rec.update(infrastructure_error=str(exc))
    except Exception as exc:                                    # error inesperado: se conserva, no se oculta
        rec.update(unexpected_error=f"{type(exc).__name__}: {exc}")
    rec["seconds"] = round(time.time() - t0, 1)
    (OUT / f"{cond}.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(cond, {k: rec.get(k) for k in ("outcome_reported", "classified", "apply_status", "infrastructure_error", "unexpected_error", "seconds")}, flush=True)
