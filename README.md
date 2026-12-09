# FSL agreement-based assessment — prototype

A small, self-contained, end-to-end prototype of the agreement-based
assessment methodology from my M.Sc. thesis exposé ("Agreement-Based
Assessment of LLM-Generated Ontology Knowledge from External Resources",
M.Sc. Web and Data Science, Universität Koblenz). It runs with **no API
key, no paid service, no internet access, and no third-party packages** for
its core path — pure Python 3 standard library — so it's easy to run and
inspect end to end.

## What it demonstrates, mapped to the exposé

| Exposé section | What's in this prototype |
|---|---|
| 4.1–4.4 Scope: TBox + ABox, Python/Java | `resources/*.json` — 4 ABox axioms (Exceptions, Closures, StaticTyping, Generators) + 3 TBox axioms (concept relationships), per language |
| 5. Resource feasibility | 4 resource files per language: FSL (the ontology itself) + 3 external arrows (PLDB, Wikipedia, official docs, a community reference) |
| 6.3 Experiment 1 — resource agreement (RQ1) | `prototype.py::experiment1` — runs on real, hand-curated/cited data, not simulation |
| 6.3 Experiment 2 — repeated-run stability (RQ2) | `prototype.py::experiment2` |
| 6.3 Experiment 3 — configuration effects (RQ3) | `prototype.py::experiment3` — grounded vs. ungrounded extraction |
| 6.3 Experiment 4 — cross-model agreement & cost (RQ4) | `prototype.py::experiment4` — frontier/mid/budget model comparison |
| 6.4 Evaluation measures | `metrics.py` — real implementations of percent agreement, Cohen's kappa, Krippendorff's alpha (nominal, missing-data-aware) |
| 3.4 Evidence-level vs. assessment-level agreement | Discussed directly in `results/summary_report.md`'s StaticTyping finding |
| Missing evidence ≠ challenge | `None` vs. `"insufficient"` are kept as distinct values throughout — see `metrics.py` docstrings |

## What's real and what's simulated

**Real:**
- Every resource file's verdicts are hand-curated/cited from real sources
  (PLDB, Wikipedia, official language docs, a community reference) — not
  LLM output and not placeholder text. They stand in for what a correct
  extraction *should* recover, the same role a gold-standard-adjacent spot
  check plays in the exposé's Section 6.4 manual review.
- Experiment 1 is a genuine agreement computation over those real
  positions. Its numbers (including a negative Krippendorff's alpha on the
  Python data) are a real, defensible finding about how these resources
  relate to each other on these axioms — see `results/summary_report.md`
  for the interpretation.
- There's also a real-LLM extraction path (`extractor.py`'s
  `ClaudeExtractor`, run via `run_real_experiment1.py` .. `4.py`) that
  makes actual Claude API calls rather than simulating anything. I've run
  all four of these for both Python and Java; results are in
  `results/real_experimentN_<language>_*.json`.
- All three agreement metrics (`metrics.py`) are correct, standard
  implementations, not placeholders.

**Simulated (clearly marked everywhere in the code and output):**
- `extractor.py`'s `NoisyExtractor` is a seeded noise function standing in
  for an LLM call, used by the zero-setup `prototype.py` demo path.
  It takes the curated ground truth and randomly flips it with some
  probability, so Experiments 2–4 have something to run against without
  needing an API key.
- Every result derived from it is labeled "(simulated)" in the console
  output, the JSON, and the markdown report.

## Running it

**1. Console version — zero setup, zero dependencies:**

```bash
cd fsl_thesis_prototype
python3 prototype.py
```

No `pip install` needed for this path; standard library only. Takes well
under a second and covers both languages.

**2. Browser dashboard (`app.py`):**

```bash
cd fsl_thesis_prototype
pip install -r requirements.txt
streamlit run app.py
```

This opens a local browser tab with a language selector and four tabs (one
per experiment), sliders to change the number of repeated runs, a
dataframe with color-coded support/challenge/insufficient verdicts, and the
same interpretive notes that are in `summary_report.md`. It reuses the same
`metrics.py` / `extractor.py` / `prototype.py` code — no duplicated logic.

**3. Real experiments against the live Claude API (optional):**

```bash
export ANTHROPIC_API_KEY=sk-ant-...
python3 run_real_experiment1.py --language java
python3 run_real_experiment2.py --language java --n-runs 5
python3 run_real_experiment3.py --language java
python3 run_real_experiment4.py --language java
```

Each makes genuine Claude API calls (a few cents per run on
`claude-haiku-4-5`) and writes `results/real_experimentN_<language>_*.json`.
Drop `--language java` to run against Python instead (the default).

### Getting a public link (Streamlit Community Cloud)

1. Push this repo to GitHub (already done if you're reading this on
   GitHub).
2. Go to [share.streamlit.io](https://share.streamlit.io), sign in with
   GitHub, click "New app."
3. Point it at this repo, branch `main`, main file path `app.py`.
4. Deploy — you'll get a shareable URL like `your-repo-name.streamlit.app`,
   no install needed on the viewer's side.

This repo has no secrets or API keys to configure, so deployment is just
those four steps.

## Outputs

- `results/prototype_results.json` — full machine-readable results, all four experiments, both languages
- `results/experiment1_resource_agreement.csv` — the real (non-simulated) experiment, spreadsheet-ready
- `results/summary_report.md` — the full written-up report with interpretation, including why the alpha comes out negative on the Python data and what that means
- `metrics.py` can also be run standalone (`python3 metrics.py`) for a tiny demo of the three metrics

## Languages: Python and Java are both implemented with real data

The exposé's scope is Python, Java, and JavaScript. **Python and Java are
both done** — `LANGUAGES = ["python", "java"]` in `prototype.py`, and every
axiom/resource combination for both languages is backed by real, cited
evidence (a genuine quote and a working source URL), not placeholder text.
For Java, the four resources are PLDB, Wikipedia, official Oracle Java
documentation (`docs.oracle.com` / `blogs.oracle.com/javamagazine` — these
live in the file still named `pythondocs_java.json`, since `pythondocs` is
a generic "official docs" resource slot shared across languages, not
literally Python-specific), and Baeldung.com (Java's closest community
reference, filling the "realpython"-slot role for Java).

One genuine cross-language finding came out of doing this for real: Java
has no `yield`-based generator-function syntax the way Python does, so
`abox_generators` is marked `"challenge"` in `fsl_java.json` rather than
blindly carried over as `"support"` from the Python version — a real,
citable ontology-revision point, not a toy example.

Axiom *labels* are language-parameterized too: `prototype.py` has
`axiom_labels_for(language)`, built from ABox templates like
`"{lang} supports Exceptions (ABox)"` plus the language-agnostic TBox
labels, instead of a single hardcoded Python-only dict. This matters
because the axiom text is what gets sent to the real LLM extractor —
without this, a Java evidence snippet would have been judged against the
sentence "Python supports Exceptions," which is simply wrong.

### Adding a third language (e.g. JavaScript)

1. Copy the five `resources/*_java.json` files to `*_javascript.json`,
   keeping the same `axiom_id` keys (`abox_exceptions`,
   `tbox_closures_functions`, etc.).
2. Rewrite each file's `"verdict"` and `"evidence"` fields with real,
   cited evidence for that language — this is exactly the TBox/ABox
   mapping work described in Section 4.4 of the exposé, done by hand here
   instead of by an extraction arrow.
3. Add `"javascript"` to the `LANGUAGES` list near the top of
   `prototype.py`.
4. Re-run `python3 prototype.py`. Nothing else changes — `metrics.py`,
   `extractor.py`, `axiom_labels_for()`, and the experiment/report code are
   fully language-agnostic already.

## A few known limitations, stated up front

- Seven axioms and two languages is a **toy scale**, deliberately — enough
  to demonstrate the full pipeline mechanically, not enough to draw any
  real conclusion about Python/Java language-feature support or about
  which model is "best." The real study (Section 9's work plan) needs a
  larger, more balanced axiom set before the agreement numbers mean
  anything on their own.
- The simulated extractor's noise model (a flat flip probability per model
  tier, halved under grounding) is a simplification chosen to make
  H2/H3/H4's *direction* demonstrable, not a model of how real LLM
  extraction errors are actually distributed. The real-API experiments
  (`run_real_experimentN.py`) don't have this limitation — they're genuine
  model output.
- `results/summary_report.md` flags one genuine statistical subtlety: in
  Experiment 3, extraction *accuracy* moves the way H3 predicts (grounding
  helps) on the Python data, but cross-resource *alpha* can move the other
  way on this small sample. The real Java run goes further and shows
  accuracy itself moving the *opposite* direction from H3 (ungrounded
  slightly beating grounded) — a reminder not to over-trust a single
  agreement number, or a single direction of effect, on a small axiom set.
