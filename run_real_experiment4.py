#!/usr/bin/env python3
"""
Run Experiment 4 for real -- cross-model agreement AND real cost, using
three actual Claude API price tiers (budget/mid/frontier) against the same
real 4-resource evidence as Experiment 1.

Cost is computed from REAL token usage returned by the API, multiplied by
REAL, currently-published per-token pricing (see extractor.py's
CLAUDE_PRICING_USD_PER_MTOK) -- not an illustrative unit like the simulated
version in prototype.py::experiment4.

Requires:
  - `pip install -r requirements.txt`
  - ANTHROPIC_API_KEY environment variable set

Usage:
  python3 run_real_experiment4.py
  python3 run_real_experiment4.py --no-grounding
"""
from __future__ import annotations
import argparse
import json
import os
import sys
from pathlib import Path
from datetime import datetime, timezone

from prototype import LANGUAGES, load_resources, experiment4_real, REAL_MODEL_TIERS

HERE = Path(__file__).resolve().parent
RESULTS_DIR = HERE / "results"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--language", default="python", choices=LANGUAGES)
    parser.add_argument("--no-grounding", action="store_true")
    args = parser.parse_args()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY is not set.")
        return 1

    resources = load_resources(args.language)
    grounding = not args.no_grounding

    print(f"Running real Experiment 4 for '{args.language}' "
          f"(grounding_required={grounding})...")
    print(f"Models: {REAL_MODEL_TIERS}\n")

    result = experiment4_real(resources, grounding_required=grounding, language=args.language)

    print(f"{'Tier':<10} {'Model':<20} {'Alpha':>8} {'Accuracy':>10} {'Calls':>7} {'Real cost (USD)':>16}")
    print("-" * 78)
    for tier, info in result.items():
        alpha = info["cross_resource_krippendorff_alpha"]
        acc = info["extraction_accuracy_vs_curated"]
        print(f"{tier:<10} {info['model_name']:<20} "
              f"{alpha:>8.3f} {acc:>9.1%} {info['n_calls']:>7} "
              f"{info['real_total_cost_usd']:>16.6f}")

    frontier_cost = result["frontier"]["real_total_cost_usd"]
    budget_cost = result["budget"]["real_total_cost_usd"]
    if frontier_cost and budget_cost:
        print(f"\nFrontier model costs {frontier_cost / budget_cost:.1f}x the budget model "
              f"for this run ({result['frontier']['n_calls']} calls each).")

    RESULTS_DIR.mkdir(exist_ok=True)
    tag = "grounded" if grounding else "ungrounded"
    out_path = RESULTS_DIR / f"real_experiment4_{args.language}_{tag}.json"
    payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "language": args.language,
        "note": "REAL experiment: three real Claude price tiers, real token usage, real published "
                "per-token pricing. Cost figures are actual USD for this run, not illustrative units.",
        "result": result,
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nSaved: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
