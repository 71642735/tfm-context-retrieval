"""Pruebas de la reconstruccion de la tabla definitiva del piloto P1 (solo lectura; sin evaluaciones, sin red, sin LLM)."""
import json
import tempfile
import unittest
from pathlib import Path

from pilot_p1 import final_table as T

REAL = T.RUN_DIR.is_dir() and T.SMOKE_DIR.is_dir()


def put(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj), encoding="utf-8")


class Reconstruction(unittest.TestCase):
    def build(self, conds, records, order):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        root = Path(td.name)
        for cond, task, status in conds:
            put(root / "run" / "conditions" / cond / "generation.json", {"task_id": task})
            put(root / "run" / "conditions" / cond / "applicability.json", {"status": status, "patch_sha256": "x"})
        put(root / "sel.json", {"selected": [{"id": t, "source": s} for t, s in {"t1": "Verified", "t2": "Poly"}.items()]})
        for attempt, cond, rec in records:
            put(root / "smoke" / attempt / f"{cond}.json", dict(rec, cond_id=cond))
        return T.build_rows(root / "run", root / "smoke", root / "sel.json", order)

    def test_last_classified_record_wins_and_infrastructure_errors_are_ignored(self):
        c = "c00-aaaaaaaa-bm25-E1"
        rows = self.build(
            [(c, "t1", "applicable")],
            [("a", c, {"classified": "apply_undetermined", "apply_status": "unknown", "run_label": "l1"}),
             ("b", c, {"classified": "not_resolved", "apply_status": "applied", "run_label": "l2",
                       "apply_evidence": {"source": "src"}}),
             ("c", c, {"infrastructure_error": "podman caido", "run_label": "l3"})],           # posterior pero sin clasificacion
            ["a", "b", "c"])
        r, = rows
        self.assertEqual((r["outcome"], r["apply_status"], r["attempt"], r["evidence_source"], r["run_label"]),
                         ("not_resolved", "applied", "b", "src", "l2"))

    def test_order_decides_not_the_file_name_and_non_applicable_conditions_have_no_result(self):
        a, n = "c00-aaaaaaaa-bm25-E1", "c00-aaaaaaaa-hybrid-E1"
        rows = self.build(
            [(a, "t1", "applicable"), (n, "t1", "not_applicable")],
            [("z_primero", a, {"classified": "not_resolved", "apply_status": "applied", "run_label": "l1"}),
             ("a_ultimo", a, {"classified": "resolved", "apply_status": "applied", "run_label": "l2"}),
             ("a_ultimo", n, {"classified": "resolved", "apply_status": "applied", "run_label": "l3"})],
            ["z_primero", "a_ultimo"])
        by = {r["cond_id"]: r for r in rows}
        self.assertEqual(by[a]["outcome"], "resolved")                                           # manda ATTEMPT_ORDER, no el nombre
        self.assertEqual((by[n]["outcome"], by[n]["attempt"]), ("", ""))                          # no aplicable: sin resultado funcional

    def test_aggregate_counts_inconclusive_and_missing_results(self):
        rows = self.build(
            [("c00-aaaaaaaa-bm25-E1", "t1", "applicable"), ("c01-bbbbbbbb-bm25-E1", "t1", "applicable"),
             ("c02-cccccccc-bm25-E1", "t1", "applicable"), ("c03-dddddddd-bm25-E1", "t1", "not_applicable")],
            [("a", "c00-aaaaaaaa-bm25-E1", {"classified": "resolved", "apply_status": "applied", "run_label": "l"}),
             ("a", "c01-bbbbbbbb-bm25-E1", {"classified": "apply_undetermined", "apply_status": "unknown", "run_label": "l"})],
            ["a"])                                                                               # c02: sin ningun registro con resultado
        table = T.aggregate(rows)
        self.assertEqual(table[0], ["Verified", "bm25", "4", "1", "3", "1", "0", "2"])
        self.assertEqual(table[-1], ["**Total**", "", "4", "1", "3", "1", "0", "2"])

    @unittest.skipUnless(REAL, "artefactos del piloto no disponibles")
    def test_definitive_table_from_the_preserved_artifacts(self):
        rows = T.build_rows()
        self.assertEqual(len(rows), 36)
        self.assertEqual(len({r["cond_id"] for r in rows}), 36)
        total = T.aggregate(rows)[-1]
        self.assertEqual(total, ["**Total**", "", "36", "17", "19", "7", "12", "0"])
        for r in rows:                                                                           # las 19 aplicables tienen resultado definitivo
            if r["applicability_G"] == "applicable":
                self.assertEqual(r["apply_status"], "applied", r["cond_id"])
                self.assertIn(r["outcome"], ("resolved", "not_resolved"), r["cond_id"])
            else:
                self.assertEqual(r["outcome"], "")

    @unittest.skipUnless(REAL and (T.ROOT / "docs" / "experiment-log.md").is_file(), "artefactos o documentacion no disponibles")
    def test_reconstructed_table_matches_the_documentation_exactly(self):
        expected = T.doc_table(T.ROOT / "docs" / "experiment-log.md")
        built = [[c.replace("*", "") for c in r] for r in T.aggregate(T.build_rows())]
        self.assertEqual(expected, built)


if __name__ == "__main__":
    unittest.main()
