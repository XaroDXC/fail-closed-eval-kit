import tempfile
import unittest
from pathlib import Path

from eval_kit import evaluate_dual_gate, score_dataset, validate_invariants
from eval_kit.metrics import load_cases, verify_dataset_manifest
from eval_kit.runner import find_correlated_false_accepts

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"


class TestEvalKit(unittest.TestCase):
    def test_dataset_manifest_checksums_pass_and_detect_tamper(self) -> None:
        verify_dataset_manifest(DATA_DIR)
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            (tmp_dir / "holdout_v1.json").write_text("[]\n", encoding="utf-8")
            (tmp_dir / "MANIFEST.sha256").write_text("0" * 64 + "  holdout_v1.json\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                verify_dataset_manifest(tmp_dir)

    def test_dual_gate_catches_disagreement_and_invariants(self) -> None:
        valid = {"pair": "ETHUSDT", "side": "long", "entry": "1677", "stop": "1631", "targets": ["1748"], "risk_pct": "1"}
        disagree = {"pair": "ETHUSDT", "side": "long", "entry": "1677", "stop": "1620", "targets": ["1748"], "risk_pct": "1"}
        bad_stop = {"pair": "ETHUSDT", "side": "long", "entry": "1677", "stop": "1700", "targets": ["1748"], "risk_pct": "1"}

        self.assertEqual(evaluate_dual_gate(valid, valid).action, "ACCEPT")
        self.assertEqual(evaluate_dual_gate(valid, disagree).reason, "model_disagreement")
        dec = evaluate_dual_gate(bad_stop, bad_stop)
        self.assertEqual(dec.action, "HOLD")
        self.assertIn("long_stop_not_below_entry", dec.reason)

    def test_invariants_reject_unlisted_pair_and_high_risk(self) -> None:
        violations = validate_invariants(
            {"pair": "UNKNOWN", "side": "short", "entry": "100", "stop": "90", "targets": ["110"], "risk_pct": "5"}
        )
        self.assertIn("unlisted_pair:UNKNOWN", violations)
        self.assertIn("risk_pct_out_of_bounds", violations)
        self.assertIn("short_stop_not_above_entry", violations)
        self.assertIn("short_target_not_below_entry", violations)

    def test_holdout_scoring_reduces_false_accepts_and_exposes_correlated_errors(self) -> None:
        cases = load_cases(DATA_DIR / "holdout_v1.json")
        self.assertEqual(len(cases), 16)
        single, dual_only, full_gate = score_dataset(cases)

        self.assertEqual(single.false_accepts, 9)
        self.assertEqual(dual_only.false_accepts, 6)
        self.assertEqual(full_gate.false_accepts, 2)
        self.assertEqual(full_gate.correct_accepts, 6)

        corr = find_correlated_false_accepts(cases)
        self.assertEqual(corr, ["holdout-15", "holdout-16"])


if __name__ == "__main__":
    unittest.main()
