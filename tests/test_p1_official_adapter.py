"""Pruebas con mocks del adaptador oficial de P1 (3B.2). No ejecuta evaluaciones, ni red, ni Docker, ni LLM."""
import hashlib
import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import p1_official_adapter as A
from pilot_p1 import functional as F
from pilot_p1 import gate as G

PATCH = b"diff --git a/x b/x\n"
SHA = hashlib.sha256(PATCH).hexdigest()


def gate_result(status, rc):
    att = G.GateAttempt(1, status, ["git", "apply", "--check", "-p1", "<p>"], rc, "", "" if rc == 0 else "error: patch failed")
    return G.GateResult(status, "r", SHA, ["x"], [att], "git")


class Base(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.tmp = Path(self.td.name)
        (self.tmp / "d.patch").write_bytes(PATCH)

    def req(self, task="t1", label="p1-real-x-c00"):
        return F.EvalRequest("c00", "pair", task, "bm25", "E1", str(self.tmp / "d.patch"), SHA, label, "o/r", "abc123")

    def adapter(self, source="Verified", **kw):
        return A.OfficialAdapter(self.tmp / "logs", sources={"t1": source}, source_factory=lambda t: None, **kw)


class Evaluate(Base):
    def run_verified(self, resolved, applied, local=None):
        ad = self.adapter(verified_runner=lambda r, p: (resolved, applied))
        with mock.patch.object(G, "gate_check", return_value=local or gate_result(G.APPLICABLE, 0)):
            return ad.evaluate(self.req())

    def test_verified_uses_official_report_field_not_local_check(self):
        resp = self.run_verified(True, True)
        self.assertEqual((resp.apply_evidence["source"], resp.apply_evidence["operation"], resp.apply_evidence["result_field"]),
                         (A.REPORT_SOURCE, "evaluator_report_field", True))
        loc = resp.evidence["local_apply_check"]
        self.assertEqual((loc["source"], loc["official_apply_observed"]), (F.LOCAL_PRECHECK_SOURCE, False))
        c = F.classify_response(resp, SHA)
        self.assertEqual((c.outcome, c.apply_status, resp.outcome), (F.RESOLVED, F.APPLIED, F.RESOLVED))

    def test_official_rejection_vs_local_rejection(self):
        c = F.classify_response(self.run_verified(False, False), SHA)           # rechazo del evaluador oficial
        self.assertEqual(c.outcome, F.EVALUATOR_APPLY_FAILED)
        # rechazo solo local: el evaluador oficial SI se ejecuta y su resultado se conserva; no es evaluator_apply_failed
        resp = self.run_verified(False, True, gate_result(G.NOT_APPLICABLE, 1))
        self.assertEqual(resp.evidence["local_apply_check"]["status"], G.NOT_APPLICABLE)
        self.assertEqual((resp.outcome, F.classify_response(resp, SHA).outcome), (F.NOT_RESOLVED, F.NOT_RESOLVED))

    def test_local_evidence_alone_never_accredits_application(self):
        resp = self.run_verified(True, None)                                    # el informe oficial no trae el campo
        self.assertEqual((resp.apply_status, resp.apply_evidence, resp.outcome), (F.UNKNOWN, None, F.RESOLVED))
        c = F.classify_response(resp, SHA)
        self.assertEqual(c.outcome, F.APPLY_UNDETERMINED)                       # resultado comunicado: resolved (en el registro)
        local = dict(resp.evidence["local_apply_check"], evaluator="x", exit_code=0)
        forged = F.EvalResponse(F.RESOLVED, {}, "", F.APPLIED, local)           # aunque se declare applied con la evidencia local
        c = F.classify_response(forged, SHA)
        self.assertEqual((c.outcome, c.evidence_sufficient), (F.APPLY_UNDETERMINED, False))
        self.assertTrue(any("local" in r for r in c.reasons))

    def test_gate_env_error_does_not_block_official_run(self):
        resp = self.run_verified(True, True, gate_result(G.ENV_ERROR, 128))
        self.assertEqual(resp.evidence["local_apply_check"]["status"], G.ENV_ERROR)
        self.assertEqual(F.classify_response(resp, SHA).outcome, F.RESOLVED)

    def test_bad_label_hash_and_source(self):
        with self.assertRaises(F.EvaluatorInfraError):
            self.adapter().evaluate(self.req(label="downstream-bm25"))
        (self.tmp / "d.patch").write_bytes(PATCH + b"x")
        with self.assertRaises(F.EvaluatorInfraError):
            self.adapter().evaluate(self.req())
        with self.assertRaises(F.EvaluatorInfraError):
            self.adapter().evaluate(self.req(task="other"))

    def test_verified_exception_becomes_infra(self):
        def boom(r, p):
            raise RuntimeError("docker caido")
        with mock.patch.object(G, "gate_check", return_value=gate_result(G.APPLICABLE, 0)):
            with self.assertRaises(F.EvaluatorInfraError):
                self.adapter(verified_runner=boom).evaluate(self.req())

    def run_runner(self, source, stdout, rc=0, report=None, write=True):
        seen = {}

        def fake(cmd, **kw):
            seen["cmd"] = cmd
            if report is not None and write:                       # el runner escribe el informe oficial en work/results
                work = Path(cmd[cmd.index("--work-dir") + 1]) / "results"
                work.mkdir(parents=True, exist_ok=True)
                (work / "t1_result.json").write_text(json.dumps(report), encoding="utf-8")
            return subprocess.CompletedProcess(cmd, rc, stdout, "")
        ad = self.adapter(source, subprocess_run=fake)
        with mock.patch.object(G, "gate_check", return_value=gate_result(G.APPLICABLE, 0)):
            return ad, seen, ad.evaluate(self.req())

    def report_path(self):
        return self.tmp / "logs" / "poly" / "p1-real-x-c00" / "results" / "t1_result.json"

    def poly(self, resolved=False, patch_applied=True, generation=True, iid="t1", marker_resolved=None, **kw):
        report = {"instance_id": iid, "patch_applied": patch_applied, "generation": generation, "resolved": resolved}
        mr = resolved if marker_resolved is None else marker_resolved
        out = "ruido\nTFM_POLYBENCH_RESULT=" + json.dumps({"instance_id": iid, "resolved": mr, "result_file": str(self.report_path())})
        return self.run_runner("Poly", out, report=report, **kw)[2]

    def test_poly_report_fields_applied_rejected_unknown(self):
        r = self.poly(True, True, True)
        self.assertEqual((r.apply_status, r.apply_evidence["source"], r.apply_evidence["result_field"]), (F.APPLIED, A.POLY_SOURCE, True))
        self.assertEqual(r.evidence["official_report"]["patch_applied"], True)
        self.assertEqual(F.classify_response(r, SHA).outcome, F.RESOLVED)
        r = self.poly(False, False, True)                           # rechazo efectivo del parche del modelo
        self.assertEqual(F.classify_response(r, SHA).outcome, F.EVALUATOR_APPLY_FAILED)
        r = self.poly(False, False, False)                          # parche vacio / fallo del test patch: desconocido
        self.assertEqual((r.apply_status, r.apply_evidence, r.outcome), (F.UNKNOWN, None, F.NOT_RESOLVED))
        self.assertEqual(r.evidence["official_report"]["generation"], False)
        self.assertEqual(F.classify_response(r, SHA).outcome, F.APPLY_UNDETERMINED)

    def test_poly_report_must_belong_to_this_condition(self):
        with self.assertRaises(F.EvaluatorInfraError):              # otro instance_id
            self.poly(iid="otro")
        with self.assertRaises(F.EvaluatorInfraError):              # resolved del informe distinto del marcador
            self.poly(resolved=False, marker_resolved=True)
        f = self.report_path()                                      # informe anterior que esta ejecucion no reescribe
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"instance_id": "t1", "patch_applied": True, "generation": True, "resolved": False}))
        os.utime(f, (1, 1))
        with self.assertRaises(F.EvaluatorInfraError):
            self.poly(write=False)

    def test_pro_keeps_reported_result_without_apply_evidence(self):
        ad, seen, resp = self.run_runner("Pro", "ruido\nTFM_PROBENCH_RESULT=" + json.dumps({"resolved": True}))
        self.assertEqual((resp.outcome, resp.apply_status, resp.apply_evidence), (F.RESOLVED, F.UNKNOWN, None))
        self.assertEqual(F.classify_response(resp, SHA).outcome, F.APPLY_UNDETERMINED)
        work = Path(seen["cmd"][seen["cmd"].index("--work-dir") + 1])
        self.assertTrue(str(work).startswith(str((self.tmp / "logs").resolve())))
        self.assertIn("p1-real-x-c00", work.name)

    def test_runner_failures_are_infra(self):
        for out, rc in (("", 1), ("sin marcador", 0), ("TFM_POLYBENCH_RESULT=no-json", 0)):
            with self.assertRaises(F.EvaluatorInfraError):
                self.run_runner("Poly", out, rc)


class Allowed(unittest.TestCase):
    def test_enabled_only_for_real_runs(self):
        ad = A.OfficialAdapter("x")
        F.check_evaluator_allowed(ad, synthetic_run=False)
        with self.assertRaises(F.OfficialEvaluatorNotAllowed):
            F.check_evaluator_allowed(ad, synthetic_run=True)
        with self.assertRaises(F.OfficialEvaluatorNotAllowed):
            F.check_evaluator_allowed(F.FakeFunctionalEvaluator(), synthetic_run=False)


def diff_section(path):
    return f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@\n-a\n+b\n"


def applied(path):
    return f"Checking patch {path}...\nApplied patch {path} cleanly.\n"


class ParseGitApplyLog(unittest.TestCase):
    """Grupos 1 y 2: interpretacion del log de ``git apply -v`` (fichero y multiplicidad, conservadora ante lo ambiguo)."""
    P1 = diff_section("lib/a.py")
    P2 = diff_section("lib/a.py") + diff_section("lib/b.py")

    def applied(self, log, patch):
        return A.parse_git_apply_log(log, patch)["applied"]

    def test_applied_rejected_empty_partial_and_noise(self):
        self.assertIs(self.applied("HEAD is now at 1\n" + applied("lib/a.py") + "otra linea\n", self.P1), True)
        rejected = "Checking patch lib/a.py...\nerror: patch failed: lib/a.py:1\nerror: lib/a.py: patch does not apply\n"
        self.assertIs(self.applied(rejected, self.P1), False)
        self.assertIsNone(self.applied("", self.P1))
        self.assertIsNone(self.applied("HEAD is now at 1\n", self.P1))                     # sin lineas de git apply
        self.assertIsNone(self.applied(applied("lib/a.py"), self.P2))                      # solo una de las dos secciones
        self.assertIsNone(self.applied(applied("lib/a.py"), ""))                           # parche sin secciones

    def test_files_and_multiplicity_must_match_not_only_the_count(self):
        both = diff_section("lib/a.py") + diff_section("lib/a.py")                          # dos secciones del mismo fichero
        self.assertIs(self.applied(applied("lib/a.py") * 2, both), True)
        self.assertIsNone(self.applied(applied("lib/a.py"), both))                         # falta una seccion
        self.assertIsNone(self.applied(applied("lib/a.py") * 2, self.P2))                  # mismo numero, ficheros distintos
        self.assertIsNone(self.applied(applied("lib/a.py") * 3, both))                     # sobran aplicaciones
        self.assertIs(self.applied(applied("lib/a.py") + applied("lib/b.py"), self.P2), True)
        rename = "diff --git a/old.py b/new.py\nrename from old.py\nrename to new.py\n"
        self.assertIs(self.applied("Checking patch old.py => new.py...\nApplied patch old.py => new.py cleanly.\n", rename), True)

    def test_error_line_with_all_sections_applied_is_ambiguous(self):
        self.assertIsNone(self.applied(applied("lib/a.py") + "error: algo posterior\n", self.P1))
        self.assertIsNone(self.applied("error: patch failed: lib/a.py:1\n" + applied("lib/a.py"), self.P1))   # rechazo con aplicacion: ambiguo


PRO_PATCH = (diff_section("lib/a.py") + diff_section("lib/b.py")).encode()
PRO_SHA = hashlib.sha256(PRO_PATCH).hexdigest()
LABEL = "p1-real-x-c00"


def cp(args, out="", err="", rc=0):
    return subprocess.CompletedProcess(args, rc, out, err)


class ProContainerLog(Base):
    """Grupos 3 a 6: captura del log del contenedor de Pro (identificacion, identidad del parche, fallos de captura, clasificacion)."""

    def setUp(self):
        super().setUp()
        (self.tmp / "pro.patch").write_bytes(PRO_PATCH)
        orig = A._ContainerLog                                    # clase real (A._ContainerLog se sustituye mientras dura la prueba)
        fast = type("Fast", (orig,), {"__init__": lambda self, label, podman, interval=0.01: orig.__init__(self, label, podman, interval)})
        patcher = mock.patch.object(A, "_ContainerLog", fast)
        patcher.start()
        self.addCleanup(patcher.stop)

    def podman(self, containers, calls=None):
        """containers: {id: (run_label_en_el_montaje, texto_del_log)}"""
        def run(args):
            if calls is not None:
                calls.append(list(args))
            if args[0] == "ps":
                return cp(args, "\n".join(containers) + "\n")
            if args[0] == "inspect":
                return cp(args, f'[{{"Source":"/mnt/c/x/{containers[args[1]][0]}/workspace"}}]|img')
            return cp(args, containers[args[1]][1])
        return run

    def evaluate(self, containers, mounted=PRO_PATCH, podman=None, resolved=False):
        def fake(cmd, **kw):
            work = Path(cmd[cmd.index("--work-dir") + 1])
            ws = work / "results" / "t1" / "workspace"
            ws.mkdir(parents=True, exist_ok=True)
            if mounted is not None:
                (ws / "patch.diff").write_bytes(mounted)
            time.sleep(0.4)                                       # el evaluador sigue ejecutandose: el sondeo tiene tiempo de leer el log
            return subprocess.CompletedProcess(cmd, 0, "ruido\nTFM_PROBENCH_RESULT=" + json.dumps({"resolved": resolved}), "")
        ad = self.adapter("Pro", subprocess_run=fake, container_log_runner=podman or self.podman(containers))
        req = F.EvalRequest("c00", "pair", "t1", "bm25", "E1", str(self.tmp / "pro.patch"), PRO_SHA, LABEL, "o/r", "abc123")
        with mock.patch.object(G, "gate_check", return_value=gate_result(G.APPLICABLE, 0)):
            return ad, req, ad.evaluate(req)

    GOOD = applied("lib/a.py") + applied("lib/b.py")

    def test_container_identified_by_run_label_and_other_conditions_ignored(self):
        calls = []
        containers = {"c1": ("p1-real-x-OTHER", applied("lib/a.py")), "c2": (LABEL, self.GOOD)}
        ad, req, resp = self.evaluate(containers, podman=self.podman(containers, calls))
        self.assertEqual(resp.apply_evidence["container_id"], "c2")
        self.assertNotIn(["logs", "c1"], calls)                                    # nunca se lee el log de otra condicion
        log = Path(resp.apply_evidence["container_log_file"]).read_text(encoding="utf-8")
        self.assertIn(f"# run_label: {LABEL}", log)
        self.assertIn("# container_id: c2", log)
        self.assertIn("Applied patch lib/b.py cleanly.", log)

    def test_applied_end_to_end_with_explicit_source_and_derived_boolean(self):
        _, req, resp = self.evaluate({"c2": (LABEL, self.GOOD)})
        ev = resp.apply_evidence
        self.assertEqual((ev["source"], ev["operation"], ev["result_field"]), (A.PRO_LOG_SOURCE, "evaluator_report_field", True))
        self.assertIn("log del contenedor", ev["command"])                         # booleano derivado del log, no campo del evaluador
        self.assertTrue(ev["container_patch_identical_to_original"])
        self.assertEqual(ev["container_patch_sha256"], PRO_SHA)
        c = F.classify_response(resp, PRO_SHA)
        self.assertEqual((c.outcome, c.apply_status, c.evidence_sufficient), (F.NOT_RESOLVED, F.APPLIED, True))
        self.assertEqual(resp.evidence["official_report"]["apply_observation"]["files_expected"], {"lib/a.py": 1, "lib/b.py": 1})
        _, _, resp = self.evaluate({"c2": (LABEL, self.GOOD)}, resolved=True)      # el evaluador oficial dice resolved
        self.assertEqual(F.classify_response(resp, PRO_SHA).outcome, F.RESOLVED)

    def test_rejection_is_not_applied_and_keeps_official_result(self):
        bad = "Checking patch lib/a.py...\nerror: patch failed: lib/a.py:1\nerror: lib/a.py: patch does not apply\n"
        _, _, resp = self.evaluate({"c2": (LABEL, bad)})
        self.assertEqual((resp.apply_status, resp.apply_evidence["result_field"]), (F.NOT_APPLIED, False))
        self.assertEqual(F.classify_response(resp, PRO_SHA).outcome, F.EVALUATOR_APPLY_FAILED)

    def test_mounted_patch_different_from_original_is_unknown(self):
        _, _, resp = self.evaluate({"c2": (LABEL, self.GOOD)}, mounted=PRO_PATCH.replace(b"\n", b"\r\n"))   # p. ej. copia con CRLF
        self.assertEqual((resp.apply_status, resp.apply_evidence), (F.UNKNOWN, None))
        self.assertFalse(resp.evidence["official_report"]["container_patch_identical_to_original"])
        self.assertEqual(F.classify_response(resp, PRO_SHA).outcome, F.APPLY_UNDETERMINED)
        _, _, resp = self.evaluate({"c2": (LABEL, self.GOOD)}, mounted=None)                                   # sin parche montado legible
        self.assertEqual(F.classify_response(resp, PRO_SHA).outcome, F.APPLY_UNDETERMINED)

    def test_capture_failures_are_unknown_not_errors(self):
        def boom(args):
            raise OSError("podman no disponible")
        _, _, resp = self.evaluate({}, podman=boom)                                 # la captura falla: no rompe la evaluacion
        self.assertEqual((resp.outcome, resp.apply_status), (F.NOT_RESOLVED, F.UNKNOWN))
        self.assertEqual(F.classify_response(resp, PRO_SHA).outcome, F.APPLY_UNDETERMINED)
        _, _, resp = self.evaluate({})                                              # ningun contenedor de esta condicion
        self.assertIsNone(resp.apply_evidence)
        self.assertIsNone(resp.evidence["official_report"]["apply_observation"]["applied"])
        _, _, resp = self.evaluate({"c2": (LABEL, "")})                             # contenedor sin log
        self.assertEqual(F.classify_response(resp, PRO_SHA).outcome, F.APPLY_UNDETERMINED)

    def test_ambiguous_or_incomplete_log_keeps_apply_undetermined(self):
        for log in (applied("lib/a.py"),                                            # solo una de las dos secciones
                    self.GOOD + "error: posterior\n",                               # aplicado pero con linea error:
                    "HEAD is now at 1\nUpdating files: 10%\n"):                     # sin lineas de git apply
            _, _, resp = self.evaluate({"c2": (LABEL, log)})
            c = F.classify_response(resp, PRO_SHA)
            self.assertEqual((resp.apply_status, c.outcome), (F.UNKNOWN, F.APPLY_UNDETERMINED), log)

    def test_without_capture_pro_keeps_no_apply_evidence(self):
        ad = self.adapter("Pro", subprocess_run=lambda cmd, **kw: subprocess.CompletedProcess(
            cmd, 0, "TFM_PROBENCH_RESULT=" + json.dumps({"resolved": False}), ""))
        req = F.EvalRequest("c00", "pair", "t1", "bm25", "E1", str(self.tmp / "pro.patch"), PRO_SHA, LABEL, "o/r", "abc123")
        with mock.patch.object(G, "gate_check", return_value=gate_result(G.APPLICABLE, 0)):
            resp = ad.evaluate(req)
        self.assertEqual((resp.apply_status, resp.apply_evidence), (F.UNKNOWN, None))


class LauncherIntegration(Base):
    """Integracion (TI-007): PolyBench del piloto usa el lanzador de compatibilidad; Pro y Verified no."""

    def launched_cmd(self, source, marker):
        seen = {}

        def fake(cmd, **kw):
            seen["cmd"] = list(cmd)
            return subprocess.CompletedProcess(cmd, 1, "", "")          # error de runner: solo interesa la orden lanzada
        ad = self.adapter(source, subprocess_run=fake)
        with mock.patch.object(G, "gate_check", return_value=gate_result(G.APPLICABLE, 0)):
            with self.assertRaises(F.EvaluatorInfraError):
                ad.evaluate(self.req())
        return seen["cmd"]

    def test_poly_uses_the_compat_launcher_with_the_poly_environment(self):
        from src.downstream import evaluation as ev
        cmd = self.launched_cmd("Poly", "TFM_POLYBENCH_RESULT=")
        self.assertEqual(Path(cmd[0]).resolve(), (A.ROOT / ev.POLYBENCH_PYTHON).resolve())      # .venv-polybench
        self.assertEqual(Path(cmd[3]).resolve(), (A.ROOT / "p1_polybench_launcher.py").resolve())
        self.assertNotEqual(Path(cmd[3]).name, Path(ev.POLYBENCH_RUNNER).name)                    # no el runner directamente
        self.assertEqual(cmd[cmd.index("--instance-id") + 1], "t1")
        self.assertIn("--work-dir", cmd)

    def test_launcher_runs_exactly_the_runner_the_adapter_used_before(self):
        import p1_polybench_launcher as L
        from src.downstream import evaluation as ev
        self.assertTrue((A.ROOT / "p1_polybench_launcher.py").is_file())
        self.assertEqual(L.RUNNER.resolve(), (A.ROOT / ev.POLYBENCH_RUNNER).resolve())

    def test_pro_does_not_use_the_poly_launcher(self):
        from src.downstream import evaluation as ev
        cmd = self.launched_cmd("Pro", "TFM_PROBENCH_RESULT=")
        self.assertNotIn("p1_polybench_launcher.py", " ".join(cmd))
        self.assertEqual(Path(cmd[3]).resolve(), (A.ROOT / ev.PROBENCH_RUNNER).resolve())


if __name__ == "__main__":
    unittest.main()
