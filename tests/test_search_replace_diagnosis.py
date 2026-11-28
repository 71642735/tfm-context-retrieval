import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.evaluation import search_replace_diagnosis as D

PROMPT = ("You are fixing an issue.\n\nISSUE:\nbug\n\nRETRIEVED CONTEXT:\n--- Chunk 1 ---\nFile: a.py\nLines: 1-3\nSymbol: f\n\n"
          "def f():\n    return 1\n\n--- Chunk 2 ---\nFile: b.py\nLines: 10-12\nSymbol: g\n\ndef g():\n    pass\n\nINSTRUCTIONS:\n- edit\n")


def make_gen(root: Path, status: str, detail: str, response: str, finish: str = "STOP", gen_status: str = "ok", parts=None, with_parts: bool = True) -> Path:
    gen = root / "conditions" / "c00-x-bm25-E1"
    gen.mkdir(parents=True)
    (gen / "prompt.txt").write_text(PROMPT, encoding="utf-8")
    (gen / "response.txt").write_text(response, encoding="utf-8")
    (gen / "applicability.json").write_text(json.dumps({"reason": f"conversion:{status}", "attempts": [], "status": "not_applicable"}), encoding="utf-8")
    (gen / "conversion.json").write_text(json.dumps({"status": status, "detail": detail, "blocks": []}), encoding="utf-8")
    g = {"finish_reason": finish, "status": gen_status}
    if with_parts:
        g["response_parts"] = {"n_parts": len(parts or []), "parts": parts or []}
    (gen / "generation.json").write_text(json.dumps(g), encoding="utf-8")
    (gen / "format_metrics.json").write_text(json.dumps({"external_fences_present": False}), encoding="utf-8")
    return gen


EDIT = "FILE: a.py\n<<<<<<< SEARCH\n{search}\n=======\n{replace}\n>>>>>>> REPLACE\n"


class TestDiffGeometry(unittest.TestCase):
    DIFF = ("--- a/a.py\n+++ b/a.py\n@@ -5,4 +5,4 @@\n keep\n-old\n+new\n keep\n--- a/b.py\n+++ b/b.py\n@@ -20,2 +20,3 @@\n x\n+added\n y\n")

    def test_touched_lines_removed_and_inserted(self):
        t = D.touched_old_lines(self.DIFF)
        self.assertEqual(t["a.py"], {6})
        self.assertEqual(t["b.py"], {20, 21})

    def test_edit_vs_reference_overlap_distance_and_other_files(self):
        ref = {"a.py": {6, 7}}
        same = D.edit_vs_reference(D.touched_old_lines(self.DIFF), ref)
        self.assertTrue(same["touches_ref_file"] and same["edit_overlaps_ref_lines"])
        near = D.edit_vs_reference({"a.py": {9}}, ref)
        self.assertEqual((near["edit_overlaps_ref_lines"], near["min_line_distance"]), (False, 2))
        other = D.edit_vs_reference({"c.py": {1}}, ref)
        self.assertTrue(other["touches_only_other_files"] and not other["touches_ref_file"])

    def test_context_vs_reference_uses_chunk_ranges_and_files(self):
        chunks = D.parse_chunks(D.da.split_prompt(PROMPT)[2])
        self.assertEqual([(c["file"], c["start"], c["end"]) for c in chunks], [("a.py", 1, 3), ("b.py", 10, 12)])
        inside = D.context_vs_reference(chunks, {"a.py": {2, 3}})
        self.assertTrue(inside["context_covers_all_ref_lines"])
        partly = D.context_vs_reference(chunks, {"a.py": {3, 50}})
        self.assertTrue(partly["context_covers_any_ref_line"] and not partly["context_covers_all_ref_lines"])
        none = D.context_vs_reference(chunks, {"z.py": {1}})
        self.assertFalse(none["context_has_ref_file"] or none["context_covers_any_ref_line"])


class TestNonApplicable(unittest.TestCase):
    def run_case(self, **kw):
        with tempfile.TemporaryDirectory() as tmp:
            gen = make_gen(Path(tmp), **kw)
            before = sorted(p.name for p in gen.iterdir())
            out = D.diagnose_non_applicable(gen)
            self.assertEqual(before, sorted(p.name for p in gen.iterdir()))          # solo lectura
        return out

    def test_failure_stage_is_conversion_not_git_apply(self):
        out = self.run_case(status="parse_error", detail="linea 1: texto fuera de un bloque: 'To fix'", response="To fix the issue.\n")
        self.assertEqual(out["stage_failed"], "conversion")
        self.assertEqual(out["parse_subtype"], "prosa_fuera_de_bloque")

    def test_empty_responses_are_split_by_what_the_model_returned(self):
        fc = [{"kinds": ["function_call"], "function_call": {"name": "x"}}]
        self.assertEqual(self.run_case(status="parse_error", detail="no hay ningun bloque SEARCH/REPLACE", response="", parts=fc)["empty_response_kind"], "function_call")
        self.assertEqual(self.run_case(status="parse_error", detail="no hay ningun bloque SEARCH/REPLACE", response="", parts=[])["empty_response_kind"], "sin_partes")
        self.assertEqual(self.run_case(status="parse_error", detail="no hay ningun bloque SEARCH/REPLACE", response="", with_parts=False)["empty_response_kind"], "sin_registro_de_partes")

    def test_truncated_response_with_text(self):
        out = self.run_case(status="parse_error", detail="linea 1: texto fuera de un bloque", response="partial text", finish="MAX_TOKENS")
        self.assertEqual(out["parse_subtype"], "truncada_por_max_tokens")

    def test_search_not_found_relation_with_context(self):
        absent = self.run_case(status="search_not_found", detail="bloque 0 (a.py): SEARCH no aparece en el fichero", response=EDIT.format(search="def h():\n    return 9", replace="x"))
        self.assertEqual(absent["search_context_category"], "texto_no_en_contexto")
        self.assertTrue(absent["path_in_context"])
        self.assertEqual(absent["search_line_frac_in_context"], 0.0)
        spaced = self.run_case(status="search_not_found", detail="bloque 0 (a.py): SEARCH no aparece en el fichero", response=EDIT.format(search="def  f():\n  return 1", replace="x"))
        self.assertEqual(spaced["search_context_category"], "en_contexto_con_formato_distinto")
        literal = self.run_case(status="search_not_found", detail="bloque 0 (a.py): SEARCH no aparece en el fichero", response=EDIT.format(search="def f():\n    return 1", replace="x"))
        self.assertEqual(literal["search_context_category"], "literal_en_contexto")

    def test_path_outside_context_and_empty_diff(self):
        outside = self.run_case(status="search_not_found", detail="bloque 0 (zz.py): SEARCH no aparece en el fichero",
                                response="FILE: zz.py\n<<<<<<< SEARCH\nfoo\n=======\nbar\n>>>>>>> REPLACE\n")
        self.assertFalse(outside["path_in_context"])
        same = self.run_case(status="empty_diff", detail="las ediciones no cambian ningun fichero", response=EDIT.format(search="same", replace="same"))
        self.assertTrue(same["search_equals_replace"])


class TestTestLevel(unittest.TestCase):
    def test_verified_report_observable_outcomes_and_independent_p2p_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            func = Path(tmp)
            d = func / "logs" / "run_evaluation" / "lab" / "model" / "task"
            d.mkdir(parents=True)
            (d / "test_output.txt").write_text("E   AssertionError: x\n=== 1 failed in 0.1s ===\n", encoding="utf-8")

            def report(f_ok, f_bad, p_bad):
                (d / "report.json").write_text(json.dumps({"task": {"tests_status": {"FAIL_TO_PASS": {"success": ["t"] * f_ok, "failure": ["t"] * f_bad},
                                                                                       "PASS_TO_PASS": {"success": ["p"] * 3, "failure": ["p"] * p_bad}}}}), encoding="utf-8")
            report(0, 2, 0)
            self.assertEqual(D.test_level("Verified", func, "lab", None, "task")["test_outcome"], "ningun_f2p_pasa")
            report(1, 1, 0)
            self.assertEqual(D.test_level("Verified", func, "lab", None, "task")["test_outcome"], "algunos_f2p_pasan")
            report(2, 0, 4)
            out = D.test_level("Verified", func, "lab", None, "task")
            self.assertEqual((out["test_outcome"], out["p2p_regression"]), ("todos_f2p_pasan", True))           # regresión P2P con todos los F2P pasando
            report(0, 2, 4)
            out = D.test_level("Verified", func, "lab", None, "task")
            self.assertEqual((out["test_outcome"], out["p2p_regression"]), ("ningun_f2p_pasa", True))          # coexiste con fallos F2P
            self.assertEqual(out["log_error_classes"], "AssertionError:1")

    def test_poly_and_pro_use_reference_lists(self):
        refs = {"f2p": ["a", "b"], "p2p": ["c"]}
        with tempfile.TemporaryDirectory() as tmp:
            func = Path(tmp)
            r = func / "logs" / "poly" / "lab" / "results"
            r.mkdir(parents=True)
            (r / "x_result.json").write_text(json.dumps({"passed_tests": ["a", "c"], "failed_tests": ["b"], "no_p2p_failed": True}), encoding="utf-8")
            out = D.test_level("Poly", func, "lab", refs, "x")
            self.assertEqual((out["test_outcome"], out["n_f2p_pass"], out["p2p_regression"]), ("algunos_f2p_pasan", 1, False))
            p = func / "logs" / "pro" / "labp" / "results" / "inst"
            p.mkdir(parents=True)
            (p / "tfm_output.json").write_text(json.dumps({"tests": []}), encoding="utf-8")
            self.assertEqual(D.test_level("Pro", func, "labp", refs, "inst")["test_outcome"], "sin_datos_de_tests")
            (p / "tfm_output.json").write_text(json.dumps({"tests": [{"name": "a", "status": "PASSED"}, {"name": "b", "status": "FAILED"}, {"name": "c", "status": "FAILED"}]}), encoding="utf-8")
            out = D.test_level("Pro", func, "labp", refs, "inst")
            self.assertEqual((out["test_outcome"], out["p2p_regression"]), ("algunos_f2p_pasan", True))


class TestInterpretation(unittest.TestCase):
    BASE = {"test_outcome": "ningun_f2p_pasa", "ref_lines_total": 5, "model_files": 1, "context_has_ref_file": True, "context_covers_any_ref_line": True,
            "touches_only_other_files": False, "edit_overlaps_ref_lines": True}

    def test_levels_and_no_forced_classification(self):
        self.assertEqual(D.hint({**self.BASE, "test_outcome": "sin_datos_de_tests"})[0], "indeterminada")
        self.assertEqual(D.hint({**self.BASE, "context_has_ref_file": False, "context_covers_any_ref_line": False})[0], "plausible")
        self.assertEqual(D.hint({**self.BASE, "touches_only_other_files": True, "edit_overlaps_ref_lines": False})[0], "indeterminada")
        self.assertEqual(D.hint(self.BASE)[0], "plausible")
        self.assertEqual(D.hint({**self.BASE, "edit_overlaps_ref_lines": False})[0], "indeterminada")
        self.assertEqual(D.hint({**self.BASE, "ref_lines_total": 0})[0], "indeterminada")

    def test_low_f1_alone_never_defines_a_retrieval_failure(self):
        text = " ".join(D.hint({**self.BASE, "context_covers_any_ref_line": False, "context_has_ref_file": False})[1:])
        self.assertIn("no demostrado", text)


class TestSummariesAndConstants(unittest.TestCase):
    def test_stage_counts_cover_the_150_conditions(self):
        self.assertEqual(sum(D.EXPECTED_STAGE_COUNTS.values()), 150)
        self.assertEqual(D.EXPECTED_STAGE_COUNTS["aplicada_no_resuelta"] + D.EXPECTED_STAGE_COUNTS["resuelta"], 69)

    def test_stage_of_maps_every_outcome(self):
        base = {"applicability_G": "applicable"}
        self.assertEqual(D.stage_of({**base, "outcome": "not_resolved"}), "aplicada_no_resuelta")
        self.assertEqual(D.stage_of({**base, "outcome": "apply_undetermined"}), "indeterminada")
        self.assertEqual(D.stage_of({**base, "outcome": "evaluator_apply_failed"}), "rechazada_evaluador")
        self.assertEqual(D.stage_of({"applicability_G": "not_applicable", "outcome": ""}), "no_aplicable")

    def test_rows_report_denominators_and_exclusivity(self):
        rows = D._rows("s", "d", ["a", "a", "b"], 3, True)
        self.assertEqual({r["category"]: (r["n"], r["denominator"]) for r in rows}, {"a": (2, 3), "b": (1, 3)})
        self.assertTrue(all(r["exclusive"] for r in rows))

    def test_special_cases_use_the_operational_threshold(self):
        d = pd.DataFrame({"stage": ["aplicada_no_resuelta", "aplicada_no_resuelta", "resuelta", "indeterminada"], "f1_line_k10": [0.3, 0.29, 0.0, 0.1],
                          "benchmark": ["Poly", "Poly", "Verified", "Pro"], "cond_id": list("abcd"), "task_id": list("wxyz"), "strategy": ["bm25"] * 4, "sample": ["extension"] * 4,
                          "f1_file_k10": [0.1] * 4})
        s = D.special_cases(d)
        high = s[s.case.str.startswith("aplicada_no_resuelta_con_F1")]
        self.assertEqual(high.cond_id.tolist(), ["a"])
        self.assertEqual(s[s.case.str.startswith("resuelta_con_F1_linea_0")].cond_id.tolist(), ["c"])
        self.assertEqual(D.F1_LINE_HIGH, 0.3)

    def test_output_names_do_not_collide_with_previous_analyses(self):
        existing = {"retrieval-paired-tests.csv", "downstream-summary.csv", "downstream-paired-tests.csv"}
        self.assertFalse(existing & set(D.FILES.values()))
        self.assertTrue(all(n.startswith("p1-diagnosis-") for n in D.FILES.values()))


class TestRepoReader(unittest.TestCase):
    """La ausencia del SEARCH en el contexto del prompt y en el fichero del repositorio son comprobaciones distintas; esta contrasta la segunda con ``git show``."""

    def make_repo(self, root: Path) -> str:
        import subprocess
        repo = root / "repos" / "o__r"
        repo.mkdir(parents=True)
        run = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True, text=True)
        run("init", "-q")
        (repo / "a.py").write_text("def f():\n    return 1\n", encoding="utf-8", newline="\n")
        run("add", "a.py")
        run("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x")
        commit = run("rev-parse", "HEAD").stdout.strip()
        (root / "tasks.csv").write_text(f"original_inst_id,repo,base_commit\ntask-a,o/r,{commit}\n", encoding="utf-8")
        return commit

    def test_text_status_ok_no_file_and_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_repo(root)
            rr = D.RepoReader(root / "tasks.csv", root / "repos")
            self.assertEqual(rr.text("task-a", "a.py"), ("ok", "def f():\n    return 1\n"))
            self.assertEqual(rr.text("task-a", "nope.py")[0], "no_file")
            self.assertEqual(rr.text("other", "a.py")[0], "unavailable")
            self.assertEqual(D.RepoReader(root / "missing.csv", root / "repos").text("task-a", "a.py")[0], "unavailable")

    def test_search_absent_from_context_but_present_in_file_up_to_whitespace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.make_repo(root)
            rr = D.RepoReader(root / "tasks.csv", root / "repos")
            gen = make_gen(root / "gen", status="search_not_found", detail="bloque 0 (a.py): SEARCH no aparece en el fichero",
                           response="FILE: a.py\n<<<<<<< SEARCH\ndef  f():\n  return 1\n=======\nx\n>>>>>>> REPLACE\n")
            out = D.diagnose_non_applicable(gen, "task-a", rr)
            self.assertEqual(out["search_context_category"], "en_contexto_con_formato_distinto")
            self.assertTrue(out["file_exists_in_repo"])
            self.assertEqual((out["search_in_repo_exact"], out["search_in_repo_ws"]), (False, True))
            gen2 = make_gen(root / "gen2", status="search_not_found", detail="bloque 0 (a.py): SEARCH no aparece en el fichero",
                            response="FILE: a.py\n<<<<<<< SEARCH\ndef totally_other():\n    pass\n=======\nx\n>>>>>>> REPLACE\n")
            out2 = D.diagnose_non_applicable(gen2, "task-a", rr)
            self.assertEqual(out2["search_context_category"], "texto_no_en_contexto")
            self.assertEqual((out2["search_in_repo_exact"], out2["search_in_repo_ws"]), (False, False))

    def test_without_repository_the_columns_are_absent_not_guessed(self):
        with tempfile.TemporaryDirectory() as tmp:
            gen = make_gen(Path(tmp), status="search_not_found", detail="bloque 0 (a.py): SEARCH no aparece en el fichero", response=EDIT.format(search="x", replace="y"))
            out = D.diagnose_non_applicable(gen)
            self.assertNotIn("search_in_repo_exact", out)


EVIDENCE = D.P1_PATH.is_file() and all(p.is_dir() for p in D.GEN_ROOTS.values()) and all(p.is_dir() for p in D.FUNC_ROOTS.values())


@unittest.skipUnless(EVIDENCE, "evidencia local de SEARCH/REPLACE no disponible")
class TestRealEvidence(unittest.TestCase):
    def test_reproduces_the_audited_counts_and_is_deterministic(self):
        with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2:
            a = D.main(Path(t1))
            b = D.main(Path(t2))
            pd.testing.assert_frame_equal(a["conditions"], b["conditions"])
            d = a["conditions"]
            self.assertEqual(d.stage.value_counts().to_dict(), D.EXPECTED_STAGE_COUNTS)
            na = d[d.stage == "no_aplicable"]
            self.assertEqual(set(na.stage_failed), {"conversion"})                        # ninguna falla en git apply
            self.assertEqual(na.conversion_status.value_counts().to_dict(), {"parse_error": 52, "search_not_found": 21, "empty_diff": 3, "ambiguous_match": 1})
            au = d[d.stage == "aplicada_no_resuelta"]
            self.assertEqual(len(au), 46)
            self.assertEqual(au["sample"].value_counts().to_dict(), {"extension": 34, "original": 12})
            self.assertEqual(au.test_outcome.value_counts().sum(), 46)
            self.assertEqual(len(a["special"][a["special"].case.str.startswith("resuelta_con_F1_linea_0")]), 3)
            self.assertEqual(len(a["special"][a["special"].case.str.startswith("aplicada_no_resuelta_con_F1")]), 5)


if __name__ == "__main__":
    unittest.main()
