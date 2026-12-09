#!/usr/bin/env python3
"""
Run Experiment 3 for real -- configuration effects (RQ3): grounded vs.
ungrounded extraction, same model, same resources, same axioms. Makes two
full real passes (grounded, then ungrounded) and reports them side by side,
instead of leaving two separate JSON files for you to compare by hand.

Requires:
  - `pip install -r requirements.txt`
  - ANTHROPIC_API_KEY environment variable set

Usage:
  python3 run_real_experiment3.py
  python3 run_real_experiment3.py --model claude-haiku-4-5
"""
from __future__ import annotations
import argparse
import json
import os
import sys
from pathlib import Path
from datetime import datetime, timezone

from prototype import LANGUAGES, load_resources, experiment3_real, EXTERNAL_RESOURCES

HERE = Path(__file__).resolve().parent
RESULTS_DIR = HERE / "results"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--language", default="python", choices=LANGUAGES)
    parser.add_argument("--model", default="claude-haiku-4-5")
    args = parser.parse_args()

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY is not set.")
        return 1

    resources = load_resources(args.language)

    print(f"Running real Experiment 3 for '{args.language}' (model={args.model})...")
    print("This makes TWO full passes (grounded + ungrounded) -- about 56 real API calls.\n")

    result = experiment3_real(resources, model_name=args.model, language=args.language)

    print("=" * 100)
    print("PER-AXIOM: grounded vs. ungrounded verdicts")
    print("=" * 100)
    for axiom_id, info in result["per_axiom"].items():
        print(f"\nAxiom: {info['axiom']}")
        for res in EXTERNAL_RESOURCES:
            g = info["grounded_verdicts"][res]
            u = info["ungrounded_verdicts"][res]
            flag = "  <-- CHANGED" if info["changed_by_grounding"][res] else ""
            print(f"  - {res:<12}: grounded={g:<13} ungrounded={u:<13}{flag}")
        gs, us = info["grounded_summary"], info["ungrounded_summary"]
        print(f"  Grounded:   {gs['n_support']} support, {gs['n_challenge']} challenge, "
              f"{gs['n_insufficient']} insufficient -- {gs['overall_agreement_pct']}% agreement")
        print(f"  Ungrounded: {us['n_support']} support, {us['n_challenge']} challenge, "
              f"{us['n_insufficient']} insufficient -- {us['overall_agreement_pct']}% agreement")

    print("\n" + "=" * 100)
    print("OVERALL")
    print("=" * 100)
    print(f"Extraction accuracy vs. curated ground truth: "
          f"grounded={result['grounded_extraction_accuracy_vs_curated']:.1%}, "
          f"ungrounded={result['ungrounded_extraction_accuracy_vs_curated']:.1%}")
    print(f"Grounding-override rate: "
          f"grounded={result['grounded_override_rate']:.1%}, "
          f"ungrounded={result['ungrounded_override_rate']:.1%}")
    print(f"Verdicts that changed when grounding was removed: "
          f"{result['n_verdicts_changed_by_grounding']} of {result['n_axiom_resource_pairs']} "
          f"({result['pct_verdicts_changed_by_grounding']}%)")
    print(f"Supplementary alpha: grounded={result['grounded_alpha_supplementary']:.3f}, "
          f"ungrounded={result['ungrounded_alpha_supplementary']:.3f}")

    RESULTS_DIR.mkdir(exist_ok=True)
    out_path = RESULTS_DIR / f"real_experiment3_{args.language}.json"
    payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "language": args.language,
        "note": "REAL experiment: grounded vs. ungrounded extraction, same model, same resources, "
                "same axioms, reported side by side in one place.",
        "result": result,
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nSaved: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
