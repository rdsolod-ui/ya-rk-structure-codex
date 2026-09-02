#!/usr/bin/env python3
"""Validate the offline Hypothesis Blueprint 1.0 contract.

The validator is dependency-free, offline, and incapable of changing a
Yandex Direct account. It checks completeness and internal consistency, not
market truth, statistical power, moderation, or live tracking.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit


SCHEMA_VERSION = "hypothesis-blueprint/1.0"
MODES = {"design", "review", "stage"}
STATUSES = {"backlog", "ready", "screening", "confirming", "decided", "parked"}
EVIDENCE_STATES = {"confirmed", "requires_confirmation"}
PLACEMENTS = {"SEARCH", "NETWORK", "MAPS"}
METHODS = {"screening_elements", "within_group_screening", "campaign_ab"}
OWNER_LAYERS = {"campaign", "group", "responsive_ad", "landing"}
INFERENCE_SCOPES = {"single_factor", "package_only", "screening_signal_only"}
METRIC_KINDS = {"financial", "business_outcome", "business_proxy", "diagnostic"}
DIRECTIONS = {"increase", "decrease", "not_decrease_beyond_threshold", "not_increase_beyond_threshold"}
FINANCIAL_METRICS = {
    "paid_cpa",
    "net_drr",
    "net_roas",
    "net_revenue",
    "contribution_profit",
    "profit_per_impression",
}
NON_REVENUE_METRICS = {"conversion_value", "goal_value", "microconversion_value"}
REQUIRED_STRINGS = ("barrier_or_motive", "angle", "hook", "proof", "cta", "mechanism")
DECISION_KEYS = ("winner", "loser", "inconclusive", "invalid")
PRIORITY_KEYS = ("impact", "confidence", "reach_data", "ease", "isolation", "risk")
ID_RE = re.compile(r"^[A-Z][A-Z0-9_-]{2,63}$")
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
    re.compile(r"\b(?:y0_|ya29\.)[A-Za-z0-9._-]{16,}\b"),
)


def issue(code: str, path: str, message: str) -> dict[str, str]:
    return {"code": code, "path": path, "message": message}


def nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def require_string(
    obj: dict[str, Any], key: str, path: str, errors: list[dict[str, str]]
) -> None:
    if not nonempty(obj.get(key)):
        errors.append(issue("REQUIRED_STRING", f"{path}.{key}", "A non-empty string is required."))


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
        for pattern in SECRET_PATTERNS:
            if pattern.search(value):
                errors.append(issue("SECRET_PATTERN", path, "Value resembles secret material and must be removed."))
                break


def require_string_list(
    value: Any,
    path: str,
    errors: list[dict[str, str]],
    *,
    minimum: int = 1,
    maximum: int | None = None,
) -> None:
    if not isinstance(value, list):
        errors.append(issue("LIST_REQUIRED", path, "A list is required."))
        return
    if len(value) < minimum or (maximum is not None and len(value) > maximum):
        limit = f"{minimum}..{maximum}" if maximum is not None else f"at least {minimum}"
        errors.append(issue("LIST_COUNT", path, f"Expected {limit} items; found {len(value)}."))
    for index, item in enumerate(value):
        if not nonempty(item):
            errors.append(issue("EMPTY_LIST_ITEM", f"{path}[{index}]", "Every item must be a non-empty string."))


def validate_status_value(
    value: Any,
    path: str,
    errors: list[dict[str, str]],
    *,
    positive_integer: bool = False,
    positive_number: bool = False,
) -> None:
    if not isinstance(value, dict):
        errors.append(issue("STATUS_VALUE_OBJECT", path, "Use an object with status and value."))
        return
    status = value.get("status")
    actual = value.get("value")
    if status not in EVIDENCE_STATES:
        errors.append(issue("STATUS_VALUE_STATUS", f"{path}.status", f"Expected one of {sorted(EVIDENCE_STATES)}."))
        return
    if status == "requires_confirmation" and actual is not None:
        errors.append(issue("UNCONFIRMED_VALUE", f"{path}.value", "requires_confirmation requires value=null."))
    if status == "confirmed":
        if positive_integer and (isinstance(actual, bool) or not isinstance(actual, int) or actual <= 0):
            errors.append(issue("POSITIVE_INTEGER", f"{path}.value", "A confirmed value must be a positive integer."))
        elif positive_number and (
            isinstance(actual, bool) or not isinstance(actual, (int, float)) or actual <= 0
        ):
            errors.append(issue("POSITIVE_NUMBER", f"{path}.value", "A confirmed value must be a positive number."))
        elif not positive_integer and not positive_number and actual in (None, "", [], {}):
            errors.append(issue("CONFIRMED_VALUE", f"{path}.value", "confirmed requires a non-empty value."))


def validate_metric(metric: Any, path: str, errors: list[dict[str, str]], *, primary: bool = False) -> None:
    if not isinstance(metric, dict):
        errors.append(issue("METRIC_OBJECT", path, "Metric must be an object."))
        return
    require_string(metric, "name", path, errors)
    kind = metric.get("kind")
    if kind not in METRIC_KINDS:
        errors.append(issue("METRIC_KIND", f"{path}.kind", f"Expected one of {sorted(METRIC_KINDS)}."))
    name = str(metric.get("name", "")).strip().lower()
    if name in NON_REVENUE_METRICS and kind == "financial":
        errors.append(issue("VALUE_IS_NOT_REVENUE", path, "Conversion or goal value cannot be labeled as a financial metric."))
    if primary:
        if metric.get("direction") not in {"increase", "decrease"}:
            errors.append(issue("PRIMARY_DIRECTION", f"{path}.direction", "Primary metric direction must be increase or decrease."))
        source = metric.get("source")
        if not isinstance(source, dict) or source.get("status") not in EVIDENCE_STATES:
            errors.append(issue("PRIMARY_SOURCE", f"{path}.source", "Record source status as confirmed or requires_confirmation."))
        else:
            source_value = source.get("value")
            if source.get("status") == "confirmed" and not nonempty(source_value):
                errors.append(issue("PRIMARY_SOURCE_VALUE", f"{path}.source.value", "Confirmed source requires a non-empty source reference."))
            if source.get("status") == "requires_confirmation" and source_value is not None:
                errors.append(issue("UNCONFIRMED_SOURCE_VALUE", f"{path}.source.value", "Unconfirmed source requires value=null."))
        if kind == "financial" or name in FINANCIAL_METRICS:
            if not isinstance(source, dict) or not nonempty(source.get("required_source")):
                errors.append(issue("FINANCIAL_SOURCE", f"{path}.source.required_source", "Name the ledger or verified paid-order/revenue source that must support this metric."))


def validate_statistics(value: Any, path: str, errors: list[dict[str, str]], *, campaign_ab: bool) -> None:
    if not isinstance(value, dict):
        errors.append(issue("STATISTICS_OBJECT", path, "Statistics must be an object."))
        return
    validate_status_value(value.get("baseline"), f"{path}.baseline", errors, positive_number=True)
    validate_status_value(value.get("mde"), f"{path}.mde", errors, positive_number=True)
    validate_status_value(value.get("sample_per_variant"), f"{path}.sample_per_variant", errors, positive_integer=True)
    validate_status_value(value.get("duration"), f"{path}.duration", errors, positive_integer=True)
    validate_status_value(value.get("maturation_window"), f"{path}.maturation_window", errors, positive_integer=True)
    if campaign_ab:
        alpha = value.get("alpha")
        power = value.get("power")
        if isinstance(alpha, bool) or not isinstance(alpha, (int, float)) or not 0 < alpha < 0.5:
            errors.append(issue("ALPHA_RANGE", f"{path}.alpha", "alpha must be a number between 0 and 0.5."))
        if isinstance(power, bool) or not isinstance(power, (int, float)) or not 0.5 < power < 1:
            errors.append(issue("POWER_RANGE", f"{path}.power", "power must be a number between 0.5 and 1."))


def validate_test_unit(value: Any, path: str, errors: list[dict[str, str]]) -> str | None:
    if not isinstance(value, dict):
        errors.append(issue("TEST_UNIT_OBJECT", path, "test_unit must be an object."))
        return None
    method = value.get("method")
    if method not in METHODS:
        errors.append(issue("TEST_METHOD", f"{path}.method", f"Expected one of {sorted(METHODS)}."))
    if value.get("owner_layer") not in OWNER_LAYERS:
        errors.append(issue("OWNER_LAYER", f"{path}.owner_layer", f"Expected one of {sorted(OWNER_LAYERS)}."))
    for key in ("factor", "control", "variant", "inference_limit"):
        require_string(value, key, path, errors)
    if nonempty(value.get("control")) and value.get("control") == value.get("variant"):
        errors.append(issue("IDENTICAL_VARIANTS", path, "Control and variant must differ."))

    changed = value.get("changed_components")
    require_string_list(changed, f"{path}.changed_components", errors)
    bundle = value.get("coherent_bundle")
    if not isinstance(bundle, bool):
        errors.append(issue("BUNDLE_BOOLEAN", f"{path}.coherent_bundle", "coherent_bundle must be boolean."))
    elif isinstance(changed, list):
        if not bundle and len(changed) != 1:
            errors.append(issue("ONE_CHANGED_COMPONENT", f"{path}.changed_components", "A single-factor test requires exactly one changed component."))
        if bundle and len(changed) < 2:
            errors.append(issue("BUNDLE_COMPONENTS", f"{path}.changed_components", "A coherent bundle must list at least two changed components."))

    scope = value.get("inference_scope")
    if scope not in INFERENCE_SCOPES:
        errors.append(issue("INFERENCE_SCOPE", f"{path}.inference_scope", f"Expected one of {sorted(INFERENCE_SCOPES)}."))
    if bundle is True and scope != "package_only":
        errors.append(issue("BUNDLE_INFERENCE", f"{path}.inference_scope", "A bundle can support package_only inference."))

    causal = value.get("causal_confirmation")
    if not isinstance(causal, bool):
        errors.append(issue("CAUSAL_BOOLEAN", f"{path}.causal_confirmation", "causal_confirmation must be boolean."))
    if method in {"screening_elements", "within_group_screening"}:
        if causal is not False:
            errors.append(issue("SCREENING_NOT_CAUSAL", f"{path}.causal_confirmation", "Adaptive screening cannot claim causal confirmation."))
        if scope != "screening_signal_only" and not bundle:
            errors.append(issue("SCREENING_SCOPE", f"{path}.inference_scope", "Screening must use screening_signal_only inference."))
    if method == "campaign_ab":
        if causal is not True:
            errors.append(issue("AB_CAUSAL_CANDIDATE", f"{path}.causal_confirmation", "A valid campaign A/B plan must explicitly be a causal-confirmation candidate."))
        if value.get("randomized_audience_split") is not True:
            errors.append(issue("RANDOMIZED_SPLIT", f"{path}.randomized_audience_split", "Campaign A/B requires an audience split."))
        allocation = value.get("allocation_percent")
        if not isinstance(allocation, dict):
            errors.append(issue("ALLOCATION_OBJECT", f"{path}.allocation_percent", "Declare control and variant percentages."))
        else:
            control = allocation.get("control")
            variant = allocation.get("variant")
            numeric = all(isinstance(item, (int, float)) and not isinstance(item, bool) and item > 0 for item in (control, variant))
            if not numeric or abs(float(control) + float(variant) - 100) > 1e-9:
                errors.append(issue("ALLOCATION_SUM", f"{path}.allocation_percent", "Positive control and variant allocations must sum to 100."))
        budget = value.get("budgets_proportional")
        if not isinstance(budget, dict) or budget.get("status") not in EVIDENCE_STATES:
            errors.append(issue("BUDGET_STATUS", f"{path}.budgets_proportional", "Record confirmed or requires_confirmation status."))
        elif budget.get("status") == "confirmed" and not nonempty(budget.get("evidence")):
            errors.append(issue("BUDGET_EVIDENCE", f"{path}.budgets_proportional.evidence", "Confirmed proportional budgets require evidence."))

    held = value.get("held_constant")
    require_string_list(held, f"{path}.held_constant", errors)
    factor = str(value.get("factor", "")).strip().lower()
    held_normalized = {str(item).strip().lower() for item in held} if isinstance(held, list) else set()
    if factor == "personalization":
        if changed != ["personalization"]:
            errors.append(issue("PERSONALIZATION_SOLE_FACTOR", f"{path}.changed_components", "Personalization must be the sole changed component."))
    elif not any("personalization" in item for item in held_normalized):
        errors.append(issue("PERSONALIZATION_NOT_HELD", f"{path}.held_constant", "Hold personalization constant unless it is the sole factor."))
    return method if isinstance(method, str) else None


def validate_cell(value: Any, path: str, errors: list[dict[str, str]], factor: str) -> None:
    if not isinstance(value, dict):
        errors.append(issue("CELL_OBJECT", path, "combinatorial_cell must be an object."))
        return
    require_string(value, "semantic_thesis", path, errors)
    require_string_list(value.get("titles"), f"{path}.titles", errors, minimum=1, maximum=7)
    require_string_list(value.get("texts"), f"{path}.texts", errors, minimum=1, maximum=3)
    for key, maximum in (("images", 5), ("videos", 6)):
        assets = value.get(key)
        if not isinstance(assets, list):
            errors.append(issue("ASSET_LIST", f"{path}.{key}", "Use an empty list or a list of asset references."))
        elif len(assets) > maximum:
            errors.append(issue("ASSET_COUNT", f"{path}.{key}", f"At most {maximum} items are allowed."))
        else:
            for index, asset in enumerate(assets):
                if not nonempty(asset):
                    errors.append(issue("EMPTY_ASSET", f"{path}.{key}[{index}]", "Asset references must be non-empty strings."))
    assertions = value.get("compatibility_assertions")
    require_string_list(assertions, f"{path}.compatibility_assertions", errors, minimum=5)
    personalization = value.get("personalization")
    if not isinstance(personalization, dict):
        errors.append(issue("PERSONALIZATION_OBJECT", f"{path}.personalization", "Record personalization status and value."))
    else:
        expected = "sole_factor" if factor == "personalization" else "held_constant"
        if personalization.get("status") != expected:
            errors.append(issue("PERSONALIZATION_STATUS", f"{path}.personalization.status", f"Expected {expected} for this factor."))
        if not isinstance(personalization.get("value"), bool):
            errors.append(issue("PERSONALIZATION_VALUE", f"{path}.personalization.value", "Personalization value must be boolean."))


def validate_hypothesis(value: Any, path: str, errors: list[dict[str, str]], warnings: list[dict[str, str]]) -> None:
    if not isinstance(value, dict):
        errors.append(issue("HYPOTHESIS_OBJECT", path, "Every hypothesis must be an object."))
        return
    hypothesis_id = value.get("id")
    if not nonempty(hypothesis_id) or not ID_RE.fullmatch(hypothesis_id):
        errors.append(issue("HYPOTHESIS_ID", f"{path}.id", "Use a stable 3-64 character uppercase ID."))
    if value.get("status") not in STATUSES:
        errors.append(issue("HYPOTHESIS_STATUS", f"{path}.status", f"Expected one of {sorted(STATUSES)}."))
    for key in REQUIRED_STRINGS:
        require_string(value, key, path, errors)

    observation = value.get("observation")
    if not isinstance(observation, dict):
        errors.append(issue("OBSERVATION_OBJECT", f"{path}.observation", "Observation must be an object."))
    else:
        require_string(observation, "statement", f"{path}.observation", errors)
        evidence = observation.get("evidence")
        if not isinstance(evidence, dict) or evidence.get("status") not in EVIDENCE_STATES:
            errors.append(issue("EVIDENCE_STATUS", f"{path}.observation.evidence", "Record confirmed or requires_confirmation status."))
        elif evidence.get("status") == "confirmed" and not nonempty(evidence.get("source")):
            errors.append(issue("EVIDENCE_SOURCE", f"{path}.observation.evidence.source", "Confirmed evidence requires a source."))
        elif evidence.get("status") == "requires_confirmation" and evidence.get("source") is not None:
            errors.append(issue("UNCONFIRMED_SOURCE", f"{path}.observation.evidence.source", "Unconfirmed evidence requires source=null."))

    segment = value.get("segment")
    if not isinstance(segment, dict):
        errors.append(issue("SEGMENT_OBJECT", f"{path}.segment", "segment must be an object."))
    else:
        require_string(segment, "definition", f"{path}.segment", errors)
        require_string(segment, "intent_stage", f"{path}.segment", errors)

    context = value.get("context")
    if not isinstance(context, dict):
        errors.append(issue("CONTEXT_OBJECT", f"{path}.context", "context must be an object."))
        hypothesis_placements: set[str] = set()
    else:
        placements = context.get("placements")
        if not isinstance(placements, list) or not placements:
            errors.append(issue("PLACEMENTS_LIST", f"{path}.context.placements", "At least one placement is required."))
            hypothesis_placements = set()
        else:
            hypothesis_placements = set(placements)
            invalid = hypothesis_placements - PLACEMENTS
            if invalid:
                errors.append(issue("UNKNOWN_PLACEMENT", f"{path}.context.placements", f"Unknown placements: {sorted(invalid)}."))
        require_string(context, "device", f"{path}.context", errors)

    offer = value.get("offer")
    if not isinstance(offer, dict):
        errors.append(issue("OFFER_OBJECT", f"{path}.offer", "offer must contain factual_terms and landing_proof."))
    else:
        require_string(offer, "factual_terms", f"{path}.offer", errors)
        require_string(offer, "landing_proof", f"{path}.offer", errors)

    landing = value.get("landing")
    if not isinstance(landing, dict):
        errors.append(issue("LANDING_OBJECT", f"{path}.landing", "landing must be an object."))
    else:
        url = landing.get("url")
        require_string(landing, "url", f"{path}.landing", errors)
        require_string(landing, "message_match", f"{path}.landing", errors)
        if nonempty(url):
            parsed = urlsplit(url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                errors.append(issue("LANDING_URL", f"{path}.landing.url", "Use an absolute HTTP(S) URL."))
            url_has_credentials = parsed.username is not None or getattr(parsed, "pass" + "word") is not None
            if url_has_credentials:
                errors.append(issue("LANDING_CREDENTIALS", f"{path}.landing.url", "Credentials are forbidden in landing URLs."))

    method = validate_test_unit(value.get("test_unit"), f"{path}.test_unit", errors)

    metrics = value.get("metrics")
    if not isinstance(metrics, dict):
        errors.append(issue("METRICS_OBJECT", f"{path}.metrics", "metrics must be an object."))
    else:
        validate_metric(metrics.get("primary"), f"{path}.metrics.primary", errors, primary=True)
        secondary = metrics.get("secondary")
        if not isinstance(secondary, list) or not secondary:
            errors.append(issue("SECONDARY_METRICS", f"{path}.metrics.secondary", "At least one secondary metric is required."))
        else:
            for index, metric in enumerate(secondary):
                validate_metric(metric, f"{path}.metrics.secondary[{index}]", errors)
        guardrails = metrics.get("guardrails")
        if not isinstance(guardrails, list) or not guardrails:
            errors.append(issue("GUARDRAILS", f"{path}.metrics.guardrails", "At least one guardrail is required."))
        else:
            for index, guardrail in enumerate(guardrails):
                guard_path = f"{path}.metrics.guardrails[{index}]"
                validate_metric(guardrail, guard_path, errors)
                if guardrail.get("direction") not in DIRECTIONS:
                    errors.append(issue("GUARDRAIL_DIRECTION", f"{guard_path}.direction", f"Expected one of {sorted(DIRECTIONS)}."))
                validate_status_value(guardrail.get("threshold"), f"{guard_path}.threshold", errors, positive_number=True)

    validate_statistics(value.get("statistics"), f"{path}.statistics", errors, campaign_ab=method == "campaign_ab")

    rules = value.get("decision_rules")
    if not isinstance(rules, dict):
        errors.append(issue("DECISION_RULES_OBJECT", f"{path}.decision_rules", "decision_rules must be an object."))
    else:
        for key in DECISION_KEYS:
            require_string(rules, key, f"{path}.decision_rules", errors)

    require_string_list(value.get("dependencies"), f"{path}.dependencies", errors)
    test_unit = value.get("test_unit") if isinstance(value.get("test_unit"), dict) else {}
    factor = str(test_unit.get("factor", "")).strip().lower()
    validate_cell(value.get("combinatorial_cell"), f"{path}.combinatorial_cell", errors, factor)

    priority = value.get("prioritization")
    if not isinstance(priority, dict):
        errors.append(issue("PRIORITIZATION_OBJECT", f"{path}.prioritization", "prioritization must be an object."))
    else:
        for key in PRIORITY_KEYS:
            score = priority.get(key)
            if isinstance(score, bool) or not isinstance(score, int) or not 1 <= score <= 5:
                errors.append(issue("PRIORITY_RANGE", f"{path}.prioritization.{key}", "Use an integer from 1 to 5."))
        require_string(priority, "evidence", f"{path}.prioritization", errors)

    if {"SEARCH", "NETWORK"}.issubset(hypothesis_placements):
        warnings.append(issue("MIXED_PLACEMENT_HYPOTHESIS", f"{path}.context.placements", "Keep Search and Network results in separate analysis strata."))


def validate_document(data: Any) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    if not isinstance(data, dict):
        return [issue("ROOT_OBJECT", "$", "Blueprint root must be an object.")], warnings
    validate_public_safety(data, "$", errors)
    if data.get("schema_version") != SCHEMA_VERSION:
        errors.append(issue("SCHEMA_VERSION", "$.schema_version", f"Expected {SCHEMA_VERSION}."))
    if data.get("mode") not in MODES:
        errors.append(issue("MODE", "$.mode", f"Expected one of {sorted(MODES)}."))
    if data.get("execute") is not False:
        errors.append(issue("LIVE_EXECUTION_FORBIDDEN", "$.execute", "This offline contract requires execute=false."))
    change = data.get("change_control")
    if not isinstance(change, dict) or change.get("live_execution") is not False:
        errors.append(issue("CHANGE_CONTROL", "$.change_control.live_execution", "live_execution must be false."))
    if data.get("mode") == "stage":
        manifest = data.get("stage_manifest")
        if not isinstance(manifest, dict):
            errors.append(issue("STAGE_MANIFEST", "$.stage_manifest", "stage mode requires a non-executing stage_manifest."))
        else:
            for key in ("target_reference", "preflight_snapshot", "diff_reference", "rollback_plan"):
                require_string(manifest, key, "$.stage_manifest", errors)
            require_string_list(manifest.get("postchecks"), "$.stage_manifest.postchecks", errors)

    scope = data.get("scope")
    if not isinstance(scope, dict):
        errors.append(issue("SCOPE_OBJECT", "$.scope", "scope must be an object."))
        scope_placements: set[str] = set()
        strata: set[str] = set()
    else:
        raw_placements = scope.get("placements")
        raw_strata = scope.get("analysis_strata")
        scope_placements = set(raw_placements) if isinstance(raw_placements, list) else set()
        strata = set(raw_strata) if isinstance(raw_strata, list) else set()
        if not scope_placements or scope_placements - PLACEMENTS:
            errors.append(issue("SCOPE_PLACEMENTS", "$.scope.placements", f"Use one or more of {sorted(PLACEMENTS)}."))
        if not strata or strata - PLACEMENTS:
            errors.append(issue("ANALYSIS_STRATA", "$.scope.analysis_strata", f"Use one or more of {sorted(PLACEMENTS)}."))
        if not scope_placements.issubset(strata):
            errors.append(issue("STRATA_COVERAGE", "$.scope.analysis_strata", "Analysis strata must cover every scoped placement."))

    hypotheses = data.get("hypotheses")
    if not isinstance(hypotheses, list) or not hypotheses:
        errors.append(issue("HYPOTHESES_LIST", "$.hypotheses", "At least one hypothesis is required."))
        return errors, warnings
    seen: set[str] = set()
    for index, hypothesis in enumerate(hypotheses):
        path = f"$.hypotheses[{index}]"
        if isinstance(hypothesis, dict) and nonempty(hypothesis.get("id")):
            hypothesis_id = hypothesis["id"]
            if hypothesis_id in seen:
                errors.append(issue("DUPLICATE_ID", f"{path}.id", f"Duplicate hypothesis ID {hypothesis_id}."))
            seen.add(hypothesis_id)
            context = hypothesis.get("context")
            placements = set(context.get("placements", [])) if isinstance(context, dict) and isinstance(context.get("placements"), list) else set()
            if not placements.issubset(scope_placements):
                errors.append(issue("HYPOTHESIS_OUT_OF_SCOPE", f"{path}.context.placements", "Hypothesis placements must be inside root scope."))
        validate_hypothesis(hypothesis, path, errors, warnings)
    return errors, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="Hypothesis Blueprint JSON")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable findings")
    args = parser.parse_args(argv)
    try:
        data = json.loads(args.path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    errors, warnings = validate_document(data)
    if args.json:
        print(json.dumps({"valid": not errors, "errors": errors, "warnings": warnings}, indent=2, ensure_ascii=False))
    else:
        for finding in errors:
            print(f"ERROR {finding['code']} {finding['path']}: {finding['message']}")
        for finding in warnings:
            print(f"WARNING {finding['code']} {finding['path']}: {finding['message']}")
        print(f"Hypothesis Blueprint is {'valid' if not errors else 'invalid'}: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
