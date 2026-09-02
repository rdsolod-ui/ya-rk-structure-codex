#!/usr/bin/env python3
"""Validate a public-safe Yandex Direct three-layer campaign blueprint.

The validator is intentionally dependency-free, offline, and read-only.  It
checks the skill's planning schema; it is not a substitute for the current
Yandex Direct API request schema or a test request against the intended
advertiser account.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlsplit


CAMPAIGN_TYPE = "UNIFIED_CAMPAIGN"
GROUP_TYPE = "UNIFIED_AD_GROUP"
AD_TYPE = "RESPONSIVE_AD"

KNOWN_PLACEMENTS = {
    "SEARCH",
    "NETWORK",
    "MAPS",
    "PRODUCT_GALLERY",
    "DYNAMIC_PLACES",
}
AUTOTARGETING_REQUIRED_PLACEMENTS = {
    "SEARCH",
    "MAPS",
    "PRODUCT_GALLERY",
    "DYNAMIC_PLACES",
}
ACTIVE_STATES = {"ACTIVE", "ON", "ENABLED"}
ARCHIVED_STATES = {"ARCHIVED"}
LOGICAL_STATES = {"inherit", "override", "disable", "unknown"}
WIRE_STATES = {"omitted", "null", "set"}
CAMPAIGN_GROUP_LAYERED_FIELDS = ("tracking_params", "sitelinks", "callouts", "promo")
AD_LAYERED_FIELDS = ("tracking_params", "sitelinks", "callouts")
DECISION_STATES = {"confirmed", "assumed", "requires_confirmation", "not_applicable"}
REQUIRED_CAMPAIGN_DECISIONS = (
    "bidding_strategy",
    "budget",
    "goals",
    "attribution_model",
)
KNOWN_RESOLVABLE_MODIFIER_TYPES = {
    "MOBILE",
    "DESKTOP",
    "DEMOGRAPHICS",
    "AUDIENCE",
    "RETARGETING",
    "REGION",
}
MANUAL_GATE_MODIFIER_TYPES = {"SMART_TV", "VIDEO", "SERP_LAYOUT"}
GROUP_MISOWNED_FIELDS = {
    "attribution_model",
    "bidding_strategy",
    "budget",
    "counter_ids",
    "goals",
    "placements",
}
AD_MISOWNED_FIELDS = GROUP_MISOWNED_FIELDS | {
    "autotargeting",
    "keywords",
    "modifiers",
    "negative_keywords",
    "region_ids",
    "regions",
}
CAMPAIGN_MISOWNED_FIELDS = {
    "ads",
    "autotargeting",
    "keywords",
    "region_ids",
    "regions",
}

# These names represent settings described by the Direct UI whose exact public
# API v5 wire mapping is absent or incomplete.  They are warnings, not errors.
UI_ONLY_KEYS = {
    "seed_url",
    "map_geography",
    "map_audience_presence",
    "new_audience_scenario",
    "smart_centers",
    "carousel",
    "cta_button",
    "logo",
    "weather_adjustment",
    "category_spend_adjustment",
    "adult_content",
}
API_GAP_KEYS = {
    "max_profit_strategy",
    "smart_tv_adjustment",
    "video_adjustment",
    "serp_layout_adjustment",
}

SECRET_KEY_NAMES = {
    "access_token",
    "api_key",
    "client_secret",
    "cookie",
    "oauth_token",
    "password",
    "private_key",
    "refresh_token",
    "secret",
    "token",
}
SECRET_PATTERNS = (
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("github-token", re.compile(r"\b(?:gh[oprsu]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("oauth-token", re.compile(r"\b(?:y0_|ya29\.)[A-Za-z0-9._-]{16,}\b")),
    ("bearer-token", re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{16,}", re.IGNORECASE)),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")),
)


def _issue(code: str, path: str, message: str) -> dict[str, str]:
    return {"code": code, "path": path, "message": message}


def _nonempty_string(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _valid_reference(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return value > 0
    return _nonempty_string(value)


def _tracking_parts(value: str) -> list[str]:
    return [part for part in value.strip().lstrip("?").split("&") if part]


def _valid_tracking_block(value: str) -> bool:
    parts = _tracking_parts(value)
    return bool(parts) and all(part.partition("=")[0].strip() for part in parts)


def _validate_decision(
    campaign: dict[str, Any],
    field: str,
    errors: list[dict[str, str]],
    warnings: list[dict[str, str]],
) -> None:
    item_path = f"$.campaign.{field}"
    if field not in campaign:
        warnings.append(
            _issue(
                "DECISION_MISSING",
                item_path,
                "Record this campaign-owned decision explicitly, using requires_confirmation when unknown.",
            )
        )
        return
    decision = campaign[field]
    if not isinstance(decision, dict):
        errors.append(
            _issue(
                "DECISION_OBJECT",
                item_path,
                "Use an object with status and value; do not encode an unresolved decision as an absent or scalar field.",
            )
        )
        return
    status = decision.get("status")
    value = decision.get("value")
    if status not in DECISION_STATES:
        errors.append(
            _issue(
                "DECISION_STATUS",
                f"{item_path}.status",
                f"Expected one of {sorted(DECISION_STATES)}.",
            )
        )
        return
    if status in {"confirmed", "assumed"} and value in (None, "", [], {}):
        errors.append(
            _issue(
                "DECISION_VALUE_REQUIRED",
                f"{item_path}.value",
                f"status={status} requires a non-empty value.",
            )
        )
    if status in {"requires_confirmation", "not_applicable"} and value is not None:
        errors.append(
            _issue(
                "DECISION_VALUE_MUST_BE_NULL",
                f"{item_path}.value",
                f"status={status} requires value=null.",
            )
        )


def _reject_misowned_fields(
    item: dict[str, Any],
    item_path: str,
    forbidden: set[str],
    owner: str,
    errors: list[dict[str, str]],
) -> None:
    for field in sorted(forbidden & item.keys()):
        errors.append(
            _issue(
                "FIELD_OWNERSHIP",
                f"{item_path}.{field}",
                f"{field} is owned by {owner}, not this layer.",
            )
        )


def _reject_aliases(item: dict[str, Any], item_path: str, errors: list[dict[str, str]]) -> None:
    aliases = {
        "url_parameters": "tracking_params",
        "bid_modifiers": "modifiers",
    }
    for old, new in aliases.items():
        if old in item:
            errors.append(
                _issue(
                    "FIELD_ALIAS",
                    f"{item_path}.{old}",
                    f"Use the canonical portable field {new}; {old} is not interpreted.",
                )
            )


def _normalized_key(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")


def _path(parent: str, key: Any) -> str:
    if isinstance(key, int):
        return f"{parent}[{key}]"
    return f"{parent}.{key}" if parent else str(key)


def _walk(value: Any, parent: str = "$") -> Iterable[tuple[str, Any, Any]]:
    """Yield (path, key, value) for every nested value."""
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = _path(parent, key)
            yield child_path, key, child
            yield from _walk(child, child_path)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            child_path = _path(parent, index)
            yield child_path, index, child
            yield from _walk(child, child_path)


def _validate_public_safety(
    data: dict[str, Any], errors: list[dict[str, str]], warnings: list[dict[str, str]]
) -> None:
    reported_ui_paths: set[str] = set()
    reported_gap_paths: set[str] = set()

    for item_path, key, value in _walk(data):
        if isinstance(key, str):
            normalized = _normalized_key(key)
            if normalized in {"textad", "text_ad"}:
                errors.append(
                    _issue(
                        "LEGACY_TEXT_AD",
                        item_path,
                        "Legacy TextAd fields are forbidden; use native ResponsiveAd data only.",
                    )
                )
            if normalized in UI_ONLY_KEYS and item_path not in reported_ui_paths:
                warnings.append(
                    _issue(
                        "UI_ONLY_FIELD",
                        item_path,
                        "This setting is UI-only in the studied mapping; preserve it as an explicit unresolved/UI value.",
                    )
                )
                reported_ui_paths.add(item_path)
            if normalized in API_GAP_KEYS and item_path not in reported_gap_paths:
                warnings.append(
                    _issue(
                        "API_GAP_FIELD",
                        item_path,
                        "The public API mapping for this setting is incomplete or conflicting; require a test request and readback.",
                    )
                )
                reported_gap_paths.add(item_path)
            if normalized in SECRET_KEY_NAMES and value not in (None, "", [], {}):
                errors.append(
                    _issue(
                        "SECRET_KEY",
                        item_path,
                        "Secret-like fields must not be stored in a public blueprint.",
                    )
                )

        if isinstance(value, str):
            for pattern_name, pattern in SECRET_PATTERNS:
                if pattern.search(value):
                    errors.append(
                        _issue(
                            "SECRET_PATTERN",
                            item_path,
                            f"Value resembles a {pattern_name}; remove it before publication.",
                        )
                    )
                    break

        if isinstance(value, dict):
            support = str(value.get("api_support", "")).strip().lower()
            surface = str(value.get("surface", "")).strip().lower()
            if surface == "ui_only" and item_path not in reported_ui_paths:
                warnings.append(
                    _issue(
                        "UI_ONLY_FIELD",
                        item_path,
                        "Marked UI-only; do not invent an API field when translating the blueprint.",
                    )
                )
                reported_ui_paths.add(item_path)
            if support in {"gap", "partial", "conflict", "unknown"} and item_path not in reported_gap_paths:
                warnings.append(
                    _issue(
                        "API_GAP_FIELD",
                        item_path,
                        f"Marked api_support={support}; require a test request and readback before a write.",
                    )
                )
                reported_gap_paths.add(item_path)


def _state_parts(value: Any) -> tuple[str | None, str | None, Any]:
    if not isinstance(value, dict):
        return None, None, None
    return value.get("logical_state"), value.get("wire_state"), value.get("value")


def _validate_layered_field(
    value: Any,
    item_path: str,
    errors: list[dict[str, str]],
    warnings: list[dict[str, str]],
    *,
    field: str,
    layer: str,
    strict_wire: bool,
) -> None:
    if not isinstance(value, dict):
        errors.append(
            _issue(
                "STATE_OBJECT_REQUIRED",
                item_path,
                "Use an object with separate logical_state and wire_state values.",
            )
        )
        return

    logical, wire, setting_value = _state_parts(value)
    if logical not in LOGICAL_STATES:
        errors.append(
            _issue(
                "INVALID_LOGICAL_STATE",
                f"{item_path}.logical_state",
                f"Expected one of {sorted(LOGICAL_STATES)}.",
            )
        )
    if wire not in WIRE_STATES:
        errors.append(
            _issue(
                "INVALID_WIRE_STATE",
                f"{item_path}.wire_state",
                f"Expected one of {sorted(WIRE_STATES)}.",
            )
        )

    if logical == "override" and setting_value in (None, "", [], {}):
        errors.append(
            _issue(
                "OVERRIDE_VALUE_REQUIRED",
                f"{item_path}.value",
                "logical_state=override requires a non-empty value.",
            )
        )
    if wire == "set" and setting_value in (None, "", [], {}):
        errors.append(
            _issue(
                "WIRE_VALUE_REQUIRED",
                f"{item_path}.value",
                "wire_state=set requires a non-empty value.",
            )
        )
    if logical == "unknown" and wire == "set":
        errors.append(
            _issue(
                "UNKNOWN_CANNOT_SET",
                item_path,
                "An unknown logical value cannot safely be emitted as a concrete wire value.",
            )
        )
    if logical in {"inherit", "disable", "unknown"} and setting_value is not None:
        errors.append(
            _issue(
                "STATE_VALUE_MUST_BE_NULL",
                f"{item_path}.value",
                f"logical_state={logical} requires value=null so ignored data cannot masquerade as effective state.",
            )
        )

    expected_wire = {
        "inherit": "omitted",
        "override": "set",
        "disable": "null",
        "unknown": "omitted",
    }.get(logical)
    if expected_wire and wire in WIRE_STATES and wire != expected_wire:
        issue = _issue(
            "LOGICAL_WIRE_MISMATCH",
            item_path,
            f"logical_state={logical} usually maps to wire_state={expected_wire}, not {wire}; keep the two meanings explicit.",
        )
        (errors if strict_wire else warnings).append(issue)

    if layer == "campaign" and logical == "inherit":
        warnings.append(
            _issue(
                "NO_PARENT_TO_INHERIT",
                item_path,
                "Campaign-level inherit has no parent in this three-layer model; effective state is unknown.",
            )
        )

    if field == "tracking_params":
        if logical == "override" and not isinstance(setting_value, str):
            errors.append(
                _issue(
                    "TRACKING_PARAMS_STRING",
                    f"{item_path}.value",
                    "Tracking parameters must be one complete query-string block.",
                )
            )
        elif logical == "override" and not _valid_tracking_block(setting_value):
            errors.append(
                _issue(
                    "TRACKING_PARAMS_EMPTY",
                    f"{item_path}.value",
                    "Tracking override must contain at least one non-empty parameter key; punctuation-only blocks are invalid.",
                )
            )
        if isinstance(setting_value, str) and len(setting_value) > 1024 and layer == "group":
            errors.append(
                _issue(
                    "GROUP_TRACKING_PARAMS_TOO_LONG",
                    f"{item_path}.value",
                    "Group TrackingParams must not exceed 1024 characters.",
                )
            )
        if layer == "group" and logical == "override":
            warnings.append(
                _issue(
                    "GROUP_TRACKING_API_GAP",
                    item_path,
                    "Unified-group URL parameters are documented in UI, while public API compatibility is limited; require effective-URL readback.",
                )
            )
        if layer == "ad" and logical == "override":
            warnings.append(
                _issue(
                    "AD_TRACKING_API_GAP",
                    item_path,
                    "ResponsiveAd has no separately published TrackingParams wire field; the query may need materialization into Href.",
                )
            )
        if layer in {"group", "ad"} and logical == "disable":
            warnings.append(
                _issue(
                    "TRACKING_DISABLE_UNPROVEN",
                    item_path,
                    "A child null/empty block does not prove suppression of the parent URL block; effective state remains unknown until UI/API readback.",
                )
            )


def _validate_modifiers(
    value: Any, item_path: str, errors: list[dict[str, str]], warnings: list[dict[str, str]]
) -> None:
    if value is None:
        return
    if not isinstance(value, list):
        errors.append(_issue("MODIFIERS_LIST", item_path, "Modifiers must be a list."))
        return

    seen: set[str] = set()
    for index, modifier in enumerate(value):
        modifier_path = _path(item_path, index)
        if not isinstance(modifier, dict):
            errors.append(_issue("MODIFIER_OBJECT", modifier_path, "Each modifier must be an object."))
            continue
        modifier_type = str(modifier.get("type", "")).strip().upper()
        if not modifier_type:
            errors.append(_issue("MODIFIER_TYPE", f"{modifier_path}.type", "Modifier type is required."))
        elif modifier_type in MANUAL_GATE_MODIFIER_TYPES:
            warnings.append(
                _issue(
                    "MODIFIER_MANUAL_GATE",
                    f"{modifier_path}.type",
                    "This modifier has an incomplete/conflicting compatibility contract and is excluded from numeric resolution.",
                )
            )
        elif modifier_type not in KNOWN_RESOLVABLE_MODIFIER_TYPES:
            errors.append(
                _issue(
                    "UNKNOWN_MODIFIER_TYPE",
                    f"{modifier_path}.type",
                    "Unknown or UI-only modifier types cannot enter the portable numeric model.",
                )
            )
        elif modifier_type in seen:
            errors.append(
                _issue(
                    "DUPLICATE_MODIFIER_TYPE",
                    f"{modifier_path}.type",
                    "Use one normalized modifier entry per type so group override is deterministic.",
                )
            )
        else:
            seen.add(modifier_type)
        bid_modifier = modifier.get("bid_modifier")
        if isinstance(bid_modifier, bool) or not isinstance(bid_modifier, (int, float)):
            errors.append(
                _issue(
                    "BID_MODIFIER_NUMBER",
                    f"{modifier_path}.bid_modifier",
                    "bid_modifier must be an absolute API percentage, where neutral is 100.",
                )
            )
        elif not 0 <= bid_modifier <= 1300:
            errors.append(
                _issue(
                    "BID_MODIFIER_RANGE",
                    f"{modifier_path}.bid_modifier",
                    "Generic blueprint range is 0..1300; individual modifier types may be stricter.",
                )
            )
        elif bid_modifier == 0:
            warnings.append(
                _issue(
                    "ZERO_TYPE_SPECIFIC",
                    f"{modifier_path}.bid_modifier",
                    "Zero is not accepted by every modifier type; verify its current API-specific lower bound.",
                )
            )


def _validate_string_variants(
    value: Any,
    item_path: str,
    minimum: int,
    maximum: int,
    errors: list[dict[str, str]],
) -> None:
    if not isinstance(value, list):
        errors.append(_issue("VARIANTS_LIST", item_path, "Expected a list of text variants."))
        return
    if not minimum <= len(value) <= maximum:
        errors.append(
            _issue(
                "VARIANT_COUNT",
                item_path,
                f"Expected {minimum}..{maximum} variants; found {len(value)}.",
            )
        )
    for index, item in enumerate(value):
        if not _nonempty_string(item):
            errors.append(
                _issue(
                    "EMPTY_VARIANT",
                    _path(item_path, index),
                    "Every title/text variant must be a non-empty string.",
                )
            )


def _word_lengths(value: str) -> list[int]:
    words: list[int] = []
    for raw_word in value.split():
        normalized = raw_word.strip("!,. ;:\"#«»()[]{}—–-")
        if normalized:
            words.append(len(normalized))
    return words


def _validate_title_text_lengths(
    ad: dict[str, Any], item_path: str, errors: list[dict[str, str]]
) -> None:
    titles = ad.get("titles")
    if isinstance(titles, list):
        for index, title in enumerate(titles):
            if not isinstance(title, str):
                continue
            title_path = _path(f"{item_path}.titles", index)
            # Direct does not count the '#' delimiters of a dynamic template.
            if len(title.replace("#", "")) > 56:
                errors.append(
                    _issue(
                        "TITLE_LENGTH",
                        title_path,
                        "Title exceeds the 56-character planning limit (template # delimiters excluded).",
                    )
                )
            if any(length > 22 for length in _word_lengths(title)):
                errors.append(
                    _issue(
                        "TITLE_WORD_LENGTH",
                        title_path,
                        "A title word exceeds the 22-character planning limit.",
                    )
                )

    texts = ad.get("texts")
    if isinstance(texts, list):
        narrow_characters = set("!,. ;:\"")
        narrow_characters.discard(" ")
        for index, text in enumerate(texts):
            if not isinstance(text, str):
                continue
            text_path = _path(f"{item_path}.texts", index)
            narrow_count = sum(character in narrow_characters for character in text)
            regular_count = len(text) - narrow_count
            if regular_count > 81 or narrow_count > 15:
                errors.append(
                    _issue(
                        "TEXT_LENGTH",
                        text_path,
                        "Text exceeds the planning limit of 81 regular plus up to 15 narrow punctuation characters.",
                    )
                )
            if any(length > 23 for length in _word_lengths(text)):
                errors.append(
                    _issue(
                        "TEXT_WORD_LENGTH",
                        text_path,
                        "A text word exceeds the 23-character planning limit.",
                    )
                )


def _asset_value(
    ad: dict[str, Any], direct_key: str, wire_key: str
) -> tuple[bool, Any, str, bool]:
    candidates: list[tuple[str, Any]] = []
    if direct_key in ad:
        candidates.append((direct_key, ad.get(direct_key)))
    assets = ad.get("assets")
    if isinstance(assets, dict) and direct_key in assets:
        candidates.append((f"assets.{direct_key}", assets.get(direct_key)))
    if wire_key in ad:
        candidates.append((wire_key, ad.get(wire_key)))
    if not candidates:
        return False, None, direct_key, False
    actual_key, value = candidates[0]
    return True, value, actual_key, len(candidates) > 1


def _validate_assets(
    ad: dict[str, Any], item_path: str, is_update: bool, errors: list[dict[str, str]]
) -> None:
    if "assets" in ad and not isinstance(ad.get("assets"), dict):
        errors.append(
            _issue(
                "ASSETS_OBJECT",
                f"{item_path}.assets",
                "assets must be an object when present.",
            )
        )
    for direct_key, wire_key, maximum in (
        ("images", "ad_image_hashes", 5),
        ("videos", "video_extension_ids", 6),
    ):
        present, value, actual_key, alias_conflict = _asset_value(ad, direct_key, wire_key)
        if not present:
            continue
        asset_path = f"{item_path}.{actual_key}"
        if alias_conflict:
            errors.append(
                _issue(
                    "ASSET_ALIAS_CONFLICT",
                    asset_path,
                    f"Declare {direct_key} through exactly one portable representation.",
                )
            )
        if value is None:
            if not is_update:
                errors.append(
                    _issue(
                        "ASSET_NULL_ONLY_UPDATE",
                        asset_path,
                        "null means remove all assets and is valid only for an update plan.",
                    )
                )
            continue
        if not isinstance(value, list):
            errors.append(_issue("ASSET_LIST", asset_path, "Assets must be a list or update-time null."))
            continue
        if not 1 <= len(value) <= maximum:
            errors.append(
                _issue(
                    "ASSET_COUNT",
                    asset_path,
                    f"When present, {direct_key} must contain 1..{maximum} items; use omitted to preserve or update-time null to clear.",
                )
            )
        for index, item in enumerate(value):
            if not _valid_reference(item):
                errors.append(
                    _issue(
                        "ASSET_ID",
                        _path(asset_path, index),
                        "Each asset must be a non-empty synthetic/public-safe identifier.",
                    )
                )


def _operation_for_ad(
    global_operation: dict[str, Any],
    ad: dict[str, Any],
    item_path: str,
    errors: list[dict[str, str]],
) -> tuple[dict[str, Any], str]:
    ad_operation = ad.get("operation")
    if ad_operation is None:
        return global_operation, "$.operation"
    if not isinstance(ad_operation, dict):
        errors.append(
            _issue(
                "AD_OPERATION_OBJECT",
                f"{item_path}.operation",
                "Per-ad operation must be an object.",
            )
        )
        return global_operation, "$.operation"
    merged = dict(global_operation)
    local_kind = str(ad_operation.get("kind", merged.get("kind", "create"))).strip().lower()
    if local_kind not in {"create", "update", "review"}:
        errors.append(
            _issue(
                "AD_OPERATION_KIND",
                f"{item_path}.operation.kind",
                "Per-ad operation.kind must be create, update, or review.",
            )
        )
        ad_operation = {key: value for key, value in ad_operation.items() if key != "kind"}
    merged.update(ad_operation)
    return merged, f"{item_path}.operation"


def _validate_update_guard(
    operation: dict[str, Any],
    operation_path: str,
    item_path: str,
    ad: dict[str, Any],
    errors: list[dict[str, str]],
) -> None:
    if operation.get("read_before_write") is not True:
        errors.append(
            _issue(
                "READ_BEFORE_WRITE_REQUIRED",
                f"{operation_path}.read_before_write",
                "ResponsiveAd update requires a fresh read-before-write snapshot.",
            )
        )
    if not _nonempty_string(operation.get("snapshot_reference")):
        errors.append(
            _issue(
                "SNAPSHOT_REFERENCE_REQUIRED",
                f"{operation_path}.snapshot_reference",
                "Reference the fresh pre-update snapshot without embedding credentials or advertiser data.",
            )
        )
    if operation.get("full_arrays_confirmed") is not True:
        errors.append(
            _issue(
                "FULL_ARRAYS_REQUIRED",
                f"{operation_path}.full_arrays_confirmed",
                "Confirm that Titles and Texts are the complete current arrays, not a partial patch.",
            )
        )
    if not _valid_reference(ad.get("id")):
        errors.append(_issue("AD_ID_REQUIRED", f"{item_path}.id", "An update plan requires the ad ID."))


def _validate_ad(
    ad: Any,
    item_path: str,
    global_operation: dict[str, Any],
    strict_wire: bool,
    errors: list[dict[str, str]],
    warnings: list[dict[str, str]],
) -> str | None:
    if not isinstance(ad, dict):
        errors.append(_issue("AD_OBJECT", item_path, "Each ad must be an object."))
        return None
    _reject_aliases(ad, item_path, errors)
    _reject_misowned_fields(ad, item_path, AD_MISOWNED_FIELDS, "campaign or group", errors)
    if "promo" in ad:
        errors.append(
            _issue(
                "AD_PROMO_NOT_ALLOWED",
                f"{item_path}.promo",
                "Promo is owned by campaign/group inheritance and is not a ResponsiveAd field.",
            )
        )
    ad_type = str(ad.get("type", "")).strip().upper()
    if ad_type in {"TEXT_AD", "TEXTAD"}:
        errors.append(
            _issue(
                "LEGACY_TEXT_AD",
                f"{item_path}.type",
                "Legacy TextAd projection/update is destructive for responsive variants; use RESPONSIVE_AD.",
            )
        )
    elif ad_type != AD_TYPE:
        errors.append(_issue("AD_TYPE", f"{item_path}.type", f"Expected {AD_TYPE}."))

    _validate_string_variants(ad.get("titles"), f"{item_path}.titles", 1, 7, errors)
    _validate_string_variants(ad.get("texts"), f"{item_path}.texts", 1, 3, errors)
    _validate_title_text_lengths(ad, item_path, errors)

    href = ad.get("href")
    business_id = ad.get("business_id")
    has_href = _nonempty_string(href)
    has_business = _valid_reference(business_id)
    if not has_href and not has_business:
        errors.append(
            _issue(
                "DESTINATION_REQUIRED",
                item_path,
                "ResponsiveAd requires at least one destination: href or business_id.",
            )
        )
    if href is not None and not has_href:
        errors.append(_issue("HREF_STRING", f"{item_path}.href", "href must be a non-empty URL string or be omitted."))
    if has_href:
        parsed = urlsplit(str(href))
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            errors.append(
                _issue(
                    "HREF_URL",
                    f"{item_path}.href",
                    "href must contain an http/https scheme and a host.",
                )
            )
        if parsed.username is not None or parsed.password is not None:
            errors.append(
                _issue(
                    "HREF_USERINFO_FORBIDDEN",
                    f"{item_path}.href",
                    "Public blueprints must not contain URL userinfo or embedded credentials.",
                )
            )
        if len(str(href)) > 1024:
            errors.append(
                _issue(
                    "HREF_LENGTH",
                    f"{item_path}.href",
                    "href exceeds the 1024-character API limit.",
                )
            )
    display_url_path = ad.get("display_url_path")
    if isinstance(display_url_path, str) and len(display_url_path) > 20:
        errors.append(
            _issue(
                "DISPLAY_PATH_LENGTH",
                f"{item_path}.display_url_path",
                "display_url_path exceeds the 20-character API limit.",
            )
        )
    if not has_href and has_business:
        if ad.get("display_url_path") not in (None, ""):
            errors.append(
                _issue(
                    "DISPLAY_PATH_REQUIRES_HREF",
                    f"{item_path}.display_url_path",
                    "display_url_path is available only when href is present.",
                )
            )
        sitelinks = ad.get("sitelinks")
        if isinstance(sitelinks, dict) and sitelinks.get("logical_state") == "override":
            errors.append(
                _issue(
                    "SITELINKS_REQUIRE_HREF",
                    f"{item_path}.sitelinks",
                    "Ad-level sitelinks require href; BusinessId alone is not sufficient.",
                )
            )

    operation, operation_path = _operation_for_ad(global_operation, ad, item_path, errors)
    is_update = str(operation.get("kind", "")).strip().lower() == "update"
    _validate_assets(ad, item_path, is_update, errors)
    if is_update:
        _validate_update_guard(operation, operation_path, item_path, ad, errors)

    for field in AD_LAYERED_FIELDS:
        if field in ad:
            _validate_layered_field(
                ad[field],
                f"{item_path}.{field}",
                errors,
                warnings,
                field=field,
                layer="ad",
                strict_wire=strict_wire,
            )
    return str(ad.get("state", "UNKNOWN")).strip().upper() or "UNKNOWN"


def _validate_group(
    group: Any,
    item_path: str,
    placements: set[str],
    global_operation: dict[str, Any],
    mode: str,
    strict_wire: bool,
    errors: list[dict[str, str]],
    warnings: list[dict[str, str]],
) -> tuple[int, int]:
    if not isinstance(group, dict):
        errors.append(_issue("GROUP_OBJECT", item_path, "Each group must be an object."))
        return 0, 0
    _reject_aliases(group, item_path, errors)
    _reject_misowned_fields(group, item_path, GROUP_MISOWNED_FIELDS, "campaign", errors)
    if str(group.get("type", "")).strip().upper() != GROUP_TYPE:
        errors.append(_issue("GROUP_TYPE", f"{item_path}.type", f"Expected {GROUP_TYPE}."))
    if not _nonempty_string(group.get("name")):
        errors.append(_issue("GROUP_NAME", f"{item_path}.name", "Group name is required."))
    if str(global_operation.get("kind", "create")).strip().lower() == "update" and not _valid_reference(group.get("id")):
        errors.append(
            _issue(
                "GROUP_ID_REQUIRED",
                f"{item_path}.id",
                "A staged update requires the group ID.",
            )
        )

    regions = group.get("region_ids", group.get("regions"))
    if not isinstance(regions, list) or not regions:
        errors.append(
            _issue(
                "REGIONS_REQUIRED",
                f"{item_path}.region_ids",
                "A UnifiedAdGroup requires a non-empty region_ids list.",
            )
        )
    elif any(isinstance(region, bool) or not isinstance(region, int) or region <= 0 for region in regions):
        errors.append(
            _issue(
                "REGION_ID",
                f"{item_path}.region_ids",
                "Every region ID must be a positive integer.",
            )
        )

    autotargeting = group.get("autotargeting")
    if placements & AUTOTARGETING_REQUIRED_PLACEMENTS:
        if not isinstance(autotargeting, dict) or autotargeting.get("enabled") is not True:
            errors.append(
                _issue(
                    "AUTOTARGETING_REQUIRED",
                    f"{item_path}.autotargeting.enabled",
                    "Search/Maps-related placements require enabled autotargeting in every group.",
                )
            )
        else:
            categories = autotargeting.get("categories")
            if not isinstance(categories, list) or not any(_nonempty_string(item) for item in categories):
                errors.append(
                    _issue(
                        "AUTOTARGETING_CATEGORY_REQUIRED",
                        f"{item_path}.autotargeting.categories",
                        "Enable at least one autotargeting category for Search/Maps-related placements.",
                    )
                )
    elif isinstance(autotargeting, dict) and autotargeting.get("enabled") is True:
        categories = autotargeting.get("categories")
        if not isinstance(categories, list) or not any(_nonempty_string(item) for item in categories):
            errors.append(
                _issue(
                    "AUTOTARGETING_CATEGORY_REQUIRED",
                    f"{item_path}.autotargeting.categories",
                    "Enabled autotargeting requires at least one category.",
                )
            )

    _validate_modifiers(group.get("modifiers"), f"{item_path}.modifiers", errors, warnings)
    for field in CAMPAIGN_GROUP_LAYERED_FIELDS:
        if field in group:
            _validate_layered_field(
                group[field],
                f"{item_path}.{field}",
                errors,
                warnings,
                field=field,
                layer="group",
                strict_wire=strict_wire,
            )

    ads = group.get("ads")
    if not isinstance(ads, list) or not ads:
        errors.append(_issue("ADS_REQUIRED", f"{item_path}.ads", "Each group requires at least one ad blueprint."))
        return 0, 0
    if len(ads) > 10:
        errors.append(
            _issue(
                "AD_TOTAL_LIMIT",
                f"{item_path}.ads",
                f"A group can contain at most 10 ResponsiveAds including archived ads; found {len(ads)}.",
            )
        )

    states: list[str] = []
    for index, ad in enumerate(ads):
        state = _validate_ad(
            ad,
            _path(f"{item_path}.ads", index),
            global_operation,
            strict_wire,
            errors,
            warnings,
        )
        if state:
            states.append(state)
    non_archived = sum(state not in ARCHIVED_STATES for state in states)
    active = sum(state in ACTIVE_STATES for state in states)
    if non_archived > 3:
        errors.append(
            _issue(
                "AD_NON_ARCHIVED_LIMIT",
                f"{item_path}.ads",
                f"A group can contain at most 3 non-archived responsive ads; found {non_archived}.",
            )
        )
    if mode == "stage":
        inventory = group.get("inventory_snapshot")
        inventory_path = f"{item_path}.inventory_snapshot"
        if not isinstance(inventory, dict) or inventory.get("complete") is not True:
            errors.append(
                _issue(
                    "GROUP_INVENTORY_REQUIRED",
                    inventory_path,
                    "Stage mode requires a complete current/projected ad inventory for live-limit certification.",
                )
            )
        else:
            projected_total = inventory.get("projected_total_ads")
            projected_non_archived = inventory.get("projected_non_archived_ads")
            if isinstance(projected_total, bool) or not isinstance(projected_total, int) or not 0 <= projected_total <= 10:
                errors.append(
                    _issue(
                        "PROJECTED_AD_TOTAL",
                        f"{inventory_path}.projected_total_ads",
                        "Projected total ads must be an integer from 0 to 10.",
                    )
                )
            elif projected_total != len(ads):
                errors.append(
                    _issue(
                        "PROJECTED_AD_TOTAL_MISMATCH",
                        f"{inventory_path}.projected_total_ads",
                        "A complete projected inventory must equal the number of ads listed in the staged blueprint.",
                    )
                )
            if (
                isinstance(projected_non_archived, bool)
                or not isinstance(projected_non_archived, int)
                or not 0 <= projected_non_archived <= 3
            ):
                errors.append(
                    _issue(
                        "PROJECTED_NON_ARCHIVED_TOTAL",
                        f"{inventory_path}.projected_non_archived_ads",
                        "Projected non-archived ResponsiveAds must be an integer from 0 to 3.",
                    )
                )
            elif projected_non_archived != non_archived:
                errors.append(
                    _issue(
                        "PROJECTED_NON_ARCHIVED_MISMATCH",
                        f"{inventory_path}.projected_non_archived_ads",
                        "A complete projected inventory must equal the non-archived ads listed in the staged blueprint.",
                    )
                )
            if not _nonempty_string(inventory.get("snapshot_reference")):
                errors.append(
                    _issue(
                        "GROUP_INVENTORY_REFERENCE",
                        f"{inventory_path}.snapshot_reference",
                        "Reference the complete timestamped group inventory snapshot.",
                    )
                )
    return len(ads), active


def _validate_write_gate(
    data: dict[str, Any], errors: list[dict[str, str]], warnings: list[dict[str, str]]
) -> bool:
    gate = data.get("write_gate")
    if gate is None:
        warnings.append(
            _issue(
                "WRITE_GATE_MISSING",
                "$.write_gate",
                "Declare execute=false because this structural skill does not execute live changes.",
            )
        )
        return False
    if not isinstance(gate, dict):
        errors.append(_issue("WRITE_GATE_OBJECT", "$.write_gate", "write_gate must be an object."))
        return False
    execute_value = gate.get("execute")
    if type(execute_value) is not bool:
        errors.append(_issue("EXECUTE_BOOLEAN", "$.write_gate.execute", "execute must be true or false."))
        return False
    execute_requested = execute_value
    if not execute_requested:
        return False
    errors.append(
        _issue(
            "LIVE_EXECUTION_OUT_OF_SCOPE",
            "$.write_gate.execute",
            "Live API execution is outside this skill. Set execute=false and hand an approved staged artifact to a separate executor.",
        )
    )
    return True


def _validate_stage_manifest(data: dict[str, Any], mode: str, errors: list[dict[str, str]]) -> None:
    if mode != "stage":
        return
    manifest = data.get("stage_manifest")
    if not isinstance(manifest, dict):
        errors.append(
            _issue(
                "STAGE_MANIFEST_REQUIRED",
                "$.stage_manifest",
                "Stage mode requires target, snapshot, diff, rollback, and postcheck references.",
            )
        )
        return
    for field in (
        "target_reference",
        "preflight_snapshot",
        "diff_reference",
        "rollback_plan",
    ):
        if not _nonempty_string(manifest.get(field)):
            errors.append(
                _issue(
                    "STAGE_MANIFEST_FIELD",
                    f"$.stage_manifest.{field}",
                    f"Stage mode requires a non-secret {field} reference.",
                )
            )
    postchecks = manifest.get("postchecks")
    if not isinstance(postchecks, list) or not postchecks or not all(_nonempty_string(item) for item in postchecks):
        errors.append(
            _issue(
                "STAGE_POSTCHECKS_REQUIRED",
                "$.stage_manifest.postchecks",
                "Stage mode requires a non-empty list of postchecks.",
            )
        )


def validate_blueprint(data: Any) -> dict[str, Any]:
    """Return a deterministic validation report for a parsed JSON value."""
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    if not isinstance(data, dict):
        errors.append(_issue("ROOT_OBJECT", "$", "Blueprint root must be a JSON object."))
        return {
            "valid": False,
            "errors": errors,
            "warnings": warnings,
            "summary": {"groups": 0, "ads": 0, "active_ads": 0, "execute_requested": False},
            "safety": "offline-read-only",
        }

    schema_version = data.get("schema_version")
    if schema_version not in {"1", "1.0"}:
        errors.append(
            _issue(
                "SCHEMA_VERSION",
                "$.schema_version",
                "Unsupported or missing schema version; this validator requires schema_version 1.0.",
            )
        )
    mode = str(data.get("mode", "design")).strip().lower()
    if mode not in {"design", "audit", "stage"}:
        errors.append(_issue("MODE", "$.mode", "mode must be design, audit, or stage."))
    strict_wire = mode == "stage"

    execute_requested = _validate_write_gate(data, errors, warnings)
    if mode == "stage" and "write_gate" not in data:
        errors.append(
            _issue(
                "WRITE_GATE_REQUIRED",
                "$.write_gate",
                "Stage mode must state execute=false explicitly.",
            )
        )
    _validate_stage_manifest(data, mode, errors)
    _validate_public_safety(data, errors, warnings)
    if "groups" in data:
        errors.append(
            _issue(
                "FIELD_OWNERSHIP",
                "$.groups",
                "Groups must be nested under $.campaign.groups.",
            )
        )

    global_operation = data.get("operation", {})
    if not isinstance(global_operation, dict):
        errors.append(_issue("OPERATION_OBJECT", "$.operation", "operation must be an object."))
        global_operation = {}
    operation_kind = str(global_operation.get("kind", "create")).strip().lower()
    if operation_kind not in {"create", "update", "review"}:
        errors.append(
            _issue("OPERATION_KIND", "$.operation.kind", "operation.kind must be create, update, or review.")
        )
    campaign = data.get("campaign")
    total_ads = 0
    total_active = 0
    group_count = 0
    if not isinstance(campaign, dict):
        errors.append(_issue("CAMPAIGN_OBJECT", "$.campaign", "campaign must be an object."))
    else:
        _reject_aliases(campaign, "$.campaign", errors)
        _reject_misowned_fields(campaign, "$.campaign", CAMPAIGN_MISOWNED_FIELDS, "group", errors)
        if str(campaign.get("type", "")).strip().upper() != CAMPAIGN_TYPE:
            errors.append(_issue("CAMPAIGN_TYPE", "$.campaign.type", f"Expected {CAMPAIGN_TYPE}."))
        if not _nonempty_string(campaign.get("name")):
            errors.append(_issue("CAMPAIGN_NAME", "$.campaign.name", "Campaign name is required."))
        if operation_kind == "update" and not _valid_reference(campaign.get("id")):
            errors.append(
                _issue(
                    "CAMPAIGN_ID_REQUIRED",
                    "$.campaign.id",
                    "A staged update requires the campaign ID.",
                )
            )
        for decision_field in REQUIRED_CAMPAIGN_DECISIONS:
            _validate_decision(campaign, decision_field, errors, warnings)
        raw_placements = campaign.get("placements")
        placements: set[str] = set()
        if not isinstance(raw_placements, list) or not raw_placements:
            errors.append(
                _issue(
                    "PLACEMENTS_REQUIRED",
                    "$.campaign.placements",
                    "Select at least one campaign placement.",
                )
            )
        else:
            for index, placement in enumerate(raw_placements):
                normalized = str(placement).strip().upper()
                if not normalized:
                    errors.append(
                        _issue("PLACEMENT_VALUE", _path("$.campaign.placements", index), "Placement cannot be empty.")
                    )
                else:
                    placements.add(normalized)
                    if normalized not in KNOWN_PLACEMENTS:
                        warnings.append(
                            _issue(
                                "UNKNOWN_PLACEMENT",
                                _path("$.campaign.placements", index),
                                "Placement is not in the studied normalized set; confirm its UI/API mapping.",
                            )
                        )
        _validate_modifiers(campaign.get("modifiers"), "$.campaign.modifiers", errors, warnings)
        for field in CAMPAIGN_GROUP_LAYERED_FIELDS:
            if field in campaign:
                _validate_layered_field(
                    campaign[field],
                    f"$.campaign.{field}",
                    errors,
                    warnings,
                    field=field,
                    layer="campaign",
                    strict_wire=strict_wire,
                )

        groups = campaign.get("groups")
        if not isinstance(groups, list) or not groups:
            errors.append(_issue("GROUPS_REQUIRED", "$.campaign.groups", "Campaign requires at least one group."))
        else:
            group_count = len(groups)
            for index, group in enumerate(groups):
                ads, active = _validate_group(
                    group,
                    _path("$.campaign.groups", index),
                    placements,
                    global_operation,
                    mode,
                    strict_wire,
                    errors,
                    warnings,
                )
                total_ads += ads
                total_active += active

    report = {
        "valid": not errors,
        "errors": errors,
        "warnings": warnings,
        "summary": {
            "groups": group_count,
            "ads": total_ads,
            "active_ads": total_active,
            "execute_requested": execute_requested,
        },
        "safety": "offline-read-only",
        "notice": "No network request or Yandex Direct account mutation was performed.",
    }
    return report


def load_blueprint(path: str | Path) -> Any:
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _print_human(report: dict[str, Any], source: Path) -> None:
    status = "VALID" if report["valid"] else "INVALID"
    summary = report["summary"]
    print(f"{status}: {source}")
    print(
        "Layers: 1 campaign, "
        f"{summary['groups']} group(s), {summary['ads']} ad(s), "
        f"{summary['active_ads']} active ad(s)"
    )
    for label, key in (("ERROR", "errors"), ("WARNING", "warnings")):
        for issue in report[key]:
            print(f"{label} {issue['code']} {issue['path']}: {issue['message']}")
    print(report["notice"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blueprint", type=Path, help="Path to a JSON blueprint")
    parser.add_argument("--json", action="store_true", help="Emit a machine-readable JSON report")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Return exit code 2 when warnings exist even if validation succeeds",
    )
    args = parser.parse_args(argv)
    try:
        data = load_blueprint(args.blueprint)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        report = {
            "valid": False,
            "errors": [_issue("INPUT", "$", str(exc))],
            "warnings": [],
            "summary": {"groups": 0, "ads": 0, "active_ads": 0, "execute_requested": False},
            "safety": "offline-read-only",
            "notice": "No network request or Yandex Direct account mutation was performed.",
        }
    else:
        report = validate_blueprint(data)

    if args.json:
        json.dump(report, sys.stdout, ensure_ascii=False, indent=2, sort_keys=True)
        print()
    else:
        _print_human(report, args.blueprint)
    if not report["valid"]:
        return 1
    if args.strict and report["warnings"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
