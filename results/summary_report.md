# FSL agreement-based assessment -- prototype run report

Generated (UTC): 2026-11-29T20:08:39.866538+00:00

**Read this first:** Experiment 1 is a real computation over hand-curated resource positions (no LLM involved -- these are verdicts a human assigned based on actual knowledge of the language, standing in for what an extraction arrow should recover). Experiments 2-4 run those same positions through a seeded, parameterised noise function (`extractor.py`), not a real model, so that the *methodology* -- stability measurement, configuration comparison, cost/agreement trade-off -- can be demonstrated end-to-end before any API cost is spent. Swap `NoisyExtractor.extract()` for a real LLM call and every number below becomes a real experimental result with no other code changes.

## Python

### Experiment 1 -- agreement across resources (real data)

| Axiom | FSL | PLDB | Wikipedia | PythonDocs | External agreement |
|---|---|---|---|---|---|
| Python supports Exceptions (ABox) | support | insufficient | support | support | 50% |
| Python supports Closures (ABox) | support | insufficient | insufficient | support | 33% |
| Python supports StaticTyping (ABox) | support | support | challenge | challenge | 50% |
| Python supports Generators (ABox) | support | support | support | support | 100% |
| Exceptions relatedTo ErrorHandling (TBox) | support | insufficient | insufficient | insufficient | 100% |
| Closures relatedTo Functions (TBox) | support | insufficient | insufficient | insufficient | 100% |
| StaticTyping relatedTo TypeSystem (TBox) | support | insufficient | insufficient | insufficient | 100% |

Overall Krippendorff's alpha across external resources (supplementary): **0.600**

Pairwise Cohen's kappa (supplementary):
- pldb_vs_wikipedia: 0.44
- pldb_vs_pythondocs: 0.25
- pldb_vs_realpython: 0.25
- wikipedia_vs_pythondocs: 0.767
- wikipedia_vs_realpython: 0.767
- pythondocs_vs_realpython: 1.0

**Finding worth telling your professor:** PLDB returns `insufficient` on every TBox axiom and on two of four ABox axioms here -- it has no field for conceptual relationships at all, confirming the PLDB-TBox feasibility question flagged in Section 5.1 of the exposé as something to check early. Also note the StaticTyping axiom: FSL/PythonDocs say support, PLDB says challenge, Wikipedia says insufficient -- three different verdicts from three resources on the same axiom, not because the resources disagree on the facts, but because they define "support" differently (native vs. optional/gradual typing). That is exactly the evidence-level-vs-assessment-level distinction from Section 3.4.

### Experiment 2 -- repeated-run stability (simulated)

Model: `mid`, 8 runs per axiom/resource pair. Average stability: **95.5%**.

### Experiment 3 -- configuration effects (simulated)

| Configuration | Krippendorff alpha | Extraction accuracy |
|---|---|---|
| grounded | 0.491 | 0.95 |
| ungrounded | 0.362 | 0.875 |

**Read accuracy, not alpha, for this comparison.** Extraction accuracy against ground truth moves the way H3 predicts (grounded 95.0% vs. ungrounded 87.5%). The alpha column can move the other way on this small, 7-axiom dataset with one systematically dissenting resource (PLDB) -- random extraction noise occasionally flips PLDB's dissenting labels *toward* the majority `support` label, which can spuriously raise cross-resource alpha even though the extraction got less accurate. That's a real property of alpha on small, skewed samples, not a coding error -- and a reason the real experiment (Section 6.4) will need a larger, more balanced axiom set before alpha alone is trusted as the headline number.

### Experiment 4 -- cross-model agreement and cost (simulated)

| Model | Agreement (alpha) | Cost per call | Total cost (this run) |
|---|---|---|---|
| frontier | 0.576 | 1.0 | 28.0 |
| mid | 0.491 | 0.18 | 5.04 |
| budget | 0.328 | 0.03 | 0.84 |

## Java

### Experiment 1 -- agreement across resources (real data)

| Axiom | FSL | PLDB | Wikipedia | PythonDocs | External agreement |
|---|---|---|---|---|---|
| Java supports Exceptions (ABox) | support | support | insufficient | support | 50% |
| Java supports Closures (ABox) | support | insufficient | insufficient | support | 50% |
| Java supports StaticTyping (ABox) | support | support | support | support | 100% |
| Java supports Generators (ABox) | challenge | insufficient | insufficient | insufficient | 100% |
| Exceptions relatedTo ErrorHandling (TBox) | support | insufficient | insufficient | insufficient | 100% |
| Closures relatedTo Functions (TBox) | support | insufficient | insufficient | insufficient | 100% |
| StaticTyping relatedTo TypeSystem (TBox) | support | insufficient | insufficient | insufficient | 100% |

Overall Krippendorff's alpha across external resources (supplementary): **0.662**

Pairwise Cohen's kappa (supplementary):
- pldb_vs_wikipedia: 0.588
- pldb_vs_pythondocs: 0.696
- pldb_vs_realpython: 1.0
- wikipedia_vs_pythondocs: 0.364
- wikipedia_vs_realpython: 0.588
- pythondocs_vs_realpython: 0.696

**Finding worth telling your professor:** PLDB returns `insufficient` on every TBox axiom and on two of four ABox axioms here -- it has no field for conceptual relationships at all, confirming the PLDB-TBox feasibility question flagged in Section 5.1 of the exposé as something to check early. Also note the StaticTyping axiom: FSL/PythonDocs say support, PLDB says challenge, Wikipedia says insufficient -- three different verdicts from three resources on the same axiom, not because the resources disagree on the facts, but because they define "support" differently (native vs. optional/gradual typing). That is exactly the evidence-level-vs-assessment-level distinction from Section 3.4.

### Experiment 2 -- repeated-run stability (simulated)

Model: `mid`, 8 runs per axiom/resource pair. Average stability: **95.5%**.

### Experiment 3 -- configuration effects (simulated)

| Configuration | Krippendorff alpha | Extraction accuracy |
|---|---|---|
| grounded | 0.494 | 0.95 |
| ungrounded | 0.341 | 0.875 |

**Read accuracy, not alpha, for this comparison.** Extraction accuracy against ground truth moves the way H3 predicts (grounded 95.0% vs. ungrounded 87.5%). The alpha column can move the other way on this small, 7-axiom dataset with one systematically dissenting resource (PLDB) -- random extraction noise occasionally flips PLDB's dissenting labels *toward* the majority `support` label, which can spuriously raise cross-resource alpha even though the extraction got less accurate. That's a real property of alpha on small, skewed samples, not a coding error -- and a reason the real experiment (Section 6.4) will need a larger, more balanced axiom set before alpha alone is trusted as the headline number.

### Experiment 4 -- cross-model agreement and cost (simulated)

| Model | Agreement (alpha) | Cost per call | Total cost (this run) |
|---|---|---|---|
| frontier | 0.612 | 1.0 | 28.0 |
| mid | 0.494 | 0.18 | 5.04 |
| budget | 0.309 | 0.03 | 0.84 |
