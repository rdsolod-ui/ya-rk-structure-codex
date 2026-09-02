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
SCRIPT = ROOT / "skills" / "ya-rk-structure-codex" / "scripts" / "validate_hypothesis_blueprint.py"
EXAMPLE = ROOT / "skills" / "ya-rk-structure-codex" / "examples" / "hypothesis-blueprint.example.json"
SPEC = importlib.util.spec_from_file_location("hypothesis_validator", SCRIPT)
assert SPEC and SPEC.loader
validator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validator)


def blueprint() -> dict:
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def error_codes(data: dict) -> set[str]:
    errors, _ = validator.validate_document(data)
    return {item["code"] for item in errors}


class HypothesisBlueprintTests(unittest.TestCase):
    def test_normative_example_is_valid(self) -> None:
        errors, warnings = validator.validate_document(blueprint())
        self.assertEqual([], errors)
        self.assertEqual([], warnings)

    def test_wrong_schema_is_rejected(self) -> None:
        data = blueprint()
        data["schema_version"] = "hypothesis-blueprint/9.9"
        self.assertIn("SCHEMA_VERSION", error_codes(data))

    def test_live_execution_is_rejected(self) -> None:
        data = blueprint()
        data["execute"] = True
        data["change_control"]["live_execution"] = True
        self.assertTrue({"LIVE_EXECUTION_FORBIDDEN", "CHANGE_CONTROL"}.issubset(error_codes(data)))

    def test_duplicate_ids_are_rejected(self) -> None:
        data = blueprint()
        data["hypotheses"].append(copy.deepcopy(data["hypotheses"][0]))
        self.assertIn("DUPLICATE_ID", error_codes(data))

    def test_missing_causal_component_is_rejected(self) -> None:
        data = blueprint()
        data["hypotheses"][0]["mechanism"] = ""
        self.assertIn("REQUIRED_STRING", error_codes(data))

    def test_single_factor_requires_one_changed_component(self) -> None:
        data = blueprint()
        data["hypotheses"][0]["test_unit"]["changed_components"] = ["hook", "landing"]
        self.assertIn("ONE_CHANGED_COMPONENT", error_codes(data))

    def test_bundle_requires_package_only_inference(self) -> None:
        data = blueprint()
        unit = data["hypotheses"][0]["test_unit"]
        unit["coherent_bundle"] = True
        unit["changed_components"] = ["hook", "landing"]
        unit["inference_scope"] = "single_factor"
        self.assertIn("BUNDLE_INFERENCE", error_codes(data))

    def test_adaptive_screening_cannot_claim_causality(self) -> None:
        data = blueprint()
        unit = data["hypotheses"][0]["test_unit"]
        unit["method"] = "screening_elements"
        unit["causal_confirmation"] = True
        unit["inference_scope"] = "screening_signal_only"
        self.assertIn("SCREENING_NOT_CAUSAL", error_codes(data))

    def test_valid_screening_contract_is_accepted(self) -> None:
        data = blueprint()
        unit = data["hypotheses"][0]["test_unit"]
        unit["method"] = "within_group_screening"
        unit["causal_confirmation"] = False
        unit["inference_scope"] = "screening_signal_only"
        errors, _ = validator.validate_document(data)
        self.assertEqual([], errors)

    def test_ab_allocation_must_sum_to_100(self) -> None:
        data = blueprint()
        data["hypotheses"][0]["test_unit"]["allocation_percent"] = {"control": 60, "variant": 60}
        self.assertIn("ALLOCATION_SUM", error_codes(data))

    def test_ab_requires_randomized_audience_split(self) -> None:
        data = blueprint()
        data["hypotheses"][0]["test_unit"]["randomized_audience_split"] = False
        self.assertIn("RANDOMIZED_SPLIT", error_codes(data))

    def test_personalization_must_be_held_constant(self) -> None:
        data = blueprint()
        data["hypotheses"][0]["test_unit"]["held_constant"] = ["bidding strategy"]
        self.assertIn("PERSONALIZATION_NOT_HELD", error_codes(data))

    def test_personalization_can_be_the_sole_factor(self) -> None:
        data = blueprint()
        hypothesis = data["hypotheses"][0]
        unit = hypothesis["test_unit"]
        unit["factor"] = "personalization"
        unit["changed_components"] = ["personalization"]
        unit["held_constant"] = ["bidding strategy", "attribution model"]
        hypothesis["combinatorial_cell"]["personalization"]["status"] = "sole_factor"
        errors, _ = validator.validate_document(data)
        self.assertEqual([], errors)

    def test_conversion_value_cannot_masquerade_as_revenue(self) -> None:
        data = blueprint()
        primary = data["hypotheses"][0]["metrics"]["primary"]
        primary["name"] = "conversion_value"
        primary["kind"] = "financial"
        self.assertIn("VALUE_IS_NOT_REVENUE", error_codes(data))

    def test_primary_financial_metric_requires_ledger_source(self) -> None:
        data = blueprint()
        data["hypotheses"][0]["metrics"]["primary"]["source"] = {
            "status": "requires_confirmation",
            "value": None,
            "required_source": "",
        }
        self.assertIn("FINANCIAL_SOURCE", error_codes(data))

    def test_confirmed_primary_source_requires_reference(self) -> None:
        data = blueprint()
        source = data["hypotheses"][0]["metrics"]["primary"]["source"]
        source["status"] = "confirmed"
        self.assertIn("PRIMARY_SOURCE_VALUE", error_codes(data))

    def test_unconfirmed_numeric_value_must_be_null(self) -> None:
        data = blueprint()
        data["hypotheses"][0]["statistics"]["mde"]["value"] = 0.1
        self.assertIn("UNCONFIRMED_VALUE", error_codes(data))

    def test_confirmed_sample_must_be_positive_integer(self) -> None:
        data = blueprint()
        sample = data["hypotheses"][0]["statistics"]["sample_per_variant"]
        sample["status"] = "confirmed"
        sample["value"] = 1.5
        self.assertIn("POSITIVE_INTEGER", error_codes(data))

    def test_alpha_and_power_ranges_are_enforced(self) -> None:
        data = blueprint()
        stats = data["hypotheses"][0]["statistics"]
        stats["alpha"] = 0.8
        stats["power"] = 0.4
        self.assertTrue({"ALPHA_RANGE", "POWER_RANGE"}.issubset(error_codes(data)))

    def test_combinatorial_limits_are_enforced(self) -> None:
        data = blueprint()
        cell = data["hypotheses"][0]["combinatorial_cell"]
        cell["titles"] = [f"Title {index}" for index in range(8)]
        cell["texts"] = []
        cell["images"] = [f"image-{index}" for index in range(6)]
        codes = error_codes(data)
        self.assertIn("LIST_COUNT", codes)
        self.assertIn("ASSET_COUNT", codes)

    def test_five_compatibility_assertions_are_required(self) -> None:
        data = blueprint()
        data["hypotheses"][0]["combinatorial_cell"]["compatibility_assertions"] = ["Only one check"]
        self.assertIn("LIST_COUNT", error_codes(data))

    def test_scope_requires_separate_analysis_strata(self) -> None:
        data = blueprint()
        data["scope"]["placements"] = ["SEARCH", "NETWORK"]
        data["scope"]["analysis_strata"] = ["SEARCH"]
        data["hypotheses"][0]["context"]["placements"] = ["SEARCH", "NETWORK"]
        self.assertIn("STRATA_COVERAGE", error_codes(data))

    def test_all_four_decision_states_are_required(self) -> None:
        data = blueprint()
        del data["hypotheses"][0]["decision_rules"]["invalid"]
        self.assertIn("REQUIRED_STRING", error_codes(data))

    def test_landing_credentials_are_rejected(self) -> None:
        data = blueprint()
        data["hypotheses"][0]["landing"]["url"] = "https://user:pass@example.invalid/offer"
        self.assertIn("LANDING_CREDENTIALS", error_codes(data))

    def test_stage_mode_requires_manifest(self) -> None:
        data = blueprint()
        data["mode"] = "stage"
        self.assertIn("STAGE_MANIFEST", error_codes(data))

    def test_complete_nonexecuting_stage_manifest_is_valid(self) -> None:
        data = blueprint()
        data["mode"] = "stage"
        data["stage_manifest"] = {
            "target_reference": "synthetic-target",
            "preflight_snapshot": "synthetic-snapshot",
            "diff_reference": "synthetic-diff",
            "rollback_plan": "restore the verified prior snapshot",
            "postchecks": ["validate readback without enabling delivery"],
        }
        errors, _ = validator.validate_document(data)
        self.assertEqual([], errors)

    def test_secret_like_fields_and_values_are_rejected(self) -> None:
        data = blueprint()
        data["api_key"] = "synthetic-value-that-must-not-ship"
        data["hypotheses"][0]["proof"] = "Bearer synthetic-token-value-1234567890"
        codes = error_codes(data)
        self.assertTrue({"SECRET_KEY", "SECRET_PATTERN"}.issubset(codes))

    def test_cli_json_contract_and_invalid_exit(self) -> None:
        data = blueprint()
        data["execute"] = True
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "invalid.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "--json", str(path)],
                check=False,
                capture_output=True,
                text=True,
            )
        payload = json.loads(result.stdout)
        self.assertEqual(1, result.returncode)
        self.assertFalse(payload["valid"])
        self.assertIn("LIVE_EXECUTION_FORBIDDEN", {item["code"] for item in payload["errors"]})

    def test_cli_malformed_json_returns_usage_error_code(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "malformed.json"
            path.write_text("{not-json", encoding="utf-8")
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
