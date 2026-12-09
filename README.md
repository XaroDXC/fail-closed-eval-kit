# fail-closed-eval-kit

[![CI](https://github.com/XaroDXC/fail-closed-eval-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/XaroDXC/fail-closed-eval-kit/actions/workflows/ci.yml)

Zero-dependency Python 3.11+ offline evaluation harness for structured trade-plan extraction. Compares single-model output, dual-model agreement, and fail-closed plain-code domain invariants on versioned synthetic fixtures with SHA-256 holdout verification.

- **Pain solved:** Relying on a single LLM extraction silently passes inverted stops, hallucinated decimals, and oversized risk into downstream systems, while naive dual-model voting still misses correlated errors where both models make the same mistake.
- **Outcome:** Deterministic scoring with exact numerators/denominators shows how much risk dual agreement removes, how much plain-code invariants remove, and exactly which correlated errors remain visible only through labeled holdout evaluation.

> **Honesty & provenance:** Every case in `data/dev_v1.json` and `data/holdout_v1.json` is explicitly tagged `"source": "synthetic"`. No proprietary production messages or live trading figures are included. Holdout checksums are sealed in `data/MANIFEST.sha256` and verified before scoring.

## Holdout Results (`data/holdout_v1.json`, N = 16 synthetic cases)

| Policy | Accepted | Correct Accept | False Accept | Held | Hold Breakdown |
| --- | --- | --- | --- | --- | --- |
| 1. Single model (schema only) | 15/16 (93.8%) | 6/16 (37.5%) | 9/16 (56.2%) | 1/16 (6.2%) | `schema=1` |
| 2. Dual agreement (no invariants) | 12/16 (75.0%) | 6/16 (37.5%) | 6/16 (37.5%) | 4/16 (25.0%) | `model_a_schema=1, model_disagreement=3` |
| 3. Fail-closed (dual + invariants) | 8/16 (50.0%) | 6/16 (37.5%) | 2/16 (12.5%) | 8/16 (50.0%) | `invariant=4, model_a_schema=1, model_disagreement=3` |

## What Dual Consensus Still Misses (Correlated Errors)

Two holdout cases (`holdout-15` negated note: *"Do NOT long ETHUSDT..."*, and `holdout-16` historical recap: *"Recap from last week... flat now"*) pass **both** dual-model agreement and every numeric invariant because both models misread intent the same way while producing syntactically valid numbers.

This is why dual-model agreement is a guardrail, not proof of correctness: labeled holdout evaluations and explicit intent/status classification (`active` vs. `cancelled` vs. `recap`) are still required.

## Run Locally (Zero Paid API, Zero External Dependencies)

```bash
python -B -m unittest discover -s tests -v
python -B -m eval_kit.runner
```

> **Interview note:** Pick any rule or holdout case on a call. I can extend the invariant suite, add a new failure mode, and walk through the trade-off between false-accept rate and hold rate live without AI tools.
