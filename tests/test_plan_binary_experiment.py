from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "ya-rk-structure-codex" / "scripts" / "plan_binary_experiment.py"
SPEC = importlib.util.spec_from_file_location("binary_planner", SCRIPT)
assert SPEC and SPEC.loader
planner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(planner)


class BinaryExperimentPlannerTests(unittest.TestCase):
    def test_known_equal_arm_example(self) -> None:
        self.assertEqual(8158, planner.required_sample_per_variant(0.05, 0.01))

    def test_smaller_mde_requires_more_data(self) -> None:
        small = planner.required_sample_per_variant(0.05, 0.005)
        large = planner.required_sample_per_variant(0.05, 0.02)
        self.assertGreater(small, large)

    def test_higher_power_requires_more_data(self) -> None:
        low = planner.required_sample_per_variant(0.05, 0.01, power=0.8)
        high = planner.required_sample_per_variant(0.05, 0.01, power=0.9)
        self.assertGreater(high, low)

    def test_decrease_direction_is_supported(self) -> None:
        result = planner.required_sample_per_variant(0.10, 0.02, direction="decrease")
        self.assertGreater(result, 0)

    def test_invalid_probability_inputs_are_rejected(self) -> None:
        cases = [
            (0.0, 0.01, 0.05, 0.8, "increase"),
            (0.05, 0.0, 0.05, 0.8, "increase"),
            (0.05, 0.01, 0.8, 0.8, "increase"),
            (0.05, 0.01, 0.05, 0.4, "increase"),
            (0.99, 0.02, 0.05, 0.8, "increase"),
            (0.05, 0.01, 0.05, 0.8, "sideways"),
        ]
        for args in cases:
            with self.subTest(args=args), self.assertRaises(ValueError):
                planner.required_sample_per_variant(*args)

    def test_duration_uses_larger_of_sample_and_minimum_cycle(self) -> None:
        plan = planner.build_plan(0.05, 0.01, 0.05, 0.8, "increase", 14, 7, 500)
        self.assertEqual(17, plan["sample_driven_days"])
        self.assertEqual(17, plan["planned_exposure_days"])
        self.assertEqual(24, plan["earliest_analysis_day_from_start"])

    def test_duration_without_daily_volume_stays_explicitly_unknown(self) -> None:
        plan = planner.build_plan(0.05, 0.01, 0.05, 0.8, "increase", 14, 7, None)
        self.assertIsNone(plan["sample_driven_days"])
        self.assertEqual(14, plan["planned_exposure_days"])

    def test_cli_json_contract(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--baseline-rate",
                "0.05",
                "--mde-absolute",
                "0.01",
                "--minimum-exposure-days",
                "14",
                "--maturation-days",
                "7",
                "--json",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        payload = json.loads(result.stdout)
        self.assertEqual(0, result.returncode)
        self.assertEqual(8158, payload["required_sample_per_variant"])
        self.assertTrue(payload["not_authorization"])

    def test_cli_rejects_negative_duration(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--baseline",
                "0.05",
                "--mde-absolute",
                "0.01",
                "--minimum-exposure-days",
                "-1",
                "--maturation-days",
                "7",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(2, result.returncode)
        self.assertIn("ERROR:", result.stderr)

    def test_legacy_baseline_alias_remains_supported(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "--baseline",
                "0.05",
                "--mde-absolute",
                "0.01",
                "--minimum-exposure-days",
                "14",
                "--maturation-days",
                "7",
                "--json",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(0, result.returncode)


if __name__ == "__main__":
    unittest.main()
