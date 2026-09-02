#!/usr/bin/env python3
"""Validate and analyze a two-arm campaign A/B result for a binary metric.

The calculation is offline and read-only. It supports two independent binary
rates only and never authorizes rollout, budget, campaign, or account changes.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import date
from pathlib import Path
from statistics import NormalDist
from typing import Any


SCHEMA_VERSION = "experiment-result/1.0"
GATE_STATUSES = {"pass", "fail", "unknown"}
REQUIRED_GATES = {
    "randomized_audience_split",
    "proportional_budgets",
    "data_source_verified",
    "tracking_verified",
    "moderation_symmetry",
    "factor_isolation",
    "attribution_constant",
    "personalization_controlled",
    "no_mid_test_changes",
    "placement_strata_separate",
    "platform_learning_and_data_floor",
    "traffic_mix_reviewed",
}
ID_RE = re.compile(r"^[A-Z][A-Z0-9_-]{2,63}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
SECRET_KEYS = {
    "access_token",
    "api_key",
    "client_secret",
    "cookie",
    "oauth_token",
    "private_key",
    "refresh_token",
    "secret",
    "token",
}
SECRET_PATTERNS = (
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{16,}", re.IGNORECASE),
    re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
)


def issue(code: str, path: str, message: str) -> dict[str, str]:
    return {"code": code, "path": path, "message": message}


def nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_public_safety(value: Any, path: str, errors: list[dict[str, str]]) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = f"{path}.{key}"
            normalized = re.sub(r"[^a-z0-9]+", "_", str(key).lower()).strip("_")
            if normalized in SECRET_KEYS and child not in (None, "", [], {}):
                errors.append(issue("SECRET_KEY", child_path, "Secret-like fields must be empty or removed."))
            validate_public_safety(child, child_path, errors)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            validate_public_safety(child, f"{path}[{index}]", errors)
    elif isinstance(value, str):
        if any(pattern.search(value) for pattern in SECRET_PATTERNS):
            errors.append(issue("SECRET_PATTERN", path, "Value resembles secret material and must be removed."))


def validate_count_block(value: Any, path: str, errors: list[dict[str, str]]) -> None:
    if not isinstance(value, dict):
        errors.append(issue("COUNT_BLOCK", path, "Use an object with observations and outcomes."))
        return
    observations = value.get("observations")
    outcomes = value.get("outcomes")
    if isinstance(observations, bool) or not isinstance(observations, int) or observations <= 0:
        errors.append(issue("OBSERVATIONS", f"{path}.observations", "observations must be a positive integer."))
    if isinstance(outcomes, bool) or not isinstance(outcomes, int) or outcomes < 0:
        errors.append(issue("OUTCOMES", f"{path}.outcomes", "outcomes must be a non-negative integer."))
    if isinstance(observations, int) and not isinstance(observations, bool) and isinstance(outcomes, int) and not isinstance(outcomes, bool) and outcomes > observations:
        errors.append(issue("OUTCOMES_EXCEED_OBSERVATIONS", path, "outcomes cannot exceed observations."))


def validate_result(data: Any) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    if not isinstance(data, dict):
        return [issue("ROOT_OBJECT", "$", "Result root must be an object.")], warnings
    validate_public_safety(data, "$", errors)
    if data.get("schema_version") != SCHEMA_VERSION:
        errors.append(issue("SCHEMA_VERSION", "$.schema_version", f"Expected {SCHEMA_VERSION}."))
    if data.get("mode") != "review":
        errors.append(issue("MODE", "$.mode", "Experiment results use review mode."))
    if data.get("execute") is not False:
        errors.append(issue("LIVE_EXECUTION_FORBIDDEN", "$.execute", "This result contract requires execute=false."))
    if data.get("test_method") != "campaign_ab":
        errors.append(issue("TEST_METHOD", "$.test_method", "Only randomized campaign_ab results are supported."))

    hypothesis = data.get("hypothesis")
    if not isinstance(hypothesis, dict):
        errors.append(issue("HYPOTHESIS_OBJECT", "$.hypothesis", "Link the result to a frozen hypothesis snapshot."))
    else:
        if not nonempty(hypothesis.get("id")) or not ID_RE.fullmatch(hypothesis["id"]):
            errors.append(issue("HYPOTHESIS_ID", "$.hypothesis.id", "Use a stable uppercase hypothesis ID."))
        if not SHA256_RE.fullmatch(str(hypothesis.get("blueprint_sha256", ""))):
            errors.append(issue("HYPOTHESIS_SHA256", "$.hypothesis.blueprint_sha256", "Use the lowercase SHA-256 of the frozen blueprint."))
        if not nonempty(hypothesis.get("pre_registration_reference")):
            errors.append(issue("PREREGISTRATION_REFERENCE", "$.hypothesis.pre_registration_reference", "A pre-registration reference is required."))

    cutoff = data.get("analysis_cutoff")
    try:
        date.fromisoformat(cutoff)
    except (TypeError, ValueError):
        errors.append(issue("ANALYSIS_CUTOFF", "$.analysis_cutoff", "Use an ISO date in YYYY-MM-DD form."))

    source = data.get("data_source")
    if not isinstance(source, dict):
        errors.append(issue("DATA_SOURCE_OBJECT", "$.data_source", "Document the metric source and counting rules."))
    else:
        status = source.get("status")
        reference = source.get("reference")
        if status not in {"confirmed", "requires_confirmation"}:
            errors.append(issue("DATA_SOURCE_STATUS", "$.data_source.status", "Expected confirmed or requires_confirmation."))
        if status == "confirmed" and not nonempty(reference):
            errors.append(issue("DATA_SOURCE_REFERENCE", "$.data_source.reference", "Confirmed data requires a source reference."))
        if status == "requires_confirmation" and reference is not None:
            errors.append(issue("UNCONFIRMED_DATA_SOURCE", "$.data_source.reference", "Unconfirmed source requires reference=null."))
        for key in ("metric_definition", "deduplication_rule", "attribution_and_cutoff"):
            if not nonempty(source.get(key)):
                errors.append(issue("DATA_SOURCE_DETAIL", f"$.data_source.{key}", "A non-empty definition is required."))

    primary = data.get("primary_metric")
    if not isinstance(primary, dict):
        errors.append(issue("PRIMARY_METRIC_OBJECT", "$.primary_metric", "primary_metric must be an object."))
    else:
        if not nonempty(primary.get("name")):
            errors.append(issue("PRIMARY_METRIC_NAME", "$.primary_metric.name", "A metric name is required."))
        if primary.get("unit") != "binary_rate":
            errors.append(issue("PRIMARY_METRIC_UNIT", "$.primary_metric.unit", "Only binary_rate is supported."))
        if primary.get("direction") not in {"increase", "decrease"}:
            errors.append(issue("PRIMARY_DIRECTION", "$.primary_metric.direction", "Use increase or decrease."))
        alpha = primary.get("alpha")
        mde = primary.get("mde_absolute")
        if isinstance(alpha, bool) or not isinstance(alpha, (int, float)) or not 0 < alpha < 0.5:
            errors.append(issue("ALPHA_RANGE", "$.primary_metric.alpha", "alpha must be between 0 and 0.5."))
        if isinstance(mde, bool) or not isinstance(mde, (int, float)) or not 0 < mde < 1:
            errors.append(issue("MDE_RANGE", "$.primary_metric.mde_absolute", "mde_absolute must be between 0 and 1."))

    readiness = data.get("readiness")
    if not isinstance(readiness, dict):
        errors.append(issue("READINESS_OBJECT", "$.readiness", "readiness must be an object."))
    else:
        for key in ("planned_sample_per_variant", "planned_minimum_exposure_days", "actual_exposure_days", "full_business_cycles"):
            value = readiness.get(key)
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                errors.append(issue("READINESS_POSITIVE_INTEGER", f"$.readiness.{key}", "Use a positive integer."))
        maturation_days = readiness.get("maturation_window_days")
        if isinstance(maturation_days, bool) or not isinstance(maturation_days, int) or maturation_days < 0:
            errors.append(issue("MATURATION_DAYS", "$.readiness.maturation_window_days", "Use a non-negative integer."))
        if not isinstance(readiness.get("maturation_complete"), bool):
            errors.append(issue("MATURATION_COMPLETE", "$.readiness.maturation_complete", "Use a boolean."))

    allocation = data.get("allocation_check")
    if not isinstance(allocation, dict):
        errors.append(issue("ALLOCATION_CHECK_OBJECT", "$.allocation_check", "Record expected and observed assignment counts."))
    else:
        if not nonempty(allocation.get("unit")):
            errors.append(issue("ALLOCATION_UNIT", "$.allocation_check.unit", "Name the randomization/assignment unit."))
        expected = allocation.get("expected_percent")
        observed = allocation.get("observed")
        if not isinstance(expected, dict):
            errors.append(issue("EXPECTED_ALLOCATION", "$.allocation_check.expected_percent", "Declare control and variant percentages."))
        else:
            control_percent = expected.get("control")
            variant_percent = expected.get("variant")
            numeric = all(isinstance(item, (int, float)) and not isinstance(item, bool) and item > 0 for item in (control_percent, variant_percent))
            if not numeric or abs(float(control_percent) + float(variant_percent) - 100) > 1e-9:
                errors.append(issue("EXPECTED_ALLOCATION_SUM", "$.allocation_check.expected_percent", "Positive percentages must sum to 100."))
        if not isinstance(observed, dict):
            errors.append(issue("OBSERVED_ALLOCATION", "$.allocation_check.observed", "Declare observed control and variant assignment counts."))
        else:
            for role in ("control", "variant"):
                count = observed.get(role)
                if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
                    errors.append(issue("OBSERVED_ALLOCATION_COUNT", f"$.allocation_check.observed.{role}", "Use a positive integer."))
        srm_alpha = allocation.get("srm_alpha")
        if isinstance(srm_alpha, bool) or not isinstance(srm_alpha, (int, float)) or not 0 < srm_alpha < 0.5:
            errors.append(issue("SRM_ALPHA", "$.allocation_check.srm_alpha", "srm_alpha must be between 0 and 0.5."))

    variants = data.get("variants")
    if not isinstance(variants, list) or len(variants) != 2:
        errors.append(issue("TWO_VARIANTS", "$.variants", "Exactly one control and one variant are required."))
    else:
        roles: list[str] = []
        for index, variant in enumerate(variants):
            path = f"$.variants[{index}]"
            if not isinstance(variant, dict):
                errors.append(issue("VARIANT_OBJECT", path, "Each variant must be an object."))
                continue
            roles.append(str(variant.get("role", "")))
            if not nonempty(variant.get("name")):
                errors.append(issue("VARIANT_NAME", f"{path}.name", "A variant name is required."))
            validate_count_block(variant, path, errors)
        if sorted(roles) != ["control", "variant"]:
            errors.append(issue("VARIANT_ROLES", "$.variants", "Roles must be exactly control and variant."))

    gates = data.get("validity_gates")
    if not isinstance(gates, list):
        errors.append(issue("VALIDITY_GATES_LIST", "$.validity_gates", "validity_gates must be a list."))
    else:
        seen: set[str] = set()
        for index, gate in enumerate(gates):
            path = f"$.validity_gates[{index}]"
            if not isinstance(gate, dict):
                errors.append(issue("VALIDITY_GATE_OBJECT", path, "Each gate must be an object."))
                continue
            name = gate.get("name")
            status = gate.get("status")
            if not nonempty(name):
                errors.append(issue("VALIDITY_GATE_NAME", f"{path}.name", "A gate name is required."))
            elif name in seen:
                errors.append(issue("DUPLICATE_VALIDITY_GATE", f"{path}.name", f"Duplicate gate {name}."))
            else:
                seen.add(name)
            if status not in GATE_STATUSES:
                errors.append(issue("VALIDITY_GATE_STATUS", f"{path}.status", f"Expected one of {sorted(GATE_STATUSES)}."))
            if status in {"pass", "fail"} and not nonempty(gate.get("evidence")):
                errors.append(issue("VALIDITY_GATE_EVIDENCE", f"{path}.evidence", "Pass/fail requires evidence."))
        missing = REQUIRED_GATES - seen
        if missing:
            errors.append(issue("MISSING_VALIDITY_GATES", "$.validity_gates", f"Missing gates: {sorted(missing)}."))

    guardrails = data.get("guardrails")
    if not isinstance(guardrails, list) or not guardrails:
        errors.append(issue("GUARDRAILS_LIST", "$.guardrails", "At least one guardrail is required."))
    else:
        seen_guardrails: set[str] = set()
        for index, guardrail in enumerate(guardrails):
            path = f"$.guardrails[{index}]"
            if not isinstance(guardrail, dict):
                errors.append(issue("GUARDRAIL_OBJECT", path, "Each guardrail must be an object."))
                continue
            name = guardrail.get("name")
            if not nonempty(name):
                errors.append(issue("GUARDRAIL_NAME", f"{path}.name", "A guardrail name is required."))
            elif name in seen_guardrails:
                errors.append(issue("DUPLICATE_GUARDRAIL", f"{path}.name", f"Duplicate guardrail {name}."))
            else:
                seen_guardrails.add(name)
            if guardrail.get("unit") != "binary_rate":
                errors.append(issue("GUARDRAIL_UNIT", f"{path}.unit", "Only binary_rate guardrails are supported."))
            if guardrail.get("direction") not in {"not_increase", "not_decrease"}:
                errors.append(issue("GUARDRAIL_DIRECTION", f"{path}.direction", "Use not_increase or not_decrease."))
            threshold = guardrail.get("max_absolute_change")
            if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not 0 <= threshold < 1:
                errors.append(issue("GUARDRAIL_THRESHOLD", f"{path}.max_absolute_change", "Use a number from 0 inclusive to 1 exclusive."))
            validate_count_block(guardrail.get("control"), f"{path}.control", errors)
            validate_count_block(guardrail.get("variant"), f"{path}.variant", errors)

    if not nonempty(data.get("notes")):
        errors.append(issue("NOTES", "$.notes", "Document whether data is synthetic and record material context."))
    return errors, warnings


def rate(block: dict[str, int]) -> float:
    return block["outcomes"] / block["observations"]


def wilson_interval(outcomes: int, observations: int, z: float) -> tuple[float, float]:
    proportion = outcomes / observations
    denominator = 1 + z * z / observations
    center = (proportion + z * z / (2 * observations)) / denominator
    half = z * math.sqrt(
        proportion * (1 - proportion) / observations
        + z * z / (4 * observations * observations)
    ) / denominator
    return max(0.0, center - half), min(1.0, center + half)


def analyze_binary(control: dict[str, int], variant: dict[str, int], alpha: float) -> dict[str, Any]:
    control_rate = rate(control)
    variant_rate = rate(variant)
    difference = variant_rate - control_rate
    pooled = (control["outcomes"] + variant["outcomes"]) / (
        control["observations"] + variant["observations"]
    )
    standard_error = math.sqrt(
        pooled
        * (1 - pooled)
        * (1 / control["observations"] + 1 / variant["observations"])
    )
    z_score = difference / standard_error if standard_error else 0.0
    p_value = math.erfc(abs(z_score) / math.sqrt(2)) if standard_error else 1.0
    critical = NormalDist().inv_cdf(1 - alpha / 2)
    control_interval = wilson_interval(control["outcomes"], control["observations"], critical)
    variant_interval = wilson_interval(variant["outcomes"], variant["observations"], critical)
    lower = difference - math.sqrt(
        (variant_rate - variant_interval[0]) ** 2
        + (control_interval[1] - control_rate) ** 2
    )
    upper = difference + math.sqrt(
        (variant_interval[1] - variant_rate) ** 2
        + (control_rate - control_interval[0]) ** 2
    )
    return {
        "control_rate": control_rate,
        "variant_rate": variant_rate,
        "absolute_difference": difference,
        "relative_lift": difference / control_rate if control_rate else None,
        "z_score": z_score,
        "two_sided_p_value": p_value,
        "difference_confidence_interval": [lower, upper],
        "confidence_interval_method": "Newcombe-Wilson score interval without continuity correction",
    }


def arm_by_role(data: dict[str, Any], role: str) -> dict[str, Any]:
    return next(item for item in data["variants"] if item["role"] == role)


def sample_ratio_mismatch(allocation: dict[str, Any]) -> dict[str, Any]:
    expected_probability = allocation["expected_percent"]["control"] / 100
    control = allocation["observed"]["control"]
    variant = allocation["observed"]["variant"]
    total = control + variant
    expected_control = total * expected_probability
    standard_error = math.sqrt(total * expected_probability * (1 - expected_probability))
    z_score = (control - expected_control) / standard_error if standard_error else 0.0
    p_value = math.erfc(abs(z_score) / math.sqrt(2)) if standard_error else 1.0
    return {
        "unit": allocation["unit"],
        "control_observed": control,
        "variant_observed": variant,
        "control_expected": expected_control,
        "z_score": z_score,
        "two_sided_p_value": p_value,
        "alpha": allocation["srm_alpha"],
        "mismatch_detected": p_value < allocation["srm_alpha"],
        "method": "large-sample binomial assignment-ratio check",
    }


def analyze_result(data: dict[str, Any]) -> dict[str, Any]:
    errors, warnings = validate_result(data)
    if errors:
        return {"valid": False, "errors": errors, "warnings": warnings}

    primary = data["primary_metric"]
    control = arm_by_role(data, "control")
    variant = arm_by_role(data, "variant")
    stats = analyze_binary(control, variant, primary["alpha"])
    srm = sample_ratio_mismatch(data["allocation_check"])

    weak_cells = []
    for arm in (control, variant):
        if arm["outcomes"] < 10 or arm["observations"] - arm["outcomes"] < 10:
            weak_cells.append(arm["role"])
    if weak_cells:
        warnings.append(
            issue(
                "LARGE_SAMPLE_ASSUMPTION_WEAK",
                "$.variants",
                f"Fewer than 10 outcomes or non-outcomes in: {sorted(weak_cells)}; do not use the normal approximation for a decision.",
            )
        )

    gates = {item["name"]: item for item in data["validity_gates"]}
    failed_gates = sorted(name for name, item in gates.items() if item["status"] == "fail")
    unknown_gates = sorted(name for name, item in gates.items() if item["status"] == "unknown")
    if data["data_source"]["status"] != "confirmed":
        unknown_gates.append("data_source_status")
    if srm["mismatch_detected"]:
        failed_gates.append("sample_ratio_mismatch")
    failed_gates = sorted(set(failed_gates))

    readiness = data["readiness"]
    readiness_reasons = []
    if any(arm["observations"] < readiness["planned_sample_per_variant"] for arm in (control, variant)):
        readiness_reasons.append("planned_sample_not_reached")
    if readiness["actual_exposure_days"] < readiness["planned_minimum_exposure_days"]:
        readiness_reasons.append("minimum_exposure_not_reached")
    if readiness["full_business_cycles"] < 2:
        readiness_reasons.append("fewer_than_two_full_business_cycles")
    if not readiness["maturation_complete"]:
        readiness_reasons.append("conversion_maturation_incomplete")
    if weak_cells:
        readiness_reasons.append("large_sample_assumption_weak")

    guardrail_results = []
    triggered_guardrails = []
    for guardrail in data["guardrails"]:
        control_rate = rate(guardrail["control"])
        variant_rate = rate(guardrail["variant"])
        difference = variant_rate - control_rate
        threshold = guardrail["max_absolute_change"]
        triggered = (
            guardrail["direction"] == "not_increase" and difference > threshold
        ) or (
            guardrail["direction"] == "not_decrease" and difference < -threshold
        )
        guardrail_results.append(
            {
                "name": guardrail["name"],
                "control_rate": control_rate,
                "variant_rate": variant_rate,
                "absolute_difference": difference,
                "threshold": threshold,
                "triggered": triggered,
                "method": "predeclared hard threshold; no significance claim",
            }
        )
        if triggered:
            triggered_guardrails.append(guardrail["name"])

    reasons: list[str] = []
    if failed_gates or unknown_gates:
        decision = "invalid"
        reasons.extend(f"failed_gate:{name}" for name in failed_gates)
        reasons.extend(f"unknown_gate:{name}" for name in sorted(set(unknown_gates)))
    elif triggered_guardrails:
        decision = "loser"
        reasons.extend(f"guardrail_triggered:{name}" for name in triggered_guardrails)
    elif readiness_reasons:
        decision = "inconclusive"
        reasons.extend(readiness_reasons)
    else:
        desired_effect = stats["absolute_difference"] if primary["direction"] == "increase" else -stats["absolute_difference"]
        significant = stats["two_sided_p_value"] < primary["alpha"]
        if significant and desired_effect < 0:
            decision = "loser"
            reasons.append("statistically_significant_effect_in_wrong_direction")
        elif significant and desired_effect >= primary["mde_absolute"]:
            decision = "winner"
            reasons.append("statistically_and_practically_significant_primary_effect")
        elif significant:
            decision = "inconclusive"
            reasons.append("statistically_detectable_but_below_mde")
        else:
            decision = "inconclusive"
            reasons.append("primary_effect_not_statistically_significant")

    return {
        "valid": True,
        "decision": decision,
        "reasons": reasons,
        "primary": stats,
        "readiness": {
            "ready": not readiness_reasons,
            "reasons": readiness_reasons,
            "planned_sample_per_variant": readiness["planned_sample_per_variant"],
            "observed_sample": {
                "control": control["observations"],
                "variant": variant["observations"],
            },
        },
        "validity": {
            "all_pass": not failed_gates and not unknown_gates,
            "failed": failed_gates,
            "unknown": sorted(set(unknown_gates)),
            "sample_ratio_check": srm,
        },
        "guardrails": guardrail_results,
        "warnings": warnings,
        "analysis_method": "two-sided pooled two-proportion z test plus Newcombe-Wilson difference interval",
        "limitations": [
            "Two independent binary rates only.",
            "Not valid for CPA, revenue, AOV, profit, repeated users, clustered observations, adaptive screening, or peeking-adjusted inference.",
            "The sample-ratio check must use the actual randomization unit, not a downstream denominator changed by the treatment.",
            "A winner is a review decision candidate and never authorizes rollout or a Yandex Direct write.",
        ],
        "decision_authorizes_rollout": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="Experiment Result JSON")
    parser.add_argument("--json", action="store_true", help="Emit JSON")
    args = parser.parse_args(argv)
    try:
        data = json.loads(args.path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    result = analyze_result(data)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif not result["valid"]:
        for finding in result["errors"]:
            print(f"ERROR {finding['code']} {finding['path']}: {finding['message']}")
    else:
        print(f"decision: {result['decision']}")
        print(f"reasons: {', '.join(result['reasons'])}")
        print(f"control_rate: {result['primary']['control_rate']:.6f}")
        print(f"variant_rate: {result['primary']['variant_rate']:.6f}")
        print(f"absolute_difference: {result['primary']['absolute_difference']:.6f}")
        print(f"two_sided_p_value: {result['primary']['two_sided_p_value']:.6g}")
        print("decision_authorizes_rollout: false")
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
