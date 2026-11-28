"""Decision E (fase 3B.2, solo sintetica): estados funcionales descriptivos, evidencia de aplicacion y su tratamiento.

Solo evaluadores falsos y datos sinteticos en directorios temporales. Nada de lo que se comprueba aqui es un resultado del piloto."""
import inspect
import json
import unittest

from pilot_p1 import decision as DEC
from pilot_p1 import functional as F
from pilot_p1 import orchestrator as O
from pilot_p1.client import FakeClient
from pilot_p1.tests import test_functional as TF
from pilot_p1.tests import test_orchestrator as TO

H = "a" * 64
DROP = F._DROP


def evidence(**ov):
    d = {"source": "unit-test", "evaluator": "fake", "operation": "git_apply", "exit_code": 0, "patch_sha256": H}
    d.update(ov)
    return {k: v for k, v in d.items() if v is not DROP}


def response(outcome, status=F.UNKNOWN, ev=None, **kw):
    return F.EvalResponse(outcome, apply_status=status, apply_evidence=ev, **kw)


class ClassificationTable(unittest.TestCase):
    def cls(self, outcome, status, ev):
        return F.classify_response(response(outcome, status, ev), H)

    def test_states_and_categories(self):
        good_applied, good_failed = evidence(exit_code=0), evidence(exit_code=1)
        cases = [
            (F.RESOLVED, F.APPLIED, good_applied, F.RESOLVED, "ok"),
            (F.NOT_RESOLVED, F.APPLIED, good_applied, F.NOT_RESOLVED, "ok"),
            (F.NOT_RESOLVED, F.NOT_APPLIED, good_failed, F.EVALUATOR_APPLY_FAILED, "evaluator_apply_failed"),
            (F.NOT_RESOLVED, F.UNKNOWN, None, F.APPLY_UNDETERMINED, "apply_undetermined"),
            (F.RESOLVED, F.UNKNOWN, None, F.APPLY_UNDETERMINED, "apply_undetermined"),
        ]
        for outcome, status, ev, want, category in cases:
            with self.subTest(outcome=outcome, status=status):
                c = self.cls(outcome, status, ev)
                self.assertEqual((c.outcome, c.category), (want, category))

    def test_resolved_requires_accredited_application(self):
        self.assertEqual(self.cls(F.RESOLVED, F.APPLIED, None).outcome, F.APPLY_UNDETERMINED)          # sin evidencia
        self.assertEqual(self.cls(F.RESOLVED, F.APPLIED, evidence(patch_sha256="b" * 64)).outcome, F.APPLY_UNDETERMINED)
        c = self.cls(F.RESOLVED, F.NOT_APPLIED, evidence(exit_code=1))                                 # contradictorio
        self.assertEqual(c.outcome, F.APPLY_UNDETERMINED)
        self.assertTrue(any("resolved" in n for n in c.notes))

    def test_rejection_without_sufficient_evidence_is_never_evaluator_apply_failed(self):
        for ev in (None, {}, evidence(source=DROP), evidence(evaluator=""), evidence(patch_sha256=DROP),
                   evidence(patch_sha256="c" * 64), evidence(exit_code=DROP, output_excerpt=""), evidence(exit_code=True),
                   evidence(operation=DROP)):
            with self.subTest(ev=ev):
                c = self.cls(F.NOT_RESOLVED, F.NOT_APPLIED, ev)
                self.assertEqual(c.outcome, F.APPLY_UNDETERMINED)
                self.assertFalse(c.evidence_sufficient)
                self.assertTrue(c.reasons and c.notes)

    def test_sufficiency_needs_a_closed_operation_and_its_structured_observation(self):
        for extra, status in (({}, F.APPLIED), ({"exit_code": 128}, F.NOT_APPLIED),
                              ({"operation": "patch_utility"}, F.APPLIED), ({"operation": "patch_utility", "exit_code": 2}, F.NOT_APPLIED),
                              ({"operation": "evaluator_report_field", "exit_code": DROP, "result_field": True}, F.APPLIED),
                              ({"operation": "evaluator_report_field", "exit_code": DROP, "result_field": False}, F.NOT_APPLIED),
                              ({"operation": "synthetic_apply", "source": F.SYNTHETIC_SOURCE}, F.APPLIED),
                              ({"operation": "synthetic_apply", "source": F.SYNTHETIC_SOURCE, "exit_code": DROP, "result_field": True},
                               F.APPLIED)):
            with self.subTest(extra=extra, status=status):
                self.assertTrue(F.assess_apply_evidence(status, evidence(**extra), H).sufficient)

    def test_operation_is_a_closed_documented_set(self):
        self.assertEqual(set(F.APPLY_OPERATIONS), {"git_apply", "patch_utility", "evaluator_report_field", "synthetic_apply"})
        for op in F.APPLY_OPERATIONS:
            self.assertIn(op, F.__doc__)
        for op in F.NON_APPLY_OPERATIONS:
            self.assertNotIn(op, F.APPLY_OPERATIONS)
        self.assertIn("NO basta", F.__doc__)
        self.assertEqual(F.EVIDENCE_CRITERION, "E2")

    def test_exit_code_of_the_evaluator_or_the_container_is_not_proof_of_application(self):
        for op in (DROP, "", None, 3, ["git_apply"], "evaluator_run", "container_run", "test_run", "evaluation_script", "git-apply", "GIT_APPLY"):
            with self.subTest(operation=op):
                ev = evidence(operation=op, exit_code=0)
                a = F.assess_apply_evidence(F.APPLIED, ev, H)
                self.assertFalse(a.sufficient)
                self.assertTrue(any("operation" in r for r in a.reasons))
                self.assertEqual(self.cls(F.RESOLVED, F.APPLIED, ev).outcome, F.APPLY_UNDETERMINED)
                c = self.cls(F.NOT_RESOLVED, F.NOT_APPLIED, evidence(operation=op, exit_code=1))      # ni el rechazo se acredita
                self.assertEqual(c.outcome, F.APPLY_UNDETERMINED)

    def test_output_excerpt_alone_is_never_sufficient(self):
        for status in (F.APPLIED, F.NOT_APPLIED):
            ev = evidence(exit_code=DROP, output_excerpt="patch applied cleanly")
            a = F.assess_apply_evidence(status, ev, H)
            self.assertFalse(a.sufficient)
            self.assertTrue(any("output_excerpt no basta" in r for r in a.reasons))
        self.assertEqual(self.cls(F.RESOLVED, F.APPLIED, evidence(exit_code=DROP, output_excerpt="applied")).outcome, F.APPLY_UNDETERMINED)
        self.assertEqual(self.cls(F.NOT_RESOLVED, F.NOT_APPLIED, evidence(exit_code=DROP, output_excerpt="error")).outcome,
                         F.APPLY_UNDETERMINED)

    def test_observation_must_be_of_the_kind_that_belongs_to_the_operation(self):
        for ev in (evidence(exit_code=DROP, result_field=True),                                    # git_apply exige exit_code
                   evidence(operation="patch_utility", exit_code=DROP, result_field=True),
                   evidence(operation="evaluator_report_field", exit_code=0),                      # el campo exige result_field
                   evidence(operation="git_apply", exit_code=None), evidence(exit_code="0"), evidence(exit_code=False)):
            with self.subTest(ev=ev):
                self.assertFalse(F.assess_apply_evidence(F.APPLIED, ev, H).sufficient)

    def test_synthetic_operation_is_only_valid_for_synthetic_sources(self):
        a = F.assess_apply_evidence(F.APPLIED, evidence(operation="synthetic_apply"), H)               # source = unit-test
        self.assertFalse(a.sufficient)
        self.assertTrue(any("sinteticos" in r for r in a.reasons))

    def test_synthetic_evidence_of_the_fake_evaluator_meets_the_criterion(self):
        ev = F.FakeFunctionalEvaluator(script=[])
        req = F.EvalRequest("c", "p", "t", "bm25", "O1", "x", H, "p1-test")
        for status in (F.APPLIED, F.NOT_APPLIED):
            e = F.synthetic_apply_evidence(ev, req, status)
            self.assertEqual(e["operation"], "synthetic_apply")
            self.assertTrue(F.assess_apply_evidence(status, e, H).sufficient)

    def test_contradictory_evidence_is_flagged_and_downgraded(self):
        for status, ev in ((F.APPLIED, evidence(exit_code=1)), (F.NOT_APPLIED, evidence(exit_code=0)),
                           (F.APPLIED, evidence(exit_code=DROP, result_field=False)),
                           (F.NOT_APPLIED, evidence(exit_code=DROP, result_field=True))):
            with self.subTest(status=status, ev=ev):
                a = F.assess_apply_evidence(status, ev, H)
                self.assertTrue(a.contradictory and not a.sufficient)
                c = self.cls(F.NOT_RESOLVED, status, ev)
                self.assertEqual(c.outcome, F.APPLY_UNDETERMINED)

    def test_invalid_apply_status_is_treated_as_unknown(self):
        c = self.cls(F.NOT_RESOLVED, "quiza", evidence())
        self.assertEqual((c.outcome, c.declared_apply_status), (F.APPLY_UNDETERMINED, F.UNKNOWN))
        self.assertTrue(any("no valido" in n for n in c.notes))

    def test_identifiable_infrastructure_errors(self):
        self.assertTrue(F.is_infrastructure_failure(None))
        self.assertTrue(F.is_infrastructure_failure(response(F.INFRA_ERROR)))
        self.assertTrue(F.is_infrastructure_failure(response("algo-raro")))
        self.assertTrue(F.is_infrastructure_failure(response(F.NOT_RESOLVED, F.UNKNOWN, {"infrastructure_error": "timeout"})))
        self.assertFalse(F.is_infrastructure_failure(response(F.NOT_RESOLVED, F.NOT_APPLIED, evidence(exit_code=1))))
        with self.assertRaises(ValueError):
            F.classify_response(response(F.INFRA_ERROR), H)

    def test_classification_cannot_depend_on_the_arm(self):
        self.assertEqual(list(inspect.signature(F.classify_response).parameters), ["resp", "patch_sha256"])
        self.assertEqual(list(inspect.signature(F.assess_apply_evidence).parameters), ["apply_status", "apply_evidence", "patch_sha256"])

    def test_sanitize_is_bounded_serialisable_and_idempotent(self):
        raw = {"output_excerpt": "x" * 5000, "obj": object(), "n": 3, "ok": True}
        s = F.sanitize_apply_evidence(raw)
        self.assertLessEqual(len(s["output_excerpt"]), F.EXCERPT_LIMIT + 20)
        self.assertEqual(json.loads(json.dumps(s)), s)
        self.assertEqual(F.sanitize_apply_evidence(s), s)
        self.assertIsNone(F.sanitize_apply_evidence("no es un dict"))

    def test_the_historical_state_name_and_its_protocol_alias_are_documented(self):
        self.assertEqual((F.NOT_EVALUABLE, F.NOT_EVALUABLE_PROTOCOL_NAME), ("not_evaluable", "not_evaluable_infrastructure"))
        self.assertIn("not_evaluable_infrastructure", F.__doc__)
        self.assertIn("MINIMO de suficiencia", F.__doc__)
        self.assertEqual(set(F.FINAL_OUTCOMES), {"resolved", "not_resolved", "evaluator_apply_failed", "apply_undetermined",
                                                  "not_evaluable"})


def row(arm, method, outcome, reported="auto", status="auto"):
    if reported == "auto":
        reported = outcome if outcome in (F.RESOLVED, F.NOT_RESOLVED) else None
    if status == "auto":
        status = {F.RESOLVED: F.APPLIED, F.NOT_RESOLVED: F.APPLIED, F.EVALUATOR_APPLY_FAILED: F.NOT_APPLIED}.get(outcome, F.UNKNOWN)
    return {"arm": arm, "method": method, "outcome": outcome, "reported": reported, "apply_status": status}


class Breakdown(unittest.TestCase):
    ROWS = ([row("O1", "bm25", o) for o in ("resolved", "resolved", "not_resolved", "evaluator_apply_failed")]
            + [row("O1", "bm25", "apply_undetermined", reported="resolved"), row("O1", "bm25", "apply_undetermined", reported="not_resolved")]
            + [row("E1", "bm25", o) for o in ("resolved", "not_resolved", "not_resolved", "not_evaluable")]
            + [row("E1", "bm25", "apply_undetermined", reported="resolved")]
            + [row("E1", "hybrid", "evaluator_apply_failed")])

    def test_counts_by_arm_strategy_and_both(self):
        b = F.breakdown(self.ROWS)
        self.assertEqual(b["by_arm"]["O1"], {"resolved": 2, "not_resolved": 1, "evaluator_apply_failed": 1, "apply_undetermined": 2,
                                             "not_evaluable": 0})
        self.assertEqual(b["by_arm"]["E1"]["not_evaluable"], 1)
        self.assertEqual(b["by_strategy"]["hybrid"]["evaluator_apply_failed"], 1)
        self.assertEqual(b["by_arm_strategy"]["E1|bm25"]["not_resolved"], 2)
        self.assertEqual(sum(b["total"].values()), len(self.ROWS))
        for k in F.FINAL_OUTCOMES:
            self.assertEqual(sum(v[k] for v in b["by_arm"].values()), b["total"][k])

    def test_uncertainty_separates_reported_accredited_and_undetermined(self):
        u = F.breakdown(self.ROWS)["uncertainty"]["by_arm"]["O1"]
        self.assertEqual((u["applied_accredited"], u["resolved_accredited"], u["not_applied_accredited"]), (3, 2, 1))
        self.assertEqual((u["undetermined"], u["undetermined_reported_resolved"], u["undetermined_reported_not_resolved"],
                          u["undetermined_reported_other"]), (2, 1, 1, 0))
        self.assertAlmostEqual(u["resolved_rate_among_applied"], 2 / 3)          # solo con aplicacion acreditada
        self.assertEqual(u["resolved_rate_status"], "computable")
        self.assertEqual(u["resolved_conditional_max"], 3)                       # 2 acreditadas + 1 resolved informado sin evidencia

    def test_uncertainty_is_present_by_arm_strategy_and_both_and_adds_up(self):
        b = F.breakdown(self.ROWS)
        un = b["uncertainty"]
        self.assertEqual(set(un["by_arm"]), {"O1", "E1"})
        self.assertEqual(set(un["by_strategy"]), {"bm25", "hybrid"})
        self.assertEqual(set(un["by_arm_strategy"]), {"O1|bm25", "E1|bm25", "E1|hybrid"})
        u = un["total"]
        self.assertEqual(u["applied_accredited"] + u["not_applied_accredited"] + u["undetermined"]
                         + u["without_apply_evidence_legacy"] + u["not_evaluable"], len(self.ROWS))
        self.assertEqual(u["undetermined"], b["total"]["apply_undetermined"])
        self.assertEqual(u["undetermined"], u["undetermined_reported_resolved"] + u["undetermined_reported_not_resolved"]
                         + u["undetermined_reported_other"])
        self.assertEqual(u["resolved_accredited"], b["total"]["resolved"])

    def test_the_old_scenarios_that_invented_outcomes_are_gone(self):
        text = json.dumps(F.breakdown(self.ROWS))
        self.assertNotIn("extremes", text)
        self.assertNotIn("scenario_all", text)
        self.assertNotIn("extremes", inspect.getsource(F.breakdown))

    def test_no_outcome_is_assigned_to_the_undetermined(self):
        u = F.breakdown(self.ROWS)["uncertainty"]["total"]
        b = F.breakdown(self.ROWS)["total"]
        self.assertEqual(u["resolved_accredited"], b["resolved"])                # los indeterminados no se suman a las resoluciones
        self.assertEqual(u["applied_accredited"], b["resolved"] + b["not_resolved"])
        self.assertEqual(u["not_applied_accredited"], b["evaluator_apply_failed"])   # ni a los rechazos acreditados

    def test_conditional_max_only_adds_reported_resolved_and_is_documented_as_not_a_bound(self):
        u = F.breakdown([row("E1", "bm25", "apply_undetermined", reported="not_resolved")] * 3
                        + [row("E1", "bm25", "apply_undetermined", reported="resolved")] * 2
                        + [row("E1", "bm25", "resolved")])["uncertainty"]
        self.assertEqual(u["total"]["resolved_accredited"], 1)
        self.assertEqual(u["total"]["resolved_conditional_max"], 3)              # 1 + 2 informados como resolved; los 3 not_resolved no suman
        for phrase in ("no es una resolucion demostrada", "cota estadistica garantizada", "no permiten ninguna inferencia"):
            self.assertIn(phrase, u["note"])

    def test_rate_is_not_computable_without_accredited_application(self):
        u = F.breakdown([row("E1", "bm25", "evaluator_apply_failed"),
                         row("E1", "bm25", "apply_undetermined", reported="resolved")])["uncertainty"]["total"]
        self.assertIsNone(u["resolved_rate_among_applied"])
        self.assertTrue(u["resolved_rate_status"].startswith("not_computable"))
        self.assertEqual((u["applied_accredited"], u["resolved_accredited"], u["resolved_conditional_max"]), (0, 0, 1))
        empty = F.breakdown([])["uncertainty"]["total"]
        self.assertIsNone(empty["resolved_rate_among_applied"])

    def test_undetermined_with_an_unknown_reported_outcome_is_counted_apart(self):
        u = F.breakdown([row("E1", "bm25", "apply_undetermined", reported=None)])["uncertainty"]["total"]
        self.assertEqual((u["undetermined"], u["undetermined_reported_other"], u["resolved_conditional_max"]), (1, 1, 0))

    def test_records_without_apply_evidence_never_enter_the_rate(self):
        legacy = {"arm": "O1", "method": "bm25", "outcome": "resolved"}           # sin reported ni apply_status (registro anterior)
        u = F.breakdown([legacy, row("O1", "bm25", "not_resolved")])["uncertainty"]["total"]
        self.assertEqual((u["without_apply_evidence_legacy"], u["applied_accredited"], u["resolved_accredited"]), (1, 1, 0))
        self.assertEqual(u["resolved_rate_among_applied"], 0.0)
        only = F.breakdown([legacy])["uncertainty"]["total"]
        self.assertIsNone(only["resolved_rate_among_applied"])

    def test_unknown_outcomes_are_ignored_and_it_is_declared_descriptive(self):
        b = F.breakdown([{"arm": "E1", "method": "bm25", "outcome": "pending"}])
        self.assertEqual(sum(b["total"].values()), 0)
        self.assertIn("no afecta a G", b["note"])


class Helpers(TF.StageBase):
    """Ayudantes comunes (sin pruebas propias, para no duplicar pruebas en las subclases)."""
    def prepared(self):
        o = self.full()
        o.apply_gate()
        return o

    def index(self, o):
        return {c.cond_id: i for i, c in enumerate(o.conditions)}

    def mixed(self, o):
        idx = self.index(o)

        def responder(req):
            ok, bad = evidence(patch_sha256=req.patch_sha256, exit_code=0), evidence(patch_sha256=req.patch_sha256, exit_code=1)
            k = idx[req.cond_id] % 6
            return [
                response(F.RESOLVED, F.APPLIED, ok),
                response(F.NOT_RESOLVED, F.APPLIED, ok),
                response(F.NOT_RESOLVED, F.NOT_APPLIED, bad),                                 # rechazo acreditado
                response(F.NOT_RESOLVED, F.UNKNOWN, None),                                    # sin evidencia
                response(F.RESOLVED, F.APPLIED, evidence(patch_sha256="f" * 64)),             # evidencia de otro parche
                response(F.NOT_RESOLVED, F.NOT_APPLIED, evidence(patch_sha256=req.patch_sha256, exit_code=0)),   # contradictoria
            ][k]
        return F.FakeFunctionalEvaluator(responder=responder)

    def read(self, o, i):
        d = self.run_dir.path / O.COND_DIR / o.conditions[i].cond_id
        return json.loads((d / "functional.json").read_bytes())


class Orchestrated(Helpers):
    """Las condiciones de una ejecucion pequena (12) reciben cada tipo de respuesta; se comprueba lo que se registra y se resume."""

    def test_every_state_is_produced_recorded_and_never_retried(self):
        o = self.prepared()
        ev = self.mixed(o)
        stats = o.evaluate_functional(ev)
        self.assertEqual(len(ev.calls), 12)                                  # ninguna reevaluacion
        self.assertEqual((stats["evaluated"], stats["evaluator_apply_failed"], stats["apply_undetermined"], stats["not_evaluable"]),
                         (12, 2, 6, 0))
        expected = [F.RESOLVED, F.NOT_RESOLVED, F.EVALUATOR_APPLY_FAILED, F.APPLY_UNDETERMINED, F.APPLY_UNDETERMINED,
                    F.APPLY_UNDETERMINED]
        for i in range(12):
            f = self.read(o, i)
            self.assertEqual(f["outcome"], expected[i % 6], i)
            self.assertEqual((f["n_attempts"], f["recovered_after_retry"]), (1, False))
            for key in ("apply_status", "apply_status_declared", "apply_evidence", "apply_evidence_sufficient",
                        "apply_evidence_reasons", "classification_notes", "outcome_reported"):
                self.assertIn(key, f)
        f = self.read(o, 2)
        self.assertEqual((f["apply_status"], f["category"], f["apply_evidence_sufficient"]), (F.NOT_APPLIED, "evaluator_apply_failed", True))
        f = self.read(o, 3)
        self.assertEqual((f["apply_status"], f["category"]), (F.UNKNOWN, "apply_undetermined"))
        f = self.read(o, 4)
        self.assertEqual((f["apply_status_declared"], f["apply_status"], f["apply_evidence_sufficient"]), (F.APPLIED, F.UNKNOWN, False))
        self.assertTrue(f["apply_evidence_reasons"] and f["classification_notes"])
        self.assertEqual(self.read(o, 5)["apply_status"], F.UNKNOWN)
        self.assertTrue(o.verify(recompute=True).ok)

    def test_summary_counters_by_arm_strategy_and_uncertainty(self):
        o = self.prepared()
        o.evaluate_functional(self.mixed(o))
        s = self.orch(FakeClient(script=[])).summary()
        self.assertEqual(s["stages"]["functional"], {"resolved": 2, "not_resolved": 2, "not_evaluable": 0, "pending": 0, "not_applicable": 0})
        self.assertEqual(s["stages"]["functional_secondary"], {"evaluator_apply_failed": 2, "apply_undetermined": 6})
        b = s["functional_breakdown"]
        self.assertEqual(sum(b["total"].values()), 12)
        self.assertEqual({k: sum(v[k] for v in b["by_arm"].values()) for k in F.FINAL_OUTCOMES}, b["total"])
        self.assertEqual(set(b["by_arm"]), {"O1", "E1"})
        self.assertEqual(set(b["by_strategy"]), {"bm25", "semantic", "hybrid"})
        u = b["uncertainty"]["total"]
        self.assertEqual((u["applied_accredited"], u["resolved_accredited"], u["not_applied_accredited"]), (4, 2, 2))
        self.assertEqual((u["undetermined"], u["undetermined_reported_resolved"], u["undetermined_reported_not_resolved"]), (6, 2, 4))
        self.assertAlmostEqual(u["resolved_rate_among_applied"], 2 / 4)
        self.assertEqual(u["resolved_conditional_max"], 4)
        self.assertEqual(set(b["uncertainty"]["by_arm"]), {"O1", "E1"})

    def test_functional_not_resolved_counts_classified_cases_not_all_reported_ones(self):
        o = self.prepared()
        o.evaluate_functional(self.mixed(o))
        s = self.orch(FakeClient(script=[])).summary()
        reported = sum(self.read(o, i)["outcome_reported"] == F.NOT_RESOLVED for i in range(12))
        self.assertEqual(reported, 8)
        self.assertEqual(s["stages"]["functional"]["not_resolved"], 2)             # solo los de aplicacion acreditada
        self.assertLess(s["stages"]["functional"]["not_resolved"], reported)
        self.assertIn("CLASIFICADOS", s["functional_coverage"]["note"])
        self.assertIn("no todos los que el evaluador informo", s["functional_coverage"]["note"])

    def test_coverage_adds_both_blocks_and_matches_the_records_read(self):
        o = self.prepared()
        s0 = self.orch(FakeClient(script=[])).summary()["functional_coverage"]
        self.assertEqual((s0["evaluated"], s0["in_functional"], s0["in_functional_secondary"], s0["consistent"]), (0, 0, 0, True))
        o.evaluate_functional(self.mixed(o))
        c = self.orch(FakeClient(script=[])).summary()["functional_coverage"]
        self.assertEqual((c["evaluated"], c["in_functional"], c["in_functional_secondary"], c["in_breakdown"]), (12, 4, 8, 12))
        self.assertEqual((c["unrecognised"], c["consistent"]), (0, True))

    def test_coverage_with_infrastructure_and_descriptive_states_together(self):
        o = self.prepared()
        idx = self.index(o)

        def responder(req):
            if idx[req.cond_id] < 2:
                return response(F.NOT_RESOLVED, F.NOT_APPLIED, {"infrastructure_error": "timeout"})
            return response(F.NOT_RESOLVED, F.UNKNOWN, None)

        o.evaluate_functional(F.FakeFunctionalEvaluator(responder=responder))
        c = self.orch(FakeClient(script=[])).summary()["functional_coverage"]
        self.assertEqual((c["evaluated"], c["in_functional"], c["in_functional_secondary"], c["consistent"]), (12, 2, 10, True))

    def test_container_exit_code_does_not_resolve_and_is_not_retried(self):
        o = self.prepared()

        def responder(req):
            return response(F.RESOLVED, F.APPLIED, evidence(patch_sha256=req.patch_sha256, operation="container_run", exit_code=0))

        ev = F.FakeFunctionalEvaluator(responder=responder)
        o.evaluate_functional(ev)
        self.assertEqual(len(ev.calls), 12)
        f = self.read(o, 0)
        self.assertEqual((f["outcome"], f["outcome_reported"], f["apply_status"], f["apply_evidence_sufficient"]),
                         (F.APPLY_UNDETERMINED, F.RESOLVED, F.UNKNOWN, False))
        self.assertTrue(any("operation" in r for r in f["apply_evidence_reasons"]))
        u = self.orch(FakeClient(script=[])).summary()["functional_breakdown"]["uncertainty"]["total"]
        self.assertEqual((u["resolved_accredited"], u["undetermined_reported_resolved"], u["resolved_rate_among_applied"]), (0, 12, None))

    def test_every_new_record_carries_the_criterion_version(self):
        o = self.prepared()
        o.evaluate_functional(self.mixed(o))
        self.assertTrue(all(self.read(o, i)["evidence_criterion"] == F.EVIDENCE_CRITERION for i in range(12)))

    def test_identifiable_infrastructure_in_the_evidence_is_retried_and_ends_not_evaluable(self):
        o = self.prepared()
        first = o.conditions[0].cond_id
        calls = {}

        def responder(req):
            calls[req.cond_id] = calls.get(req.cond_id, 0) + 1
            if req.cond_id == first:
                return response(F.NOT_RESOLVED, F.NOT_APPLIED, {"infrastructure_error": "contenedor caido"})
            return "not_resolved"

        o.evaluate_functional(F.FakeFunctionalEvaluator(responder=responder))
        self.assertEqual(calls[first], 3)                                     # misma politica de reintentos que la infraestructura
        f = self.read(o, 0)
        self.assertEqual((f["outcome"], f["category"], f["n_attempts"]), (F.NOT_EVALUABLE, "infrastructure_not_evaluable", 3))
        self.assertEqual([a["outcome"] for a in f["attempts"]], [F.INFRA_ERROR] * 3)
        self.assertEqual(f["apply_status"], F.UNKNOWN)
        self.assertTrue(all(v == 1 for k, v in calls.items() if k != first))

    def test_descriptive_states_do_not_count_as_infrastructure_in_the_25_percent_pause(self):
        o = self.prepared()
        idx = self.index(o)
        script = [F.EvaluatorInfraError("x")] * 9                          # 3 condiciones agotan sus 3 intentos

        def responder(req):
            bad = evidence(patch_sha256=req.patch_sha256, exit_code=1)
            if 3 <= idx[req.cond_id] < 7:
                return response(F.NOT_RESOLVED, F.NOT_APPLIED, bad)
            return "resolved"

        o.evaluate_functional(F.FakeFunctionalEvaluator(script=script, responder=responder))
        s = self.orch(FakeClient(script=[])).summary()
        fx = s["functional_infrastructure"]
        self.assertEqual((fx["not_evaluable"], s["stages"]["functional_secondary"]["evaluator_apply_failed"]), (3, 4))
        # 3 de 12 = 25 %: no supera el umbral. Si los 4 descriptivos salieran del denominador seria 3/8 = 37,5 % (pausa)
        self.assertFalse(fx["pause_recommended"])

    def test_many_descriptive_states_and_no_infrastructure_never_pause(self):
        o = self.prepared()
        o.evaluate_functional(F.FakeFunctionalEvaluator(responder=lambda req: response(F.NOT_RESOLVED, F.UNKNOWN, None)))
        s = self.orch(FakeClient(script=[])).summary()
        self.assertEqual(s["stages"]["functional_secondary"]["apply_undetermined"], 12)
        self.assertFalse(s["functional_infrastructure"]["pause_recommended"])
        self.assertEqual((s["functional_infrastructure"]["retries"], s["n_excluded_pairs"], s["not_evaluable_conditions"]), (0, 0, []))

    def test_legacy_string_evaluator_keeps_its_previous_behaviour(self):
        o = self.prepared()
        ev = F.FakeFunctionalEvaluator(responder=TF.resolver)
        o.evaluate_functional(ev)
        outcomes = {self.read(o, i)["outcome"] for i in range(12)}
        self.assertTrue(outcomes <= {F.RESOLVED, F.NOT_RESOLVED})
        self.assertTrue(all(self.read(o, i)["apply_status"] == F.APPLIED and self.read(o, i)["apply_evidence_sufficient"]
                            for i in range(12)))

    def test_both_arms_are_classified_identically(self):
        o = self.prepared()

        def responder(req):                                           # solo depende del metodo, no del brazo
            bad = evidence(patch_sha256=req.patch_sha256, exit_code=1)
            return {"bm25": response(F.NOT_RESOLVED, F.NOT_APPLIED, bad), "semantic": response(F.NOT_RESOLVED, F.UNKNOWN),
                    "hybrid": "resolved"}[req.method]

        o.evaluate_functional(F.FakeFunctionalEvaluator(responder=responder))
        b = self.orch(FakeClient(script=[])).summary()["functional_breakdown"]["by_arm"]
        self.assertEqual(b["O1"], b["E1"])
        self.assertEqual((b["O1"]["evaluator_apply_failed"], b["O1"]["apply_undetermined"], b["O1"]["resolved"]), (2, 2, 2))

    def test_resume_does_not_repeat_or_overwrite_the_new_states(self):
        o = self.prepared()
        o.evaluate_functional(self.mixed(o))
        before = self.digest()
        silent = F.FakeFunctionalEvaluator(script=[])
        stats = self.orch(FakeClient(script=[]), functional_evaluator=silent).evaluate_functional()
        self.assertEqual((stats["evaluated"], stats["skipped"], silent.calls), (0, 12, []))
        self.assertEqual(self.digest(), before)

    def test_primary_decision_inputs_are_untouched_by_the_descriptive_states(self):
        o = self.prepared()
        pairs_before = o.pair_results()
        app_before = {c.cond_id: (self.run_dir.path / O.COND_DIR / c.cond_id / "applicability.json").read_bytes() for c in o.conditions}
        o.evaluate_functional(self.mixed(o))
        self.assertEqual(self.orch(FakeClient(script=[])).pair_results(), pairs_before)
        for c in o.conditions:
            self.assertEqual((self.run_dir.path / O.COND_DIR / c.cond_id / "applicability.json").read_bytes(), app_before[c.cond_id])
        src = inspect.getsource(O.Orchestrator.pair_results) + inspect.getsource(O.Orchestrator.decision_report)
        self.assertNotIn("functional", src)
        self.assertEqual(sorted(DEC.PairResult.__dataclass_fields__), ["e1_parseable", "e1_pass", "method", "o1n_pass", "task"])
        self.assertEqual((DEC.SUCCESS_GAIN, DEC.SUCCESS_E1_PASSES, DEC.ABANDON_GAIN, DEC.ABANDON_E1_PASSES, DEC.SUCCESS_PARSE,
                          DEC.ABANDON_PARSE), (6, 10, 2, 6, 0.80, 0.60))

    def test_huge_evidence_is_truncated_without_changing_the_classification(self):
        o = self.prepared()

        def responder(req):
            return response(F.NOT_RESOLVED, F.NOT_APPLIED, evidence(patch_sha256=req.patch_sha256, exit_code=1,
                                                                    output_excerpt="e" * 50000))

        o.evaluate_functional(F.FakeFunctionalEvaluator(responder=responder))
        f = self.read(o, 0)
        self.assertEqual(f["outcome"], F.EVALUATOR_APPLY_FAILED)
        self.assertLessEqual(len(f["apply_evidence"]["output_excerpt"]), F.EXCERPT_LIMIT + 20)
        self.assertTrue(o.verify(recompute=True).ok)

    def test_original_experiment_files_are_untouched(self):
        before = TO.FullSimulation._originals()
        o = self.prepared()
        o.evaluate_functional(self.mixed(o))
        self.assertEqual(TO.FullSimulation._originals(), before)


class IntegrityOfTheNewRecords(Helpers):
    def setUp(self):
        super().setUp()
        self.o = self.prepared()
        self.o.evaluate_functional(self.mixed(self.o))
        self.assertTrue(self.orch(FakeClient(script=[])).verify().ok)

    def path(self, i):
        return self.run_dir.path / O.COND_DIR / self.o.conditions[i].cond_id / "functional.json"

    def edit(self, i, **changes):
        f = json.loads(self.path(i).read_bytes())
        for k, v in changes.items():
            if v is DROP:
                f.pop(k, None)
            else:
                f[k] = v
        self.path(i).write_bytes(O.canonical(f))

    def errors(self):
        return self.orch(FakeClient(script=[])).verify().errors

    def test_upgrading_a_state_without_evidence_is_detected(self):
        self.edit(3, outcome=F.RESOLVED, category="ok")                         # indeterminado -> resuelto
        self.assertTrue(any("no se reproduce" in e for e in self.errors()))

    def test_forging_a_rejection_is_detected(self):
        self.edit(3, outcome=F.EVALUATOR_APPLY_FAILED, category="evaluator_apply_failed")
        self.assertTrue(any("no se reproduce" in e for e in self.errors()))

    def test_removing_the_evidence_is_detected(self):
        self.edit(2, apply_evidence=None)
        self.assertTrue(any("no se reproduce" in e for e in self.errors()))

    def test_changing_the_declared_status_is_detected(self):
        self.edit(0, apply_status_declared=F.NOT_APPLIED)
        self.assertTrue(any("no se reproduce" in e for e in self.errors()))

    def test_unknown_state_and_missing_reported_outcome_are_detected(self):
        self.edit(1, outcome="casi_resuelto")
        self.assertTrue(any("estado desconocido" in e for e in self.errors()))
        self.edit(1, outcome=F.RESOLVED, category="ok", outcome_reported=None)
        self.assertTrue(any("sin resultado informado" in e for e in self.errors()))

    def test_unrecognised_state_makes_the_coverage_inconsistent_without_breaking_the_summary(self):
        self.edit(1, outcome="casi_resuelto")
        c = self.orch(FakeClient(script=[])).summary()["functional_coverage"]
        self.assertEqual((c["evaluated"], c["unrecognised"], c["consistent"]), (12, 1, False))

    def test_changing_the_operation_of_the_evidence_is_detected(self):
        ev = json.loads(self.path(0).read_bytes())["apply_evidence"]
        ev["operation"] = "container_run"
        self.edit(0, apply_evidence=ev)
        self.assertTrue(any("no se reproduce" in e for e in self.errors()))

    def test_records_of_the_previous_evidence_criterion_are_accepted_but_not_reproduced(self):
        self.edit(0, evidence_criterion=DROP)                                       # registro E1 (solo sintetico, nunca persistido)
        self.assertEqual(self.errors(), [])
        self.edit(0, evidence_criterion="E9")
        self.assertEqual(self.errors(), [])

    def test_legacy_records_without_the_new_fields_are_still_accepted(self):
        legacy = ("apply_status", "apply_status_declared", "apply_evidence", "apply_evidence_sufficient", "apply_evidence_reasons",
                  "classification_notes", "outcome_reported", "evidence_criterion")
        self.edit(0, **{k: DROP for k in legacy})                                 # i=0 es un resolved
        self.assertEqual(json.loads(self.path(0).read_bytes())["outcome"], F.RESOLVED)
        self.assertEqual(self.errors(), [])


if __name__ == "__main__":
    unittest.main()
