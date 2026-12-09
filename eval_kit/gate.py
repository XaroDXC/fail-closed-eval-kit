"""Deterministic schema, domain-invariant, and dual-model agreement gate."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

ALLOWED_PAIRS = frozenset({"BTCUSDT", "ETHUSDT", "SOLUSDT", "EURUSD", "XAUUSD"})
MAX_RISK_PCT = Decimal("2.0")
REQUIRED_FIELDS = ("pair", "side", "entry", "stop", "targets", "risk_pct")


@dataclass(frozen=True)
class GateDecision:
    action: str  # "ACCEPT" | "HOLD"
    reason: str
    normalized: dict[str, Any] | None = None


def _to_dec(value: Any) -> Decimal | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        d = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    if not d.is_finite():
        return None
    return d


def normalize_extraction(raw: dict[str, Any] | None) -> tuple[dict[str, Any] | None, str | None]:
    """Check minimal schema and normalize scalar representations."""
    if not isinstance(raw, dict):
        return None, "missing_payload"
    for field in REQUIRED_FIELDS:
        if field not in raw or raw[field] is None:
            return None, f"missing_{field}"

    pair = str(raw["pair"]).strip().upper()
    side = str(raw["side"]).strip().lower()
    entry = _to_dec(raw["entry"])
    stop = _to_dec(raw["stop"])
    risk_pct = _to_dec(raw["risk_pct"])
    targets_raw = raw["targets"]

    if not pair or side not in ("long", "short"):
        return None, "invalid_pair_or_side"
    if entry is None or stop is None or risk_pct is None:
        return None, "non_numeric_field"
    if not isinstance(targets_raw, list) or len(targets_raw) == 0:
        return None, "missing_targets"

    targets: list[Decimal] = []
    for item in targets_raw:
        td = _to_dec(item)
        if td is None:
            return None, "non_numeric_target"
        targets.append(td)

    return {
        "pair": pair,
        "side": side,
        "entry": str(entry.normalize()),
        "stop": str(stop.normalize()),
        "targets": [str(t.normalize()) for t in targets],
        "risk_pct": str(risk_pct.normalize()),
    }, None


def validate_invariants(norm: dict[str, Any]) -> list[str]:
    """Plain-code domain invariants enforced independently of any LLM."""
    violations: list[str] = []
    pair = norm["pair"]
    side = norm["side"]
    entry = Decimal(norm["entry"])
    stop = Decimal(norm["stop"])
    risk_pct = Decimal(norm["risk_pct"])
    targets = [Decimal(t) for t in norm["targets"]]

    if pair not in ALLOWED_PAIRS:
        violations.append(f"unlisted_pair:{pair}")
    if entry <= 0 or stop <= 0:
        violations.append("non_positive_price")
    if risk_pct <= 0 or risk_pct > MAX_RISK_PCT:
        violations.append("risk_pct_out_of_bounds")

    if side == "long":
        if stop >= entry:
            violations.append("long_stop_not_below_entry")
        if any(t <= entry for t in targets):
            violations.append("long_target_not_above_entry")
    elif side == "short":
        if stop <= entry:
            violations.append("short_stop_not_above_entry")
        if any(t >= entry for t in targets):
            violations.append("short_target_not_below_entry")

    if len(set(targets)) != len(targets):
        violations.append("duplicate_targets")

    return violations


def evaluate_candidate(raw: dict[str, Any] | None, *, enforce_invariants: bool = False) -> GateDecision:
    norm, err = normalize_extraction(raw)
    if err or norm is None:
        return GateDecision(action="HOLD", reason=f"schema:{err}")
    if enforce_invariants:
        violations = validate_invariants(norm)
        if violations:
            return GateDecision(action="HOLD", reason=f"invariant:{','.join(violations)}")
    return GateDecision(action="ACCEPT", reason="ok", normalized=norm)


def evaluate_dual_gate(
    model_a: dict[str, Any] | None,
    model_b: dict[str, Any] | None,
    *,
    enforce_invariants: bool = True,
) -> GateDecision:
    norm_a, err_a = normalize_extraction(model_a)
    norm_b, err_b = normalize_extraction(model_b)
    if err_a or norm_a is None:
        return GateDecision(action="HOLD", reason=f"model_a_schema:{err_a}")
    if err_b or norm_b is None:
        return GateDecision(action="HOLD", reason=f"model_b_schema:{err_b}")
    if norm_a != norm_b:
        return GateDecision(action="HOLD", reason="model_disagreement")
    if enforce_invariants:
        violations = validate_invariants(norm_a)
        if violations:
            return GateDecision(action="HOLD", reason=f"invariant:{','.join(violations)}")
    return GateDecision(action="ACCEPT", reason="ok", normalized=norm_a)
