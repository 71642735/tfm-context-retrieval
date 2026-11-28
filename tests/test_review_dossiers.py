import hashlib
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from src.evaluation import review_dossiers as R

REVIEW = Path("results/tables/p1-diagnosis-review.csv")
EVIDENCE = R.CONDITIONS_PATH.is_file() and R.D.P1_PATH.is_file() and all(p.is_dir() for p in R.D.GEN_ROOTS.values())


class TestHelpers(unittest.TestCase):
    def test_compact_diff_keeps_only_changes_and_truncates(self):
        diff = "--- a/x.py\n+++ b/x.py\n@@ -1,3 +1,3 @@\n keep\n-old\n+new\n keep\n"
        out = R.compact_diff(diff, 500)
        self.assertEqual([ln for ln in out.splitlines() if ln.startswith(("-", "+"))], ["-old", "+new"])
        self.assertIn("FILE x.py", out)
        self.assertNotIn("keep", out)
        long = "+++ b/y.py\n@@ -1,1 +1,1 @@\n" + "\n".join("+" + "z" * 50 for _ in range(100))
        self.assertIn("… (+", R.compact_diff(long, 300))

    def test_new_file_diffs_keep_only_the_first_lines(self):
        diff = "--- /dev/null\n+++ b/n.py\n@@ -0,0 +1,20 @@\n" + "\n".join(f"+line {i}" for i in range(20))
        out = R.compact_diff(diff, 5000)
        self.assertIn("+line 7", out)
        self.assertNotIn("+line 9", out)
        self.assertIn("fichero nuevo", out)

    def test_errors_excerpt_dedupes_and_limits(self):
        log = "E   ValueError: a\nE   ValueError: a\nE   KeyError: b\nFAILED t.py::test_x - KeyError\n=== 1 failed in 0.1s ===\n"
        out = R.errors_excerpt(log, 5).splitlines()
        self.assertEqual(out[:2], ["E   ValueError: a", "E   KeyError: b"])
        self.assertEqual(R.errors_excerpt(log, 1).splitlines()[0], "E   ValueError: a")
        self.assertEqual(R.errors_excerpt("", 3), "(sin líneas de error en el log)")


@unittest.skipUnless(EVIDENCE and REVIEW.is_file(), "evidencia o revisión no disponible")
class TestReviewTable(unittest.TestCase):
    def setUp(self):
        self.df = pd.read_csv(REVIEW, keep_default_na=False)

    def test_covers_exactly_the_46_conditions_with_the_fixed_vocabulary(self):
        R.validate_review(self.df)
        self.assertEqual(len(self.df), 46)

    def test_rejects_values_outside_the_vocabulary_and_missing_conditions(self):
        bad = self.df.copy()
        bad.loc[0, "tipo_solucion"] = "inventado"
        with self.assertRaises(ValueError):
            R.validate_review(bad)
        with self.assertRaises(ValueError):
            R.validate_review(self.df.iloc[1:])
        flagged = self.df.copy()
        flagged.loc[0, "flags"] = "no_existe"
        with self.assertRaises(ValueError):
            R.validate_review(flagged)

    def test_interpretations_are_never_labelled_as_verified_facts(self):
        self.assertTrue(set(self.df.nivel_interpretacion) <= {"plausible", "indeterminada"})
        self.assertTrue((self.df.hechos_observables.str.len() > 0).all() and (self.df.evidencia.str.len() > 0).all())


@unittest.skipUnless(EVIDENCE, "evidencia local no disponible")
class TestBuild(unittest.TestCase):
    def test_one_dossier_per_task_with_all_46_conditions_and_inputs_untouched(self):
        before = hashlib.sha256(R.CONDITIONS_PATH.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            names = R.build(Path(tmp))
            text = "\n".join((Path(tmp) / n).read_text(encoding="utf-8") for n in names)
            self.assertEqual(len(names), 25)
            au = pd.read_csv(R.CONDITIONS_PATH).query("stage == 'aplicada_no_resuelta'")
            self.assertTrue(all(c in text for c in au.cond_id))
            self.assertLess(max((Path(tmp) / n).stat().st_size for n in names), 12_000)
        self.assertEqual(before, hashlib.sha256(R.CONDITIONS_PATH.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
