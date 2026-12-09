#!/usr/bin/env python3
"""
Run Experiment 1 for real -- using an actual Claude model call, not the
curated verdicts directly and not NoisyExtractor's simulated noise.

Requires:
  - `pip install -r requirements.txt` (brings in the `anthropic` package)
  - the ANTHROPIC_API_KEY environment variable set to a valid key
    (never hardcode a key into this file or any other)

Usage:
  python3 run_real_experiment1.py                      # default: grounded, claude-haiku-4-5
  python3 run_real_experiment1.py --no-grounding        # compare against ungrounded
  python3 run_real_experiment1.py --model claude-haiku-4-5

This writes results/real_experiment1_<language>.json and prints a summary,
including the grounding-override finding: cases where the resource's own
evidence said "insufficient" but the model answered support/challenge
anyway, drawing on its own background knowledge instead of staying strictly
grounded in the given evidence text.
"""
from __future__ import annotations
import argparse
import json
import os
import sys
from pathlib import Path
from datetime import datetime, timezone

from prototype import LANGUAGES, load_resources, experiment1_real, axiom_labels_for, EXTERNAL_RESOURCES

HERE = Path(__file__).resolve().parent
RESULTS_DIR = HERE / "results"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--language", default="python", choices=LANGUAGES)
    parser.add_argument("--model", default="claude-haiku-4-5")
    parser.add_argument("--no-grounding", action="store_true",
                         help="Allow the model to use outside knowledge, not just the given evidence.")
    args = parser.parse_args()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY is not set.")
        print("Set it first, e.g.:")
        print("  Windows (cmd):  set ANTHROPIC_API_KEY=sk-ant-...")
        print("  Mac/Linux:      export ANTHROPIC_API_KEY=sk-ant-...")
        return 1

    resources = load_resources(args.language)
    grounding = not args.no_grounding

    print(f"Running real Experiment 1 for '{args.language}' "
          f"(model={args.model}, grounding_required={grounding})...")
    print("This makes one API call per axiom/resource pair -- a handful of cents, a few seconds.\n")

    result = experiment1_real(resources, model_name=args.model, grounding_required=grounding,
                               language=args.language)

    lang_labels = axiom_labels_for(args.language)
    print("=" * 100)
    print("PER-AXIOM BREAKDOWN -- one LLM, four resources, same prompt/model/config")
    print("=" * 100)
    for axiom_id, info in result["per_axiom"].items():
        s = info["summary"]
        print(f"\nAxiom: {lang_labels[axiom_id]}")
        for res in EXTERNAL_RESOURCES:
            print(f"  - {res:<12}: {info['model_verdicts'][res]}")
        print(f"  -> {s['n_support']} support, {s['n_challenge']} challenge, "
              f"{s['n_insufficient']} insufficient (of {s['n_resources_total']} resources)")
        print(f"  -> Evidence coverage: {s['evidence_coverage_pct']}% of resources addressed this topic at all")
        print(f"  -> Overall agreement: {s['overall_agreement_pct']}% of resources gave the same "
              f"('{s['overall_most_common_label']}') verdict")
        if s["conflicting"]:
            print(f"  -> CONFLICT: at least one resource supports AND at least one challenges")

    print("\n" + "=" * 100)
    print("SUPPLEMENTARY (not the headline number): Krippendorff's alpha / Cohen's kappa")
    print("=" * 100)
    alpha = result['overall_krippendorff_alpha_supplementary']
    print(f"Overall Krippendorff's alpha: {alpha:.3f}" if alpha is not None else "Overall Krippendorff's alpha: n/a")
    print(f"Extraction accuracy vs. curated ground truth: {result['extraction_accuracy_vs_curated']:.1%} "
          f"({result['n_calls']} calls)")
    print(f"Grounding-override rate: {result['grounding_override_rate']:.1%} "
          f"({len(result['grounding_overrides'])} of {result['n_calls']} calls)")

    if result["grounding_overrides"]:
        print("\nGrounding overrides (curated 'insufficient', model answered anyway):")
        for ov in result["grounding_overrides"]:
            print(f"  - {ov['axiom']} / {ov['resource']}: model said '{ov['model_said']}' "
                  f"despite evidence: \"{ov['evidence']}\"")

    RESULTS_DIR.mkdir(exist_ok=True)
    grounding_tag = "grounded" if grounding else "ungrounded"
    out_path = RESULTS_DIR / f"real_experiment1_{args.language}_{grounding_tag}.json"
    payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "language": args.language,
        "note": "REAL experiment: verdicts extracted by an actual Claude API call, "
                "blind to the curated ground truth. Compare against results/prototype_results.json's "
                "experiment1 (curated-verdict version) and the simulated Experiments 2-4.",
        "result": result,
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nSaved: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
