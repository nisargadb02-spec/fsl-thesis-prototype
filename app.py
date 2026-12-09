"""
Streamlit dashboard for the FSL agreement-based assessment prototype.

Same logic as prototype.py (metrics.py, extractor.py, the four experiments) --
this file only adds a browser UI on top so it can run locally with
`streamlit run app.py`, or be deployed to Streamlit Community Cloud for a
shareable link, the same way observer-effect-llms.streamlit.app works.

Nothing about the underlying computation changes: Experiment 1 is still the
real agreement computation over hand-curated resource positions; Experiments
2-4 are still clearly labelled as running on a simulated extractor.
"""
from __future__ import annotations
import json
import pandas as pd
import streamlit as st

from metrics import percent_agreement, cohens_kappa, krippendorff_alpha_nominal
from extractor import NoisyExtractor, MODEL_PROFILES
from prototype import (
    LANGUAGES, EXTERNAL_RESOURCES, ALL_RESOURCES, axiom_labels_for,
    load_resources, ground_truth_table, experiment1, experiment2,
    experiment3, experiment4,
)

st.set_page_config(page_title="FSL agreement-based assessment", layout="wide")

VERDICT_COLOR = {"support": "#1a7f37", "challenge": "#cf222e", "insufficient": "#9a6700", None: "#8c959f"}


def verdict_badge(v):
    if v is None:
        return "<span style='color:#8c959f'>(no data)</span>"
    color = VERDICT_COLOR.get(v, "#444")
    return f"<span style='color:{color}; font-weight:600'>{v}</span>"


st.title("FSL agreement-based assessment — prototype")
st.caption(
    "A small, end-to-end demonstration of the thesis methodology: agreement across "
    "resources, repeated-run stability, configuration effects, and cross-model cost "
    "comparison. Built to run with no API key and no internet dependency."
)

st.info(
    "**What's real vs. simulated** — Experiment 1 runs on hand-curated resource "
    "positions (a human's knowledge of the language standing in for correct extraction, "
    "not an LLM). Experiments 2–4 run those same positions through a seeded noise "
    "function (`extractor.py`) in place of a real LLM call, so the methodology — "
    "stability, configuration effects, cost/agreement trade-off — can be demonstrated "
    "end to end before any model API is called. Swap `NoisyExtractor.extract()` for a "
    "real LLM call and every number below becomes a real result with no other code "
    "changes.",
    icon="ℹ️",
)

language = st.selectbox("Language", LANGUAGES, format_func=str.capitalize)
resources = load_resources(language)
table = ground_truth_table(resources)
AXIOM_LABELS = axiom_labels_for(language)

tab1, tab2, tab3, tab4 = st.tabs([
    "1 · Resource agreement (real)",
    "2 · Repeated-run stability",
    "3 · Configuration effects",
    "4 · Model & cost comparison",
])

# ---------------------------------------------------------------------------
with tab1:
    st.subheader("Experiment 1 — agreement across knowledge resources (RQ1)")
    st.caption("Real computation over the curated verdicts in resources/*.json — no simulation here.")

    exp1 = experiment1(table)

    st.markdown(
        "**Headline reporting format (per supervisor spec):** counts, percentages, and "
        "evidence-level vs. assessment-level agreement — not alpha/kappa."
    )
    summary_rows = []
    for axiom_id, info in exp1["per_axiom"].items():
        s = info["summary"]
        summary_rows.append({
            "Axiom": AXIOM_LABELS[axiom_id],
            "Support": s["n_support"], "Challenge": s["n_challenge"],
            "Insufficient": s["n_insufficient"],
            "Evidence coverage": f"{s['evidence_coverage_pct']:.0f}%" if s["evidence_coverage_pct"] is not None else "n/a",
            "Overall agreement": f"{s['overall_agreement_pct']:.0f}%" if s["overall_agreement_pct"] is not None else "n/a",
            "Conflicting?": "yes" if s["conflicting"] else "no",
        })
    st.dataframe(pd.DataFrame(summary_rows), use_container_width=True, hide_index=True)

    rows = []
    for axiom_id, info in exp1["per_axiom"].items():
        v = info["resource_verdicts"]
        rows.append({
            "Axiom": AXIOM_LABELS[axiom_id],
            "FSL": v.get("fsl"),
            "PLDB": v.get("pldb"),
            "Wikipedia": v.get("wikipedia"),
            "PythonDocs": v.get("pythondocs"),
            "RealPython": v.get("realpython"),
            "External agreement": f"{info['external_percent_agreement']:.0%}"
            if info["external_percent_agreement"] is not None else "n/a",
        })
    df = pd.DataFrame(rows)

    verdict_cols = ["FSL", "PLDB", "Wikipedia", "PythonDocs", "RealPython"]

    def style_verdict(val):
        color = VERDICT_COLOR.get(val, None)
        return f"color: {color}; font-weight: 600" if color else ""

    try:
        styled = df.style.map(style_verdict, subset=verdict_cols)
    except AttributeError:
        # Older pandas (<2.1) doesn't have Styler.map yet.
        styled = df.style.applymap(style_verdict, subset=verdict_cols)
    st.dataframe(styled, use_container_width=True, hide_index=True)

    c1, c2 = st.columns(2)
    with c1:
        alpha = exp1["overall_krippendorff_alpha_supplementary"]
        st.metric("Krippendorff's alpha (supplementary)", f"{alpha:.3f}" if alpha is not None else "n/a")
    with c2:
        st.write("**Pairwise Cohen's kappa (supplementary)**")
        for pair, k in exp1["pairwise_cohens_kappa_supplementary"].items():
            st.write(f"- {pair.replace('_', ' ')}: `{k if k is None else round(k, 3)}`")

    if alpha is not None and alpha < 0:
        st.warning(
            f"Alpha is negative ({alpha:.3f}) — and that's a real finding, not a bug. Most axioms "
            "get unanimous \"support\" from the resources that have evidence at all, which pulls "
            "chance agreement very high. PLDB then disagrees on most axioms via explicit "
            "`insufficient`/`challenge` verdicts, not missing data. A systematically dissenting "
            "resource produces worse-than-chance agreement — exactly what a negative alpha is "
            "defined to flag.",
            icon="⚠️",
        )

    if language == "python":
        st.success(
            "**Resource-feasibility finding:** PLDB returns `insufficient` on every TBox axiom here — "
            "it has no field for conceptual relationships at all. This directly answers the "
            "PLDB-TBox feasibility question from the exposé's Section 5.1. Also note StaticTyping: "
            "FSL/PythonDocs say support, PLDB says challenge, Wikipedia says insufficient — three "
            "different verdicts not because the facts are disputed, but because \"support\" is defined "
            "differently (native vs. optional/gradual typing) — the evidence-level vs. assessment-level "
            "distinction from Section 3.4.",
            icon="💡",
        )
    elif language == "java":
        st.success(
            "**Cross-language ontology-revision finding:** FSL's Python-derived claim "
            "\"nativelySupports Generators\" does **not** carry over to Java unchanged — Java has no "
            "`yield`-based generator-function syntax, so `fsl_java.json` marks this axiom `challenge` "
            "rather than blindly inheriting Python's `support`, and all four external resources agree "
            "(`insufficient`, since none of them discuss generator functions for Java at all). This is "
            "exactly the kind of language-specific axiom revision the exposé's TBox/ABox mapping work "
            "(Section 4.4) anticipates — a claim that is true for one language and false for another is "
            "not a resource disagreement, it's a sign the ontology itself needs a per-language axiom. "
            "Also note: PLDB again returns `insufficient` on every TBox axiom, the same structural gap "
            "as in Python, reinforcing the PLDB-TBox feasibility finding from Section 5.1 as a "
            "resource-level limitation rather than a one-language fluke.",
            icon="💡",
        )

    with st.expander("Evidence snippets per resource"):
        for res in ALL_RESOURCES:
            if res not in resources:
                continue
            st.write(f"**{resources[res]['resource']}**")
            for axiom_id, info in resources[res]["axioms"].items():
                st.write(f"- *{AXIOM_LABELS.get(axiom_id, axiom_id)}* — {verdict_badge(info['verdict'])}: {info['evidence']}", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
with tab2:
    st.subheader("Experiment 2 — repeated-run stability (RQ2)")
    st.caption("Simulated extraction: same model, resource, query and configuration, run N times.")

    model_choice = st.selectbox("Model", list(MODEL_PROFILES.keys()), index=1, key="exp2_model")
    n_runs = st.slider("Number of repeated runs", min_value=3, max_value=20, value=8, key="exp2_runs")

    extractor = NoisyExtractor(MODEL_PROFILES[model_choice], grounding_required=True)
    rows = []
    for axiom_id, by_res in table.items():
        for res in EXTERNAL_RESOURCES:
            gt = by_res[res]
            if gt is None:
                continue
            runs = [extractor.extract(axiom_id, res, gt, run_index=i) for i in range(n_runs)]
            majority = max(set(runs), key=runs.count)
            stability = 100 * sum(1 for r in runs if r == majority) / n_runs
            rows.append({
                "Axiom": AXIOM_LABELS[axiom_id], "Resource": res, "Ground truth": gt,
                "Runs": " → ".join(runs), "Stability %": round(stability, 1),
            })
    df2 = pd.DataFrame(rows)
    st.dataframe(df2, use_container_width=True, hide_index=True)
    st.metric("Average stability across all axiom/resource pairs", f"{df2['Stability %'].mean():.1f}%")

# ---------------------------------------------------------------------------
with tab3:
    st.subheader("Experiment 3 — configuration effects (RQ3)")
    st.caption("Grounded (cited-passage-required) vs. ungrounded extraction, averaged over repeated runs.")

    n_runs3 = st.slider("Runs averaged per configuration", min_value=3, max_value=20, value=10, key="exp3_runs")
    exp3 = experiment3(table, n_runs=n_runs3)

    c1, c2 = st.columns(2)
    for col, (cfg_name, cfg_label) in zip((c1, c2), [("grounded", "Grounded"), ("ungrounded", "Ungrounded")]):
        info = exp3[cfg_name]
        with col:
            st.write(f"**{cfg_label}**")
            st.metric("Extraction accuracy vs. ground truth", f"{info['extraction_accuracy_vs_ground_truth']:.1%}")
            st.metric("Krippendorff's alpha", f"{info['krippendorff_alpha']:.3f}" if info['krippendorff_alpha'] is not None else "n/a")

    ga = exp3["grounded"]["extraction_accuracy_vs_ground_truth"]
    ug = exp3["ungrounded"]["extraction_accuracy_vs_ground_truth"]
    st.warning(
        f"Read **accuracy**, not alpha, for this comparison. Accuracy moves the way H3 predicts "
        f"(grounded {ga:.1%} vs. ungrounded {ug:.1%}). Alpha can move the other way on this small, "
        "7-axiom sample with one systematically dissenting resource — a real property of alpha on "
        "small, skewed data, not a bug, and a reason to grow the axiom set before trusting alpha alone.",
        icon="⚠️",
    )

# ---------------------------------------------------------------------------
with tab4:
    st.subheader("Experiment 4 — cross-model agreement and cost (RQ4)")
    st.caption("Three illustrative model tiers; cost figures are illustrative units, not real API pricing.")

    n_runs4 = st.slider("Runs averaged per model (for alpha stability)", min_value=3, max_value=20, value=10, key="exp4_runs")
    exp4 = experiment4(table, n_runs=n_runs4)

    rows4 = [{
        "Model": k, "Cross-resource alpha": round(v["cross_resource_krippendorff_alpha"], 3),
        "Cost per call": v["cost_per_call"], "Calls in this run": v["n_calls"],
        "Total cost (this run)": v["total_cost_this_run"],
    } for k, v in exp4.items()]
    df4 = pd.DataFrame(rows4)
    st.dataframe(df4, use_container_width=True, hide_index=True)
    st.bar_chart(df4.set_index("Model")[["Cross-resource alpha"]])

    st.caption(
        "The practical question this experiment is built to answer: is a cheaper model's agreement "
        "close enough to the frontier model's to justify its much lower cost? Swap in real per-call "
        "pricing and a real extractor to get an answer that means something."
    )

st.divider()
with st.expander("Java is done; a real model is done too -- here's how to add a third language"):
    st.markdown("""
**Java is already implemented with real, cited evidence** (not a future step):
`LANGUAGES = ["python", "java"]` in `prototype.py`, and `resources/*_java.json`
holds real quotes and source URLs from PLDB, Wikipedia, Oracle's official Java
docs, and Baeldung. See the "Java" tab/section of the results above.

**A real model is already wired in too:** `extractor.py`'s `ClaudeExtractor`
makes actual Claude API calls instead of `NoisyExtractor`'s simulated noise.
The `run_real_experiment1.py` .. `run_real_experiment4.py` scripts run it —
e.g. `python run_real_experiment1.py --language java` — and write genuine,
non-simulated results to `results/real_experimentN_<language>_*.json`.

**To add a third language (e.g. JavaScript):** copy `resources/*_java.json`
to `*_javascript.json`, rewrite the `verdict`/`evidence` fields with real,
cited evidence for that language's actual behaviour, add `"javascript"` to
`LANGUAGES` in `prototype.py`. Nothing else changes — `metrics.py`,
`extractor.py`, `axiom_labels_for()`, and this dashboard are all
language-agnostic already.
""")
