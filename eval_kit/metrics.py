"""Offline scoring and holdout integrity checks with exact numerators/denominators."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .gate import GateDecision, evaluate_candidate, evaluate_dual_gate, normalize_extraction


@dataclass(frozen=True)
class PolicyMetrics:
    name: str
    total: int
    accepted: int
    correct_accepts: int
    false_accepts: int
    holds: int
    held_bad_inputs: int
    held_good_inputs: int
    hold_reasons: dict[str, int]

    def frac(self, num: int) -> str:
        pct = (100.0 * num / self.total) if self.total else 0.0
        return f"{num}/{self.total} ({pct:.1f}%)"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_dataset_manifest(data_dir: Path, manifest_name: str = "MANIFEST.sha256") -> None:
    manifest_path = data_dir / manifest_name
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing dataset manifest: {manifest_path}")
    for line in manifest_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        expected_hash, rel_name = line.split(None, 1)
        target = data_dir / rel_name.strip()
        if not target.is_file():
            raise FileNotFoundError(f"Missing dataset file listed in manifest: {target}")
        actual = sha256_file(target)
        if actual != expected_hash:
            raise ValueError(
                f"Dataset checksum mismatch for {rel_name}: expected {expected_hash}, got {actual}"
            )


def load_cases(path: Path) -> list[dict[str, Any]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list) or not raw:
        raise ValueError(f"Expected non-empty JSON list in {path}")
    for case in raw:
        if case.get("source") not in ("synthetic", "recorded"):
            raise ValueError(f"Case {case.get('id')} missing valid provenance field 'source'")
        if case.get("split") not in ("dev", "holdout"):
            raise ValueError(f"Case {case.get('id')} missing valid 'split'")
    return raw


def _matches_truth(normalized: dict[str, Any] | None, truth: dict[str, Any] | None) -> bool:
    if normalized is None or truth is None:
        return False
    truth_norm, err = normalize_extraction(truth)
    if err or truth_norm is None:
        return False
    return normalized == truth_norm


def _score_policy(name: str, cases: list[dict[str, Any]], decisions: list[GateDecision]) -> PolicyMetrics:
    accepted = 0
    correct_accepts = 0
    false_accepts = 0
    holds = 0
    held_bad = 0
    held_good = 0
    reasons: dict[str, int] = {}

    for case, dec in zip(cases, decisions, strict=True):
        truth = case.get("ground_truth")
        if dec.action == "ACCEPT":
            accepted += 1
            if _matches_truth(dec.normalized, truth):
                correct_accepts += 1
            else:
                false_accepts += 1
        else:
            holds += 1
            bucket = dec.reason.split(":", 1)[0]
            reasons[bucket] = reasons.get(bucket, 0) + 1
            if truth is None:
                held_bad += 1
            else:
                cand_a, _ = normalize_extraction(case.get("model_a"))
                if _matches_truth(cand_a, truth):
                    held_good += 1
                else:
                    held_bad += 1

    return PolicyMetrics(
        name=name,
        total=len(cases),
        accepted=accepted,
        correct_accepts=correct_accepts,
        false_accepts=false_accepts,
        holds=holds,
        held_bad_inputs=held_bad,
        held_good_inputs=held_good,
        hold_reasons=dict(sorted(reasons.items())),
    )


def score_dataset(cases: list[dict[str, Any]]) -> list[PolicyMetrics]:
    p1 = [evaluate_candidate(c.get("model_a"), enforce_invariants=False) for c in cases]
    p2 = [evaluate_dual_gate(c.get("model_a"), c.get("model_b"), enforce_invariants=False) for c in cases]
    p3 = [evaluate_dual_gate(c.get("model_a"), c.get("model_b"), enforce_invariants=True) for c in cases]
    return [
        _score_policy("1. Single model (schema only)", cases, p1),
        _score_policy("2. Dual agreement (no invariants)", cases, p2),
        _score_policy("3. Fail-closed (dual + invariants)", cases, p3),
    ]


def format_markdown_report(split_label: str, metrics: list[PolicyMetrics], correlated_ids: list[str]) -> str:
    lines = [
        f"## {split_label}",
        "",
        "| Policy | Accepted | Correct Accept | False Accept | Held | Hold Breakdown |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for m in metrics:
        breakdown = ", ".join(f"{k}={v}" for k, v in m.hold_reasons.items()) or "none"
        lines.append(
            f"| {m.name} | {m.frac(m.accepted)} | {m.frac(m.correct_accepts)} "
            f"| {m.frac(m.false_accepts)} | {m.frac(m.holds)} | {breakdown} |"
        )
    if correlated_ids:
        lines.append("")
        lines.append(
            f"Correlated dual-model false accepts remaining after full gate: "
            f"{len(correlated_ids)}/{metrics[-1].total} ({', '.join(correlated_ids)})"
        )
    return "\n".join(lines)
