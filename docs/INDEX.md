# Documentation index

Scientific and technical documentation of the experiment. The documents are written in Spanish. Start with the repository
[`README.md`](../README.md).

## Experiment and results

| Document | Content |
|---|---|
| [`experiment-log.md`](experiment-log.md) | Chronological log of the experiment: design decisions, retrieval and LLM results, statistical analyses (retrieval, between strategies, between procedures) and SEARCH/REPLACE pilot and extension |
| [`downstream-patch-diagnostics.md`](downstream-patch-diagnostics.md) | Diagnosis of the original patches (applicability, line endings and paths), of the SEARCH/REPLACE failures, the individual review of the 46 applied-but-unresolved conditions and the technical-correctness audit |
| [`technical-issues.md`](technical-issues.md) | Technical incidents (TI-nnn) found while running the experiment and the decisions taken |
| [`pilot-p1-exploratory-log.md`](pilot-p1-exploratory-log.md) | Exploratory tests that preceded the SEARCH/REPLACE protocol |
| [`future-work.md`](future-work.md) | Future work derived from the limitations |

## Reproducibility

| Document | Content |
|---|---|
| [`commands.md`](commands.md) | Commands, classified by what they need (existing results, recomputation, new LLM calls and evaluations) |
| [`reproducibility-test.md`](reproducibility-test.md) | Independent re-run of the retrieval stage (20 tasks, 360 combinations) and its limits |
| [`reproducibility-pilot-p1.md`](reproducibility-pilot-p1.md) | Reproducibility guide of the SEARCH/REPLACE pilot (environment, external code, tables, integrity) |
| [`modificaciones-locales-externos.md`](modificaciones-locales-externos.md) | Local modifications of external code (SWE-bench Pro line endings): purpose, runs affected, what cannot be determined |
| [`extension-pilot-p1.md`](extension-pilot-p1.md) | Protocol, order and results of the extension of the pilot to 50 tasks |
| [`../pilot_p1/README.md`](../pilot_p1/README.md) | Technical description of the SEARCH/REPLACE pipeline |
| [`../reproducibility/LICENCIAS-Y-REDISTRIBUCION.md`](../reproducibility/LICENCIAS-Y-REDISTRIBUCION.md) | Third-party content, licenses and redistribution limits |
| [`../reproducibility/original-audit/ANONIMIZACION.md`](../reproducibility/original-audit/ANONIMIZACION.md) | Anonymisation of the audit evidence of the original experiment |

## Not scientific documentation

Planning and thesis-writing notes (`archivo/plan-trabajo-*.md`, `archivo/pendientes-memoria-entrega3.md`) are kept for traceability and are working material of the
author, not needed to reproduce or verify the results. Personal defence-preparation notes are not versioned.
`docs/screenshots/` holds illustrative captures.
