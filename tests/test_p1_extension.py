"""Pruebas de la ampliacion del piloto P1 a 50 tareas (seleccion anidada, lanzador, tabla, reproduccion sin API, plan de imagenes).
Sin API, sin red, sin Podman, sin escrituras en artefactos del piloto original."""
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from pilot_p1 import final_table as T
from pilot_p1 import image_plan as IP
from pilot_p1 import orchestrator as O
from pilot_p1 import prompts as P
from pilot_p1 import replay_validation as RV
from pilot_p1 import run_generation as R
from pilot_p1 import select_tasks as S


def put(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj), encoding="utf-8")


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = R.main(argv)
    return code, out.getvalue(), err.getvalue()


class Selection(unittest.TestCase):
    def setUp(self):
        self.om = S.load_manifest()
        self.pop = {r["id"]: r["source"] for r in self.om["population"]}
        self.repos = S.repo_map()
        self.plan = S.extension_plan(self.pop, self.repos)

    def test_original_sample_is_untouched(self):
        ids = S.verify_manifest(self.om)
        self.assertEqual((len(ids), S.selection_hash(ids)), (12, "6dbd0c9f9365690c"))
        self.assertEqual(self.plan["original_selection_hash"], "6dbd0c9f9365690c")

    def test_rounds_are_nested_quotas_and_contain_the_original_twelve(self):
        original = set(S.select(self.pop))
        prev = original
        for r, (n, quotas, h) in zip(self.plan["rounds"], S.EXTENSION_ROUNDS):
            self.assertEqual((r["round"], r["selection_hash"], r["n_tasks"]), (n, h, n))
            ids = set(r["tasks"])
            self.assertTrue(prev <= ids)                                           # cada ronda contiene a la anterior (la primera, a las 12)
            self.assertEqual({s: sum(1 for i in ids if self.pop[i] == s) for s in S.SOURCES}, quotas)
            self.assertTrue({t["id"] for t in r["new_tasks"]}.isdisjoint(prev))      # las nuevas no estan en la ronda anterior
            self.assertEqual(set(t["id"] for t in r["new_tasks"]) | prev, ids)
            prev = ids
        self.assertEqual(prev, set(self.pop))                                      # la ronda 50 es toda la poblacion del experimento original

    def test_new_tasks_counts_hash_and_conditions(self):
        self.assertEqual([len(r["new_tasks"]) for r in self.plan["rounds"]], [8, 10, 20])
        self.assertEqual((self.plan["n_new_tasks"], self.plan["n_conditions"]), (38, 114))
        self.assertEqual(len(set(self.plan["generation_order"])), 38)
        self.assertTrue(set(self.plan["generation_order"]).isdisjoint(S.select(self.pop)))
        self.assertEqual(self.plan["extension_hash"], S.EXTENSION_EXPECTED_HASH)

    def test_order_groups_by_repository_inside_each_source_and_ignores_results(self):
        order = ["a1", "b1", "a2", "c1", "b2"]
        repos = {"a1": "A", "a2": "A", "b1": "B", "b2": "B", "c1": "C"}
        self.assertEqual(S._grouped(order, repos), ["a1", "a2", "b1", "b2", "c1"])    # grupos por primera aparicion; dentro, orden hash
        for r in self.plan["rounds"]:                                              # fuente en bloques Verified, Poly, Pro
            seq = [S.SOURCES.index(t["source"]) for t in r["new_tasks"]]
            self.assertEqual(seq, sorted(seq))
            repos_seq = [t["repo"] for t in r["new_tasks"]]
            seen = []
            for x in repos_seq:                                                    # un repositorio no reaparece despues de otro dentro de su fuente
                if not seen or seen[-1] != x:
                    self.assertNotIn(x, seen)
                    seen.append(x)

    def test_saved_file_matches_the_recomputed_selection_and_a_changed_hash_is_rejected(self):
        order = S.verify_extension(S.load_extension())
        self.assertEqual(order, self.plan["generation_order"])
        bad = (S.EXTENSION_ROUNDS[0][0], S.EXTENSION_ROUNDS[0][1], "0000000000000000")
        with mock.patch.object(S, "EXTENSION_ROUNDS", (bad,) + S.EXTENSION_ROUNDS[1:]):
            with self.assertRaises(S.SelectionHashMismatch):
                S.extension_plan(self.pop, self.repos)
        tampered = dict(S.load_extension(), generation_order=list(reversed(order)))
        with self.assertRaises(S.SelectionError):
            S.verify_extension(tampered)


class LauncherExtension(unittest.TestCase):
    def test_check_extension_reproduces_the_expected_manifest_core(self):
        code, out, _ = run_cli(["check", "--sample", "extension"])
        self.assertEqual(code, 0, out)
        self.assertIn("114 condiciones", out)
        self.assertIn(S.load_extension()["expected_manifest_core_sha256"][:16], out)

    def test_check_original_is_unchanged(self):
        code, out, _ = run_cli(["check"])
        self.assertEqual(code, 0, out)
        self.assertIn("36 condiciones", out)

    def test_generate_and_gate_guards(self):
        for mode in ("generate", "gate"):
            self.assertEqual(run_cli([mode, "--sample", "extension", "--out-dir", str(R.PROTECTED)])[0], 2)         # run original protegido
            self.assertEqual(run_cli([mode, "--sample", "original", "--out-dir", str(R.PROTECTED)])[0], 2)           # tambien con --sample original
            code, _, err = run_cli([mode, "--sample", "extension", "--out-dir", str(O.RUNS_ROOT / "p1_run_otro")])
            self.assertEqual(code, 2)
            self.assertIn(R.EXTENSION_PREFIX, err)

    def test_generate_needs_the_api_key_and_creates_nothing(self):
        d = O.RUNS_ROOT / "p1_run_extension_test_sin_clave"
        env = {k: v for k, v in os.environ.items() if k not in R.KEY_VARS}
        with mock.patch.dict(os.environ, env, clear=True):
            code, _, err = run_cli(["generate", "--sample", "extension", "--out-dir", str(d)])
        self.assertEqual(code, 2)
        self.assertIn("GEMINI_API_KEY", err)
        self.assertFalse(d.exists())

    def test_check_extension_detects_a_changed_configuration(self):
        data = dict(S.load_extension(), expected_manifest_core_sha256="0" * 64)
        with tempfile.TemporaryDirectory() as td, mock.patch.object(S, "load_extension", return_value=data):
            code, _, err = run_cli(["check", "--sample", "extension", "--out-dir", str(Path(td) / "p1_run_extension_t")])      # sin run: compara con la huella
        self.assertEqual(code, 1)
        self.assertIn("DIFERENCIA", err)


class TableExtension(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.root = Path(self.td.name)

    def fixture(self):
        r = self.root
        put(r / "sel.json", {"population": [{"id": "t1", "source": "Verified"}, {"id": "t2", "source": "Poly"}, {"id": "t3", "source": "Verified"}]})
        put(r / "ext.json", {"rounds": [{"round": 20, "new_tasks": [{"id": "t1"}, {"id": "t2"}]}, {"round": 30, "new_tasks": [{"id": "t3"}]}]})
        for cond, task, status in (("c00-aaaaaaaa-bm25-E1", "t1", "applicable"), ("c01-bbbbbbbb-bm25-E1", "t2", "applicable"),
                                   ("c02-cccccccc-bm25-E1", "t3", "not_applicable")):
            put(r / "run" / "conditions" / cond / "generation.json", {"task_id": task})
            put(r / "run" / "conditions" / cond / "applicability.json", {"status": status, "patch_sha256": "x"})
        put(r / "smoke" / "01_ronda20" / "c00-aaaaaaaa-bm25-E1.json", {"cond_id": "c00-aaaaaaaa-bm25-E1", "classified": "apply_undetermined",
                                                                       "apply_status": "unknown", "run_label": "l1"})
        put(r / "smoke" / "02_reintento" / "c00-aaaaaaaa-bm25-E1.json", {"cond_id": "c00-aaaaaaaa-bm25-E1", "classified": "resolved",
                                                                         "apply_status": "applied", "run_label": "l2"})
        put(r / "smoke" / "02_reintento" / "c01-bbbbbbbb-bm25-E1.json", {"cond_id": "c01-bbbbbbbb-bm25-E1", "classified": "not_resolved",
                                                                         "apply_status": "applied", "run_label": "l3"})

    def rows(self):
        self.fixture()
        return T.build_extension_rows(self.root / "run", self.root / "smoke", self.root / "sel.json", self.root / "ext.json")

    def test_attempt_folders_are_ordered_by_name_and_rounds_are_attached(self):
        self.assertEqual(T.discover_attempts(self.root / "nada"), [])
        rows = {r["cond_id"]: r for r in self.rows()}
        self.assertEqual(T.discover_attempts(self.root / "smoke"), ["01_ronda20", "02_reintento"])
        self.assertEqual((rows["c00-aaaaaaaa-bm25-E1"]["outcome"], rows["c00-aaaaaaaa-bm25-E1"]["attempt"]), ("resolved", "02_reintento"))
        self.assertEqual({c: (r["sample"], r["round"]) for c, r in rows.items()},
                         {"c00-aaaaaaaa-bm25-E1": ("extension", 20), "c01-bbbbbbbb-bm25-E1": ("extension", 20), "c02-cccccccc-bm25-E1": ("extension", 30)})

    def test_by_round_tables_are_cumulative_and_pooled_includes_the_original(self):
        ext = self.rows()
        orig = [{"benchmark": "Verified", "strategy": "bm25", "applicability_G": "applicable", "outcome": "not_resolved",
                 "apply_status": "applied", "task_id": "o1", "round": 0, "sample": "original"}]
        sep = T.by_round_sections(orig, ext, pooled=False)
        self.assertEqual([len({r["task_id"] for r in rows}) for _, rows in sep], [2, 3, 3])      # 20: t1,t2; 30 y 50: t1,t2,t3
        pooled = T.by_round_sections(orig, ext, pooled=True)
        self.assertEqual([len({r["task_id"] for r in rows}) for _, rows in pooled], [3, 4, 4])   # + la original
        self.assertTrue(all(r["sample"] == "original" for r in pooled[0][1][:1]))
        total = T.aggregate(ext)[-1]
        self.assertEqual(total, ["**Total**", "", "3", "1", "2", "1", "1", "0"])

    def test_missing_extension_run_is_reported_not_invented(self):
        with self.assertRaises(FileNotFoundError):
            T.build_extension_rows(self.root / "no_existe", self.root / "smoke")
        err = io.StringIO()
        boom = mock.Mock(side_effect=FileNotFoundError("no existe la ejecucion de la ampliacion: x"))
        with redirect_stderr(err), mock.patch.object(T, "build_extension_rows", boom):
            self.assertEqual(T.main(["--sample", "extension"]), 1)
        self.assertIn("no existe la ejecucion de la ampliacion", err.getvalue())


class Replay(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        self.root = Path(self.td.name)

    def source(self):
        d = self.root / "src" / "conditions" / "c00-x-bm25-E1"
        d.mkdir(parents=True)
        (d / "prompt.txt").write_bytes(P.serialize_prompt("hola"))
        (d / "response.txt").write_bytes("respuesta".encode())
        put(d / "generation.json", {"usage": {"input": 7, "output": 3, "thinking": 0, "total": 10}, "model_version": "m", "finish_reason": "STOP"})
        return self.root / "src"

    def test_replay_client_returns_the_stored_response_by_prompt_and_rejects_unknown_prompts(self):
        c = RV.ReplayClient(self.source())
        r = c.generate("hola", model="m", max_output_tokens=1, thinking_level="minimal")
        self.assertEqual((r.text, r.input_tokens, r.output_tokens, r.model_version, r.finish_reason), ("respuesta", 7, 3, "m", "STOP"))
        self.assertFalse(c.is_synthetic)
        with self.assertRaises(RV.UnknownPrompt):
            c.generate("otro prompt", model="m", max_output_tokens=1, thinking_level="minimal")
        self.assertEqual(c.calls, ["c00-x-bm25-E1"])

    def test_compare_distinguishes_identical_timing_only_and_real_differences(self):
        def cond(base, name, app, conv, patch):
            d = base / "conditions" / name
            d.mkdir(parents=True)
            put(d / "applicability.json", app)
            put(d / "conversion.json", conv)
            if patch is not None:
                (d / "diff.patch").write_text(patch, encoding="utf-8")
        a, b = self.root / "a", self.root / "b"
        att = lambda t: {"status": "applicable", "attempts": [{"attempt": 1, "duration_s": t, "returncode": 0}]}
        cond(a, "c0", att(1.0), {"status": "ok"}, "P")
        cond(b, "c0", att(2.0), {"status": "ok"}, "P")                    # solo cambia la duracion medida
        cond(a, "c1", att(1.0), {"status": "ok"}, "P")
        cond(b, "c1", att(1.0), {"status": "otro"}, "P")                  # diferencia real en conversion
        cond(a, "c2", {"status": "not_applicable", "attempts": []}, {"status": "ok"}, None)
        cond(b, "c2", {"status": "applicable", "attempts": []}, {"status": "ok"}, None)   # cambia el estado de aplicabilidad
        rep = RV.compare(a, b, names=("applicability.json", "conversion.json", "diff.patch"))
        self.assertEqual(rep["files"]["applicability.json"]["identical_except_timing"], 1)
        self.assertEqual(rep["files"]["conversion.json"]["different"], 1)
        self.assertEqual(rep["files"]["diff.patch"]["identical"], 3)      # c2 sin parche en ambos cuenta como identico
        self.assertEqual(rep["applicability_status_mismatches"], ["c2"])
        self.assertFalse(rep["identical_everywhere"])
        self.assertEqual({d["cond_id"] for d in rep["details"]}, {"c1", "c2"})

    def test_replay_refuses_the_original_run_and_non_empty_directories(self):
        with self.assertRaises(ValueError):
            RV.replay(RV.SOURCE_RUN)
        d = self.root / "p1_run_x"
        d.mkdir()
        (d / "algo.txt").write_text("x")
        with self.assertRaises(ValueError):
            RV.replay(d)


class ImagePlan(unittest.TestCase):
    def test_references_are_deterministic_for_verified_and_poly_only(self):
        self.assertEqual(IP.image_ref("psf__requests-2931", "Verified"), "docker.io/swebench/sweb.eval.x86_64.psf_1776_requests-2931:latest")
        self.assertEqual(IP.image_ref("Significant-Gravitas__AutoGPT-4652", "Poly"),
                         "ghcr.io/timesler/swe-polybench.eval.x86_64.significant-gravitas__autogpt-4652:latest")
        self.assertIsNone(IP.image_ref("instance_ansible__ansible-1", "Pro"))

    def test_plan_lists_the_38_new_tasks_in_the_predetermined_order_without_touching_podman(self):
        rows = IP.plan()
        self.assertEqual([r["order"] for r in rows], list(range(1, 39)))
        self.assertEqual([r["round"] for r in rows], [20] * 8 + [30] * 10 + [50] * 20)
        self.assertTrue(all(r["local"] is None for r in rows))
        self.assertEqual([r["task_id"] for r in rows], S.load_extension()["generation_order"])
        self.assertEqual(len(IP.plan((30,))), 10)

    def test_summary_counts_local_and_pending_images(self):
        rows = IP.plan((20,), local=["docker.io/library/x:latest"])
        self.assertEqual(IP.summary(rows)["ronda 20"], {"tareas": 8, "locales": 0, "por_descargar": 8, "por_fuente": {"Verified": 5, "Poly": 2, "Pro": 1}})
        local = ["ghcr.io/timesler/swe-polybench.eval.x86_64.keras-team__keras-19201:latest"]
        self.assertTrue(IP.present("keras-team__keras-19201", "Poly", local))
        self.assertFalse(IP.present("yt-dlp__yt-dlp-5933", "Poly", local))


if __name__ == "__main__":
    unittest.main()
