from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "ya-rk-structure-codex"
SCRIPTS = SKILL / "scripts"
EXAMPLE = SKILL / "examples" / "blueprint.example.json"
sys.path.insert(0, str(SCRIPTS))

import resolve_effective_settings as resolver  # noqa: E402


class ResolveEffectiveSettingsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data = json.loads(EXAMPLE.read_text(encoding="utf-8"))

    def first_resolution(self) -> dict:
        report = resolver.resolve_blueprint(self.data)
        self.assertTrue(report["valid"], report["validation"]["errors"])
        return report["resolutions"][0]

    def test_campaign_tracking_block_wins_href_collisions(self) -> None:
        item = self.first_resolution()
        tracking = item["settings"]["tracking_params"]
        self.assertEqual("campaign", tracking["source"])
        self.assertIn("shared=campaign", item["effective_url"])
        self.assertNotIn("shared=href", item["effective_url"])
        self.assertIn("existing=1", item["effective_url"])
        self.assertIn("utm_campaign={campaign_id}", item["effective_url"])

    def test_one_complete_group_block_is_selected_without_campaign_merge(self) -> None:
        group = self.data["campaign"]["groups"][0]
        group["tracking_params"] = {
            "logical_state": "override",
            "wire_state": "set",
            "value": "utm_content=group&shared=group",
        }
        item = self.first_resolution()
        tracking = item["settings"]["tracking_params"]
        self.assertEqual("group", tracking["source"])
        self.assertIn("utm_content=group", item["effective_url"])
        self.assertIn("shared=group", item["effective_url"])
        self.assertNotIn("utm_campaign=", item["effective_url"])

    def test_ad_block_has_highest_precedence(self) -> None:
        ad = self.data["campaign"]["groups"][0]["ads"][0]
        ad["tracking_params"] = {
            "logical_state": "override",
            "wire_state": "set",
            "value": "utm_content=ad",
        }
        item = self.first_resolution()
        self.assertEqual("ad", item["settings"]["tracking_params"]["source"])
        self.assertIn("utm_content=ad", item["effective_url"])
        self.assertNotIn("utm_campaign=", item["effective_url"])

    def test_same_type_group_modifier_replaces_campaign_then_types_multiply(self) -> None:
        item = self.first_resolution()
        modifiers = item["modifiers"]
        self.assertEqual("group", modifiers["by_type"]["MOBILE"]["source"])
        self.assertEqual(120, modifiers["by_type"]["MOBILE"]["bid_modifier"])
        self.assertEqual("campaign", modifiers["by_type"]["DEMOGRAPHICS"]["source"])
        self.assertAlmostEqual(1.08, modifiers["conditional_factor_if_all_types_apply"])
        self.assertAlmostEqual(108.0, modifiers["conditional_percent_if_all_types_apply"])
        self.assertEqual("not_evaluated", modifiers["context_status"])

    def test_disable_and_unknown_remain_distinct_from_inherit(self) -> None:
        group = self.data["campaign"]["groups"][0]
        group["promo"] = {"logical_state": "disable", "wire_state": "null", "value": None}
        item = self.first_resolution()
        self.assertEqual("disabled", item["settings"]["promo"]["status"])
        self.assertEqual("group", item["settings"]["promo"]["source"])

        group["promo"] = {"logical_state": "unknown", "wire_state": "omitted", "value": None}
        item = self.first_resolution()
        self.assertEqual("unknown", item["settings"]["promo"]["status"])
        self.assertEqual("group", item["settings"]["promo"]["source"])

    def test_missing_child_state_does_not_fake_inheritance(self) -> None:
        ad = self.data["campaign"]["groups"][0]["ads"][0]
        ad.pop("sitelinks")
        item = self.first_resolution()
        sitelinks = item["settings"]["sitelinks"]
        self.assertEqual("unknown", sitelinks["status"])
        self.assertEqual("ad", sitelinks["source"])

    def test_child_tracking_disable_is_unknown_not_parent_fallback(self) -> None:
        ad = self.data["campaign"]["groups"][0]["ads"][0]
        ad["tracking_params"] = {
            "logical_state": "disable",
            "wire_state": "null",
            "value": None,
        }
        item = self.first_resolution()
        self.assertEqual("unknown", item["settings"]["tracking_params"]["status"])
        self.assertIsNone(item["effective_url"])

    def test_all_tracking_layers_inherit_is_unknown(self) -> None:
        campaign = self.data["campaign"]
        campaign["tracking_params"] = {
            "logical_state": "inherit",
            "wire_state": "omitted",
            "value": None,
        }
        report = resolver.resolve_blueprint(self.data)
        self.assertTrue(report["valid"], report["validation"]["errors"])
        tracking = report["resolutions"][0]["settings"]["tracking_params"]
        self.assertEqual("unknown", tracking["status"])
        self.assertEqual("campaign", tracking["source"])

    def test_unknown_and_manual_modifier_types_are_not_multiplied(self) -> None:
        group = self.data["campaign"]["groups"][0]
        group["modifiers"].append({"type": "SMART_TV", "bid_modifier": 150})
        report = resolver.resolve_blueprint(self.data)
        self.assertTrue(report["valid"], report["validation"]["errors"])
        modifiers = report["resolutions"][0]["modifiers"]
        self.assertNotIn("SMART_TV", modifiers["by_type"])
        self.assertAlmostEqual(1.08, modifiers["conditional_factor_if_all_types_apply"])

    def test_invalid_blueprint_has_no_resolution(self) -> None:
        invalid = copy.deepcopy(self.data)
        invalid["campaign"]["groups"][0]["ads"][0]["type"] = "TEXT_AD"
        report = resolver.resolve_blueprint(invalid)
        self.assertFalse(report["valid"])
        self.assertEqual([], report["resolutions"])

    def test_unsupported_schema_has_no_resolution(self) -> None:
        invalid = copy.deepcopy(self.data)
        invalid["schema_version"] = "999"
        report = resolver.resolve_blueprint(invalid)
        self.assertFalse(report["valid"])
        self.assertEqual([], report["resolutions"])

    def test_merge_preserves_fragment_and_dynamic_placeholders(self) -> None:
        merged = resolver.merge_tracking_params(
            "https://example.invalid/path?a=old&keep=yes#section",
            "a={campaign_id}&new=1",
        )
        self.assertEqual(
            "https://example.invalid/path?keep=yes&a={campaign_id}&new=1#section",
            merged,
        )

    def test_cli_json_contract(self) -> None:
        process = subprocess.run(
            [sys.executable, str(SCRIPTS / "resolve_effective_settings.py"), str(EXAMPLE), "--json"],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(0, process.returncode, process.stderr)
        report = json.loads(process.stdout)
        self.assertTrue(report["valid"])
        self.assertEqual(2, len(report["resolutions"]))
        self.assertEqual("offline-read-only", report["safety"])

    def test_invalid_utf8_json_mode_returns_machine_readable_error(self) -> None:
        with tempfile.NamedTemporaryFile(suffix=".json") as handle:
            handle.write(b"\xff\xfe\x00")
            handle.flush()
            process = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS / "resolve_effective_settings.py"),
                    handle.name,
                    "--json",
                ],
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(1, process.returncode)
        report = json.loads(process.stdout)
        self.assertFalse(report["valid"])
        self.assertEqual("INPUT", report["validation"]["errors"][0]["code"])


if __name__ == "__main__":
    unittest.main()
