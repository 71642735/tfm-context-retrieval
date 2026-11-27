"""Interfaz de evaluacion funcional de P1 (fase 3B.1): adaptadores inyectables y evaluador FALSO.

En esta fase NO existe ningun adaptador del evaluador oficial. El evaluador original (``src/downstream/evaluation.py``) no se puede
reutilizar tal cual (ver README, "Efectos secundarios del evaluador original"): hace ``git fetch`` y ``git checkout --force`` sobre los
repositorios de trabajo, usa la red (clone, ``podman pull``, ``load_dataset``), escribe en ``logs/`` con identificadores de ejecucion
fijos y parchea globalmente ``Path.write_text``. Un adaptador futuro (3B.2) tendra que implementar esta misma interfaz en un entorno
aislado.

Resolver o no una tarea es un resultado distinto de la aplicabilidad (G) y no tiene criterio de decision en el protocolo.

Decision E (3B.2, autorizada solo para implementacion sintetica; aprobacion definitiva pendiente)
------------------------------------------------------------------------------------------------
Estados funcionales finales (todos descriptivos; no afectan a G, a la comparacion primaria ni a los umbrales):

* ``resolved``                aplicacion acreditada y pruebas superadas
* ``not_resolved``            aplicacion acreditada y pruebas no superadas
* ``evaluator_apply_failed``  parche aprobado por G pero rechazado al aplicarse en el evaluador (rechazo ACREDITADO)
* ``apply_undetermined``      no se puede acreditar ni la aplicacion ni su rechazo
* ``not_evaluable``           error de infraestructura identificable (valor tecnico conservado por compatibilidad; equivale al
                              ``not_evaluable_infrastructure`` del protocolo)

El evaluador informa ``apply_status`` (``applied`` / ``not_applied`` / ``unknown``) y un registro ``apply_evidence``. ``classify_response``
aplica reglas conservadoras (``resolved`` exige aplicacion acreditada; sin evidencia suficiente o con evidencia contradictoria:
``apply_undetermined``; un error de infraestructura identificable, incluso declarado en la evidencia, se reintenta y acaba en ``not_evaluable``).

Criterio MINIMO de suficiencia de la evidencia (version ``E2``; definido para las pruebas sinteticas; NO se asume que PolyBench, SWE-bench Pro
ni ningun evaluador real lo proporcionen: un adaptador real tendra que demostrarlo en 3B.2 real):
1. ``apply_status`` es ``applied`` o ``not_applied`` (``unknown`` no acredita nada);
2. ``apply_evidence`` es un diccionario con ``source`` (procedencia) y ``evaluator`` (identidad) no vacios;
3. ``apply_evidence["patch_sha256"]`` coincide con el hash del parche enviado (la evidencia es sobre ESE parche);
4. ``apply_evidence["operation"]`` es un valor del CONJUNTO CERRADO ``APPLY_OPERATIONS`` (abajo): identifica la operacion concreta de aplicacion
   del parche a la que se refiere la observacion;
5. observacion ESTRUCTURADA de esa operacion, del tipo que le corresponde (``exit_code`` entero o ``result_field`` booleano);
   ``output_excerpt`` NO basta, ni solo ni como unica observacion;
6. sin contradicciones: con ``exit_code``, ``applied`` exige 0 y ``not_applied`` distinto de 0; con ``result_field``, ``applied`` exige True.
Se recomienda ademas ``command``, ``evaluator_version`` y el extracto, que se conservan si existen.

Valores admitidos de ``operation`` (conjunto cerrado; cualquier otro, o su ausencia, deja la evidencia insuficiente -> ``apply_undetermined``):

* ``git_apply``              orden ``git apply`` (con o sin ``--check``/``-v``) ejecutada sobre el parche exacto; la observacion es el
                             ``exit_code`` de ESA orden, no el del proceso que la lanza. Es la operacion que usa el filtro G.
* ``patch_utility``          utilidad ``patch`` (p. ej. ``patch -p1``) ejecutada sobre el parche exacto; observacion: ``exit_code`` de esa orden.
* ``evaluator_report_field`` campo booleano del informe del evaluador que ese evaluador define expresamente como "el parche se aplico"
                             (p. ej. un campo del tipo ``patch_applied``, a verificar); observacion: ``result_field``.
* ``synthetic_apply``        solo evaluadores falsos (``source == "fake_evaluator_synthetic"``); observacion: ``exit_code`` o ``result_field``.

Justificacion: la causa del riesgo corregido es que un ``exit_code`` 0 puede ser el de un contenedor o del script del evaluador y no el de la
aplicacion del parche. Por eso el valor de ``operation`` nombra la orden o el campo cuya observacion se aporta, y se exige que la observacion sea
del tipo propio de esa operacion. Los codigos de salida del evaluador o del contenedor (``evaluator_run``, ``container_run``...) NO estan en el
conjunto y no se interpretan como prueba de aplicacion. El conjunto es cerrado para que la admision de una operacion nueva sea una decision
explicita y documentada. LIMITACION: P1 no puede comprobar que el adaptador diga la verdad sobre la operacion que declara; solo exige que la
declare, que sea una de las admitidas y que la observacion sea coherente con el estado. Verificarlo contra los evaluadores reales queda [PENDIENTE].

Cobertura del resumen: ``stages.functional`` (``resolved``, ``not_resolved``, ``not_evaluable``) y ``stages.functional_secondary``
(``evaluator_apply_failed``, ``apply_undetermined``) se mantienen separados por compatibilidad. ``functional.not_resolved`` cuenta los casos
CLASIFICADOS como ``not_resolved`` (aplicacion acreditada), no todos los que el evaluador informo como ``not_resolved``: parte de ellos puede
haber pasado a ``evaluator_apply_failed`` o ``apply_undetermined``. ``functional_coverage`` suma ambos bloques y la contrasta con el numero de
``functional.json`` leidos.

Analisis descriptivo de incertidumbre (``breakdown(...)["uncertainty"]``): distingue el resultado INFORMADO por el evaluador, la aplicacion
ACREDITADA y la aplicacion INDETERMINADA. No asigna ningun resultado a los indeterminados: los desglosa por ``outcome_reported``.
``resolved_accredited`` es el numero de resoluciones con aplicacion acreditada; ``resolved_conditional_max`` solo suma los
``reported_resolved`` sin evidencia suficiente y NO es una resolucion demostrada ni una cota estadistica garantizada.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Protocol, Union

RESOLVED, NOT_RESOLVED, NOT_EVALUABLE = "resolved", "not_resolved", "not_evaluable"
INFRA_ERROR = "infrastructure_error"
EVALUATOR_APPLY_FAILED, APPLY_UNDETERMINED = "evaluator_apply_failed", "apply_undetermined"
APPLIED, NOT_APPLIED, UNKNOWN = "applied", "not_applied", "unknown"
APPLY_STATUSES = (APPLIED, NOT_APPLIED, UNKNOWN)
FINAL_OUTCOMES = (RESOLVED, NOT_RESOLVED, EVALUATOR_APPLY_FAILED, APPLY_UNDETERMINED, NOT_EVALUABLE)
SECONDARY_OUTCOMES = (EVALUATOR_APPLY_FAILED, APPLY_UNDETERMINED)
NOT_EVALUABLE_PROTOCOL_NAME = "not_evaluable_infrastructure"      # nombre del protocolo para el valor tecnico NOT_EVALUABLE
EXCERPT_LIMIT = 2000
EVIDENCE_CRITERION = "E2"            # version del criterio de suficiencia (se registra en functional.json)
SYNTHETIC_SOURCE = "fake_evaluator_synthetic"
LOCAL_PRECHECK_SOURCE = "p1_local_git_apply"     # precomprobacion local de aplicabilidad: NUNCA acredita aplicacion por el evaluador
# Conjunto CERRADO de operaciones de aplicacion y observacion estructurada que acredita cada una (ver docstring del modulo)
OP_GIT_APPLY, OP_PATCH_UTILITY, OP_REPORT_FIELD, OP_SYNTHETIC = "git_apply", "patch_utility", "evaluator_report_field", "synthetic_apply"
APPLY_OPERATIONS = {
    OP_GIT_APPLY: ("exit_code",),
    OP_PATCH_UTILITY: ("exit_code",),
    OP_REPORT_FIELD: ("result_field",),
    OP_SYNTHETIC: ("exit_code", "result_field"),
}
# ejemplos de operaciones que NO acreditan aplicacion (documentan por que un exit_code del evaluador o del contenedor no basta)
NON_APPLY_OPERATIONS = ("evaluator_run", "container_run", "test_run", "evaluation_script")


class EvaluatorInfraError(Exception):
    """Fallo de infraestructura del evaluador (contenedor, red, tiempo...). No es un resultado del modelo."""


class OfficialEvaluatorNotAllowed(RuntimeError):
    """Se intento conectar el evaluador original u otro no sintetico en la fase 3B.1."""


@dataclass(frozen=True)
class EvalRequest:
    cond_id: str
    pair_id: str
    task_id: str
    method: str
    arm: str
    patch_path: str
    patch_sha256: str
    run_label: str                       # identificador unico de P1 (prefijo p1-), nunca los run_id originales
    repo: Optional[str] = None
    base_commit: Optional[str] = None


@dataclass
class EvalResponse:
    outcome: str                          # resolved | not_resolved | infrastructure_error
    evidence: Dict[str, object] = field(default_factory=dict)
    detail: str = ""
    apply_status: str = UNKNOWN           # applied | not_applied | unknown (por defecto no se acredita nada)
    apply_evidence: Optional[Dict[str, object]] = None


class FunctionalEvaluator(Protocol):
    is_synthetic: bool
    name: str
    version: str

    def evaluate(self, request: EvalRequest) -> EvalResponse: ...


class FakeFunctionalEvaluator:
    """Evaluador falso. ``script``: lista de respuestas (en orden) o ``responder(request)``; un elemento ``Exception`` se lanza.

    Registra las peticiones recibidas (``calls``). Sus resultados son sinteticos y nunca resultados experimentales."""

    is_synthetic = True
    name = "fake-functional-evaluator"
    version = "1"

    def __init__(self, script: Optional[List[Union[str, EvalResponse, Exception]]] = None,
                 responder: Optional[Callable[[EvalRequest], Union[str, EvalResponse]]] = None):
        self._script = list(script or [])
        self._responder = responder
        self.calls: List[EvalRequest] = []

    def evaluate(self, request: EvalRequest) -> EvalResponse:
        self.calls.append(request)
        if self._script:
            item = self._script.pop(0)
        elif self._responder is not None:
            item = self._responder(request)
        else:
            raise AssertionError("FakeFunctionalEvaluator sin respuestas programadas")
        if isinstance(item, Exception):
            raise item
        if isinstance(item, str):
            if item in (RESOLVED, NOT_RESOLVED):      # resultado con aplicacion acreditada (sintetica)
                return EvalResponse(item, {"synthetic": True, "fake_report": {"resolved": item == RESOLVED},
                                           "patch_sha256": request.patch_sha256}, apply_status=APPLIED,
                                    apply_evidence=synthetic_apply_evidence(self, request, APPLIED))
            return EvalResponse(item, {"synthetic": True, "fake_report": {"resolved": False},
                                       "patch_sha256": request.patch_sha256})
        return item


# ----------------------------------------------------------------------------- decision E: evidencia y clasificacion
def synthetic_apply_evidence(evaluator, request: EvalRequest, status: str, **overrides) -> Dict[str, object]:
    """Evidencia SINTETICA que cumple el criterio minimo (para evaluadores falsos y pruebas); ``overrides`` la degrada a voluntad."""
    ev: Dict[str, object] = {
        "source": SYNTHETIC_SOURCE, "evaluator": evaluator.name, "evaluator_version": evaluator.version,
        "operation": OP_SYNTHETIC, "command": "synthetic-apply", "exit_code": 0 if status == APPLIED else 1,
        "output_excerpt": "synthetic: patch applied" if status == APPLIED else "synthetic: patch failed to apply",
        "patch_sha256": request.patch_sha256,
    }
    ev.update(overrides)
    return {k: v for k, v in ev.items() if v is not _DROP}


_DROP = object()          # valor centinela: ``synthetic_apply_evidence(..., source=_DROP)`` elimina la clave


def sanitize_apply_evidence(evidence) -> Optional[Dict[str, object]]:
    """Copia serializable y acotada de la evidencia (idempotente)."""
    if not isinstance(evidence, dict):
        return None
    out: Dict[str, object] = {}
    for k, v in evidence.items():
        if not isinstance(v, (str, int, float, bool, type(None))):
            v = str(v)
        if isinstance(v, str) and len(v) > EXCERPT_LIMIT:
            v = v[:EXCERPT_LIMIT] + "...[truncado]"
        out[str(k)] = v
    return out


@dataclass
class EvidenceAssessment:
    sufficient: bool
    reasons: List[str] = field(default_factory=list)
    contradictory: bool = False


def assess_apply_evidence(apply_status: str, apply_evidence, patch_sha256: str) -> EvidenceAssessment:
    """Aplica el criterio minimo de suficiencia (ver docstring del modulo)."""
    if apply_status not in (APPLIED, NOT_APPLIED):
        return EvidenceAssessment(False, ["apply_status no acredita aplicacion ni rechazo (unknown o no valido)"])
    ev = sanitize_apply_evidence(apply_evidence)
    if ev is None:
        return EvidenceAssessment(False, ["sin registro de evidencia de aplicacion"])
    reasons: List[str] = []
    for key in ("source", "evaluator"):
        if not (isinstance(ev.get(key), str) and ev[key].strip()):
            reasons.append(f"falta {key} (procedencia o identidad del evaluador)")
    if ev.get("source") == LOCAL_PRECHECK_SOURCE:
        reasons.append("git apply local previo: acredita aplicabilidad, no la aplicacion efectiva por el evaluador")
    if ev.get("patch_sha256") != patch_sha256:
        reasons.append("la evidencia no corresponde al parche enviado (patch_sha256 ausente o distinto)")
    code, field_ = ev.get("exit_code"), ev.get("result_field")
    has_code = isinstance(code, int) and not isinstance(code, bool)
    has_field = isinstance(field_, bool)
    op = ev.get("operation")
    allowed = APPLY_OPERATIONS.get(op) if isinstance(op, str) else None
    if allowed is None:
        reasons.append(f"operation ausente o fuera del conjunto cerrado de operaciones de aplicacion ({op!r}); un codigo de salida del "
                       "evaluador o del contenedor no acredita la aplicacion del parche")
    else:
        valid = {"exit_code": has_code, "result_field": has_field}
        if not any(valid[k] for k in allowed):
            reasons.append(f"sin observacion estructurada de la operacion {op!r} (se esperaba {' o '.join(allowed)}); "
                           "output_excerpt no basta")
        if op == OP_SYNTHETIC and ev.get("source") != SYNTHETIC_SOURCE:
            reasons.append("synthetic_apply solo es admisible en evaluadores sinteticos")
    contradictory = False
    if has_code and ((apply_status == APPLIED) != (code == 0)):
        contradictory = True
        reasons.append(f"evidencia contradictoria: exit_code={code} con apply_status={apply_status}")
    if has_field and (apply_status == APPLIED) != field_:
        contradictory = True
        reasons.append(f"evidencia contradictoria: result_field={field_} con apply_status={apply_status}")
    return EvidenceAssessment(not reasons, reasons, contradictory)


def is_infrastructure_failure(resp: Optional[EvalResponse]) -> bool:
    """Error de infraestructura identificable: sin respuesta, resultado distinto de resolved/not_resolved, o declarado en la evidencia."""
    if resp is None or resp.outcome not in (RESOLVED, NOT_RESOLVED):
        return True
    ev = resp.apply_evidence
    return bool(isinstance(ev, dict) and ev.get("infrastructure_error"))


@dataclass
class Classification:
    outcome: str
    category: str
    apply_status: str                    # efectivo (unknown si la evidencia no es suficiente)
    declared_apply_status: str
    evidence_sufficient: bool
    reasons: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)


def classify_response(resp: EvalResponse, patch_sha256: str) -> Classification:
    """Clasificacion conservadora y simetrica (no depende del brazo). Para respuestas que NO son fallos de infraestructura."""
    declared = resp.apply_status if resp.apply_status in APPLY_STATUSES else UNKNOWN
    notes: List[str] = []
    if resp.apply_status not in APPLY_STATUSES:
        notes.append(f"apply_status no valido ({resp.apply_status!r}): se trata como unknown")
    ass = assess_apply_evidence(declared, resp.apply_evidence, patch_sha256)
    effective = declared if ass.sufficient else UNKNOWN
    if declared in (APPLIED, NOT_APPLIED) and not ass.sufficient:
        notes.append("estado de aplicacion declarado sin evidencia suficiente: no se acepta")
    if resp.outcome == RESOLVED:
        if effective == APPLIED:
            out = RESOLVED
        else:
            out = APPLY_UNDETERMINED
            notes.append("resolved sin aplicacion acreditada" + (" (contradictorio con not_applied)" if effective == NOT_APPLIED else ""))
    elif resp.outcome == NOT_RESOLVED:
        out = {APPLIED: NOT_RESOLVED, NOT_APPLIED: EVALUATOR_APPLY_FAILED}.get(effective, APPLY_UNDETERMINED)
    else:
        raise ValueError(f"classify_response no admite el resultado {resp.outcome!r} (infraestructura)")
    if ass.contradictory:
        out = APPLY_UNDETERMINED
        notes.append("evidencia contradictoria")
    category = {RESOLVED: "ok", NOT_RESOLVED: "ok", EVALUATOR_APPLY_FAILED: "evaluator_apply_failed",
                APPLY_UNDETERMINED: "apply_undetermined"}[out]
    return Classification(out, category, effective, declared, ass.sufficient, ass.reasons, notes)


# ----------------------------------------------------------------------------- recuentos descriptivos
def _zero() -> Dict[str, int]:
    return {o: 0 for o in FINAL_OUTCOMES}


def _rate(num: int, den: int):
    return None if den == 0 else num / den


def _unc_zero() -> Dict[str, int]:
    return {"applied_accredited": 0, "resolved_accredited": 0, "not_applied_accredited": 0, "undetermined": 0,
            "undetermined_reported_resolved": 0, "undetermined_reported_not_resolved": 0, "undetermined_reported_other": 0,
            "without_apply_evidence_legacy": 0, "not_evaluable": 0}


def _unc_add(u: Dict[str, int], row) -> None:
    o = row["outcome"]
    if o in (RESOLVED, NOT_RESOLVED):
        if row.get("apply_status") == APPLIED:                 # aplicacion ACREDITADA (criterio de suficiencia superado)
            u["applied_accredited"] += 1
            u["resolved_accredited"] += o == RESOLVED
        else:                                                  # registros anteriores a la decision E: nada que acredite la aplicacion
            u["without_apply_evidence_legacy"] += 1
    elif o == EVALUATOR_APPLY_FAILED:
        u["not_applied_accredited"] += 1
    elif o == APPLY_UNDETERMINED:                              # aplicacion INDETERMINADA: se desglosa por lo que informo el evaluador
        u["undetermined"] += 1
        rep = row.get("reported")
        u["undetermined_reported_resolved" if rep == RESOLVED else
          "undetermined_reported_not_resolved" if rep == NOT_RESOLVED else "undetermined_reported_other"] += 1
    elif o == NOT_EVALUABLE:
        u["not_evaluable"] += 1


def _unc_finish(u: Dict[str, int]) -> Dict[str, object]:
    applied = u["applied_accredited"]
    out: Dict[str, object] = dict(u)
    out["resolved_rate_among_applied"] = _rate(u["resolved_accredited"], applied)      # solo con aplicacion acreditada
    out["resolved_rate_status"] = ("computable" if applied else "not_computable: ningun caso con aplicacion acreditada")
    # NO es una resolucion demostrada ni una cota estadistica garantizada: solo suma los resolved INFORMADOS sin evidencia suficiente
    out["resolved_conditional_max"] = u["resolved_accredited"] + u["undetermined_reported_resolved"]
    return out


UNCERTAINTY_NOTE = (
    "Descriptivo. Distingue resultado informado por el evaluador, aplicacion acreditada y aplicacion indeterminada, y no asigna ningun "
    "resultado a los indeterminados. resolved_accredited = resoluciones con aplicacion acreditada (cota inferior de lo acreditado). "
    "resolved_conditional_max = resolved_accredited + undetermined_reported_resolved: solo vale SI se aceptasen los resolved informados sin "
    "evidencia suficiente; no es una resolucion demostrada ni una cota estadistica garantizada, y los undetermined_reported_not_resolved no "
    "permiten ninguna inferencia (pudieron no aplicarse). resolved_rate_among_applied usa solo casos con aplicacion acreditada y es None "
    "(no calculable) si no hay ninguno; no hay correccion por sesgo de seleccion: los casos acreditados pueden no ser representativos.")


def breakdown(rows) -> Dict[str, object]:
    """Recuentos por brazo, estrategia y brazo x estrategia y analisis descriptivo de incertidumbre sobre la aplicacion.
    ``rows``: iterable de dicts con ``arm``, ``method``, ``outcome`` y, opcionalmente, ``reported`` (resultado informado por el evaluador) y
    ``apply_status`` (efectivo). Puramente descriptivo; no interviene en ninguna decision."""
    total, by_arm, by_strategy, by_both = _zero(), {}, {}, {}
    u_total, u_arm, u_strategy, u_both = _unc_zero(), {}, {}, {}
    for r in rows:
        o = r["outcome"]
        if o not in FINAL_OUTCOMES:
            continue
        for bucket, ub, key in ((by_arm, u_arm, r["arm"]), (by_strategy, u_strategy, r["method"]),
                                (by_both, u_both, f"{r['arm']}|{r['method']}")):
            bucket.setdefault(key, _zero())[o] += 1
            _unc_add(ub.setdefault(key, _unc_zero()), r)
        total[o] += 1
        _unc_add(u_total, r)
    return {
        "total": total, "by_arm": by_arm, "by_strategy": by_strategy, "by_arm_strategy": by_both,
        "uncertainty": {"total": _unc_finish(u_total), "by_arm": {k: _unc_finish(v) for k, v in u_arm.items()},
                        "by_strategy": {k: _unc_finish(v) for k, v in u_strategy.items()},
                        "by_arm_strategy": {k: _unc_finish(v) for k, v in u_both.items()}, "note": UNCERTAINTY_NOTE},
        "note": "descriptivo; no afecta a G, a la comparacion primaria ni a los umbrales; not_evaluable = not_evaluable_infrastructure",
    }


def check_evaluator_allowed(evaluator, *, synthetic_run: bool) -> None:
    """Impide mezclar resultados sinteticos y reales y conectar el evaluador original por error."""
    module = type(evaluator).__module__ or ""
    if module.startswith("src.") or module == "src" or "swebench" in module:
        raise OfficialEvaluatorNotAllowed(f"evaluador no permitido en 3B.1 (modulo {module})")
    is_syn = bool(getattr(evaluator, "is_synthetic", False))
    if getattr(evaluator, "is_official_adapter", False) is True and not is_syn:      # 3B.2: unico evaluador real habilitado
        if synthetic_run:
            raise OfficialEvaluatorNotAllowed("el adaptador oficial no se admite en una ejecucion sintetica")
        for attr in ("name", "version", "evaluate"):
            if not hasattr(evaluator, attr):
                raise OfficialEvaluatorNotAllowed(f"el evaluador no implementa {attr}")
        return
    if synthetic_run and not is_syn:
        raise OfficialEvaluatorNotAllowed("una ejecucion sintetica solo admite evaluadores sinteticos")
    if not synthetic_run and is_syn:
        raise OfficialEvaluatorNotAllowed("una ejecucion real no admite evaluadores sinteticos")
    if not synthetic_run:
        raise OfficialEvaluatorNotAllowed("en 3B.1 no hay ningun evaluador real habilitado")
    for attr in ("name", "version", "evaluate"):
        if not hasattr(evaluator, attr):
            raise OfficialEvaluatorNotAllowed(f"el evaluador no implementa {attr}")
