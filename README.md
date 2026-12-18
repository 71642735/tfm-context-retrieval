# Context Retrieval Strategies for LLM-Based Issue Resolution

Experimental code, results and evidence of a Master's Thesis (TFM) in Artificial Intelligence (Universidad Internacional de La Rioja) that
compares lexical, semantic and hybrid **context retrieval** strategies and studies how the retrieved context relates to the resolution of
real software issues by an LLM.

> The thesis document (in Spanish) is not part of this repository. Most of the documentation under `docs/` is also written in Spanish.

## 1. Research objective

The work evaluates retrieval strategies under **controlled conditions**; it does not build a complete coding agent (no iterative
exploration, planning or self-correction). Two questions guide it:

1. How do lexical (BM25), semantic (UniXcoder) and hybrid (RRF) retrieval compare when retrieving relevant code from a repository?
2. To what extent does retrieval quality relate to the ability of an LLM to generate patches that resolve the issue, and how much does the
   result also depend on the procedure used to generate and apply those patches?

## 2. Experimental design

| Element | Value |
|---|---|
| Benchmark | [ContextBench](https://github.com/EuniAI/ContextBench), Python tasks only (512 tasks in 20 repositories) |
| Sample | 50 tasks, one fixed reproducible selection (seed 42, at most 5 tasks per repository; 1–3 selected from each of the 20 repositories): 29 SWE-bench Verified, 12 SWE-PolyBench, 9 SWE-bench Pro. Listed in `results/final_tasks.csv` |
| Code units | AST-based chunks (functions and methods, including nested ones), identical for the three strategies |
| Strategies | **BM25** (lexical), **UniXcoder** (`microsoft/unixcoder-base`, semantic), **RRF** (Reciprocal Rank Fusion of both rankings, constant 60, depth 100) |
| Retrieval evaluation | K = 5, 10, 20; coverage, precision and F1 at file and line level against the ContextBench gold context (900 task × strategy × K × level combinations) |
| Statistics | Paired per-task analysis: Wilcoxon, paired bootstrap 95 % CIs (10,000 resamples, seed 42), Holm correction, α = 0.05 |
| LLM evaluation | Same 50 tasks, three strategies and K = 10 → 150 conditions per procedure, one generation per condition (Pass@1), model `gemini-3.5-flash-lite` |

### Two LLM evaluation procedures (same tasks, strategies and retrieved chunks)

- **Original procedure.** The model writes a patch directly as a `unified diff`. Outcomes: locally applicable (`git apply --check`), resolved or not
  by the official evaluator, or non-applicable patch.
- **Complementary procedure (SEARCH/REPLACE, "P1").** The model writes SEARCH/REPLACE blocks that a deterministic converter turns into a diff. Three
  stages are reported separately: **local applicability** (filter G, `git apply --check`), **effective application** in the official evaluator
  and **functional resolution** (official tests).

The procedures differ in prompt, output format, response processing and evaluation environment, and the generations were produced at different
times, so their difference cannot be attributed only to the edit format.

Evaluators: SWE-bench Verified and SWE-bench Pro run in containers (Podman) through `src/downstream/` and `p1_official_adapter.py`; SWE-PolyBench uses its own
harness in a separate environment (`p1_polybench_launcher.py`).

## 3. Main results (final)

Retrieval (mean F1, 50 tasks): BM25 obtains the highest mean F1 in all six K/level configurations (for example K = 10, file level: BM25 0.244,
RRF 0.222, UniXcoder 0.160). None of the 18 paired comparisons is significant after Holm correction; non-significance is not evidence of
equivalence. Increasing K raises coverage and lowers precision and F1.

LLM evaluation (150 conditions per procedure):

| Criterion | Original | SEARCH/REPLACE |
|---|---|---|
| Local applicability | 9 (6.0 %) | 73 (48.7 %) |
| Effective application | 8 (5.3 %) ¹ | 69 (46.0 %) |
| Functional resolution | 2 (1.3 %) | 23 (15.3 %) |

¹ Two SWE-bench Pro conditions of the original procedure have their application inferred from the evaluator logs.

- The improvement between procedures is statistically significant (global resolution: Holm-adjusted p = 0.0053).
- Resolution by strategy with SEARCH/REPLACE: BM25 20 %, UniXcoder 16 %, RRF 10 %; differences between strategies are not significant
  (a paired McNemar test with only 14 of 50 tasks solved by any strategy has very low power).
- Conditions that are resolved have, on average, higher retrieval F1, especially at line level (exploratory association, not causal).
- The diagnosis of non-applicable and applied-but-unresolved patches (`docs/downstream-patch-diagnostics.md`) is **exploratory and post hoc**.

## 4. Limitations

- One model, one generation per condition (Pass@1), 50 tasks and few resolved tasks: low statistical power.
- Static retrieval with a fixed K = 10 for the LLM evaluation; no iterative retrieval, planning or self-correction.
- The ordered retrieval rankings used for the retrieval metrics were not kept, so the exact correspondence between the ten chunks given to the
  LLM and the first ten ranked chunks cannot be verified (both LLM procedures were checked to receive the same chunks).
- SWE-bench Pro prompts omit the `requirements` and `interface` fields of the official protocol, and there is no positive control with reference patches.
- The review of the 46 applied-but-unresolved conditions was assisted by an AI model, by a single reviewer and with truncated dossiers.
- Reproducibility checks cover the retrieval numbers (20 of 50 tasks) and the processing of stored LLM responses; they do not guarantee identical
  outputs from a new call to the model.

## 5. Repository structure

| Path | Content |
|---|---|
| `src/` | Chunking, retrieval (BM25, UniXcoder, RRF), metrics, downstream generation and evaluation code, statistical analysis and figures |
| `pilot_p1/` | SEARCH/REPLACE pipeline (prompts, converter, filter G, orchestrator, functional evaluation) and its tests |
| `results/` | Frozen results (`final_*.csv`, `downstream_results*.jsonl`), `tables/` and `figures/` |
| `reproducibility/` | Evidence: `pilot-p1/` (pooled results, environment freezes, image digests), `pilot-p1-extension/` (generations, applicability and functional logs of the 50-task evaluation), `original-audit/` (anonymised audit of the original experiment) and `LICENCIAS-Y-REDISTRIBUCION.md` |
| `pilot_p1_runs/` | Versioned runs of the initial 12-task SEARCH/REPLACE pilot (final generation and functional evaluation); the other run folders are not versioned |
| `logs/downstream/` | Prompts, responses and patches of the original LLM procedure |
| `diagnostics/` | Read-only diagnostics of the original patches |
| `scripts/` | `validate_reproducibility.py`, and `exploration/` (early exploration scripts; see its README) |
| `tests/` | Unit tests of the analysis code and of the evaluator adapters |
| `docs/` | Experiment log, technical issues, diagnostics and reproducibility guides (see `docs/INDEX.md`) |
| root `*.py` | Entry points of the original pipeline (`select_final_tasks.py`, `run_experiments.py`, `run_downstream_experiments.py`, …) and the P1 evaluator adapters |

Not versioned (see `.gitignore`): virtual environments, `repos/` (clones of the evaluated repositories), `cache/` (semantic indexes), `external/`
(third-party benchmarks) and unanonymised local logs.

### Final versus preliminary material

- **Final:** `results/final_tasks.csv`, `final_retrieval_results.csv`, `final_retrieval_summary.csv`, `downstream_results_final.jsonl` (150 definitive
  records; `downstream_results.jsonl` is the raw log of 166 records including repeated attempts), `results/tables/`, `results/figures/`,
  `reproducibility/pilot-p1/extension-pooled-results.csv` (150 conditions of the SEARCH/REPLACE procedure) and `reproducibility/pilot-p1-extension/`.
- **Preliminary or superseded:** `results/retrieval_results.csv` and `retrieval_summary.csv` (5-task pilot), `downstream_validation_results.jsonl`
  (single-condition check), the early exploration scripts in `scripts/exploration/`,
  `docs/archivo/`, and the old tests in `pilot_p1/tests/` written for the 72-condition protocol (some fail by design; see
  `docs/reproducibility-pilot-p1.md`).

## 6. Environment setup

Developed and run on Windows 11 with Python 3.14.4. The record of the environment actually used is kept as pip freezes:

| File | Environment | Used for |
|---|---|---|
| `requirements.txt` | `.venv`, Python 3.14.4 | Retrieval, analysis, figures, generation code, Verified and Pro evaluator adapters, P1 pipeline, tests |
| `requirements-polybench.txt` | `.venv-polybench`, Python 3.11.9 | SWE-PolyBench evaluator only |

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The requirement files are records of the original environments; they were created without reinstalling the packages. Third-party code is cloned
into `external/` at pinned commits (ContextBench `1436c28`, SWE-PolyBench `9c836c5`, SWE-bench Pro `66f9276`; full hashes and a note on one local
one-line change to the SWE-bench Pro evaluator are in `docs/commands.md`, section D). The functional evaluators need Podman (rootless, WSL provider). Generating new LLM responses requires
a Gemini API key in the session (`GEMINI_API_KEY` or `GOOGLE_API_KEY`); keys are never stored in the repository.

## 7. Reproducibility

The statistical analyses and the tables derived from the stored results can be recomputed **without network access, containers or model calls**,
using only versioned files:

```powershell
python -m src.evaluation.statistical_analysis          # retrieval statistics (18 comparisons)
python -m src.evaluation.downstream_paired_analysis    # comparisons between strategies and between procedures
```

Not every number can be regenerated from versioned files alone:

- `python -m src.evaluation.search_replace_diagnosis` also needs local clones in `repos/` and the Hugging Face dataset cache for some checks.
- The consolidated SEARCH/REPLACE table `reproducibility/pilot-p1/extension-pooled-results.csv` is versioned as a result. `pilot_p1.final_table` and
  `reproducibility/pilot-p1/audit_extension_final.py` rebuild or audit it only when the local, non-versioned run folders of `pilot_p1_runs/` are present;
  the versioned evidence for those runs is the anonymised copy in `reproducibility/pilot-p1-extension/`.
- Retrieval and LLM outputs can be re-generated only with the downloads, containers and API calls described below, and the LLM outputs may differ.

`docs/commands.md` classifies every command into: (A) analyses over existing results, (B) recomputation of retrieval (downloads), and (C) new
generations or functional evaluations (API calls, containers). Some commands overwrite files in `results/`; run them in a copy of the repository.
Reproducibility guides and their limits: `docs/reproducibility-test.md` (independent retrieval re-run), `docs/reproducibility-pilot-p1.md` and
`docs/extension-pilot-p1.md` (SEARCH/REPLACE evaluation).

## 8. Documentation, redistribution and citation

- Scientific documentation index: [`docs/INDEX.md`](docs/INDEX.md).
- Third-party content (code of 20 open-source projects, benchmark data, model outputs) and redistribution conditions:
  [`reproducibility/LICENCIAS-Y-REDISTRIBUCION.md`](reproducibility/LICENCIAS-Y-REDISTRIBUCION.md). Some of the included content comes from
  copyleft projects; read that document before reusing the evidence.
- No license is granted for the author's own code, documentation or figures, and this repository is not presented as an open-source project. Provenance and verified licenses of third-party content: [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
- Citation metadata: [`CITATION.cff`](CITATION.cff).
