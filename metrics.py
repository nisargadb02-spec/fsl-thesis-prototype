"""
Agreement metrics for the FSL agreement-based assessment prototype.

Pure Python, no external dependencies (no numpy, no scikit-learn, no nltk)
so this runs anywhere a plain `python3 metrics.py` would. These are the
real metrics named in the exposé (Section 6.4) -- nothing here is mocked;
only the *inputs* fed to them (the extracted labels) are, in Experiments
2-4, produced by the simulated extractor in extractor.py.

Labels are one of: "support", "challenge", "insufficient", or None
(meaning: no rating / the resource gave no usable evidence at all --
different from an explicit "insufficient evidence" verdict, and both are
kept separate from "challenge" per the exposé's missing-evidence rule).
"""
from __future__ import annotations
from typing import Dict, List, Optional
from collections import Counter

LABELS = ("support", "challenge", "insufficient")


def percent_agreement(ratings: List[Optional[str]]) -> Optional[float]:
    """Simple observed agreement for one item across >=2 raters.
    Returns the fraction of rater PAIRS that agree. None values (no rating)
    are excluded from the comparison, matching the 'missing is not a vote'
    rule. Returns None if fewer than 2 non-missing ratings exist."""
    present = [r for r in ratings if r is not None]
    if len(present) < 2:
        return None
    pairs = 0
    agree = 0
    for i in range(len(present)):
        for j in range(i + 1, len(present)):
            pairs += 1
            if present[i] == present[j]:
                agree += 1
    return agree / pairs if pairs else None


def cohens_kappa(a: List[Optional[str]], b: List[Optional[str]]) -> Optional[float]:
    """Pairwise Cohen's kappa between two raters over the same ordered list
    of items. Items where either rater has no rating are dropped (kappa is
    undefined over missing data, so we report it only over the overlap and
    note the dropped count is coverage, reported separately)."""
    paired = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
    n = len(paired)
    if n == 0:
        return None
    labels = sorted(set([p[0] for p in paired] + [p[1] for p in paired]))
    po = sum(1 for x, y in paired if x == y) / n
    a_counts = Counter(p[0] for p in paired)
    b_counts = Counter(p[1] for p in paired)
    pe = sum((a_counts[l] / n) * (b_counts[l] / n) for l in labels)
    if pe == 1:
        return 1.0 if po == 1 else 0.0
    return (po - pe) / (1 - pe)


def krippendorff_alpha_nominal(data: Dict[str, Dict[str, Optional[str]]]) -> Optional[float]:
    """Krippendorff's alpha for nominal data, missing values handled natively.

    data: {item_id: {rater_id: label_or_None}}
    Units (items) with fewer than 2 non-missing ratings contribute nothing
    and are excluded, per the standard definition.
    """
    # Build, per unit, the list of non-missing labels
    unit_labels: List[List[str]] = []
    for item_id, ratings in data.items():
        present = [v for v in ratings.values() if v is not None]
        if len(present) >= 2:
            unit_labels.append(present)
    if not unit_labels:
        return None

    all_labels = sorted(set(l for unit in unit_labels for l in unit))
    if len(all_labels) < 2:
        return 1.0  # no disagreement possible: everyone who rated, agreed

    # Observed disagreement Do
    total_pairs = 0
    disagree_pairs = 0
    for unit in unit_labels:
        m = len(unit)
        for i in range(m):
            for j in range(i + 1, m):
                total_pairs += 1
                if unit[i] != unit[j]:
                    disagree_pairs += 1
    if total_pairs == 0:
        return None
    Do = disagree_pairs / total_pairs

    # Expected disagreement De: based on overall label frequency across all
    # non-missing ratings (pooled), nominal metric (delta = 0 if same, 1 if different)
    pooled = [l for unit in unit_labels for l in unit]
    N = len(pooled)
    counts = Counter(pooled)
    # Expected proportion of disagreeing pairs if labels were assigned at random
    # from the observed marginal distribution:
    De = 1 - sum((counts[l] / N) * ((counts[l] - 1) / (N - 1)) for l in counts) if N > 1 else 0
    if De == 0:
        return 1.0 if Do == 0 else 0.0
    return 1 - (Do / De)


def label_distribution(ratings: List[Optional[str]]) -> Dict[str, int]:
    counts = Counter(r for r in ratings if r is not None)
    counts["(no rating)"] = sum(1 for r in ratings if r is None)
    return dict(counts)


def resource_agreement_summary(verdicts: Dict[str, Optional[str]]) -> Dict:
    """The exact breakdown requested for Experiment 1: per axiom, how many
    of the N resources gave each verdict, whether they conflict, and
    evidence-level coverage (did the resource address the topic at all)
    kept separate from assessment-level agreement (direction, among those
    that did address it). This is deliberately NOT Krippendorff's alpha or
    Cohen's kappa -- those remain available as a supplementary cross-check,
    but the headline numbers here are plain counts and percentages, as
    requested: "3 out of 4 resources supporting" means 75% of the four
    resources gave that assessment, not that the axiom is 75% correct.

    verdicts: {resource_name: "support"|"challenge"|"insufficient"|None}
    """
    n_total = len(verdicts)
    present = {r: v for r, v in verdicts.items() if v is not None}
    n_support = sum(1 for v in present.values() if v == "support")
    n_challenge = sum(1 for v in present.values() if v == "challenge")
    n_insufficient = sum(1 for v in present.values() if v == "insufficient")
    n_no_rating = n_total - len(present)

    # Evidence-level coverage: did the resource address the topic at all?
    # ("insufficient" and missing/no-rating both count as "no usable evidence";
    # support/challenge both count as "addressed the topic".)
    n_with_evidence = n_support + n_challenge
    evidence_coverage_pct = round(100 * n_with_evidence / n_total, 1) if n_total else None

    # Assessment-level agreement: among resources that DID address the topic,
    # do they agree on the direction (support vs challenge)?
    conflicting = n_support > 0 and n_challenge > 0
    if n_with_evidence > 0:
        majority_count = max(n_support, n_challenge)
        assessment_agreement_pct = round(100 * majority_count / n_with_evidence, 1)
        majority_verdict = "support" if n_support >= n_challenge else "challenge"
    else:
        assessment_agreement_pct = None
        majority_verdict = None

    # Overall agreement across all N resources (treats "insufficient" as its
    # own category, exactly like the professor's worked example: 3 of 4 = 75%).
    overall_counts = Counter(present.values())
    if overall_counts:
        top_label, top_count = overall_counts.most_common(1)[0]
        overall_agreement_pct = round(100 * top_count / n_total, 1)
    else:
        top_label, top_count, overall_agreement_pct = None, 0, None

    return {
        "n_resources_total": n_total,
        "n_support": n_support,
        "n_challenge": n_challenge,
        "n_insufficient": n_insufficient,
        "n_no_rating": n_no_rating,
        "evidence_coverage_pct": evidence_coverage_pct,      # % of resources that addressed the topic at all
        "conflicting": conflicting,                           # True if both support AND challenge appear
        "assessment_agreement_pct": assessment_agreement_pct, # % agreement on direction, among those with evidence
        "majority_verdict_among_evidenced": majority_verdict,
        "overall_most_common_label": top_label,
        "overall_agreement_pct": overall_agreement_pct,        # % of ALL resources giving the single most common label
    }


if __name__ == "__main__":
    demo = {
        "ax1": {"wikipedia": "support", "pldb": "support", "pythondocs": "support"},
        "ax2": {"wikipedia": "insufficient", "pldb": "challenge", "pythondocs": "support"},
        "ax3": {"wikipedia": "support", "pldb": None, "pythondocs": "support"},
    }
    print("Krippendorff alpha (demo):", krippendorff_alpha_nominal(demo))
    print("Cohen kappa wikipedia vs pythondocs (demo):",
          cohens_kappa([v["wikipedia"] for v in demo.values()],
                       [v["pythondocs"] for v in demo.values()]))
