"""
SIMULATED extraction layer.

This stands in for the LLM-based ARROW extraction step described in the
exposé. It is NOT calling any language model -- it is a seeded, parameterised
noise function over the curated ground-truth verdicts in resources/*.json,
built so that Experiments 2-4 (which need many repeated/varied extraction
"runs" to be meaningful) can be demonstrated mechanically without an API key
or any cost.

THE SWAP POINT: replace NoisyExtractor.extract() with a real call to an LLM
(prompt built from the resource's evidence snippet + the candidate axiom,
asking for support/challenge/insufficient-evidence + a cited passage) and
every experiment, metric and report in this package keeps working unchanged
-- they only consume (axiom_id, resource, verdict) triples, however those
verdicts were produced.
"""
from __future__ import annotations
import random
from dataclasses import dataclass
from typing import Optional

LABELS = ("support", "challenge", "insufficient")


@dataclass
class ModelProfile:
    name: str
    # probability the simulated extraction FLIPS the ground-truth label
    # to a different one -- stands in for a weaker/cheaper model being
    # less reliable at the extraction task
    base_noise: float
    # relative cost per extraction call (illustrative units, not real pricing)
    cost_per_call: float


MODEL_PROFILES = {
    "frontier": ModelProfile("frontier", base_noise=0.04, cost_per_call=1.00),
    "mid":      ModelProfile("mid",      base_noise=0.12, cost_per_call=0.18),
    "budget":   ModelProfile("budget",   base_noise=0.27, cost_per_call=0.03),
}


class NoisyExtractor:
    """Simulates one LLM extraction call for one (axiom, resource) pair.

    noise_rate: probability the returned verdict differs from the curated
        ground truth (i.e. a simulated extraction error).
    grounding_required: when True, noise_rate is halved -- standing in for
        H3's claim that requiring a cited source passage reduces unsupported
        assessments. This is an assumed effect size for demonstration, not a
        measured one; replace with real data once a real extractor exists.
    seed: makes a given (axiom, resource, run_index) combination reproducible.
    """

    def __init__(self, model: ModelProfile, grounding_required: bool = True):
        self.model = model
        self.grounding_required = grounding_required

    def extract(self, axiom_id: str, resource: str, ground_truth: Optional[str],
                run_index: int = 0) -> Optional[str]:
        if ground_truth is None:
            return None  # no evidence to extract from -> no call made
        noise = self.model.base_noise * (0.5 if self.grounding_required else 1.0)
        rng = random.Random(f"{axiom_id}|{resource}|{self.model.name}|{run_index}")
        if rng.random() < noise:
            # simulated extraction error: pick a different label at random
            others = [l for l in LABELS if l != ground_truth]
            return rng.choice(others)
        return ground_truth


# ---------------------------------------------------------------------------
# REAL extractor -- the swap point described above, now implemented.
# ---------------------------------------------------------------------------
class ClaudeExtractor:
    """Calls a real Anthropic Claude model to independently judge an axiom
    against one resource's evidence text.

    This is the real counterpart to NoisyExtractor: instead of randomly
    flipping a pre-curated verdict, it sends the model the resource's own
    evidence sentence plus the candidate axiom statement and asks the model
    to decide support / challenge / insufficient for itself, exactly as a
    human annotator would. The curated "ground_truth" field in resources/*.json
    is NOT shown to the model -- it is only used afterwards, by you, to sanity
    check the model's answers; the extraction itself is blind to it, the same
    way a real extraction arrow would be.

    Requires the ANTHROPIC_API_KEY environment variable to be set. Never
    hardcode a key into this file or any other -- read it from the
    environment only.
    """

    def __init__(self, model_name: str = "claude-haiku-4-5", grounding_required: bool = True):
        import os
        import anthropic

        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not set. Set it as an environment variable "
                "before running -- never hardcode it into this file."
            )
        self._client = anthropic.Anthropic(api_key=api_key)
        self.model_name = model_name
        self.grounding_required = grounding_required
        self.last_usage = {"input_tokens": 0, "output_tokens": 0}  # updated after every extract() call
        self.total_usage = {"input_tokens": 0, "output_tokens": 0}  # running total across all calls

    def extract(self, axiom_id: str, resource_name: str, axiom_statement: str,
                evidence_text: str, run_index: int = 0) -> Optional[str]:
        """Ask the real model to judge one axiom against one evidence snippet.

        axiom_statement: a human-readable statement of the axiom being
            checked, e.g. "Python supports exception handling."
        evidence_text: the resource's own evidence sentence for this axiom
            (resources/<name>.json -> axioms[axiom_id]['evidence']). The model
            sees only this text, not the curated verdict.
        Returns one of "support" / "challenge" / "insufficient", or None if
        the call fails or the model's reply can't be parsed.
        """
        grounding_clause = (
            "You must base your answer ONLY on the evidence text given below. "
            "Do not use any outside knowledge about the language, even if you "
            "personally know the answer -- judge strictly by what this evidence "
            "text says. If the evidence text does not explicitly state whether "
            "the axiom holds (for example, if it says a field is missing, is "
            "empty, or does not mention the topic at all), you MUST answer "
            "\"insufficient\", even if you believe the axiom is true from "
            "general knowledge. This is a strict grounding rule: never fill a "
            "gap in the evidence with your own knowledge."
            if self.grounding_required else
            "Use your own general knowledge about the language if the evidence "
            "text given below is not sufficient on its own."
        )
        prompt = f"""You are assessing a single ontology axiom against one knowledge resource's evidence.

Axiom being assessed: {axiom_statement}

Resource: {resource_name}
Evidence text from this resource: "{evidence_text}"

{grounding_clause}

Reply with exactly one line in this format:
VERDICT: <support|challenge|insufficient>

- "support" = the evidence text POSITIVELY CONFIRMS the axiom.
- "challenge" = the evidence text POSITIVELY CONTRADICTS or DENIES the axiom
  -- the resource actually addressed this topic and said the opposite.
- "insufficient" = the evidence text does not let you decide, for ANY reason,
  including: the resource simply does not mention this topic; the resource
  has no mechanism/field/category for expressing this kind of claim at all
  (e.g. it says "no field for this", "not structured for this kind of
  evidence", "does not encode relationships"); or the text is ambiguous.
  IMPORTANT: a resource being structurally unable to express a claim, or
  simply not discussing a topic, is NEVER the same as that resource denying
  or disagreeing with the claim -- that is "insufficient", not "challenge".
  Only use "challenge" when the resource actively states the opposite of
  the axiom.
"""
        try:
            resp = self._client.messages.create(
                model=self.model_name,
                max_tokens=500,  # headroom for models that use internal thinking tokens before the answer
                messages=[{"role": "user", "content": prompt}],
            )
            self.last_usage = {"input_tokens": resp.usage.input_tokens,
                                "output_tokens": resp.usage.output_tokens}
            self.total_usage["input_tokens"] += resp.usage.input_tokens
            self.total_usage["output_tokens"] += resp.usage.output_tokens
            # Some models (e.g. claude-haiku-5-5) may return a leading
            # ThinkingBlock before the actual text block -- find the text
            # block explicitly instead of assuming content[0] is it.
            text_block = next((b for b in resp.content if getattr(b, "type", None) == "text"), None)
            if text_block is None:
                print(f"[ClaudeExtractor] no text block in response for {axiom_id}/{resource_name} "
                      f"(got block types: {[getattr(b, 'type', '?') for b in resp.content]})")
                return None
            text = text_block.text.strip().lower()
            for label in LABELS:
                if label in text:
                    return label
            return None
        except Exception as exc:  # pragma: no cover -- network/API errors
            print(f"[ClaudeExtractor] call failed for {axiom_id}/{resource_name}: {exc}")
            return None


# ---------------------------------------------------------------------------
# Real, published per-million-token pricing (USD), as of 2026-11-09.
# Source: https://platform.claude.com/docs/about-claude/pricing
# Haiku 5.5 has a two-tier price depending on prompt length; our prompts here
# are short (well under 100,000 tokens), so the short-prompt tier applies.
# ---------------------------------------------------------------------------
CLAUDE_PRICING_USD_PER_MTOK = {
    "claude-haiku-5-5": {"input": 0.10, "output": 0.50},   # short-prompt tier
    "claude-haiku-4-5": {"input": 1.00, "output": 5.00},
    "claude-sonnet-5":  {"input": 2.00, "output": 10.00},
}


def real_cost_usd(model_name: str, input_tokens: int, output_tokens: int) -> Optional[float]:
    """Compute real USD cost from real token counts and real published pricing."""
    price = CLAUDE_PRICING_USD_PER_MTOK.get(model_name)
    if price is None:
        return None
    return round(input_tokens / 1_000_000 * price["input"] + output_tokens / 1_000_000 * price["output"], 6)
