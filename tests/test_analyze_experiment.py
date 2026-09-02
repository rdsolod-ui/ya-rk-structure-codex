from __future__ import annotations

import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "ya-rk-structure-codex" / "scripts" / "analyze_experiment.py"
EXAMPLE = ROOT / "skills" / "ya-rk-structure-codex" / "examples" / "experiment-result.example.json"
SPEC = importlib.util.spec_from_file_location("experiment_analyzer", SCRIPT)
assert SPEC and SPEC.loader
analyzer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(analyzer)


def result_fixture() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def codes(data: dict) -> set[str]:
    errors, _ = analyzer.validate_result(data)
    return {item["code"] for item in errors}


def gate(data: dict, name: str) -> dict:
    return next(item for item in data["validity_gates"] if item["name"] == name)


class ExperimentAnalyzerTests(unittest.TestCase):
    def test_normative_example_is_a_non_authorizing_winner(self) -> None:
        result = analyzer.analyze_result(result_fixture())
        self.assertTrue(result["valid"])
        self.assertEqual("winner", result["decision"])
        self.assertFalse(result["decision_authorizes_rollout"])
        self.assertAlmostEqual(0.015, result["primary"]["absolute_difference"])
        self.assertAlmostEqual(5.2090256474695595e-06, result["primary"]["two_sided_p_value"])

    def test_significant_wrong_direction_is_loser(self) -> None:
        data = result_fixture()
        data["variants"][1]["outcomes"] = 350
        result = analyzer.analyze_result(data)
        self.assertEqual("loser", result["decision"])
        self.assertIn("statistically_significant_effect_in_wrong_direction", result["reasons"])

    def test_nonsignificant_effect_is_inconclusive(self) -> None:
        data = result_fixture()
        data["variants"][1]["outcomes"] = 510
        result = analyzer.analyze_result(data)
        self.assertEqual("inconclusive", result["decision"])
        self.assertIn("primary_effect_not_statistically_significant", result["reasons"])

    def test_significant_effect_below_mde_is_inconclusive(self) -> None:
        data = result_fixture()
        data["primary_metric"]["mde_absolute"] = 0.02
        result = analyzer.analyze_result(data)
        self.assertEqual("inconclusive", result["decision"])
        self.assertIn("statistically_detectable_but_below_mde", result["reasons"])

    def test_failed_validity_gate_makes_result_invalid(self) -> None:
        data = result_fixture()
        target = gate(data, "tracking_verified")
        target["status"] = "fail"
        target["evidence"] = "Synthetic tracking mismatch"
        result = analyzer.analyze_result(data)
        self.assertEqual("invalid", result["decision"])
        self.assertIn("failed_gate:tracking_verified", result["reasons"])

    def test_unknown_validity_gate_makes_result_invalid(self) -> None:
        data = result_fixture()
        target = gate(data, "traffic_mix_reviewed")
        target["status"] = "unknown"
        target["evidence"] = None
        result = analyzer.analyze_result(data)
        self.assertEqual("invalid", result["decision"])
        self.assertIn("unknown_gate:traffic_mix_reviewed", result["reasons"])

    def test_unconfirmed_data_source_makes_result_invalid(self) -> None:
        data = result_fixture()
        data["data_source"]["status"] = "requires_confirmation"
        data["data_source"]["reference"] = None
        result = analyzer.analyze_result(data)
        self.assertEqual("invalid", result["decision"])
        self.assertIn("unknown_gate:data_source_status", result["reasons"])

    def test_sample_shortfall_is_inconclusive(self) -> None:
        data = result_fixture()
        data["readiness"]["planned_sample_per_variant"] = 12000
        result = analyzer.analyze_result(data)
        self.assertEqual("inconclusive", result["decision"])
        self.assertIn("planned_sample_not_reached", result["reasons"])

    def test_exposure_shortfall_is_inconclusive(self) -> None:
        data = result_fixture()
        data["readiness"]["actual_exposure_days"] = 7
        result = analyzer.analyze_result(data)
        self.assertIn("minimum_exposure_not_reached", result["reasons"])

    def test_fewer_than_two_cycles_is_inconclusive(self) -> None:
        data = result_fixture()
        data["readiness"]["full_business_cycles"] = 1
        result = analyzer.analyze_result(data)
        self.assertIn("fewer_than_two_full_business_cycles", result["reasons"])

    def test_incomplete_maturation_is_inconclusive(self) -> None:
        data = result_fixture()
        data["readiness"]["maturation_complete"] = False
        result = analyzer.analyze_result(data)
        self.assertIn("conversion_maturation_incomplete", result["reasons"])

    def test_weak_large_sample_cells_block_decision(self) -> None:
        data = result_fixture()
        data["variants"][0].update({"observations": 20, "outcomes": 1})
        data["variants"][1].update({"observations": 20, "outcomes": 4})
        data["readiness"]["planned_sample_per_variant"] = 20
        result = analyzer.analyze_result(data)
        self.assertEqual("inconclusive", result["decision"])
        self.assertIn("large_sample_assumption_weak", result["reasons"])
        self.assertIn("LARGE_SAMPLE_ASSUMPTION_WEAK", {item["code"] for item in result["warnings"]})

    def test_guardrail_trigger_is_loser_without_significance_claim(self) -> None:
        data = result_fixture()
        data["guardrails"][0]["variant"]["outcomes"] = 100
        result = analyzer.analyze_result(data)
        self.assertEqual("loser", result["decision"])
        self.assertTrue(result["guardrails"][0]["triggered"])
        self.assertIn("no significance claim", result["guardrails"][0]["method"])

    def test_balanced_assignment_has_no_sample_ratio_mismatch(self) -> None:
        result = analyzer.analyze_result(result_fixture())
        check = result["validity"]["sample_ratio_check"]
        self.assertFalse(check["mismatch_detected"])
        self.assertEqual(1.0, check["two_sided_p_value"])

    def test_sample_ratio_mismatch_invalidates_result(self) -> None:
        data = result_fixture()
        data["allocation_check"]["observed"] = {"control": 30000, "variant": 10000}
        result = analyzer.analyze_result(data)
        self.assertEqual("invalid", result["decision"])
        self.assertIn("failed_gate:sample_ratio_mismatch", result["reasons"])

    def test_allocation_contract_is_validated(self) -> None:
        data = result_fixture()
        data["allocation_check"]["expected_percent"] = {"control": 70, "variant": 40}
        data["allocation_check"]["observed"]["control"] = 0
        data["allocation_check"]["srm_alpha"] = 1
        self.assertTrue({"EXPECTED_ALLOCATION_SUM", "OBSERVED_ALLOCATION_COUNT", "SRM_ALPHA"}.issubset(codes(data)))

    def test_wrong_schema_method_and_live_intent_are_rejected(self) -> None:
        data = result_fixture()
        data["schema_version"] = "experiment-result/9.9"
        data["test_method"] = "within_group_screening"
        data["execute"] = True
        self.assertTrue({"SCHEMA_VERSION", "TEST_METHOD", "LIVE_EXECUTION_FORBIDDEN"}.issubset(codes(data)))

    def test_hypothesis_hash_and_date_are_validated(self) -> None:
        data = result_fixture()
        data["hypothesis"]["blueprint_sha256"] = "not-a-hash"
        data["analysis_cutoff"] = "02/04/2026"
        self.assertTrue({"HYPOTHESIS_SHA256", "ANALYSIS_CUTOFF"}.issubset(codes(data)))

    def test_only_binary_primary_metric_is_supported(self) -> None:
        data = result_fixture()
        data["primary_metric"]["unit"] = "currency_per_order"
        self.assertIn("PRIMARY_METRIC_UNIT", codes(data))

    def test_outcomes_cannot_exceed_observations(self) -> None:
        data = result_fixture()
        data["variants"][0]["outcomes"] = 10001
        self.assertIn("OUTCOMES_EXCEED_OBSERVATIONS", codes(data))

    def test_roles_must_be_control_and_variant(self) -> None:
        data = result_fixture()
        data["variants"][1]["role"] = "control"
        self.assertIn("VARIANT_ROLES", codes(data))

    def test_all_required_gates_are_required(self) -> None:
        data = result_fixture()
        data["validity_gates"] = data["validity_gates"][:-1]
        self.assertIn("MISSING_VALIDITY_GATES", codes(data))

    def test_duplicate_validity_gate_is_rejected(self) -> None:
        data = result_fixture()
        data["validity_gates"].append(copy.deepcopy(data["validity_gates"][0]))
        self.assertIn("DUPLICATE_VALIDITY_GATE", codes(data))

    def test_guardrail_contract_is_validated(self) -> None:
        data = result_fixture()
        guardrail = data["guardrails"][0]
        guardrail["unit"] = "currency"
        guardrail["direction"] = "improve"
        guardrail["max_absolute_change"] = 2
        self.assertTrue({"GUARDRAIL_UNIT", "GUARDRAIL_DIRECTION", "GUARDRAIL_THRESHOLD"}.issubset(codes(data)))

    def test_secret_material_is_rejected(self) -> None:
        data = result_fixture()
        data["api_key"] = "synthetic-value-that-must-not-ship"
        data["notes"] = "Bearer synthetic-token-value-1234567890"
        self.assertTrue({"SECRET_KEY", "SECRET_PATTERN"}.issubset(codes(data)))

    def test_cli_json_contract(self) -> None:
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(EXAMPLE), "--json"],
            check=False,
            capture_output=True,
            text=True,
        )
        payload = json.loads(result.stdout)
        self.assertEqual(0, result.returncode)
        self.assertEqual("winner", payload["decision"])
        self.assertFalse(payload["decision_authorizes_rollout"])

    def test_cli_invalid_json_returns_two(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "invalid.json"
            path.write_text("{invalid", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(SCRIPT), str(path)],
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(2, result.returncode)
        self.assertIn("ERROR:", result.stderr)


if __name__ == "__main__":
    unittest.main()
