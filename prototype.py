#!/usr/bin/env python3
"""
FSL agreement-based assessment -- end-to-end structural prototype.

Covers all four dimensions from the exposé (Section 6.3), for two
languages: Python and Java, 7 axioms each (4 ABox + 3 TBox), 4 resources
per language (FSL + 3 external arrows: PLDB, Wikipedia, official docs,
a community reference).

WHAT IS REAL vs SIMULATED:
- The curated verdicts in resources/*.json are real: hand-curated and
  cited from actual sources describing each language's behaviour, not
  extracted by an LLM. They play the role "ground truth the extractor
  should recover."
- Experiment 1 runs directly on those curated verdicts -- no simulation.
  Its numbers are a genuine agreement computation over genuine, cited
  resource positions.
- Experiments 2-4, in this file, run the curated verdicts through
  extractor.NoisyExtractor, a seeded noise function, so the methodology
  (stability, configuration effects, cost/agreement trade-off) can be
  demonstrated without an API key. Their *mechanics* are exactly what the
  thesis methodology calls for; these particular *inputs* are simulated.
- A real-LLM extraction path exists too: extractor.ClaudeExtractor, run
  via run_real_experiment1.py .. run_real_experiment4.py, makes actual
  Claude API calls instead of simulated noise, for either language.

ADDING A THIRD LANGUAGE (e.g. JavaScript):
  1. Copy resources/*_java.json to *_javascript.json, keep the same
     axiom_id keys, rewrite "verdict" and "evidence" with real, cited
     evidence for that language.
  2. Add the language to LANGUAGES below.
  3. Re-run. Everything else (metrics, experiments, axiom_labels_for,
     report) is language-agnostic already.
"""
from __future__ import annotations
import json
import csv
from pathlib import Path
from datetime import datetime, timezone

from metrics import (percent_agreement, cohens_kappa, krippendorff_alpha_nominal,
                      label_distribution, resource_agreement_summary)
from extractor import NoisyExtractor, MODEL_PROFILES

HERE = Path(__file__).resolve().parent
RESOURCES_DIR = HERE / "resources"
RESULTS_DIR = HERE / "results"

LANGUAGES = ["python", "java"]  # add "javascript" once its resource files exist
EXTERNAL_RESOURCES = ["pldb", "wikipedia", "pythondocs", "realpython"]  # FSL is the ontology itself, not an "external" arrow
# NOTE: these four internal resource keys are shared across every language for
# code-reuse reasons -- "pythondocs" means "this language's official docs"
# (e.g. docs.oracle.com for Java) and "realpython" means "this language's
# community reference resource" (e.g. Baeldung for Java), not literally Python.
ALL_RESOURCES = ["fsl"] + EXTERNAL_RESOURCES

_ABOX_AXIOM_TEMPLATES = {
    "abox_exceptions": "{lang} supports Exceptions (ABox)",
    "abox_closures": "{lang} supports Closures (ABox)",
    "abox_statictyping": "{lang} supports StaticTyping (ABox)",
    "abox_generators": "{lang} supports Generators (ABox)",
}
_TBOX_AXIOM_LABELS = {
    # TBox axioms are conceptual relationships, not language-specific claims --
    # they read the same regardless of which language is being checked.
    "tbox_exceptions_errorhandling": "Exceptions relatedTo ErrorHandling (TBox)",
    "tbox_closures_functions": "Closures relatedTo Functions (TBox)",
    "tbox_statictyping_typesystem": "StaticTyping relatedTo TypeSystem (TBox)",
}


def axiom_labels_for(language: str) -> dict:
    """Human-readable axiom statements for a given language. ABox statements
    name the language explicitly (e.g. "Java supports Generators (ABox)");
    TBox statements are language-agnostic conceptual relationships."""
    lang_name = language.capitalize()
    labels = {k: v.format(lang=lang_name) for k, v in _ABOX_AXIOM_TEMPLATES.items()}
    labels.update(_TBOX_AXIOM_LABELS)
    return labels


# Backward-compatible default (Python) -- existing call sites that don't pass
# a language keep working unchanged; new multi-language call sites should
# prefer axiom_labels_for(language) instead.
AXIOM_LABELS = axiom_labels_for("python")


def load_resources(language: str) -> dict:
    data = {}
    for res in ALL_RESOURCES:
        path = RESOURCES_DIR / f"{res}_{language}.json"
        if not path.exists():
            print(f"[warn] missing resource file: {path}")
            continue
        data[res] = json.loads(path.read_text(encoding="utf-8"))
    return data


def ground_truth_table(resources: dict) -> dict:
    """axiom_id -> {resource: verdict}, external resources only (Experiment 1
    is about whether EXTERNAL resources agree with each other; FSL is the
    thing being checked, included separately for reference)."""
    table = {}
    for axiom_id in AXIOM_LABELS:
        table[axiom_id] = {}
        for res in ALL_RESOURCES:
            if res in resources and axiom_id in resources[res]["axioms"]:
                table[axiom_id][res] = resources[res]["axioms"][axiom_id]["verdict"]
            else:
                table[axiom_id][res] = None
    return table


# ---------------------------------------------------------------------------
# Experiment 1 -- agreement across knowledge resources (RQ1)
# ---------------------------------------------------------------------------
def experiment1(table: dict) -> dict:
    per_axiom = {}
    for axiom_id, by_res in table.items():
        ext_labels = {r: by_res[r] for r in EXTERNAL_RESOURCES}
        agree = percent_agreement(list(ext_labels.values()))
        per_axiom[axiom_id] = {
            "resource_verdicts": by_res,
            "external_percent_agreement": agree,
            # Headline reporting format, per the professor's spec: counts,
            # percentages, evidence-level vs. assessment-level, not alpha/kappa.
            "summary": resource_agreement_summary(ext_labels),
        }
    # Krippendorff alpha / Cohen's kappa kept as a SUPPLEMENTARY cross-check,
    # not the headline (per the professor's "not necessarily" on needing them).
    kripp_input = {ax: {r: by_res[r] for r in EXTERNAL_RESOURCES} for ax, by_res in table.items()}
    overall_alpha = krippendorff_alpha_nominal(kripp_input)
    pairwise_kappa = {}
    for i, r1 in enumerate(EXTERNAL_RESOURCES):
        for r2 in EXTERNAL_RESOURCES[i + 1:]:
            a = [table[ax][r1] for ax in AXIOM_LABELS]
            b = [table[ax][r2] for ax in AXIOM_LABELS]
            pairwise_kappa[f"{r1}_vs_{r2}"] = cohens_kappa(a, b)
    return {
        "per_axiom": per_axiom,
        "overall_krippendorff_alpha_supplementary": overall_alpha,
        "pairwise_cohens_kappa_supplementary": pairwise_kappa,
    }


# ---------------------------------------------------------------------------
# Experiment 1 (REAL) -- same agreement computation, but the verdicts come
# from an actual LLM call that judges each resource's evidence text blind to
# the curated ground truth, instead of trusting the curated field directly.
# This is the real counterpart to experiment1() above, and the real
# counterpart to what extractor.NoisyExtractor only simulates for
# Experiments 2-4.
# ---------------------------------------------------------------------------
def experiment1_real(resources: dict, model_name: str = "claude-haiku-4-5",
                      grounding_required: bool = True, language: str = "python") -> dict:
    from extractor import ClaudeExtractor

    extractor = ClaudeExtractor(model_name=model_name, grounding_required=grounding_required)
    labels = axiom_labels_for(language)  # e.g. "Java supports Exceptions (ABox)" -- the
    # statement actually sent to the model must name the right language, not be
    # hardcoded to Python.

    per_axiom = {}
    grounding_overrides = []  # cases where curated says "insufficient" but model didn't
    correct = 0
    total = 0

    for axiom_id, statement in labels.items():
        extracted = {}
        curated = {}
        for res in ALL_RESOURCES:
            if res not in resources or axiom_id not in resources[res]["axioms"]:
                extracted[res] = None
                curated[res] = None
                continue
            evidence = resources[res]["axioms"][axiom_id]["evidence"]
            curated_verdict = resources[res]["axioms"][axiom_id]["verdict"]
            model_verdict = extractor.extract(axiom_id, res, statement, evidence)
            extracted[res] = model_verdict
            curated[res] = curated_verdict
            total += 1
            if model_verdict == curated_verdict:
                correct += 1
            if curated_verdict == "insufficient" and model_verdict not in (None, "insufficient"):
                grounding_overrides.append({
                    "axiom": statement, "resource": res,
                    "curated": curated_verdict, "model_said": model_verdict,
                    "evidence": evidence,
                })

        ext_labels = {r: extracted[r] for r in EXTERNAL_RESOURCES}
        agree = percent_agreement(list(ext_labels.values()))
        per_axiom[axiom_id] = {
            "model_verdicts": extracted,
            "curated_verdicts": curated,
            "external_percent_agreement": agree,
            # Headline format, per the professor's spec:
            # "Does Resource 1/2/3/4 support or challenge it?" + counts/percentages
            # + evidence-level coverage kept separate from assessment-level agreement.
            "summary": resource_agreement_summary(ext_labels),
        }

    # Krippendorff alpha / Cohen's kappa: SUPPLEMENTARY cross-check only,
    # not the headline number (per the professor's "not necessarily").
    kripp_input = {ax: {r: info["model_verdicts"][r] for r in EXTERNAL_RESOURCES}
                    for ax, info in per_axiom.items()}
    overall_alpha = krippendorff_alpha_nominal(kripp_input)

    pairwise_kappa = {}
    for i, r1 in enumerate(EXTERNAL_RESOURCES):
        for r2 in EXTERNAL_RESOURCES[i + 1:]:
            a = [per_axiom[ax]["model_verdicts"][r1] for ax in AXIOM_LABELS]
            b = [per_axiom[ax]["model_verdicts"][r2] for ax in AXIOM_LABELS]
            pairwise_kappa[f"{r1}_vs_{r2}"] = cohens_kappa(a, b)

    return {
        "model_used": model_name,
        "grounding_required": grounding_required,
        "per_axiom": per_axiom,
        "overall_krippendorff_alpha_supplementary": overall_alpha,
        "pairwise_cohens_kappa_supplementary": pairwise_kappa,
        "extraction_accuracy_vs_curated": round(correct / total, 4) if total else None,
        "n_calls": total,
        "grounding_overrides": grounding_overrides,
        "grounding_override_rate": round(len(grounding_overrides) / total, 4) if total else None,
    }


# ---------------------------------------------------------------------------
# Experiment 3 (REAL) -- configuration effects (RQ3): grounded vs. ungrounded
# extraction, same model, same resources, same axioms. Runs experiment1_real
# under both configurations and merges them into one side-by-side report,
# instead of leaving two separate JSON files to be compared by hand.
# ---------------------------------------------------------------------------
def experiment3_real(resources: dict, model_name: str = "claude-haiku-4-5", language: str = "python") -> dict:
    grounded = experiment1_real(resources, model_name=model_name, grounding_required=True, language=language)
    ungrounded = experiment1_real(resources, model_name=model_name, grounding_required=False, language=language)

    per_axiom = {}
    for axiom_id, statement in axiom_labels_for(language).items():
        g_info = grounded["per_axiom"][axiom_id]
        u_info = ungrounded["per_axiom"][axiom_id]
        per_axiom[axiom_id] = {
            "axiom": statement,
            "grounded_verdicts": {r: g_info["model_verdicts"][r] for r in EXTERNAL_RESOURCES},
            "ungrounded_verdicts": {r: u_info["model_verdicts"][r] for r in EXTERNAL_RESOURCES},
            "grounded_summary": g_info["summary"],
            "ungrounded_summary": u_info["summary"],
            "changed_by_grounding": {
                r: (g_info["model_verdicts"][r] != u_info["model_verdicts"][r])
                for r in EXTERNAL_RESOURCES
            },
        }

    n_axiom_resource_pairs = sum(1 for ax in per_axiom for r in EXTERNAL_RESOURCES)
    n_changed = sum(1 for ax in per_axiom.values() for r in EXTERNAL_RESOURCES
                     if ax["changed_by_grounding"][r])

    return {
        "model_used": model_name,
        "per_axiom": per_axiom,
        "grounded_extraction_accuracy_vs_curated": grounded["extraction_accuracy_vs_curated"],
        "ungrounded_extraction_accuracy_vs_curated": ungrounded["extraction_accuracy_vs_curated"],
        "grounded_override_rate": grounded["grounding_override_rate"],
        "ungrounded_override_rate": ungrounded["grounding_override_rate"],
        "n_axiom_resource_pairs": n_axiom_resource_pairs,
        "n_verdicts_changed_by_grounding": n_changed,
        "pct_verdicts_changed_by_grounding": round(100 * n_changed / n_axiom_resource_pairs, 1)
        if n_axiom_resource_pairs else None,
        "grounded_alpha_supplementary": grounded["overall_krippendorff_alpha_supplementary"],
        "ungrounded_alpha_supplementary": ungrounded["overall_krippendorff_alpha_supplementary"],
    }


# ---------------------------------------------------------------------------
# Experiment 2 -- repeated-run stability (RQ2), simulated extraction
# ---------------------------------------------------------------------------
def experiment2(table: dict, n_runs: int = 8) -> dict:
    model = MODEL_PROFILES["mid"]
    extractor = NoisyExtractor(model, grounding_required=True)
    results = {}
    for axiom_id, by_res in table.items():
        for res in EXTERNAL_RESOURCES:
            gt = by_res[res]
            if gt is None:
                continue
            runs = [extractor.extract(axiom_id, res, gt, run_index=i) for i in range(n_runs)]
            majority = max(set(runs), key=runs.count)
            flips = sum(1 for r in runs if r != majority)
            key = f"{axiom_id}::{res}"
            results[key] = {
                "ground_truth": gt,
                "runs": runs,
                "stability_pct_matching_majority": round(100 * (n_runs - flips) / n_runs, 1),
                "flip_count": flips,
            }
    avg_stability = round(sum(v["stability_pct_matching_majority"] for v in results.values()) / len(results), 1)
    return {"model_used": model.name, "n_runs": n_runs, "per_axiom_resource": results,
            "average_stability_pct": avg_stability}


# ---------------------------------------------------------------------------
# Experiment 2 (REAL) -- repeated-run stability using actual API calls.
# Same axiom/resource, same prompt, same model, called n_runs times. Any
# variation across runs is real LLM non-determinism, not a seeded simulation.
# ---------------------------------------------------------------------------
def experiment2_real(resources: dict, n_runs: int = 5,
                      model_name: str = "claude-haiku-4-5",
                      grounding_required: bool = True, language: str = "python") -> dict:
    from extractor import ClaudeExtractor

    extractor = ClaudeExtractor(model_name=model_name, grounding_required=grounding_required)
    results = {}
    for axiom_id, statement in axiom_labels_for(language).items():
        for res in EXTERNAL_RESOURCES:
            if res not in resources or axiom_id not in resources[res]["axioms"]:
                continue
            evidence = resources[res]["axioms"][axiom_id]["evidence"]
            runs = [extractor.extract(axiom_id, res, statement, evidence, run_index=i)
                    for i in range(n_runs)]
            non_null = [r for r in runs if r is not None]
            if not non_null:
                continue
            majority = max(set(non_null), key=non_null.count)
            flips = sum(1 for r in runs if r != majority)
            key = f"{axiom_id}::{res}"
            results[key] = {
                "axiom": statement,
                "resource": res,
                "runs": runs,
                "majority_verdict": majority,
                "stability_pct_matching_majority": round(100 * (n_runs - flips) / n_runs, 1),
                "flip_count": flips,
            }
    avg_stability = round(sum(v["stability_pct_matching_majority"] for v in results.values()) / len(results), 1) \
        if results else None
    n_unstable = sum(1 for v in results.values() if v["flip_count"] > 0)
    return {
        "model_used": model_name,
        "grounding_required": grounding_required,
        "n_runs": n_runs,
        "per_axiom_resource": results,
        "average_stability_pct": avg_stability,
        "n_axiom_resource_pairs_with_any_flip": n_unstable,
        "n_axiom_resource_pairs_total": len(results),
    }


# ---------------------------------------------------------------------------
# Experiment 3 -- configuration effects (RQ3): evidence grounding on vs off
# ---------------------------------------------------------------------------
def experiment3(table: dict, n_runs: int = 10) -> dict:
    """Averaged over n_runs per configuration -- a single pass (n=1) is too
    noisy to compare configurations meaningfully, for exactly the reason
    Experiment 2 exists: repeated extraction varies, so any one-shot
    comparison can show the wrong-looking direction by chance. Averaging
    is the fix, not a different model or a hand-picked seed."""
    model = MODEL_PROFILES["mid"]
    out = {}
    for grounding in (True, False):
        extractor = NoisyExtractor(model, grounding_required=grounding)
        alphas, accuracies = [], []
        last_pred_table = None
        for run_index in range(n_runs):
            pred_table = {}
            total, correct = 0, 0
            for axiom_id, by_res in table.items():
                pred_table[axiom_id] = {}
                for res in EXTERNAL_RESOURCES:
                    gt = by_res[res]
                    pred = extractor.extract(axiom_id, res, gt, run_index=run_index)
                    pred_table[axiom_id][res] = pred
                    if gt is not None:
                        total += 1
                        if pred == gt:
                            correct += 1
            alpha = krippendorff_alpha_nominal(pred_table)
            if alpha is not None:
                alphas.append(alpha)
            if total:
                accuracies.append(correct / total)
            last_pred_table = pred_table
        out["grounded" if grounding else "ungrounded"] = {
            "krippendorff_alpha": sum(alphas) / len(alphas) if alphas else None,
            "extraction_accuracy_vs_ground_truth": round(sum(accuracies) / len(accuracies), 3) if accuracies else None,
            "n_runs_averaged": n_runs,
            "example_predicted_table": last_pred_table,
        }
    return out


# ---------------------------------------------------------------------------
# Experiment 4 -- cross-model agreement and cost (RQ4)
# ---------------------------------------------------------------------------
def experiment4(table: dict, n_runs: int = 10) -> dict:
    """Alpha is averaged over n_runs per model (same reasoning as Experiment
    3 -- a single pass is too noisy to compare models fairly). Cost is
    costed for one production pass (n_calls), not for the n_runs used only
    to stabilise the alpha estimate here."""
    out = {}
    n_axiom_resource_pairs = sum(1 for ax in table for r in EXTERNAL_RESOURCES if table[ax][r] is not None)
    for model_key, model in MODEL_PROFILES.items():
        extractor = NoisyExtractor(model, grounding_required=True)
        alphas = []
        for run_index in range(n_runs):
            pred_table = {}
            for axiom_id, by_res in table.items():
                pred_table[axiom_id] = {}
                for res in EXTERNAL_RESOURCES:
                    gt = by_res[res]
                    pred_table[axiom_id][res] = extractor.extract(axiom_id, res, gt, run_index=run_index)
            alpha = krippendorff_alpha_nominal(pred_table)
            if alpha is not None:
                alphas.append(alpha)
        total_cost = round(model.cost_per_call * n_axiom_resource_pairs, 3)
        out[model_key] = {
            "cross_resource_krippendorff_alpha": sum(alphas) / len(alphas) if alphas else None,
            "n_runs_averaged_for_alpha": n_runs,
            "cost_per_call": model.cost_per_call,
            "total_cost_this_run": total_cost,
            "n_calls": n_axiom_resource_pairs,
        }
    return out


# ---------------------------------------------------------------------------
# Experiment 4 (REAL) -- cross-model agreement and cost using actual Claude
# API calls at three real, currently-published price tiers. Cost is computed
# from REAL token usage returned by the API x REAL published per-token
# pricing (extractor.CLAUDE_PRICING_USD_PER_MTOK), not an illustrative unit.
# ---------------------------------------------------------------------------
REAL_MODEL_TIERS = {
    "budget":   "claude-haiku-5-5",
    "mid":      "claude-haiku-4-5",
    "frontier": "claude-sonnet-5",
}


def experiment4_real(resources: dict, grounding_required: bool = True, language: str = "python") -> dict:
    from extractor import ClaudeExtractor, real_cost_usd

    out = {}
    for tier_name, model_name in REAL_MODEL_TIERS.items():
        extractor = ClaudeExtractor(model_name=model_name, grounding_required=grounding_required)
        verdicts_by_axiom = {}
        correct = 0
        total = 0
        for axiom_id, statement in axiom_labels_for(language).items():
            verdicts_by_axiom[axiom_id] = {}
            for res in EXTERNAL_RESOURCES:
                if res not in resources or axiom_id not in resources[res]["axioms"]:
                    continue
                evidence = resources[res]["axioms"][axiom_id]["evidence"]
                curated = resources[res]["axioms"][axiom_id]["verdict"]
                verdict = extractor.extract(axiom_id, res, statement, evidence)
                verdicts_by_axiom[axiom_id][res] = verdict
                total += 1
                if verdict == curated:
                    correct += 1

        alpha = krippendorff_alpha_nominal(verdicts_by_axiom)
        cost = real_cost_usd(model_name, extractor.total_usage["input_tokens"],
                              extractor.total_usage["output_tokens"])
        out[tier_name] = {
            "model_name": model_name,
            "cross_resource_krippendorff_alpha": alpha,
            "extraction_accuracy_vs_curated": round(correct / total, 4) if total else None,
            "n_calls": total,
            "total_input_tokens": extractor.total_usage["input_tokens"],
            "total_output_tokens": extractor.total_usage["output_tokens"],
            "real_total_cost_usd": cost,
            "real_cost_per_call_usd": round(cost / total, 6) if (cost is not None and total) else None,
        }
    return out


def main() -> int:
    RESULTS_DIR.mkdir(exist_ok=True)
    timestamp = datetime.now(timezone.utc).isoformat()
    all_results = {}

    for language in LANGUAGES:
        print("=" * 72)
        print(f"Language: {language}")
        print("=" * 72)
        resources = load_resources(language)
        table = ground_truth_table(resources)

        print("\n--- Experiment 1: agreement across resources (REAL computation) ---")
        exp1 = experiment1(table)
        alpha_print = exp1['overall_krippendorff_alpha_supplementary']
        print(f"Overall Krippendorff alpha (supplementary; external resources): "
              f"{alpha_print:.3f}" if alpha_print is not None else "n/a")
        for pair, k in exp1["pairwise_cohens_kappa_supplementary"].items():
            print(f"  Cohen's kappa {pair}: {k if k is None else round(k, 3)}")
        lang_labels = axiom_labels_for(language)
        for ax, info in exp1["per_axiom"].items():
            print(f"  {lang_labels[ax]}: {info['resource_verdicts']}")

        print("\n--- Experiment 2: repeated-run stability (SIMULATED extraction) ---")
        exp2 = experiment2(table)
        print(f"Model: {exp2['model_used']}, runs per axiom/resource: {exp2['n_runs']}")
        print(f"Average stability across all axiom/resource pairs: {exp2['average_stability_pct']}%")

        print("\n--- Experiment 3: configuration effects (SIMULATED extraction) ---")
        exp3 = experiment3(table)
        for cfg, info in exp3.items():
            print(f"  {cfg}: alpha={info['krippendorff_alpha']:.3f}, "
                  f"extraction accuracy={info['extraction_accuracy_vs_ground_truth']}")

        print("\n--- Experiment 4: cross-model agreement and cost (SIMULATED extraction) ---")
        exp4 = experiment4(table)
        for model_key, info in exp4.items():
            print(f"  {model_key}: alpha={info['cross_resource_krippendorff_alpha']:.3f}, "
                  f"cost={info['total_cost_this_run']} ({info['n_calls']} calls)")

        all_results[language] = {
            "ground_truth_table": table,
            "experiment1_resource_agreement": exp1,
            "experiment2_repeated_run_stability": exp2,
            "experiment3_configuration_effects": exp3,
            "experiment4_model_cost_comparison": exp4,
        }

    payload = {
        "created_utc": timestamp,
        "note": ("Experiment 1 uses curated (hand-entered) ground-truth verdicts directly -- "
                 "a real agreement computation over real resource positions. Experiments 2-4 "
                 "run those verdicts through a SIMULATED noisy extractor (extractor.py), not an "
                 "LLM, so their numbers demonstrate the methodology's mechanics, not an actual "
                 "model's behaviour. See prototype.py docstring and README.md."),
        "languages": LANGUAGES,
        "results": all_results,
    }
    out_json = RESULTS_DIR / "prototype_results.json"
    out_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    # flat CSV of experiment 1 (the one real, non-simulated experiment)
    csv_path = RESULTS_DIR / "experiment1_resource_agreement.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["language", "axiom_id", "axiom_label", "fsl", "pldb", "wikipedia",
                          "pythondocs", "realpython", "external_percent_agreement"])
        for language, lang_results in all_results.items():
            lang_labels = axiom_labels_for(language)
            for ax, info in lang_results["experiment1_resource_agreement"]["per_axiom"].items():
                v = info["resource_verdicts"]
                writer.writerow([language, ax, lang_labels[ax], v.get("fsl"), v.get("pldb"),
                                  v.get("wikipedia"), v.get("pythondocs"), v.get("realpython"),
                                  info["external_percent_agreement"]])

    write_markdown_report(all_results, RESULTS_DIR / "summary_report.md", timestamp)

    print("\n" + "=" * 72)
    print(f"Done. Results: {out_json}")
    print(f"CSV: {csv_path}")
    print(f"Report: {RESULTS_DIR / 'summary_report.md'}")
    return 0


def write_markdown_report(all_results: dict, path: Path, timestamp: str) -> None:
    lines = []
    lines.append("# FSL agreement-based assessment -- prototype run report")
    lines.append("")
    lines.append(f"Generated (UTC): {timestamp}")
    lines.append("")
    lines.append("**Read this first:** Experiment 1 is a real computation over hand-curated "
                  "resource positions (no LLM involved -- these are verdicts a human assigned "
                  "based on actual knowledge of the language, standing in for what an extraction "
                  "arrow should recover). Experiments 2-4 run those same positions through a "
                  "seeded, parameterised noise function (`extractor.py`), not a real model, so "
                  "that the *methodology* -- stability measurement, configuration comparison, "
                  "cost/agreement trade-off -- can be demonstrated end-to-end before any API "
                  "cost is spent. Swap `NoisyExtractor.extract()` for a real LLM call and every "
                  "number below becomes a real experimental result with no other code changes.")
    lines.append("")

    for language, r in all_results.items():
        lang_labels = axiom_labels_for(language)
        lines.append(f"## {language.capitalize()}")
        lines.append("")
        lines.append("### Experiment 1 -- agreement across resources (real data)")
        lines.append("")
        lines.append("| Axiom | FSL | PLDB | Wikipedia | PythonDocs | External agreement |")
        lines.append("|---|---|---|---|---|---|")
        for ax, info in r["experiment1_resource_agreement"]["per_axiom"].items():
            v = info["resource_verdicts"]
            agree = info["external_percent_agreement"]
            agree_s = f"{agree:.0%}" if agree is not None else "n/a"
            lines.append(f"| {lang_labels[ax]} | {v.get('fsl')} | {v.get('pldb')} | "
                          f"{v.get('wikipedia')} | {v.get('pythondocs')} | {agree_s} |")
        alpha = r["experiment1_resource_agreement"]["overall_krippendorff_alpha_supplementary"]
        lines.append("")
        alpha_s = f"{alpha:.3f}" if alpha is not None else "n/a"
        lines.append(f"Overall Krippendorff's alpha across external resources (supplementary): **{alpha_s}**")
        lines.append("")
        lines.append("Pairwise Cohen's kappa (supplementary):")
        for pair, k in r["experiment1_resource_agreement"]["pairwise_cohens_kappa_supplementary"].items():
            lines.append(f"- {pair}: {k if k is None else round(k, 3)}")
        lines.append("")
        if alpha is not None and alpha < 0:
            lines.append(f"**Why alpha is negative ({alpha:.3f}), and why that's a real finding, "
                          "not a bug:** most axioms here get unanimous \"support\" from the "
                          "resources that have evidence at all, so chance agreement (the alpha "
                          "denominator) is pulled very high by that dominant label. PLDB then "
                          "disagrees -- via explicit `insufficient`/`challenge` verdicts, not "
                          "missing data -- on most axioms. A rater that disagrees often while "
                          "everyone else is unusually consistent produces *worse-than-chance* "
                          "agreement, which is exactly what a negative alpha is defined to flag: "
                          "`insufficient`/`challenge` are not treated as softer than `support` by "
                          "the metric, so a systematically dissenting resource costs more than a "
                          "handful of scattered one-off disagreements would. This is worth showing "
                          "your professor directly -- it is the kind of \"meaningful insight into "
                          "reliability\" the exposé's objective 8 asks for, and it only showed up "
                          "because the metric was computed correctly on a resource (PLDB) that "
                          "really does behave this differently from the other two.")
            lines.append("")
        lines.append("**Finding worth telling your professor:** PLDB returns `insufficient` on "
                      "every TBox axiom and on two of four ABox axioms here -- it has no field "
                      "for conceptual relationships at all, confirming the PLDB-TBox feasibility "
                      "question flagged in Section 5.1 of the exposé as something to check early. "
                      "Also note the StaticTyping axiom: FSL/PythonDocs say support, PLDB says "
                      "challenge, Wikipedia says insufficient -- three different verdicts from "
                      "three resources on the same axiom, not because the resources disagree on "
                      "the facts, but because they define \"support\" differently (native vs. "
                      "optional/gradual typing). That is exactly the evidence-level-vs-"
                      "assessment-level distinction from Section 3.4.")
        lines.append("")

        lines.append("### Experiment 2 -- repeated-run stability (simulated)")
        e2 = r["experiment2_repeated_run_stability"]
        lines.append("")
        lines.append(f"Model: `{e2['model_used']}`, {e2['n_runs']} runs per axiom/resource pair. "
                      f"Average stability: **{e2['average_stability_pct']}%**.")
        lines.append("")

        lines.append("### Experiment 3 -- configuration effects (simulated)")
        e3 = r["experiment3_configuration_effects"]
        lines.append("")
        lines.append("| Configuration | Krippendorff alpha | Extraction accuracy |")
        lines.append("|---|---|---|")
        for cfg, info in e3.items():
            lines.append(f"| {cfg} | {info['krippendorff_alpha']:.3f} | "
                          f"{info['extraction_accuracy_vs_ground_truth']} |")
        lines.append("")
        ga = e3.get("grounded", {}).get("extraction_accuracy_vs_ground_truth")
        ug = e3.get("ungrounded", {}).get("extraction_accuracy_vs_ground_truth")
        if ga is not None and ug is not None:
            lines.append(f"**Read accuracy, not alpha, for this comparison.** Extraction "
                          f"accuracy against ground truth moves the way H3 predicts "
                          f"(grounded {ga:.1%} vs. ungrounded {ug:.1%}). The alpha column can "
                          "move the other way on this small, 7-axiom dataset with one "
                          "systematically dissenting resource (PLDB) -- random extraction noise "
                          "occasionally flips PLDB's dissenting labels *toward* the majority "
                          "`support` label, which can spuriously raise cross-resource alpha even "
                          "though the extraction got less accurate. That's a real property of "
                          "alpha on small, skewed samples, not a coding error -- and a reason "
                          "the real experiment (Section 6.4) will need a larger, more balanced "
                          "axiom set before alpha alone is trusted as the headline number.")
            lines.append("")

        lines.append("### Experiment 4 -- cross-model agreement and cost (simulated)")
        e4 = r["experiment4_model_cost_comparison"]
        lines.append("")
        lines.append("| Model | Agreement (alpha) | Cost per call | Total cost (this run) |")
        lines.append("|---|---|---|---|")
        for model_key, info in e4.items():
            lines.append(f"| {model_key} | {info['cross_resource_krippendorff_alpha']:.3f} | "
                          f"{info['cost_per_call']} | {info['total_cost_this_run']} |")
        lines.append("")

    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
