# Repository Context Retrieval for LLM-Based Software Issue Resolution

## Overview

This repository contains the experimental implementation developed for a Master's Thesis (TFM) investigating how different code retrieval strategies affect the context provided to Large Language Models (LLMs) for software issue resolution.

The study addresses two main research questions:

1. How do lexical, semantic, and hybrid retrieval strategies compare when retrieving relevant code from software repositories?
2. To what extent does retrieval quality relate to an LLM's ability to generate patches that successfully resolve software issues?

The experiments use real software issues from ContextBench and evaluate retrieval quality independently from downstream issue resolution.

## Retrieval Strategies

Three retrieval strategies are compared:

| Strategy         | Description                                                                             |
| ---------------- | --------------------------------------------------------------------------------------- |
| **BM25**         | Lexical retrieval based on term matching between the issue description and code chunks. |
| **UniXcoder**    | Semantic retrieval using vector representations of issue descriptions and code chunks.  |
| **Hybrid (RRF)** | Combines BM25 and UniXcoder rankings using Reciprocal Rank Fusion.                      |

All three strategies operate on the same code chunks to ensure a controlled comparison.

### Code Chunking

Python repositories are divided into code chunks using an AST-based approach, primarily based on functions and methods.

Each chunk retains metadata such as its file path, symbol, source code, and line boundaries.

### Hybrid

## Statistical Analysis

An exploratory paired analysis of the per-task F1 scores (BM25 vs UniXcoder vs RRF, 18 comparisons with Holm correction, paired bootstrap 95 % CIs) is computed from the frozen results, without re-running any retrieval:

```powershell
python -m src.evaluation.statistical_analysis
```

Outputs: `results/tables/retrieval-paired-tests.csv` and `retrieval-paired-tests-meta.json`. Methodology, results and limitations are documented in `docs/experiment-log.md`.

The same conventions (50 tasks, paired bootstrap with seed 42 and 10,000 resamples, Holm, alpha 0.05) are applied to the downstream evaluation, with **exact McNemar** instead of Wilcoxon because the outcomes are binary (local applicability, official application and resolution over the 150 generated conditions; original experiment vs. SEARCH/REPLACE; descriptive retrieval-vs-outcome relation). It only reads existing results and writes new `results/tables/downstream-*` files; it does not modify the retrieval analysis:

```powershell
python -m src.evaluation.downstream_paired_analysis
```

Methodology, results and limitations: `docs/experiment-log.md` (section "Análisis pareado de la evaluación downstream").

A read-only descriptive diagnosis of the SEARCH/REPLACE failures (non-applicable and applied-but-unresolved patches, special cases; verified facts vs. plausible hypotheses) is in `docs/downstream-patch-diagnostics.md` (section 17) and `results/tables/p1-diagnosis-*`:

```powershell
python -m src.evaluation.search_replace_diagnosis
```
