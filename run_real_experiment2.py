#!/usr/bin/env python3
"""
Run Experiment 2 for real -- repeated-run stability using actual Claude API
calls, not extractor.NoisyExtractor's simulated noise.

Same axiom, same resource, same evidence text, same model, called n_runs
times in a row. Any variation across those runs is the model's real
non-determinism, which is exactly what RQ2 asks about.

Requires:
  - `pip install -r requirements.txt` (brings in the `anthropic` package)
  - the ANTHROPIC_API_KEY environment variable set to a valid key

Usage:
  python3 run_real_experiment2.py                  # default: 5 runs, grounded
  python3 run_real_experiment2.py --n-runs 8
  python3 run_real_experiment2.py --no-grounding

Cost note: this makes n_runs x 7 axioms x 3 resources calls (e.g. 5 runs =
105 calls). Still only a few cents on claude-haiku-4-5, but noticeably more
than Experiment 1's single pass -- that's inherent to measuring stability.
"""
from __future__ import annotations
import argparse
import json
import os
import sys
from pathlib import Path
from datetime import datetime, timezone

from prototype import LANGUAGES, load_resources, experiment2_real

HERE = Path(__file__).resolve().parent
RESULTS_DIR = HERE / "results"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--language", default="python", choices=LANGUAGES)
    parser.add_argument("--model", default="claude-haiku-4-5")
    parser.add_argument("--n-runs", type=int, default=5)
    parser.add_argument("--no-grounding", action="store_true")
    args = parser.parse_args()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY is not set.")
        print("  Windows (cmd):  set ANTHROPIC_API_KEY=sk-ant-...")
        print("  Mac/Linux:      export ANTHROPIC_API_KEY=sk-ant-...")
        return 1

    resources = load_resources(args.language)
    grounding = not args.no_grounding

    print(f"Running real Experiment 2 for '{args.language}' "
          f"(model={args.model}, n_runs={args.n_runs}, grounding_required={grounding})...")
    print("This makes n_runs x axioms x resources real API calls -- check the cost note "
          "in this script's docstring if you raise n_runs a lot.\n")

    result = experiment2_real(resources, n_runs=args.n_runs, model_name=args.model,
                               grounding_required=grounding, language=args.language)

    print(f"Average stability across all axiom/resource pairs: {result['average_stability_pct']}%")
    print(f"Pairs with at least one flip: {result['n_axiom_resource_pairs_with_any_flip']} "
          f"of {result['n_axiom_resource_pairs_total']}")

    unstable = {k: v for k, v in result["per_axiom_resource"].items() if v["flip_count"] > 0}
    if unstable:
        print("\nUnstable axiom/resource pairs (the model didn't give the same answer every time):")
        for key, info in unstable.items():
            print(f"  - {info['axiom']} / {info['resource']}: runs={info['runs']} "
                  f"(majority: {info['majority_verdict']}, stability: "
                  f"{info['stability_pct_matching_majority']}%)")
    else:
        print("\nEvery axiom/resource pair gave the identical verdict across all runs -- "
              "perfect stability on this small sample.")

    RESULTS_DIR.mkdir(exist_ok=True)
    grounding_tag = "grounded" if grounding else "ungrounded"
    out_path = RESULTS_DIR / f"real_experiment2_{args.language}_{grounding_tag}.json"
    payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "language": args.language,
        "note": "REAL experiment: repeated real Claude API calls per axiom/resource pair. "
                "Any variation across runs is genuine model non-determinism, not simulated noise.",
        "result": result,
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nSaved: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
