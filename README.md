# FSL agreement-based assessment — complete structural prototype

This is a small, self-contained, end-to-end prototype of your whole thesis
methodology, built to match your exposé section by section. It runs with
**no API key, no paid service, no internet access, and no third-party
packages** — pure Python 3 standard library — so you can run it in front of
your professor right now.

## What it demonstrates, mapped to your exposé

| Exposé section | What's in this prototype |
|---|---|
| 4.1–4.4 Scope: TBox + ABox, Python | `resources/*.json` — 4 ABox axioms (Exceptions, Closures, StaticTyping, Generators) + 3 TBox axioms (concept relationships), all for Python |
| 5. Resource feasibility | 4 resource files: FSL (the ontology itself) + 3 external arrows: PLDB, Wikipedia, PythonDocs |
| 6.3 Experiment 1 — resource agreement (RQ1) | `prototype.py::experiment1` — **this one runs on real, hand-curated data, not simulation** |
| 6.3 Experiment 2 — repeated-run stability (RQ2) | `prototype.py::experiment2` |
| 6.3 Experiment 3 — configuration effects (RQ3) | `prototype.py::experiment3` — grounded vs. ungrounded extraction |
| 6.3 Experiment 4 — cross-model agreement & cost (RQ4) | `prototype.py::experiment4` — frontier/mid/budget model comparison |
| 6.4 Evaluation measures | `metrics.py` — real implementations of percent agreement, Cohen's kappa, Krippendorff's alpha (nominal, missing-data-aware) |
| 3.4 Evidence-level vs. assessment-level agreement | Discussed directly in `results/summary_report.md`'s StaticTyping finding |
| Missing evidence ≠ challenge | `None` vs. `"insufficient"` are kept as distinct values throughout — see `metrics.py` docstrings |

## What is real and what is simulated — be upfront about this with your professor

**Real:**
- The four resource files' verdicts are **hand-curated by you/a human who knows
  Python**, not LLM output. They stand in for what a correct extraction
  *should* recover — this is the same role a gold-standard-adjacent spot check
  plays in your Section 6.4 manual review, not the extraction itself.
- **Experiment 1 is a genuine agreement computation** over those real
  positions. Its numbers (including the negative Krippendorff's alpha) are a
  real, defensible finding about how these four particular resources relate
  to each other on these seven axioms — see `results/summary_report.md` for
  the interpretation.
- All three agreement metrics (`metrics.py`) are correct, standard
  implementations, not placeholders.

**Simulated (clearly marked everywhere in the code and output):**
- `extractor.py`'s `NoisyExtractor` is a seeded noise function standing in
  for an actual LLM call. It takes the curated ground truth and randomly
  flips it with some probability, so Experiments 2–4 (which need many
  extraction attempts to say anything about stability/config/cost) have
  something to run against.
- Every result derived from it is labeled "(simulated)" in the console
  output, the JSON, and the markdown report.

**The swap point:** replace `NoisyExtractor.extract()` in `extractor.py` with
a real call to an LLM (build a prompt from the resource's evidence snippet +
candidate axiom, ask for support/challenge/insufficient-evidence + a cited
passage) and every experiment, metric, and report keeps working with zero
other code changes, because they only ever consume
`(axiom_id, resource, verdict)` triples.

## Run it two ways

**1. Console version — zero setup, zero dependencies:**

```bash
cd fsl_thesis_prototype
python3 prototype.py
```

No `pip install` needed, standard library only. Takes well under a second.

**2. Browser dashboard (`app.py`) — the same thing your professor can click through, like observer-effect-llms.streamlit.app:**

```bash
cd fsl_thesis_prototype
pip install -r requirements.txt
streamlit run app.py
```

This opens a local browser tab with four tabs (one per experiment), sliders
to change the number of repeated runs, a dataframe with color-coded
support/challenge/insufficient verdicts, and the same interpretive notes
that are in `summary_report.md`. It needs `streamlit` and `pandas`
(`requirements.txt` has both) but otherwise runs exactly the same
`metrics.py` / `extractor.py` / `prototype.py` code — no duplicated logic.

### Getting a public link like observer-effect-llms.streamlit.app

Streamlit Community Cloud is free and is almost certainly how that project
is hosted. To get the same kind of shareable URL for this one:

1. Push this folder to a **public** GitHub repo (Streamlit Cloud needs to
   read it from GitHub — it won't deploy from a local folder or a zip).
2. Go to [share.streamlit.io](https://share.streamlit.io), sign in with
   GitHub, click "New app."
3. Point it at your repo, branch `main`, main file path `app.py`.
4. Deploy. You'll get a URL like `your-repo-name.streamlit.app` — share
   that with your professor directly, no install needed on his side at all.

This repo has no secrets or API keys to configure, so deployment is just
those four clicks once the code is on GitHub.

## Outputs

- `results/prototype_results.json` — full machine-readable results, all four experiments
- `results/experiment1_resource_agreement.csv` — the real (non-simulated) experiment, spreadsheet-ready
- `results/summary_report.md` — **read this one** — a written-up report with interpretation, including why the alpha comes out negative and what that means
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
citable ontology-revision point for the thesis, not a toy example.

Axiom *labels* are now language-parameterized too: `prototype.py` has
`axiom_labels_for(language)`, built from ABox templates like
`"{lang} supports Exceptions (ABox)"` plus the language-agnostic TBox
labels, instead of a single hardcoded Python-only dict. This matters
because the axiom text is what gets sent to the real LLM extractor
(`run_real_experiment1.py` etc.) — without this, a Java evidence snippet
would have been judged against the sentence "Python supports Exceptions,"
which is simply wrong.

### Adding a third language (e.g. JavaScript)

1. Copy the five `resources/*_java.json` files to `*_javascript.json`,
   keeping the same `axiom_id` keys (`abox_exceptions`,
   `tbox_closures_functions`, etc.).
2. Rewrite each file's `"verdict"` and `"evidence"` fields with real,
   cited evidence for that language — this is exactly the TBox/ABox
   mapping work described in Section 4.4 of the exposé, done by hand here
   instead of by an extraction arrow. Don't skip the real citations; that's
   what makes this data trustworthy rather than illustrative.
3. Add `"javascript"` to the `LANGUAGES` list near the top of
   `prototype.py`.
4. Re-run `python3 prototype.py`. Nothing else changes — `metrics.py`,
   `extractor.py`, `axiom_labels_for()`, and the experiment/report code are
   fully language-agnostic already.

### Running the real experiments for Java

The `run_real_experimentN.py` scripts all accept `--language java` now
(they default to `--language python`), e.g.:

```
export ANTHROPIC_API_KEY=sk-ant-...
python3 run_real_experiment1.py --language java
python3 run_real_experiment2.py --language java --n-runs 5
python3 run_real_experiment3.py --language java
python3 run_real_experiment4.py --language java
```

These make real Claude API calls (a few cents each run on
`claude-haiku-4-5`) and write `results/real_experimentN_java_*.json`.

## Extending to a real LLM extractor

1. Open `extractor.py`.
2. Replace the body of `NoisyExtractor.extract()` with a real API call:
   build a prompt from `resources/<resource>_<language>.json`'s evidence
   snippet for that axiom, send it to your chosen model, parse the response
   into one of `"support"` / `"challenge"` / `"insufficient"`, and return it
   (or `None` if the call fails/returns nothing usable).
3. You'll want to record and return the model's own stated evidence snippet
   and confidence too, per Section 6.2 of the exposé — add those as extra
   return fields and thread them through to the result JSON; the current
   code only tracks the verdict because that's all the metrics need.
4. Everything downstream (Experiments 1–4, the metrics, the report) is
   unchanged.

## A few known limitations, worth stating up front rather than having your professor find them

- Seven axioms and one language is a **toy scale**, deliberately — enough to
  demonstrate the full pipeline mechanically, not enough to draw any real
  conclusion about Python language-feature support or about which model is
  "best." The real study (Section 9's work plan) needs a larger, more
  balanced axiom set before the agreement numbers mean anything on their own.
- The simulated extractor's noise model (a flat flip probability per model
  tier, halved under grounding) is a simplification chosen to make H2/H3/H4's
  *direction* demonstrable, not a model of how real LLM extraction errors
  are actually distributed.
- `results/summary_report.md` flags one genuine statistical subtlety worth
  understanding before your meeting: in Experiment 3, extraction *accuracy*
  moves the way H3 predicts (grounding helps), but cross-resource *alpha*
  can move the other way on this small sample — the report explains why,
  and why that is itself informative about not over-trusting a single
  agreement number on a small axiom set.
