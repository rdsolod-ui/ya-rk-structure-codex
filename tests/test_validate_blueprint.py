from __future__ import annotations

import copy
import json
import re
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

import validate_blueprint as validator  # noqa: E402


def issue_codes(report: dict, bucket: str) -> set[str]:
    return {issue["code"] for issue in report[bucket]}


class ValidateBlueprintTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data = json.loads(EXAMPLE.read_text(encoding="utf-8"))

    def make_stage(self) -> None:
        self.data["mode"] = "stage"
        self.data["write_gate"] = {"execute": False}
        self.data["stage_manifest"] = {
            "target_reference": "synthetic-target",
            "preflight_snapshot": "synthetic-snapshot",
            "diff_reference": "synthetic-diff",
            "rollback_plan": "synthetic-rollback",
            "postchecks": ["readback", "effective URL"],
        }
        for group in self.data["campaign"]["groups"]:
            group["inventory_snapshot"] = {
                "complete": True,
                "projected_total_ads": len(group["ads"]),
                "projected_non_archived_ads": sum(
                    str(ad.get("state", "")).upper() != "ARCHIVED" for ad in group["ads"]
                ),
                "snapshot_reference": "synthetic-group-snapshot",
            }

    def test_public_example_is_valid_and_offline(self) -> None:
        report = validator.validate_blueprint(self.data)
        self.assertTrue(report["valid"], report["errors"])
        self.assertEqual([], report["errors"])
        self.assertEqual([], report["warnings"])
        self.assertEqual("offline-read-only", report["safety"])
        self.assertEqual(1, report["summary"]["groups"])
        self.assertEqual(2, report["summary"]["ads"])
        self.assertFalse(report["summary"]["execute_requested"])

    def test_search_requires_enabled_autotargeting_and_category(self) -> None:
        group = self.data["campaign"]["groups"][0]
        group["autotargeting"] = {"enabled": False, "categories": []}
        report = validator.validate_blueprint(self.data)
        self.assertFalse(report["valid"])
        self.assertIn("AUTOTARGETING_REQUIRED", issue_codes(report, "errors"))

        group["autotargeting"] = {"enabled": True, "categories": []}
        report = validator.validate_blueprint(self.data)
        self.assertIn("AUTOTARGETING_CATEGORY_REQUIRED", issue_codes(report, "errors"))

    def test_responsive_ad_limits_and_destination_are_enforced(self) -> None:
        ad = self.data["campaign"]["groups"][0]["ads"][0]
        ad["titles"] = [f"Title {index}" for index in range(8)]
        ad["texts"] = []
        ad["assets"]["images"] = [f"image-{index}" for index in range(6)]
        ad["assets"]["videos"] = []
        ad.pop("href")
        report = validator.validate_blueprint(self.data)
        codes = issue_codes(report, "errors")
        self.assertIn("VARIANT_COUNT", codes)
        self.assertIn("ASSET_COUNT", codes)
        self.assertIn("DESTINATION_REQUIRED", codes)

    def test_title_text_and_url_length_limits_are_enforced(self) -> None:
        ad = self.data["campaign"]["groups"][0]["ads"][0]
        ad["titles"] = ["X" * 57]
        ad["texts"] = ["W" * 82]
        ad["href"] = "https://example.invalid/" + ("a" * 1002)
        ad["display_url_path"] = "p" * 21
        report = validator.validate_blueprint(self.data)
        codes = issue_codes(report, "errors")
        self.assertIn("TITLE_LENGTH", codes)
        self.assertIn("TITLE_WORD_LENGTH", codes)
        self.assertIn("TEXT_LENGTH", codes)
        self.assertIn("TEXT_WORD_LENGTH", codes)
        self.assertIn("HREF_LENGTH", codes)
        self.assertIn("DISPLAY_PATH_LENGTH", codes)

    def test_group_has_ten_total_and_three_non_archived_limit(self) -> None:
        group = self.data["campaign"]["groups"][0]
        prototype = group["ads"][0]
        group["ads"] = []
        for index in range(11):
            ad = copy.deepcopy(prototype)
            ad["name"] = f"ad-{index}"
            ad["state"] = "ARCHIVED" if index >= 4 else "ACTIVE"
            group["ads"].append(ad)
        report = validator.validate_blueprint(self.data)
        codes = issue_codes(report, "errors")
        self.assertIn("AD_TOTAL_LIMIT", codes)
        self.assertIn("AD_NON_ARCHIVED_LIMIT", codes)

    def test_update_requires_read_snapshot_complete_arrays_and_id(self) -> None:
        self.data["operation"] = {"kind": "update"}
        report = validator.validate_blueprint(self.data)
        codes = issue_codes(report, "errors")
        self.assertIn("READ_BEFORE_WRITE_REQUIRED", codes)
        self.assertIn("SNAPSHOT_REFERENCE_REQUIRED", codes)
        self.assertIn("FULL_ARRAYS_REQUIRED", codes)
        self.assertIn("AD_ID_REQUIRED", codes)

        self.data["operation"] = {
            "kind": "update",
            "read_before_write": True,
            "snapshot_reference": "snapshot-2026-09-02T10:00:00Z",
            "full_arrays_confirmed": True,
        }
        self.data["campaign"]["id"] = "synthetic-campaign-id"
        self.data["campaign"]["groups"][0]["id"] = "synthetic-group-id"
        for index, ad in enumerate(self.data["campaign"]["groups"][0]["ads"]):
            ad["id"] = f"synthetic-ad-{index}"
        report = validator.validate_blueprint(self.data)
        self.assertTrue(report["valid"], report["errors"])

    def test_legacy_text_ad_is_rejected(self) -> None:
        ad = self.data["campaign"]["groups"][0]["ads"][0]
        ad["type"] = "TEXT_AD"
        ad["text_ad"] = {"title": "A lossy legacy projection"}
        report = validator.validate_blueprint(self.data)
        self.assertFalse(report["valid"])
        self.assertIn("LEGACY_TEXT_AD", issue_codes(report, "errors"))

    def test_logical_and_wire_states_are_not_conflated(self) -> None:
        promo = self.data["campaign"]["groups"][0]["promo"]
        promo["logical_state"] = "disable"
        promo["wire_state"] = "omitted"
        report = validator.validate_blueprint(self.data)
        self.assertTrue(report["valid"], report["errors"])
        self.assertIn("LOGICAL_WIRE_MISMATCH", issue_codes(report, "warnings"))

        self.make_stage()
        self.data["write_gate"] = {
            "execute": True,
            "authorized": True,
            "target_confirmed": True,
            "dry_run_validated": True,
            "postflight_readback": True,
            "authorization_reference": "approval-record-1",
            "target_reference": "synthetic-target-1",
            "preflight_snapshot": "snapshot-1",
            "rollback_plan": "rollback-plan-1",
        }
        report = validator.validate_blueprint(self.data)
        self.assertFalse(report["valid"])
        self.assertIn("LOGICAL_WIRE_MISMATCH", issue_codes(report, "errors"))

    def test_execute_gate_blocks_live_intent(self) -> None:
        self.data["mode"] = "execute"
        self.data["write_gate"] = {"execute": True}
        report = validator.validate_blueprint(self.data)
        self.assertFalse(report["valid"])
        self.assertTrue(report["summary"]["execute_requested"])
        self.assertIn("LIVE_EXECUTION_OUT_OF_SCOPE", issue_codes(report, "errors"))

    def test_execute_gate_rejects_even_a_complete_control_record(self) -> None:
        self.data["mode"] = "stage"
        self.data["write_gate"] = {
            "execute": True,
            "authorized": True,
            "target_confirmed": True,
            "dry_run_validated": True,
            "postflight_readback": True,
            "authorization_reference": "approval-record-2026-09-02",
            "target_reference": "runtime-target-record",
            "preflight_snapshot": "snapshot-2026-09-02T10:00:00Z",
            "rollback_plan": "rollback-plan-record",
        }
        report = validator.validate_blueprint(self.data)
        self.assertFalse(report["valid"])
        self.assertTrue(report["summary"]["execute_requested"])
        self.assertIn("LIVE_EXECUTION_OUT_OF_SCOPE", issue_codes(report, "errors"))
        self.assertEqual("offline-read-only", report["safety"])

    def test_execute_must_be_a_real_boolean(self) -> None:
        for value in (0, 1, "false", None):
            with self.subTest(value=value):
                data = copy.deepcopy(self.data)
                data["write_gate"] = {"execute": value}
                report = validator.validate_blueprint(data)
                self.assertFalse(report["valid"])
                self.assertIn("EXECUTE_BOOLEAN", issue_codes(report, "errors"))

    def test_ad_operation_typo_and_false_id_cannot_bypass_update_guard(self) -> None:
        self.data["operation"] = {
            "kind": "update",
            "read_before_write": True,
            "snapshot_reference": "snapshot-1",
            "full_arrays_confirmed": True,
        }
        campaign = self.data["campaign"]
        campaign["id"] = "campaign-1"
        group = campaign["groups"][0]
        group["id"] = "group-1"
        for ad in group["ads"]:
            ad["id"] = "ad-ok"
        group["ads"][0]["operation"] = {"kind": "updtae"}
        group["ads"][0]["id"] = False
        report = validator.validate_blueprint(self.data)
        codes = issue_codes(report, "errors")
        self.assertIn("AD_OPERATION_KIND", codes)
        self.assertIn("AD_ID_REQUIRED", codes)

    def test_campaign_decisions_are_explicit_and_fields_have_owners(self) -> None:
        campaign = self.data["campaign"]
        campaign.pop("budget")
        campaign["groups"][0]["budget"] = {"status": "confirmed", "value": 100}
        campaign["groups"][0]["ads"][0]["autotargeting"] = {"enabled": True}
        report = validator.validate_blueprint(self.data)
        self.assertIn("DECISION_MISSING", issue_codes(report, "warnings"))
        self.assertIn("FIELD_OWNERSHIP", issue_codes(report, "errors"))

    def test_decision_unknown_requires_null(self) -> None:
        self.data["campaign"]["budget"] = {
            "status": "requires_confirmation",
            "value": 100,
        }
        report = validator.validate_blueprint(self.data)
        self.assertIn("DECISION_VALUE_MUST_BE_NULL", issue_codes(report, "errors"))

    def test_stage_requires_manifest_strict_wire_and_group_inventory(self) -> None:
        self.data["mode"] = "stage"
        promo = self.data["campaign"]["groups"][0]["promo"]
        promo["logical_state"] = "disable"
        promo["wire_state"] = "omitted"
        report = validator.validate_blueprint(self.data)
        codes = issue_codes(report, "errors")
        self.assertIn("STAGE_MANIFEST_REQUIRED", codes)
        self.assertIn("GROUP_INVENTORY_REQUIRED", codes)
        self.assertIn("LOGICAL_WIRE_MISMATCH", codes)

    def test_stage_inventory_must_match_the_complete_projected_list(self) -> None:
        self.make_stage()
        inventory = self.data["campaign"]["groups"][0]["inventory_snapshot"]
        inventory["projected_total_ads"] = 1
        inventory["projected_non_archived_ads"] = 1
        report = validator.validate_blueprint(self.data)
        codes = issue_codes(report, "errors")
        self.assertIn("PROJECTED_AD_TOTAL_MISMATCH", codes)
        self.assertIn("PROJECTED_NON_ARCHIVED_MISMATCH", codes)

    def test_non_override_state_cannot_hide_a_value(self) -> None:
        state = self.data["campaign"]["groups"][0]["sitelinks"]
        state["value"] = "ignored-but-dangerous"
        report = validator.validate_blueprint(self.data)
        self.assertIn("STATE_VALUE_MUST_BE_NULL", issue_codes(report, "errors"))

    def test_ad_level_promo_is_rejected(self) -> None:
        self.data["campaign"]["groups"][0]["ads"][0]["promo"] = {
            "logical_state": "inherit",
            "wire_state": "omitted",
            "value": None,
        }
        report = validator.validate_blueprint(self.data)
        self.assertIn("AD_PROMO_NOT_ALLOWED", issue_codes(report, "errors"))

    def test_empty_tracking_override_and_legacy_aliases_are_rejected(self) -> None:
        ad = self.data["campaign"]["groups"][0]["ads"][0]
        ad["tracking_params"] = {
            "logical_state": "override",
            "wire_state": "set",
            "value": "?&&",
        }
        self.data["campaign"]["url_parameters"] = "utm_source=ignored"
        self.data["campaign"]["bid_modifiers"] = []
        report = validator.validate_blueprint(self.data)
        codes = issue_codes(report, "errors")
        self.assertIn("TRACKING_PARAMS_EMPTY", codes)
        self.assertIn("FIELD_ALIAS", codes)

    def test_unknown_modifier_and_asset_alias_conflict_are_rejected(self) -> None:
        campaign = self.data["campaign"]
        campaign["modifiers"].append({"type": "BANANA", "bid_modifier": 110})
        ad = campaign["groups"][0]["ads"][0]
        ad["images"] = ["duplicate-image-source"]
        report = validator.validate_blueprint(self.data)
        codes = issue_codes(report, "errors")
        self.assertIn("UNKNOWN_MODIFIER_TYPE", codes)
        self.assertIn("ASSET_ALIAS_CONFLICT", codes)

    def test_invalid_asset_ids_are_rejected(self) -> None:
        for value in (True, False, -1, 0, "", "   "):
            with self.subTest(value=value):
                data = copy.deepcopy(self.data)
                ad = data["campaign"]["groups"][0]["ads"][0]
                ad["assets"]["images"] = [value]
                report = validator.validate_blueprint(data)
                self.assertIn("ASSET_ID", issue_codes(report, "errors"))

    def test_assets_container_must_be_an_object(self) -> None:
        for value in (None, [], "oops", 1, True):
            with self.subTest(value=value):
                data = copy.deepcopy(self.data)
                data["campaign"]["groups"][0]["ads"][0]["assets"] = value
                report = validator.validate_blueprint(data)
                self.assertIn("ASSETS_OBJECT", issue_codes(report, "errors"))

    def test_href_userinfo_is_rejected(self) -> None:
        self.data["campaign"]["groups"][0]["ads"][0]["href"] = (
            "https://user:password@example.invalid/landing"
        )
        report = validator.validate_blueprint(self.data)
        self.assertIn("HREF_USERINFO_FORBIDDEN", issue_codes(report, "errors"))

    def test_unsupported_schema_version_blocks_resolution(self) -> None:
        self.data["schema_version"] = "2.0"
        report = validator.validate_blueprint(self.data)
        self.assertFalse(report["valid"])
        self.assertIn("SCHEMA_VERSION", issue_codes(report, "errors"))

    def test_documented_portable_json_is_valid(self) -> None:
        workflow = (SKILL / "references" / "assembly-workflow.md").read_text(encoding="utf-8")
        match = re.search(r"```json\n(.*?)\n```", workflow, re.DOTALL)
        self.assertIsNotNone(match)
        documented = json.loads(match.group(1))
        report = validator.validate_blueprint(documented)
        self.assertTrue(report["valid"], report["errors"])

    def test_invalid_utf8_json_mode_returns_machine_readable_error(self) -> None:
        with tempfile.NamedTemporaryFile(suffix=".json") as handle:
            handle.write(b"\xff\xfe\x00")
            handle.flush()
            process = subprocess.run(
                [sys.executable, str(SCRIPTS / "validate_blueprint.py"), handle.name, "--json"],
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertEqual(1, process.returncode)
        report = json.loads(process.stdout)
        self.assertFalse(report["valid"])
        self.assertIn("INPUT", issue_codes(report, "errors"))

    def test_ui_api_gaps_and_secret_material_are_flagged(self) -> None:
        campaign = self.data["campaign"]
        group = campaign["groups"][0]
        campaign["map_geography"] = {"surface": "ui_only", "addresses": ["synthetic"]}
        group["tracking_params"] = {
            "logical_state": "override",
            "wire_state": "set",
            "value": "utm_content=group",
        }
        self.data["password"] = "synthetic-nonsecret-placeholder"
        report = validator.validate_blueprint(self.data)
        self.assertFalse(report["valid"])
        warning_codes = issue_codes(report, "warnings")
        self.assertIn("UI_ONLY_FIELD", warning_codes)
        self.assertIn("GROUP_TRACKING_API_GAP", warning_codes)
        self.assertIn("SECRET_KEY", issue_codes(report, "errors"))

    def test_cli_json_contract_and_exit_status(self) -> None:
        process = subprocess.run(
            [sys.executable, str(SCRIPTS / "validate_blueprint.py"), str(EXAMPLE), "--json"],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(0, process.returncode, process.stderr)
        report = json.loads(process.stdout)
        self.assertTrue(report["valid"])
        self.assertEqual("offline-read-only", report["safety"])


if __name__ == "__main__":
    unittest.main()
