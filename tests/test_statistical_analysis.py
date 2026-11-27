import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.evaluation import statistical_analysis as sa


def synthetic_csv(path: Path, n_tasks: int = 50, drop_row: bool = False,
                  duplicate_row: bool = False) -> None:
    rng = np.random.default_rng(0)
    rows = []
    for t in range(n_tasks):
        for method in sa.METHOD_LABELS:
            for k in sa.KS:
                for level in sa.LEVELS:
                    rows.append((f"task-{t}", method, k, level,
                                 round(float(rng.random()), 3)))
    df = pd.DataFrame(rows, columns=["task_id", "method", "k", "level", "f1"])
    if drop_row:
        df = df.iloc[1:]
    if duplicate_row:
        df = pd.concat([df, df.iloc[[0]]])
    df.to_csv(path, index=False)


class TestHolm(unittest.TestCase):

    def test_known_example(self):
        # m=4: 0.01*4=0.04, 0.02*3=0.06, 0.03*2=0.06 (monótono), 0.04*1=0.04 -> 0.06
        adjusted = sa.holm_adjust([0.04, 0.01, 0.03, 0.02])
        np.testing.assert_allclose(adjusted, [0.06, 0.04, 0.06, 0.06])

    def test_capped_at_one(self):
        # 0.8*2=1.6 -> 1.0 ; 0.9*1=0.9 -> máximo acumulado 1.0
        self.assertEqual(sa.holm_adjust([0.9, 0.8]), [1.0, 1.0])


class TestBootstrap(unittest.TestCase):

    def test_deterministic_and_paired(self):
        diff = np.array([0.1, 0.2, 0.0, 0.3, -0.1] * 10)
        idx = sa.bootstrap_indices(len(diff), n_boot=500, seed=42)
        again = sa.bootstrap_indices(len(diff), n_boot=500, seed=42)
        np.testing.assert_array_equal(idx, again)
        low, high = sa.bootstrap_ci(diff, idx)
        self.assertEqual((low, high), sa.bootstrap_ci(diff, again))
        self.assertLess(low, diff.mean())
        self.assertGreater(high, diff.mean())

    def test_constant_difference_has_degenerate_ci(self):
        diff = np.full(50, 0.2)
        idx = sa.bootstrap_indices(50, n_boot=200, seed=1)
        low, high = sa.bootstrap_ci(diff, idx)
        self.assertAlmostEqual(low, 0.2)
        self.assertAlmostEqual(high, 0.2)


class TestWilcoxon(unittest.TestCase):

    def test_exact_without_zeros_or_ties(self):
        diff = np.arange(1, 11) * 0.01 * np.array([1, -1] * 5)
        _, p, method = sa.wilcoxon_test(diff)
        self.assertEqual(method, "exact")
        self.assertTrue(0 < p <= 1)

    def test_zeros_force_asymptotic(self):
        # n > 13: con n <= 13 y ceros SciPy usaría una prueba de permutación
        diff = np.concatenate([[0.0, 0.0], np.arange(1, 19) * 0.01 * np.array([1, -1, 1] * 6)])
        _, _, method = sa.wilcoxon_test(diff)
        self.assertEqual(method, "asymptotic")

    def test_all_zero_raises(self):
        with self.assertRaises(ValueError):
            sa.wilcoxon_test(np.zeros(10))


class TestPipeline(unittest.TestCase):

    def test_comparisons_and_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "r.csv"
            synthetic_csv(path)
            table = sa.run_comparisons(sa.load_f1(path))
        self.assertEqual(len(table), 18)
        self.assertTrue(
            (table.wins_a + table.wins_b + table.ties == table.n_tasks).all()
        )
        self.assertTrue((table.p_holm >= table.p_raw).all())
        self.assertTrue((table.ci95_low <= table.mean_diff).all())
        self.assertTrue((table.mean_diff <= table.ci95_high).all())

    def test_rejects_incomplete_duplicate_or_wrong_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            for kwargs in ({"drop_row": True}, {"duplicate_row": True}, {"n_tasks": 49}):
                path = Path(tmp) / "r.csv"
                synthetic_csv(path, **kwargs)
                with self.assertRaises(ValueError):
                    sa.load_f1(path)


if __name__ == "__main__":
    unittest.main()
