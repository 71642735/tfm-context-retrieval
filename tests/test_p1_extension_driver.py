"""Pruebas del lanzador autonomo de la ampliacion (pilot_p1.run_extension) con un orquestador FALSO: sin API, sin red, sin Podman."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pilot_p1 import orchestrator as O
from pilot_p1 import run_extension as RE
from pilot_p1 import select_tasks as S

BASE = {"gemini-3.5-flash-lite"}
TASKS = S.load_extension()["generation_order"][:6]
CONDS = O.build_conditions(TASKS)                               # 18 condiciones reales (tareas reales de la ampliacion)


def good(cond, **over):
    g = {"cond_id": cond.cond_id, "task_id": cond.task_id, "status": "ok", "finish_reason": "STOP", "model": O.MODEL,
         "model_version": "gemini-3.5-flash-lite", "usage": {"input": 5000, "output": 400, "thinking": 0, "total": 5400},
         "attempts": [{"attempt": 1, "outcome": "response"}], "prompt_sha256": "h-" + cond.cond_id, "response_bytes": 300}
    g.update(over)
    return g


class FakeOrch:
    def __init__(self, out, state, on_interrupted="stop"):
        self.out, self.state, self.on_interrupted = out, state, on_interrupted

    def run(self, limit=None):
        st = self.state
        if st.get("interrupt_once") and self.on_interrupted == "stop":
            st["interrupt_once"] = False
            raise O.InterruptedConditionError("llamada iniciada sin respuesta")
        st["limits"].append(limit)
        (self.out).mkdir(parents=True, exist_ok=True)
        mp = self.out / O.MANIFEST
        if not mp.exists():
            mp.write_text(json.dumps({"conditions": [{"cond_id": c.cond_id, "task_id": c.task_id, "prompt_sha256": "h-" + c.cond_id} for c in CONDS]}))
        new = 0
        for c in CONDS:
            d = self.out / "conditions" / c.cond_id
            if (d / "generation.json").exists() or (d / "generation_failed.json").exists():
                continue
            if limit is not None and new >= limit:
                break
            d.mkdir(parents=True, exist_ok=True)
            (d / "prompt.txt").write_text("x" * 20000, encoding="utf-8")
            spec = st["plan"](c)
            if spec == "fail":
                (d / "generation_failed.json").write_text(json.dumps({"attempts": [{"code": st.get("fail_code", 500)}]}))
            else:
                (d / "generation.json").write_text(json.dumps(good(c, **(spec or {}))))
                new += 1
            st["generated"].append(c.cond_id)
        return {"new_generations": new}

    def apply_gate(self):
        self.state["gates"] += 1
        for c in CONDS:
            d = self.out / "conditions" / c.cond_id
            if (d / "generation.json").exists():
                (d / "applicability.json").write_text(json.dumps({"status": "applicable" if int(c.cond_id[1:3]) % 2 == 0 else "not_applicable",
                                                                  "patch_sha256": "x"}))
        return {"gate_written": len(CONDS)}


class Driver(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.root = Path(self.td.name)
        self.out = self.root / "p1_run_extension_t"
        p = mock.patch.object(RE, "LOG_DIR", self.root / "logs")
        p.start()
        self.addCleanup(p.stop)
        self.state = {"limits": [], "generated": [], "gates": 0, "plan": lambda c: None}
        self.makes = []

    def make(self, mode="stop"):
        self.makes.append(mode)
        return FakeOrch(self.out, self.state, mode)

    def drive(self, **kw):
        kw.setdefault("total", len(CONDS))
        return RE.drive(self.out, self.make, baseline=BASE, alive=lambda pid: False, **kw)

    def events(self):
        f = self.root / "logs" / "driver.jsonl"
        return [json.loads(l)["event"] for l in f.read_text(encoding="utf-8").splitlines()] if f.exists() else []

    def test_smoke_then_autonomous_continuation_gate_and_tables(self):
        self.assertEqual(self.drive(smoke=3, chunk=5), 0)
        self.assertEqual(self.state["limits"][:2], [3, 5])                       # primero las 3 de prueba, luego bloques de 5
        self.assertEqual(sorted(self.state["generated"]), sorted(c.cond_id for c in CONDS))
        self.assertEqual(len(self.state["generated"]), len(set(self.state["generated"])))      # ninguna se repite
        self.assertEqual(self.state["gates"], 1)
        ev = self.events()
        self.assertIn("smoke_ok", ev)
        self.assertEqual(ev[-1], "done")
        summary = json.loads((self.root / "logs" / "summary.json").read_text(encoding="utf-8"))
        self.assertTrue(summary["model_version_matches_pilot"])
        self.assertEqual((summary["generations"], summary["failed"], summary["applicable"]), (18, 0, 9))
        tables = (self.root / "logs" / "applicability_tables.md").read_text(encoding="utf-8")
        self.assertIn("AMPLIACION", tables)
        self.assertIn("CONJUNTO de 50 tareas", tables)
        self.assertIn("hasta la ronda 20", tables)

    def test_invalid_smoke_stops_before_continuing(self):
        self.state["plan"] = lambda c: {"finish_reason": "MAX_TOKENS"} if c.cond_id == CONDS[1].cond_id else None
        self.assertEqual(self.drive(smoke=3, chunk=5), 3)
        self.assertEqual(self.state["limits"], [3])
        self.assertEqual(self.state["gates"], 0)
        self.assertIn("stopped", self.events())

    def test_unexpected_model_version_stops_immediately(self):
        self.state["plan"] = lambda c: {"model_version": "gemini-3.5-flash-lite-002"} if c.cond_id == CONDS[7].cond_id else None
        self.assertEqual(self.drive(smoke=3, chunk=5), 3)
        self.assertEqual(self.state["gates"], 0)
        self.assertLess(len(self.state["generated"]), len(CONDS))                # no continuo hasta el final
        self.assertIn("version del modelo", json.dumps(json.loads((self.root / "logs" / "status.json").read_text(encoding="utf-8"))))

    def test_anomalous_consumption_stops(self):
        self.state["plan"] = lambda c: {"usage": {"input": 5000, "output": 400, "thinking": 0, "total": 5400}}
        self.assertEqual(self.drive(smoke=3, chunk=5, token_limit=40000), 3)    # 8 generaciones x 5.4k > 40k: parada tras un bloque
        self.assertEqual(self.state["gates"], 0)
        s = RE.scan(self.out)
        self.assertEqual(RE.violations(dict(s, fails=[]), BASE, 10 ** 9), [])    # sin el limite, el resto es normal

    def test_rejected_key_stops(self):
        self.state.update(plan=lambda c: "fail", fail_code=403)
        self.assertEqual(self.drive(smoke=3, chunk=5), 3)
        self.assertEqual(self.state["gates"], 0)

    def test_five_consecutive_failures_stop_but_isolated_ones_do_not(self):
        self.state["plan"] = lambda c: "fail" if CONDS.index(c) in (4, 9, 14) else None          # aisladas
        self.assertEqual(self.drive(smoke=3, chunk=5), 0)
        self.assertEqual((RE.scan(self.out)["fails"].__len__(), self.state["gates"]), (3, 1))
        self.setUp()
        self.state["plan"] = lambda c: "fail" if 4 <= CONDS.index(c) <= 9 else None              # 6 seguidas
        self.assertEqual(self.drive(smoke=3, chunk=5), 3)
        self.assertEqual(self.state["gates"], 0)

    def test_resume_does_not_regenerate_and_retries_interrupted_calls(self):
        self.assertEqual(self.drive(smoke=3, chunk=5), 3 - 3)                    # ejecucion completa previa (limits [3, 5, 5, 5, ...])
        before = list(self.state["generated"])
        self.state["generated"].clear()
        self.state["limits"].clear()
        self.assertEqual(self.drive(smoke=3, chunk=5), 0)                        # reanudar: nada que regenerar
        self.assertEqual(self.state["generated"], [])
        self.assertEqual(len(before), len(CONDS))
        # llamada interrumpida: se reintenta con on_interrupted='retry'
        import shutil
        shutil.rmtree(self.out / "conditions" / CONDS[-1].cond_id)
        self.state["interrupt_once"] = True
        self.makes.clear()
        self.assertEqual(self.drive(smoke=3, chunk=5), 0)
        self.assertEqual(self.makes, ["stop", "retry"])
        self.assertIn("interrupted_call_retry", self.events())
        self.assertEqual(self.state["generated"], [CONDS[-1].cond_id])

    def test_stale_lock_is_removed_and_a_live_one_blocks(self):
        self.out.mkdir(parents=True)
        lock = self.out / O.LOCK
        lock.write_text("pid=4242\n")
        self.assertEqual(RE.clear_stale_lock(self.out, alive=lambda pid: True), "busy")
        self.assertTrue(lock.exists())
        self.assertEqual(RE.drive(self.out, self.make, baseline=BASE, total=len(CONDS), alive=lambda pid: True), 4)
        self.assertEqual(RE.clear_stale_lock(self.out, alive=lambda pid: False), "removed")
        self.assertFalse(lock.exists())

    def test_violation_thresholds(self):
        base = {"cond_id": "c0", "status": "ok", "finish_reason": "STOP", "model": O.MODEL, "model_version": "gemini-3.5-flash-lite",
                "attempts": [], "prompt_sha256": "h", "response_bytes": 1, "prompt_chars": 30000, "usage": {"input": 9000, "output": 400, "thinking": 0, "total": 9400}}
        ok = {"gens": [base], "fails": []}
        self.assertEqual(RE.violations(ok, BASE), [])
        for change, text in (({"usage": {"input": 40000, "output": 400, "thinking": 0, "total": 40400}}, "entrada anomala"),
                             ({"usage": {"input": 9000, "output": 5000, "thinking": 0, "total": 14000}}, "salida anomala"),
                             ({"usage": {"input": 9000, "output": 400, "thinking": 2000, "total": 11400}}, "razonamiento"),
                             ({"model": "otro"}, "version del modelo")):
            v = RE.violations({"gens": [dict(base, **change)], "fails": []}, BASE)
            self.assertTrue(any(text in x for x in v), (change, v))

    def test_main_requires_the_api_key_without_showing_it_and_does_nothing_else(self):
        env = {k: v for k, v in os.environ.items() if k not in ("GEMINI_API_KEY", "GOOGLE_API_KEY")}
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(RE.main(["--out-dir", str(O.RUNS_ROOT / "p1_run_extension_prueba_sin_clave")]), 2)
        self.assertFalse((O.RUNS_ROOT / "p1_run_extension_prueba_sin_clave").exists())
        self.assertIn("config_error", self.events())


if __name__ == "__main__":
    unittest.main()
