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

    def test_technically_invalid_smoke_stops_before_continuing(self):
        self.state["plan"] = lambda c: {"prompt_sha256": "otro"} if c.cond_id == CONDS[1].cond_id else None      # el prompt enviado no es el del manifiesto
        self.assertEqual(self.drive(smoke=3, chunk=5), 3)
        self.assertEqual(self.state["limits"], [3])
        self.assertEqual(self.state["gates"], 0)
        self.assertIn("stopped", self.events())

    def test_model_output_errors_in_smoke_are_legitimate_results_and_are_kept(self):
        bad = {CONDS[0].cond_id: {"finish_reason": "MAX_TOKENS"},
               CONDS[1].cond_id: {"status": "empty_response", "finish_reason": "MAX_TOKENS", "response_bytes": 0},
               CONDS[2].cond_id: {"status": "empty_response", "usage": {"input": 1588, "output": 12, "thinking": 0, "total": 1600}, "response_bytes": 0}}
        self.state["plan"] = lambda c: bad.get(c.cond_id)
        self.assertEqual(self.drive(smoke=3, chunk=5), 0)                         # 3 de 18 (17 %) < 40 %: continua y termina
        self.assertEqual(self.state["limits"][:2], [3, 5])
        self.assertEqual(sorted(self.state["generated"]), sorted(c.cond_id for c in CONDS))      # las 3 se conservan, ninguna se regenera
        self.assertEqual(len(self.state["generated"]), len(set(self.state["generated"])))
        summary = json.loads((self.root / "logs" / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual((summary["non_answers"], summary["status"]), (3, {"ok": 16, "empty_response": 2}))

    def test_rate_threshold_applies_only_from_ten_conditions_and_only_above_forty_percent(self):
        self.state["plan"] = lambda c: {"status": "empty_response", "finish_reason": "MAX_TOKENS", "response_bytes": 0}   # 100 % sin respuesta util
        self.assertEqual(self.drive(smoke=3, chunk=5), 3)
        n = len(RE.scan(self.out)["gens"])
        self.assertGreaterEqual(n, 10)                                            # no se evalua con menos de 10 condiciones
        self.assertEqual(self.state["limits"][:3], [3, 5, 5])                     # tras 3 y 8 condiciones sigue; para tras superar 10
        self.assertEqual(self.state["gates"], 0)
        self.assertIn("control de consumo y deriva", json.dumps(json.loads((self.root / "logs" / "status.json").read_text(encoding="utf-8"))))
        base = {"cond_id": "c0", "status": "ok", "finish_reason": "STOP", "model": O.MODEL, "model_version": "gemini-3.5-flash-lite", "attempts": [],
                "prompt_sha256": "h", "response_bytes": 1, "prompt_chars": 30000, "usage": {"input": 9000, "output": 400, "thinking": 0, "total": 9400}}
        bad = dict(base, status="empty_response", finish_reason="MAX_TOKENS")
        self.assertEqual(RE.violations({"gens": [bad] * 4 + [base] * 6, "fails": []}, BASE), [])       # 4/10 = 40 %: no supera el umbral
        self.assertTrue(RE.violations({"gens": [bad] * 5 + [base] * 5, "fails": []}, BASE))             # 5/10 = 50 %: para
        self.assertEqual(RE.violations({"gens": [bad] * 9, "fails": []}, BASE), [])                     # menos de 10 condiciones: no se evalua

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


class PartsRecording(unittest.TestCase):
    """Registro de las partes de la respuesta de Gemini (sin tocar la peticion) y su paso a generation.json."""

    class Obj:
        def __init__(self, **kw):
            self.__dict__.update(kw)

    class Part(Obj):
        def model_dump(self, exclude=None):
            return {k: v for k, v in self.__dict__.items() if k not in (exclude or ()) and v is not None}

    def response(self, parts, finish_message=None):
        cand = self.Obj(content=self.Obj(parts=parts), finish_message=finish_message)
        return self.Obj(candidates=[cand])

    def test_summarize_parts_keeps_function_calls_text_and_never_raises(self):
        from pilot_p1.gemini_client import summarize_parts
        fc = self.Obj(name="search_files", args={"query": "x" * 400})
        parts = [self.Part(text="hola", thought=None), self.Part(function_call=fc, text=None, thought=None)]
        s = summarize_parts(self.response(parts, "MAX_TOKENS"))
        self.assertEqual((s["n_candidates"], s["n_parts"], s["finish_message"]), (1, 2, "MAX_TOKENS"))
        self.assertEqual(s["parts"][0], {"kinds": ["text"], "text_chars": 4, "thought": False})
        self.assertEqual(s["parts"][1]["kinds"], ["function_call"])
        self.assertEqual((s["parts"][1]["function_call"]["name"], len(s["parts"][1]["function_call"]["args_head"])), ("search_files", 300))
        self.assertGreater(s["parts"][1]["function_call"]["args_chars"], 400)
        self.assertEqual(summarize_parts(self.Obj(candidates=[])), {"n_candidates": 0, "n_parts": 0, "parts": [], "finish_message": None})
        self.assertIn("error", summarize_parts(object.__new__(self.Obj) if False else self.Obj(candidates=[self.Obj(content=5)])))

    def test_generation_json_records_the_parts_only_when_the_client_provides_them(self):
        from pilot_p1.client import ClientResponse, FakeClient
        task = TASKS[0]
        parts = {"n_candidates": 1, "n_parts": 1, "parts": [{"kinds": ["function_call"]}], "finish_message": None}
        for resp, expected in ((ClientResponse(text=None, input_tokens=5, parts=parts), parts), ("sin partes", None)):
            with tempfile.TemporaryDirectory() as td:
                out = Path(td) / "simulacro_partes"
                o = O.Orchestrator(out, FakeClient([resp]), synthetic=True, task_ids=[task], prompt_version="v2")
                o.run(1)
                gdir = out / "conditions" / CONDS[0].cond_id
                g = json.loads((gdir / "generation.json").read_bytes().decode("utf-8"))
                self.assertEqual(g.get("response_parts"), expected)
                self.assertEqual(g["status"], "empty_response" if expected else "ok")
                self.assertEqual(g["prompt_sha256"], "".join(c["prompt_sha256"] for c in json.loads((out / O.MANIFEST).read_bytes())["conditions"][:1]))


if __name__ == "__main__":
    unittest.main()
