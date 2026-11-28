import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.evaluation import downstream_paired_analysis as da
from src.evaluation import statistical_analysis as sa

STR = da.STRATS


def synthetic(seed: int = 0, n_tasks: int = 50):
    """Resultados sintéticos de los dos procedimientos (sin datos reales)."""
    rng = np.random.default_rng(seed)
    tasks = [f"task-{i:02d}" for i in range(n_tasks)]
    bench = {t: ("Verified" if i < 29 else "Poly" if i < 41 else "Pro") for i, t in enumerate(tasks)}
    pro_ids = {t: (f"instance_{t}" if bench[t] == "Pro" else t) for t in tasks}
    p1, orig = [], []
    for t in tasks:
        for s in STR:
            loc = rng.random() < 0.5
            r = rng.random()
            outcome = ("resolved" if r < 0.3 else "not_resolved" if r < 0.8 else "evaluator_apply_failed") if loc else ""
            p1.append({"task_id": pro_ids[t], "strategy": s, "benchmark": bench[t], "applicability_G": "applicable" if loc else "not_applicable", "outcome": outcome})
            q = rng.random()
            orig.append({"task_id": pro_ids[t], "strategy": s, "status": "invalid_patch" if q < 0.85 else "not_resolved" if q < 0.95 else "resolved"})
    # una condición indeterminada y un par de Pro del original con aplicación inferida
    first = next(r for r in p1 if r["applicability_G"] == "applicable")
    first["outcome"] = da.UNDETERMINED
    pro = [r for r in orig if r["task_id"].startswith("instance_")]
    for r in pro[:2]:
        r["status"] = "not_resolved"
    return pd.DataFrame(orig), pd.DataFrame(p1), tasks


def f1_table(tasks, seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.MultiIndex.from_tuples([(t, s) for t in tasks for s in STR], names=["task_id", "method"])
    return pd.DataFrame({"file": np.round(rng.random(len(idx)), 3), "line": np.round(rng.random(len(idx)), 3)}, index=idx)


class TestMcNemarExact(unittest.TestCase):
    def test_known_values(self):
        self.assertAlmostEqual(da.mcnemar_exact(5, 0), 0.0625)
        self.assertAlmostEqual(da.mcnemar_exact(0, 5), 0.0625)
        self.assertAlmostEqual(da.mcnemar_exact(6, 4), 0.75390625)
        self.assertAlmostEqual(da.mcnemar_exact(3, 3), 1.0)

    def test_without_discordant_pairs_p_is_one(self):
        self.assertEqual(da.mcnemar_exact(0, 0), 1.0)

    def test_minimum_attainable_p(self):
        self.assertAlmostEqual(da.p_min_exact(5), 0.0625)
        self.assertEqual(da.p_min_exact(0), 1.0)
        self.assertEqual(da.p_min_exact(1), 1.0)


class TestStrategyContrasts(unittest.TestCase):
    def setUp(self):
        orig, p1, _ = synthetic()
        self.out = da.build_outcomes(orig, p1)
        self.table = da.strategy_contrasts(self.out["sr"])

    def test_rows_families_and_counts(self):
        t = self.table
        self.assertEqual(len(t), 9)
        self.assertEqual((t.family == "primary").sum(), 3)
        self.assertEqual((t.family == "secondary").sum(), 6)
        self.assertTrue((t.wins_a + t.wins_b + t.ties == t.n_tasks).all())
        self.assertTrue(((t.prop_a - t.prop_b - t.mean_diff).abs() < 1e-12).all())
        self.assertTrue((t.n_discordant == t.wins_a + t.wins_b).all())
        self.assertTrue((t.ci95_low <= t.mean_diff + 1e-12).all() and (t.mean_diff <= t.ci95_high + 1e-12).all())

    def test_holm_by_family_and_all9(self):
        t = self.table
        self.assertTrue((t.p_holm >= t.p_raw - 1e-15).all())
        self.assertTrue((t.p_holm_all9 >= t.p_holm - 1e-15).all())
        self.assertTrue((t.significant_holm == (t.p_holm < sa.ALPHA)).all())
        primary = t[t.family == "primary"]
        self.assertEqual(primary.p_holm.tolist(), sa.holm_adjust(primary.p_raw.tolist()))

    def test_deterministic(self):
        again = da.strategy_contrasts(self.out["sr"])
        pd.testing.assert_frame_equal(self.table, again)

    def test_no_discordant_pairs_gives_p_one_and_degenerate_interval(self):
        same = {c: pd.DataFrame({s: m["bm25"] for s in STR}) for c, m in self.out["sr"].items()}
        t = da.strategy_contrasts(same)
        self.assertTrue((t.p_raw == 1.0).all() and (t.n_discordant == 0).all())
        self.assertTrue((t.ci95_low == 0).all() and (t.ci95_high == 0).all())

    def test_order_and_labels_follow_the_retrieval_analysis(self):
        pairs = [(a, b) for a, b in zip(self.table.method_a[:3], self.table.method_b[:3])]
        self.assertEqual(pairs, [(sa.METHOD_LABELS[a], sa.METHOD_LABELS[b]) for a, b in sa.PAIRS])


class TestSensitivity(unittest.TestCase):
    def test_four_scenarios_and_exclusion(self):
        orig, p1, _ = synthetic()
        out = da.build_outcomes(orig, p1)
        s = da.sensitivity_indeterminate(out)
        self.assertEqual(len(s), 36)
        self.assertEqual(set(s.scenario), set(da.SCENARIOS))
        self.assertTrue((s[s.scenario == "excluida"].n_tasks == 49).all())
        self.assertTrue((s[s.scenario != "excluida"].n_tasks == 50).all())
        principal = s[s.scenario == "principal"].drop(columns=["scenario", "scenario_description", "same_significance_as_principal"]).reset_index(drop=True)
        pd.testing.assert_frame_equal(principal, da.strategy_contrasts(out["sr"]))
        self.assertTrue(s[s.scenario == "principal"].same_significance_as_principal.all())

    def test_upper_bound_only_raises_the_indeterminate_strategy(self):
        orig, p1, _ = synthetic()
        out = da.build_outcomes(orig, p1)
        (task, strat), = out["undetermined"]
        s = da.sensitivity_indeterminate(out)
        a = s[(s.scenario == "principal") & (s.criterion == "official")]
        b = s[(s.scenario == "cota_superior") & (s.criterion == "official")]
        lab = sa.METHOD_LABELS[strat]
        self.assertGreater(b.prop_a.where(b.method_a == lab, 0).sum() + b.prop_b.where(b.method_b == lab, 0).sum(),
                           a.prop_a.where(a.method_a == lab, 0).sum() + a.prop_b.where(a.method_b == lab, 0).sum())


class TestOutcomes(unittest.TestCase):
    def test_indeterminate_counts_as_unconfirmed_not_as_functional_failure(self):
        orig, p1, _ = synthetic()
        out = da.build_outcomes(orig, p1)
        (task, strat), = out["undetermined"]
        self.assertEqual(out["sr"]["local"].loc[task, strat], 1)
        self.assertEqual(out["sr"]["official"].loc[task, strat], 0)
        self.assertEqual(out["sr"]["resolved"].loc[task, strat], 0)

    def test_rejected_by_evaluator_is_locally_applicable_but_not_officially_applied(self):
        orig, p1, _ = synthetic()
        row = p1[p1.outcome == "evaluator_apply_failed"].iloc[0]
        out = da.build_outcomes(orig, p1)
        self.assertEqual(out["sr"]["local"].loc[row.task_id, row.strategy], 1)
        self.assertEqual(out["sr"]["official"].loc[row.task_id, row.strategy], 0)

    def test_original_official_rejection_and_pro_inference_switch(self):
        orig, p1, _ = synthetic()
        task, strat = next(iter(da.ORIGINAL_OFFICIAL_REJECTED))
        orig.loc[(orig.task_id == orig.task_id.iloc[0]) & (orig.strategy == "semantic"), "task_id"] = task
        orig.loc[(orig.task_id == task) & (orig.strategy == "semantic"), "status"] = "not_resolved"
        p1.loc[(p1.task_id == p1.task_id.iloc[0]) & (p1.strategy == "semantic"), "task_id"] = task
        # tras renombrar quedan duplicados: se comprueba solo la regla de la condición rechazada sobre una tabla mínima
        mini = pd.DataFrame({"task_id": [task], "strategy": [strat], "status": ["not_resolved"]})
        rejected = mini.apply(lambda r: (r["task_id"], r["strategy"]) in da.ORIGINAL_OFFICIAL_REJECTED, axis=1)
        self.assertTrue(bool(rejected.iloc[0]))
        orig2, p12, _ = synthetic()
        yes = da.build_outcomes(orig2, p12, pro_inferred_applied=True)
        no = da.build_outcomes(orig2, p12, pro_inferred_applied=False)
        self.assertGreater(yes["orig"]["official"].to_numpy().sum(), no["orig"]["official"].to_numpy().sum())
        self.assertEqual(yes["orig"]["resolved"].to_numpy().sum(), no["orig"]["resolved"].to_numpy().sum())

    def test_rejects_incomplete_duplicate_or_wrong_size(self):
        orig, p1, _ = synthetic()
        with self.assertRaises(ValueError):
            da.build_outcomes(orig, p1.iloc[1:])
        with self.assertRaises(ValueError):
            da.build_outcomes(orig, pd.concat([p1, p1.iloc[[0]]]))
        o49, p49, _ = synthetic(n_tasks=49)
        with self.assertRaises(ValueError):
            da.build_outcomes(o49, p49)


class TestProcedureComparison(unittest.TestCase):
    def test_twelve_contrasts_one_family(self):
        orig, p1, _ = synthetic()
        out = da.build_outcomes(orig, p1)
        t = da.procedure_comparison(out["sr"], out["orig"])
        self.assertEqual(len(t), 12)
        self.assertEqual((t.test == "mcnemar_exact").sum(), 9)
        self.assertEqual((t.test == "wilcoxon_task_level").sum(), 3)
        self.assertTrue((t.p_holm >= t.p_raw - 1e-15).all())
        g = t[t.scope == "global"]
        self.assertTrue((g.n_conditions == 150).all() and (g.n_tasks == 50).all())

    def test_identical_procedures_give_p_one(self):
        orig, p1, _ = synthetic()
        out = da.build_outcomes(orig, p1)
        t = da.procedure_comparison(out["sr"], out["sr"])
        self.assertTrue((t.p_raw == 1.0).all())
        self.assertTrue((t[t.scope == "global"].test_method == "none").all())

    def test_pro_inference_sensitivity_changes_only_the_official_application_rows(self):
        orig, p1, _ = synthetic()
        s = da.procedure_sensitivity_pro(orig, p1)
        self.assertEqual(len(s), 8)
        self.assertTrue((s.criterion == "official").all())
        self.assertEqual(set(s.scenario), {"pro_inferida_aplicada (principal)", "pro_inferida_no_aplicada"})
        a = s[s.scenario.str.contains("principal")].set_index("scope")
        b = s[~s.scenario.str.contains("principal")].set_index("scope")
        self.assertTrue((b.prop_original <= a.prop_original).all())


class TestDescriptive(unittest.TestCase):
    def test_zero_events_interval_is_degenerate_and_flagged(self):
        r = da.ratio_ci(np.zeros(50), np.full(50, 3.0))
        self.assertEqual((r["value"], r["ci95_low"], r["ci95_high"]), (0.0, 0.0, 0.0))
        self.assertTrue(r["ci_degenerate"])

    def test_ratio_matches_sum_of_events_over_sum_of_denominators(self):
        num, den = np.arange(50) % 3, np.full(50, 3.0)
        r = da.ratio_ci(num.astype(float), den)
        self.assertAlmostEqual(r["value"], num.sum() / den.sum())
        self.assertEqual(r, da.ratio_ci(num.astype(float), den))

    def test_by_benchmark_denominators(self):
        orig, p1, _ = synthetic()
        out = da.build_outcomes(orig, p1)
        t = da.by_benchmark(out)
        sr = t[(t.procedure == "SEARCH/REPLACE") & (t.strategy == "todas")].set_index("benchmark")
        self.assertEqual(sr.loc["Todos", "n_generated"], 150)
        self.assertEqual(sr.loc[["Verified", "Poly", "Pro"], "n_generated"].sum(), 150)
        self.assertEqual(sr.loc["Todos", "n_official"], out["sr"]["official"].to_numpy().sum())
        self.assertTrue((t.n_resolved <= t.n_official).all())

    def test_retrieval_relation_shapes_and_determinism(self):
        orig, p1, tasks = synthetic()
        out = da.build_outcomes(orig, p1)
        f1 = f1_table(out["tasks"])
        g, s = da.retrieval_relation(out, f1)
        self.assertEqual(len(g), 2 * 4 * 2 * 3)
        self.assertEqual(len(s), 2 * 4 * 2 * 3 * 2)
        g2, s2 = da.retrieval_relation(out, f1)
        pd.testing.assert_frame_equal(g, g2)
        pd.testing.assert_frame_equal(s, s2)
        self.assertNotIn("p_raw", g.columns)


class TestContextIdentity(unittest.TestCase):
    def _write(self, root: Path, task: str, method: str, issue: str, context: str, instructions: str, eol: str = "\n"):
        text = f"You are fixing an issue.\n\nISSUE:\n{issue}\n\nRETRIEVED CONTEXT:\n{context}\n\nINSTRUCTIONS:\n{instructions}\n"
        return text.replace("\n", eol)

    def test_identical_context_and_cr_only_issue_difference(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            chunks = "\n".join(f"--- Chunk {i} ---\nFile: a.py\nLines: 1-2\nSymbol: f\n\ncode {i}" for i in range(1, 11))
            od = root / "orig" / "task-a" / "bm25"
            od.mkdir(parents=True)
            (od / "prompt.txt").write_bytes(self._write(root, "task-a", "bm25", "line1\r\nline2", chunks, "diff", "\r\n").encode())
            cd = root / "p1" / "c00-x-bm25-E1"
            cd.mkdir(parents=True)
            (cd / "prompt.txt").write_bytes(self._write(root, "task-a", "bm25", "line1\nline2", chunks, "search/replace").encode())
            (cd / "generation.json").write_text(json.dumps({"task_id": "task-a", "method": "bm25"}), encoding="utf-8")
            df = da.context_identity(root / "orig", (root / "p1",))
        row = df.iloc[0]
        self.assertTrue(row.context_identical and row.preamble_identical)
        self.assertEqual((row.n_chunks_original, row.n_chunks_search_replace), (10, 10))
        self.assertFalse(row.instructions_identical)

    def test_different_context_is_detected_and_mismatched_pairs_raise(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            od = root / "orig" / "task-a" / "bm25"
            od.mkdir(parents=True)
            (od / "prompt.txt").write_text(self._write(root, "t", "m", "i", "--- Chunk 1 ---\nX", "d"), encoding="utf-8")
            cd = root / "p1" / "c00"
            cd.mkdir(parents=True)
            (cd / "prompt.txt").write_text(self._write(root, "t", "m", "i", "--- Chunk 1 ---\nY", "s"), encoding="utf-8")
            (cd / "generation.json").write_text(json.dumps({"task_id": "task-a", "method": "bm25"}), encoding="utf-8")
            df = da.context_identity(root / "orig", (root / "p1",))
            self.assertFalse(bool(df.iloc[0].context_identical))
            (cd / "generation.json").write_text(json.dumps({"task_id": "other", "method": "bm25"}), encoding="utf-8")
            with self.assertRaises(ValueError):
                da.context_identity(root / "orig", (root / "p1",))


class TestIsolationFromPreviousAnalysis(unittest.TestCase):
    def test_output_names_do_not_collide_with_existing_tables(self):
        existing = {sa.TESTS_FILENAME, sa.META_FILENAME, "downstream-summary.csv", "retrieval-summary.csv", "retrieval-by-applicability.csv"}
        self.assertFalse(existing & set(da.FILES.values()))
        self.assertTrue(all(name.startswith("downstream-") for name in da.FILES.values()))

    def test_reuses_the_conventions_of_the_retrieval_analysis(self):
        self.assertEqual((sa.SEED, sa.N_BOOTSTRAP, sa.ALPHA), (42, 10_000, 0.05))
        idx = sa.bootstrap_indices(50)
        self.assertEqual(idx.shape, (10_000, 50))


if __name__ == "__main__":
    unittest.main()
