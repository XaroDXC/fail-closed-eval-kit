"""CLI entrypoint: verifies dataset checksums and prints exact offline eval tables."""

from __future__ import annotations

from pathlib import Path

from .gate import evaluate_dual_gate
from .metrics import (
    _matches_truth,
    format_markdown_report,
    load_cases,
    score_dataset,
    verify_dataset_manifest,
)


def find_correlated_false_accepts(cases: list[dict]) -> list[str]:
    hits: list[str] = []
    for c in cases:
        dec = evaluate_dual_gate(c.get("model_a"), c.get("model_b"), enforce_invariants=True)
        if dec.action == "ACCEPT" and not _matches_truth(dec.normalized, c.get("ground_truth")):
            hits.append(str(c["id"]))
    return hits


def main() -> int:
    data_dir = Path(__file__).resolve().parent.parent / "data"
    verify_dataset_manifest(data_dir)

    print("Dataset manifest SHA-256 verification: PASS\n")
    for label, filename in (
        ("Dev Split (synthetic fixtures, rule tuning)", "dev_v1.json"),
        ("Holdout Split (synthetic fixtures, locked before invariants)", "holdout_v1.json"),
    ):
        cases = load_cases(data_dir / filename)
        metrics = score_dataset(cases)
        corr = find_correlated_false_accepts(cases)
        print(format_markdown_report(label, metrics, corr))
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
