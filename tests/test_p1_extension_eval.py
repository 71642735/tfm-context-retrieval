"""Pruebas del lanzador autonomo de evaluacion funcional de la ampliacion (pilot_p1.run_extension_eval) con adaptador, Podman y disco FALSOS:
sin Gemini, sin evaluadores reales, sin Podman, sin descargas."""
import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from pilot_p1 import functional as F
from pilot_p1 import orchestrator as O
from pilot_p1 import run_extension_eval as E
from pilot_p1 import select_tasks as S

EXT = S.load_extension()
ORDER = EXT["generation_order"]
FAR = datetime(2099, 1, 1)


def put(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj), encoding="utf-8")


class Base(unittest.TestCase):
    """Run falso con las 38 tareas reales de la ampliacion (3 estrategias); aplicables: bm25 de cada tarea y hybrid de las dos primeras."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.root = Path(self.td.name)
        self.run, self.ev = self.root / "p1_run_extension_t", self.root / "func"
        conds = []
        for ti, t in enumerate(ORDER):
            for m in ("bm25", "hybrid", "semantic"):
                cid = f"c{ti:02d}-xx-{m}-E1"
                conds.append({"cond_id": cid, "task_id": t, "prompt_sha256": "h"})
                ok = m == "bm25" or (m == "hybrid" and ti < 2)
                d = self.run / "conditions" / cid
                put(d / "applicability.json", {"status": "applicable" if ok else "not_applicable", "patch_sha256": "s" + cid, "input_artifact": "diff.patch"})
                put(d / "generation.json", {"method": m, "arm": "E1", "task_id": t})
                (d / "diff.patch").write_text("p", encoding="utf-8")
        put(self.run / O.MANIFEST, {"run_id": "p1-real-test", "conditions": conds})
        self.calls, self.script, self.rmis, self.inspected, self.order_log = [], {}, [], [], []
        self.free_gb, self.slack, self.podman_up = 50.0, 0.0, True
        self.imgs = ["protegida:latest"]
        p = mock.patch.object(O, "default_task_info", lambda t: {"repo": "o/r", "base_commit": "abc"})
        p.start()
        self.addCleanup(p.stop)
        self.pulls, self.pull_rcs, self.pull_adds = [], [], False                   # precarga falsa: sin red ni Podman (por defecto tiene exito sin anadir imagenes)
        q = mock.patch.object(E, "podman_pull", self.fake_pull)
        q.start()
        self.addCleanup(q.stop)

    def fake_pull(self, ref):
        self.pulls.append(ref)
        rc = self.pull_rcs.pop(0) if self.pull_rcs else 0
        if rc == 0 and self.pull_adds:
            self.imgs.append(ref)
        return rc, "" if rc == 0 else f"Error: pull de {ref} fallido (rc={rc})\nunauthorized: simulado"

    def adapter_factory(self, folder):
        outer = self

        class A:
            def evaluate(self, req):
                outer.calls.append(req.cond_id)
                r = outer.script.get(req.cond_id)
                outcome = r.pop(0) if isinstance(r, list) and r else (r or "ok")
                if outcome == "infra":
                    raise F.EvaluatorInfraError("podman caido")
                if outcome == "undetermined":
                    return F.EvalResponse(F.NOT_RESOLVED, {}, "", F.UNKNOWN, None)
                ev = {"source": "t", "evaluator": "e", "operation": "evaluator_report_field", "result_field": True, "patch_sha256": req.patch_sha256}
                return F.EvalResponse(F.NOT_RESOLVED, {}, "", F.APPLIED, ev)
        return A()

    def inspect(self, ref):
        self.order_log.append(("inspect", ref))
        return {"id": "sha256:id-" + ref, "digest": "sha256:dg-" + ref, "repo_digests": [f"{ref}@sha256:dg"]}

    def rmi(self, refs):
        self.order_log.append(("rmi", list(refs)))
        self.rmis.append(list(refs))
        return 0

    def drive(self, **kw):
        kw.setdefault("deadline", FAR)
        kw.setdefault("images", lambda: list(self.imgs))
        return E.drive(self.run, self.ev, self.adapter_factory, free=lambda: self.free_gb, podman=lambda: self.podman_up, inspect=self.inspect, rmi=self.rmi,
                       space=lambda: {"host_free_gb": self.free_gb, "slack_gb": self.slack, "slack_measured": True}, sleep=lambda s: None, **kw)

    def records(self, include_failed=False):
        out = {}
        for d in sorted(self.ev.iterdir()):
            if d.is_dir() and not d.name.startswith("_"):
                for f in d.glob("c[0-9]*.json"):
                    if include_failed or "fallido" not in f.name:
                        out[f.stem] = json.loads(f.read_text(encoding="utf-8"))
        return out

    def events(self):
        f = self.ev / "_logs" / "driver.jsonl"
        return [json.loads(x)["event"] for x in f.read_text(encoding="utf-8").splitlines()] if f.exists() else []

    def logs(self, name):
        return json.loads((self.ev / "_logs" / name).read_text(encoding="utf-8"))


class Plan(Base):
    def test_plan_follows_round_order_groups_by_task_and_lists_only_applicable_conditions(self):
        plan = E.build_plan(self.run)
        self.assertEqual([p["task"] for p in plan], ORDER)
        self.assertEqual([p["round"] for p in plan], [20] * 8 + [30] * 10 + [50] * 20)
        self.assertEqual(plan[0]["conds"], ["c00-xx-bm25-E1", "c00-xx-hybrid-E1"])
        self.assertEqual(plan[3]["conds"], ["c03-xx-bm25-E1"])
        self.assertEqual(sum(len(p["conds"]) for p in plan), 38 + 2)

    @unittest.skipUnless((E.RUN_DIR / O.MANIFEST).is_file(), "run real de la ampliacion no disponible")
    def test_real_run_has_54_pending_conditions_in_three_rounds(self):
        plan = E.build_plan()
        self.assertEqual({r: sum(len(p["conds"]) for p in plan if p["round"] <= r) for r in (20, 30, 50)}, {20: 7, 30: 19, 50: 54})
        self.assertEqual(sum(1 for p in plan if p["conds"]), 25)


class Flow(Base):
    def test_evaluates_in_order_saves_each_record_and_resumes_without_repeating_conclusive_results(self):
        self.assertEqual(self.drive(), 0)
        expected = [c for p in E.build_plan(self.run) for c in p["conds"]]
        self.assertEqual(self.calls, expected)                                      # orden de rondas y tareas; condiciones de una tarea seguidas
        recs = self.records()
        self.assertEqual(set(recs), set(expected))
        self.assertTrue(all(r["classified"] == "not_resolved" and r["apply_status"] == "applied" and r["conclusive"] for r in recs.values()))
        prog = self.logs("progress.json")
        self.assertEqual((prog["state"], prog["results"]), ("done", {"not_resolved": len(expected)}))
        self.calls.clear()
        self.assertEqual(self.drive(), 0)                                           # reanudar: nada que repetir
        self.assertEqual(self.calls, [])

    def test_undetermined_is_identified_as_indeterminate_not_as_a_conclusive_failure_and_is_not_repeated(self):
        self.script["c00-xx-bm25-E1"] = "undetermined"
        self.drive(max_tasks=1)
        rec = self.records()["c00-xx-bm25-E1"]
        self.assertEqual((rec["classified"], rec["conclusive"]), ("apply_undetermined", False))
        self.assertIn("INDETERMINADO", rec["nota"])
        self.assertIn("no es un fallo funcional concluyente", rec["nota"])
        self.assertEqual(self.logs("progress.json")["results"], {"indeterminado": 1, "not_resolved": 1})
        self.calls.clear()
        self.drive(max_tasks=1)
        self.assertNotIn("c00-xx-bm25-E1", self.calls)

    def test_infrastructure_errors_keep_every_attempt_retry_immediately_and_three_in_a_row_stop(self):
        self.script["c00-xx-bm25-E1"] = ["infra", "ok"]
        self.assertEqual(self.drive(max_tasks=1), 0)
        recs = self.records(include_failed=True)
        self.assertEqual(self.calls[:2], ["c00-xx-bm25-E1", "c00-xx-bm25-E1"])
        self.assertIn("c00-xx-bm25-E1__intento01_fallido", recs)                    # el intento fallido se conserva
        self.assertTrue(recs["c00-xx-bm25-E1"]["classified"])                       # y el reintento concluyo
        self.assertTrue(recs["c00-xx-bm25-E1"]["run_label"].endswith("x02"))
        self.setUp()
        self.script["c00-xx-bm25-E1"] = ["infra", "infra", "infra"]
        self.assertEqual(self.drive(), 3)
        self.assertEqual(self.calls, ["c00-xx-bm25-E1"] * 3)
        self.assertEqual(len(self.records(include_failed=True)), 3)                 # tres ficheros de intento fallido distintos
        self.assertIn("stopped", self.events())
        self.calls.clear()
        self.script.clear()
        self.assertEqual(self.drive(max_tasks=1), 0)                                 # al relanzar se reintenta lo que quedo sin clasificar
        self.assertEqual(self.calls[0], "c00-xx-bm25-E1")
        self.assertTrue(self.records()["c00-xx-bm25-E1"]["run_label"].endswith("x04"))

    def test_podman_down_stops_safely(self):
        self.podman_up = False
        self.assertEqual(self.drive(), 3)
        self.assertEqual(self.calls, [])

    def test_space_control_counts_c_drive_and_the_vm_internal_slack(self):
        plan = E.build_plan(self.run)
        local = ["docker.io/swebench/sweb.eval.x86_64." + plan[0]["task"].replace("__", "_1776_") + ":latest",
                 f"ghcr.io/timesler/swe-polybench.eval.x86_64.{plan[0]['task'].lower()}:latest"]
        self.free_gb, self.slack = 2.0, 50.0
        self.assertEqual(self.drive(), 3)                                           # C: < 3 GB: no evalua ni con mucho hueco interno
        self.assertEqual(self.calls, [])
        self.assertIn("espacio insuficiente", (self.ev / "_logs" / "driver.jsonl").read_text(encoding="utf-8"))
        self.free_gb, self.slack = 4.0, 0.0                                         # imagen no local: 4 - 3 + 0 = 1 GB < 3 GB: no descarga
        self.assertEqual(self.drive(), 3)
        self.assertEqual(self.calls, [])
        self.slack = 2.5                                                            # 4 - 3 + 2.5 = 3.5 GB >= 3 GB: el hueco interno de la VM cuenta
        self.assertEqual(self.drive(max_tasks=1), 0)
        self.assertEqual(self.calls[0], "c00-xx-bm25-E1")
        self.setUp()
        self.free_gb, self.slack, self.imgs = 4.0, 0.0, ["protegida:latest"] + local   # imagen local: basta con 3 GB libres en C:
        self.assertEqual(self.drive(max_tasks=1), 0)

    def test_vm_slack_is_vhdx_size_minus_internal_used_and_ssh_runs_outside_the_project(self):
        home = self.root / "home"
        vhdx = home / ".local/share/containers/podman/machine/wsl/wsldist/podman-machine-default/ext4.vhdx"
        vhdx.parent.mkdir(parents=True)
        with open(vhdx, "wb") as fh:
            fh.truncate(5 * 2 ** 30)
        out = mock.Mock(stdout="/dev/sdd 1081101176832 %d 978591268864 5%% /\n" % (int(3.5 * 2 ** 30)), returncode=0)
        with mock.patch.object(Path, "home", return_value=home), mock.patch("subprocess.run", return_value=out) as run:
            self.assertAlmostEqual(E.vm_slack_gb(), 1.5, places=3)
        self.assertNotEqual(Path(run.call_args.kwargs["cwd"]), E.O.PROJECT_ROOT)    # `podman machine ssh` no escribe ficheros en el proyecto
        with mock.patch.object(E, "vm_slack_gb", side_effect=RuntimeError("sin ssh")), mock.patch.object(E, "free_gb", return_value=9.0):
            sp = E.space()
        self.assertEqual((sp["slack_gb"], sp["slack_measured"], sp["host_free_gb"]), (0.0, False, 9.0))    # si no se puede medir: criterio conservador

    def test_deadline_stops_without_losing_progress(self):
        t = {"now": datetime(2026, 12, 1, 23, 0)}

        def clock():
            t["now"] += timedelta(minutes=20)
            return t["now"]
        self.assertEqual(self.drive(deadline=datetime(2026, 12, 1, 23, 59), clock=clock), 5)
        self.assertGreaterEqual(len(self.records()), 1)
        self.assertLess(len(self.records()), 40)
        self.assertIn("deadline", self.events())

    def test_max_tasks_limits_the_launch_to_whole_tasks_and_dry_run_evaluates_nothing(self):
        self.drive(max_tasks=2)
        self.assertEqual(self.calls, ["c00-xx-bm25-E1", "c00-xx-hybrid-E1", "c01-xx-bm25-E1", "c01-xx-hybrid-E1"])
        self.assertEqual(self.logs("progress.json")["state"], "paused")
        self.calls.clear()
        self.assertEqual(self.drive(dry_run=True), 0)
        self.assertEqual(self.calls, [])


class ImageHandling(Base):
    """Garantias de la eliminacion de imagenes descargadas por el lanzador."""

    def images_after_each_task(self):
        # tras evaluar cada tarea aparece una imagen nueva (la descargaria el evaluador)
        return lambda: ["protegida:latest"] + [f"nueva{k}:1" for k in range(len({c[:3] for c in self.calls}))]

    def test_images_are_never_removed_by_default(self):
        self.drive(max_tasks=8, images=self.images_after_each_task())
        self.assertEqual(self.rmis, [])
        self.assertTrue(self.logs("image_registry.json"))                           # pero si se registran (id y digests)

    def test_with_the_flag_registers_id_and_digests_before_removing_only_the_launchers_images_at_group_end_without_force(self):
        self.drive(max_tasks=8, remove_downloaded=True, images=self.images_after_each_task())
        flat = [r for refs in self.rmis for r in refs]
        self.assertTrue(flat and all(r.startswith("nueva") for r in flat))
        self.assertNotIn("protegida:latest", flat)
        for kind, what in [x for x in self.order_log if x[0] == "rmi"]:             # cada imagen se inspecciona (id/digests) antes de su rmi
            for ref in what:
                first_inspect = next(i for i, x in enumerate(self.order_log) if x == ("inspect", ref))
                self.assertLess(first_inspect, self.order_log.index((kind, what)))
        reg = self.logs("image_registry.json")
        removed = [r for r, x in reg.items() if x.get("removed_at")]
        self.assertEqual(sorted(removed), sorted(flat))
        self.assertTrue(all(reg[r]["id"].startswith("sha256:id-") and reg[r]["digest"] for r in removed))
        self.assertEqual(self.logs("launcher_state.json")["protected_images"], ["protegida:latest"])

    def test_removal_requires_all_conditions_of_the_group_to_be_classified_and_saved(self):
        self.drive(max_tasks=1, images=self.images_after_each_task())                # descarga 1 imagen, sin flag
        reg = self.logs("image_registry.json")
        self.assertEqual(list(reg), ["nueva0:1"])
        # una condicion de esa tarea pierde su registro en disco: la imagen NO se elimina
        for f in self.ev.glob("0*/c00-xx-hybrid-E1.json"):
            f.unlink()
        self.drive(max_tasks=0, remove_downloaded=True, images=lambda: ["protegida:latest", "nueva0:1"])
        self.assertEqual(self.rmis, [])
        self.assertIn("removal_skipped", self.events())
        # con todas las condiciones clasificadas y guardadas, se elimina en la siguiente reanudacion
        self.drive(max_tasks=1, remove_downloaded=False)                              # reevalua la condicion que faltaba
        self.drive(max_tasks=0, remove_downloaded=True, images=lambda: ["protegida:latest", "nueva0:1"])
        self.assertEqual(self.rmis, [["nueva0:1"]])
        self.assertTrue(self.logs("image_registry.json")["nueva0:1"]["removed_at"])

    def test_registry_survives_resumptions_and_migrates_images_from_the_previous_launcher_state(self):
        self.drive(max_tasks=1, images=self.images_after_each_task())
        reg1 = self.logs("image_registry.json")
        self.drive(max_tasks=1, images=lambda: ["protegida:latest", "nueva0:1", "nueva1:1"])
        reg2 = self.logs("image_registry.json")
        self.assertTrue(set(reg1) <= set(reg2))                                      # el registro se conserva entre reanudaciones
        # estado antiguo sin registro: se migra con id y digests
        (self.ev / "_logs" / "image_registry.json").unlink()
        st = self.logs("launcher_state.json")
        st["downloaded"] = {ORDER[0]: ["antigua:1"]}
        (self.ev / "_logs" / "launcher_state.json").write_text(json.dumps(st), encoding="utf-8")
        self.drive(max_tasks=0, images=lambda: ["protegida:latest", "antigua:1"])
        self.assertEqual(self.logs("image_registry.json")["antigua:1"]["downloaded_at"], "lanzamiento anterior")

    def test_protected_images_are_never_removed_even_if_registered(self):
        self.drive(max_tasks=1, images=self.images_after_each_task())
        reg = self.logs("image_registry.json")
        reg["protegida:latest"] = dict(reg["nueva0:1"], task=ORDER[0])               # registro corrupto que apunta a una protegida
        (self.ev / "_logs" / "image_registry.json").write_text(json.dumps(reg), encoding="utf-8")
        self.drive(max_tasks=0, remove_downloaded=True, images=lambda: ["protegida:latest", "nueva0:1"])
        self.assertNotIn("protegida:latest", [r for refs in self.rmis for r in refs])

    def test_default_rmi_never_uses_force_and_no_prune_or_volume_commands_exist(self):
        with mock.patch("subprocess.run", return_value=mock.Mock(returncode=0)) as run:
            E.podman_rmi(["a", "b"])
        self.assertEqual(run.call_args[0][0], ["podman", "rmi", "a", "b"])
        src = Path(E.__file__).read_text(encoding="utf-8")
        for forbidden in ('"prune"', '"volume"', '"-f"', '"--force"', '"system"'):
            self.assertNotIn(forbidden, src)


class DiagnosticsAndStartCheck(Base):
    """Diagnostico de errores del lanzador, un fichero de salida por intento y comprobacion inicial de arranque de contenedores."""

    def test_infrastructure_error_message_includes_the_last_stderr_line_of_the_runner(self):
        import subprocess
        import p1_official_adapter as A
        patch = self.root / "p.diff"
        patch.write_bytes(b"x")
        req = F.EvalRequest("c0", "p", "t1", "bm25", "E1", str(patch), "h", "p1-real-x-c0-x01", "o/r", "abc")
        err = "Traceback...\n  File x\ndocker.errors.APIError: 409 Client Error: the container name is already in use\n\n"
        fake = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, "", err)
        ad = A.OfficialAdapter(self.root / "logs", sources={"t1": "Poly"}, source_factory=lambda t: None, subprocess_run=fake)
        with mock.patch.object(A.OfficialAdapter, "_local_apply", return_value={}):
            with self.assertRaises(F.EvaluatorInfraError) as cm:
                ad.evaluate(req)
        self.assertIn("runner con codigo de salida 1: docker.errors.APIError: 409 Client Error", str(cm.exception))

    def test_runner_output_is_kept_per_attempt_and_never_overwritten(self):
        import p1_official_adapter as A
        folder = self.root / "attempt"
        folder.mkdir()

        def fake_evaluate(self_, req):
            self_.subprocess_run(["python", "-c", f"print('salida {req.run_label[-3:]}')"], capture_output=True, text=True)
            return None
        with mock.patch.object(A.OfficialAdapter, "evaluate", fake_evaluate):
            ad = E.real_adapter_factory(folder)
            for label in ("p1-real-x-c00-xx-bm25-E1-x01", "p1-real-x-c00-xx-bm25-E1-x02"):
                ad.evaluate(F.EvalRequest("c00-xx-bm25-E1", "p", "t1", "bm25", "E1", "p", "h", label, "o/r", "abc"))
        files = sorted(f.name for f in folder.glob("runner_*.txt"))
        self.assertEqual(files, ["runner_c00-xx-bm25-E1__x01.txt", "runner_c00-xx-bm25-E1__x02.txt"])
        self.assertIn("salida x01", (folder / files[0]).read_text(encoding="utf-8"))

    def test_start_check_runs_once_at_launch_and_stops_with_exit_3_when_containers_cannot_start(self):
        calls = []
        self.assertEqual(self.drive(max_tasks=1, start_check=lambda: (calls.append(1), (False, "crun: controller `pids` is not available"))[1]), 3)
        self.assertEqual((calls, self.calls), ([1], []))
        self.assertIn("pids", (self.ev / "_logs" / "driver.jsonl").read_text(encoding="utf-8"))
        calls.clear()
        self.assertEqual(self.drive(max_tasks=2, start_check=lambda: (calls.append(1), (True, ""))[1]), 0)
        self.assertEqual(calls, [1])                                                # una sola vez, no antes de cada tarea
        self.assertIn("start_check_ok", self.events())
        calls.clear()
        self.drive(dry_run=True, start_check=lambda: (calls.append(1), (True, ""))[1])
        self.assertEqual(calls, [])                                                 # la simulacion no arranca contenedores

    def test_container_start_check_reports_sdk_errors_as_a_message(self):
        with mock.patch("docker.from_env", side_effect=RuntimeError("sin conexion")):
            ok, msg = E.container_start_check()
        self.assertEqual(ok, False)
        self.assertIn("RuntimeError: sin conexion", msg)


class Resilience(Base):
    """Fallos transitorios de las consultas de solo lectura a Podman y recuperacion de la trazabilidad de imagenes."""

    REF0 = "docker.io/swebench/sweb.eval.x86_64." + ORDER[0].replace("__", "_1776_") + ":latest"

    def test_retry_helper_waits_between_attempts_and_reraises_when_exhausted(self):
        sleeps, n = [], {"i": 0}

        def flaky():
            n["i"] += 1
            if n["i"] < 3:
                raise RuntimeError("podman no responde")
            return "ok"
        self.assertEqual(E.retry(flaky, (10, 30), sleeps.append), "ok")
        self.assertEqual(sleeps, [10, 30])
        sleeps.clear()
        with self.assertRaises(RuntimeError):
            E.retry(mock.Mock(side_effect=RuntimeError("x")), (1, 2, 3), sleeps.append)
        self.assertEqual(sleeps, [1, 2, 3])

    def test_transient_images_and_podman_failures_do_not_stop_the_run(self):
        state = {"calls": 0, "info": 0}

        def images():
            state["calls"] += 1
            if state["calls"] in (3, 4):                                            # fallan las dos primeras consultas de `before`
                raise RuntimeError("podman no responde (solo lectura: podman images)")
            return list(self.imgs)

        def podman():
            state["info"] += 1
            return state["info"] > 2                                                # `podman info` falla las dos primeras veces
        code = E.drive(self.run, self.ev, self.adapter_factory, deadline=FAR, max_tasks=1, images=images, podman=podman, free=lambda: 50.0,
                       space=lambda: {"host_free_gb": 50.0, "slack_gb": 0.0, "slack_measured": True}, inspect=self.inspect, rmi=self.rmi, sleep=lambda s: None)
        self.assertEqual(code, 0)
        self.assertEqual(self.calls, ["c00-xx-bm25-E1", "c00-xx-hybrid-E1"])

    def test_persistent_failure_before_a_task_stops_cleanly_with_exit_3_not_a_crash(self):
        code = self.drive(max_tasks=1, images=mock.Mock(side_effect=RuntimeError("podman no responde")))
        self.assertEqual(code, 3)
        self.assertEqual(self.calls, [])
        self.assertIn("stopped", self.events())
        self.assertNotIn("error", self.events())

    def test_images_query_failing_right_after_a_task_keeps_the_result_and_traceability_is_recovered_on_resume(self):
        n = {"i": 0}

        def images():
            n["i"] += 1
            if n["i"] >= 4:                                                         # tras evaluar la tarea, `podman images` deja de responder
                raise RuntimeError("podman no responde (solo lectura: podman images)")
            return ["protegida:latest"]
        self.assertEqual(self.drive(max_tasks=1, images=images, remove_downloaded=True), 0)
        self.assertEqual(set(self.records()), {"c00-xx-bm25-E1", "c00-xx-hybrid-E1"})      # el resultado esta guardado
        self.assertIn("images_unavailable", self.events())
        self.assertNotIn("error", self.events())
        self.assertEqual(self.rmis, [])
        # al reanudar, la imagen de la tarea (referencia determinista, no protegida) se registra como descargada por el lanzador y, con las
        # condiciones de su tarea clasificadas y guardadas, se elimina
        self.drive(max_tasks=0, remove_downloaded=True, images=lambda: ["protegida:latest", self.REF0])
        reg = self.logs("image_registry.json")
        self.assertTrue(reg[self.REF0]["reconstructed"])
        self.assertEqual(reg[self.REF0]["task"], ORDER[0])
        self.assertTrue(reg[self.REF0]["removed_at"])
        self.assertTrue(reg[self.REF0]["id"].startswith("sha256:id-"))
        self.assertEqual(self.rmis, [[self.REF0]])
        self.assertIn("registry_reconciled", self.events())

    def test_reconcile_never_registers_protected_images_nor_tasks_without_deterministic_reference(self):
        plan = E.build_plan(self.run)
        reg = {}
        present = [self.REF0, "docker.io/library/otra:latest"]
        added = E.reconcile_registry(reg, plan, present, {self.REF0}, self.inspect)          # la imagen ya estaba al primer lanzamiento
        self.assertEqual((added, reg), ([], {}))
        added = E.reconcile_registry(reg, plan, present, set(), self.inspect)
        self.assertEqual(added, [self.REF0])
        self.assertNotIn("docker.io/library/otra:latest", reg)


class Preload(Base):
    """Precarga con la CLI de Podman de las imagenes de Poly y Pro (TI-012): reintentos limitados, error real registrado, registro y proteccion."""

    def plan_tasks(self, *sources):
        return [p for p in E.build_plan(self.run) if p["source"] in sources and p["conds"]]

    def test_poly_and_pro_images_are_pulled_by_cli_before_evaluating_but_verified_never_is(self):
        self.assertEqual(self.drive(), 0)
        expected = [E.preload_ref(p["task"], p["source"], p["repo"]) for p in self.plan_tasks("Poly", "Pro")]
        self.assertEqual(self.pulls, expected)
        self.assertTrue(all(r and r.startswith(("ghcr.io/timesler/swe-polybench.eval.", "docker.io/jefzda/sweap-images:")) for r in expected))
        self.assertTrue(self.plan_tasks("Verified") and self.plan_tasks("Poly") and self.plan_tasks("Pro"))
        self.assertEqual(E.preload_ref("psf__requests-5414", "Verified", "psf/requests"), None)

    def test_pro_reference_uses_the_evaluator_function_including_the_128_character_truncation(self):
        task = "instance_internetarchive__openlibrary-910b08570210509f3bcfebf35c093a48243fe754-v0f5aece3601a5b4419f7ccec1dbda2071be28ee4"
        ref = E.preload_ref(task, "Pro", "internetarchive/openlibrary")
        self.assertEqual(ref, "docker.io/jefzda/sweap-images:internetarchive.openlibrary-internetarchive__openlibrary-910b08570210509f3bcfebf35c093a48243fe754-v0f5aece3601a5b4419f7ccec1dbda")
        self.assertEqual(len(ref.split(":", 1)[1]), 128)

    def test_image_already_local_is_not_pulled(self):
        first = self.plan_tasks("Poly")[0]
        self.imgs.append(E.preload_ref(first["task"], "Poly", first["repo"]))
        self.drive()
        self.assertNotIn(E.preload_ref(first["task"], "Poly", first["repo"]), self.pulls)

    def test_failed_pulls_are_retried_with_the_real_error_saved_per_attempt_and_the_run_resumes_on_success(self):
        first = self.plan_tasks("Poly", "Pro")[0]
        self.pull_rcs = [1, 1]                                                       # fallan 2 intentos y el 3.o funciona
        self.assertEqual(self.drive(max_tasks=len(self.plan_tasks("Verified", "Poly", "Pro"))), 0)
        ref = E.preload_ref(first["task"], first["source"], first["repo"])
        self.assertEqual(self.pulls[:3], [ref] * 3)
        evs = [json.loads(x) for x in (self.ev / "_logs" / "driver.jsonl").read_text(encoding="utf-8").splitlines()]
        pulls = [e for e in evs if e["event"] == "image_pull" and e["ref"] == ref]
        self.assertEqual([(e["attempt"], e["rc"]) for e in pulls], [(1, 1), (2, 1), (3, 0)])
        self.assertIn("unauthorized: simulado", pulls[0]["error"])                  # el error real (ultima linea de la salida) consta en el evento
        files = sorted(f.name for f in self.ev.glob(f"*/pull_{first['task'][:70]}__p*"))
        self.assertEqual(len(files), 3)
        self.assertIn("unauthorized: simulado", next(self.ev.glob(f"*/pull_{first['task'][:70]}__p01.txt")).read_text(encoding="utf-8"))

    def test_three_failed_pulls_stop_the_launcher_with_exit_3_without_consuming_evaluation_attempts(self):
        first = self.plan_tasks("Poly", "Pro")[0]
        self.pull_rcs = [1, 1, 1]
        self.assertEqual(self.drive(), 3)
        self.assertEqual(len(self.pulls), 3)
        self.assertNotIn(first["conds"][0], self.calls)                              # no se evaluo la tarea sin imagen
        self.assertEqual(self.logs("progress.json")["state"], "stopped")
        stopped = [json.loads(x) for x in (self.ev / "_logs" / "driver.jsonl").read_text(encoding="utf-8").splitlines()][-1]
        self.assertEqual(stopped["event"], "stopped")
        self.assertIn("tras 3 intentos", stopped["reason"])
        self.assertEqual(self.records(include_failed=True).keys() & {first["conds"][0]}, set())    # sin ficheros de intento fallido de evaluacion para esa tarea

    def test_pulled_image_is_registered_immediately_and_removed_only_with_the_flag_while_protected_ones_stay(self):
        self.pull_adds = True
        first = self.plan_tasks("Poly", "Pro")[0]
        ref = E.preload_ref(first["task"], first["source"], first["repo"])
        self.assertEqual(self.drive(max_tasks=len(self.plan_tasks("Verified", "Poly", "Pro"))), 0)       # sin --remove-downloaded
        reg = self.logs("image_registry.json")
        self.assertIn(ref, reg)
        self.assertEqual((reg[ref]["task"], reg[ref]["removed_at"], reg[ref]["id"]), (first["task"], None, "sha256:id-" + ref))
        self.assertNotIn("protegida:latest", reg)
        self.assertEqual(self.rmis, [])
        # reanudacion con la bandera: se elimina lo registrado una vez completo el grupo, nunca la protegida, sin tocar nada mas
        self.drive(remove_downloaded=True)
        flat = [r for refs in self.rmis for r in refs]
        self.assertIn(ref, flat)
        self.assertNotIn("protegida:latest", flat)

    def test_pull_stops_when_free_space_drops_below_the_margin_before_downloading(self):
        self.free_gb = 2.0
        self.assertEqual(self.drive(), 3)
        self.assertEqual(self.pulls, [])


if __name__ == "__main__":
    unittest.main()
