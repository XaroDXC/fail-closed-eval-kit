"""Fail-closed offline evaluation harness for dual-model structured extraction."""

from .gate import GateDecision, evaluate_candidate, evaluate_dual_gate, validate_invariants
from .metrics import PolicyMetrics, score_dataset

__all__ = [
    "GateDecision",
    "PolicyMetrics",
    "evaluate_candidate",
    "evaluate_dual_gate",
    "score_dataset",
    "validate_invariants",
]
