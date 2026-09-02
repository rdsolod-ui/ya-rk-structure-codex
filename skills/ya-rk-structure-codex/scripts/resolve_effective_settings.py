#!/usr/bin/env python3
"""Resolve effective settings for a validated three-layer campaign blueprint.

Resolution is deterministic, offline, and read-only.  It preserves unknown
states rather than pretending that omitted API fields prove UI inheritance.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import unquote_plus, urlsplit, urlunsplit

try:  # Direct script execution.
    from validate_blueprint import (
        KNOWN_RESOLVABLE_MODIFIER_TYPES,
        load_blueprint,
        validate_blueprint,
    )
except ImportError:  # Import through a package-aware loader.
    from .validate_blueprint import (
        KNOWN_RESOLVABLE_MODIFIER_TYPES,
        load_blueprint,
        validate_blueprint,
    )


RESOLVED_FIELDS = ("tracking_params", "sitelinks", "callouts", "promo")


def _state(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {
            "logical_state": "unknown",
            "wire_state": "omitted",
            "value": None,
            "declared": False,
        }
    return {
        "logical_state": value.get("logical_state", "unknown"),
        "wire_state": value.get("wire_state", "omitted"),
        "value": value.get("value"),
        "declared": True,
    }


def resolve_logical_setting(
    field: str, campaign: dict[str, Any], group: dict[str, Any], ad: dict[str, Any]
) -> dict[str, Any]:
    """Resolve an ownership-aware hierarchy using explicit logical states."""
    trace: list[dict[str, Any]] = []
    layers = (
        (("group", group), ("campaign", campaign))
        if field == "promo"
        else (("ad", ad), ("group", group), ("campaign", campaign))
    )
    for layer_name, layer in layers:
        setting = _state(layer.get(field))
        trace.append(
            {
                "layer": layer_name,
                "declared": setting["declared"],
                "logical_state": setting["logical_state"],
                "wire_state": setting["wire_state"],
            }
        )
        logical = setting["logical_state"]
        if logical == "inherit":
            continue
        if logical == "override":
            return {
                "status": "resolved",
                "source": layer_name,
                "value": setting["value"],
                "wire_state": setting["wire_state"],
                "trace": trace,
            }
        if logical == "disable":
            return {
                "status": "disabled",
                "source": layer_name,
                "value": None,
                "wire_state": setting["wire_state"],
                "trace": trace,
            }
        return {
            "status": "unknown",
            "source": layer_name,
            "value": None,
            "wire_state": setting["wire_state"],
            "reason": "The logical state is unknown or was not declared; lower layers were not assumed.",
            "trace": trace,
        }
    lowest_layer = "campaign" if field == "promo" else "campaign"
    return {
        "status": "unknown",
        "source": lowest_layer,
        "value": None,
        "wire_state": "omitted",
        "reason": "Campaign inheritance has no parent in the three-layer model.",
        "trace": trace,
    }


def _query_parts(raw_query: str) -> list[str]:
    return [part for part in raw_query.lstrip("?").split("&") if part]


def _query_key(raw_part: str) -> str:
    return unquote_plus(raw_part.partition("=")[0])


def merge_tracking_params(href: str | None, block: str | None) -> str | None:
    """Merge one selected block into Href, with block values winning collisions.

    The function deliberately does not merge campaign/group/ad blocks with one
    another.  It also preserves raw Yandex dynamic placeholders such as
    ``{campaign_id}`` instead of URL-encoding them.
    """
    if not href:
        return None
    if not block:
        return href
    parsed = urlsplit(href)
    selected_parts = _query_parts(block)
    selected_keys = {_query_key(part) for part in selected_parts}
    href_parts = [part for part in _query_parts(parsed.query) if _query_key(part) not in selected_keys]
    query = "&".join([*href_parts, *selected_parts])
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, query, parsed.fragment))


def resolve_tracking_params(
    campaign: dict[str, Any], group: dict[str, Any], ad: dict[str, Any]
) -> dict[str, Any]:
    """Choose one complete non-empty URL block: ad, else group, else campaign."""
    trace: list[dict[str, Any]] = []
    for layer_name, layer in (("ad", ad), ("group", group), ("campaign", campaign)):
        setting = _state(layer.get("tracking_params"))
        logical = setting["logical_state"]
        trace.append(
            {
                "layer": layer_name,
                "declared": setting["declared"],
                "logical_state": logical,
                "wire_state": setting["wire_state"],
                "nonempty": isinstance(setting["value"], str) and bool(setting["value"].strip()),
            }
        )
        if logical == "inherit":
            continue
        if logical == "override" and isinstance(setting["value"], str):
            selected = setting["value"].strip().lstrip("?")
            if not _query_parts(selected):
                return {
                    "status": "unknown",
                    "source": layer_name,
                    "value": None,
                    "wire_state": setting["wire_state"],
                    "reason": "The declared override contains no usable parameter key.",
                    "trace": trace,
                }
            return {
                "status": "resolved",
                "source": layer_name,
                "value": selected,
                "wire_state": setting["wire_state"],
                "rule": "one-complete-block; ad > group > campaign; no cross-layer per-key merge",
                "trace": trace,
            }
        if logical == "disable":
            if layer_name == "campaign":
                return {
                    "status": "none",
                    "source": "campaign",
                    "value": None,
                    "wire_state": setting["wire_state"],
                    "rule": "campaign block explicitly cleared",
                    "trace": trace,
                }
            return {
                "status": "unknown",
                "source": layer_name,
                "value": None,
                "wire_state": setting["wire_state"],
                "reason": "A child null/empty block does not prove suppression of the parent URL block.",
                "trace": trace,
            }
        return {
            "status": "unknown",
            "source": layer_name,
            "value": None,
            "wire_state": setting["wire_state"],
            "reason": "Missing/unknown child state prevents a safe inheritance assumption.",
            "trace": trace,
        }
    return {
        "status": "unknown",
        "source": "campaign",
        "value": None,
        "wire_state": "omitted",
        "reason": "Campaign inheritance has no parent; absence cannot be inferred from inheritance alone.",
        "trace": trace,
    }


def _modifier_map(modifiers: Any, source: str) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    if not isinstance(modifiers, list):
        return result
    for modifier in modifiers:
        if not isinstance(modifier, dict):
            continue
        modifier_type = str(modifier.get("type", "")).strip().upper()
        value = modifier.get("bid_modifier")
        if (
            modifier_type in KNOWN_RESOLVABLE_MODIFIER_TYPES
            and isinstance(value, (int, float))
            and not isinstance(value, bool)
        ):
            result[modifier_type] = {
                "source": source,
                "bid_modifier": value,
                "factor": value / 100,
            }
    return result


def resolve_modifiers(campaign: dict[str, Any], group: dict[str, Any]) -> dict[str, Any]:
    """Replace campaign entries by same-type group entries, then multiply types."""
    campaign_values = _modifier_map(campaign.get("modifiers"), "campaign")
    group_values = _modifier_map(group.get("modifiers"), "group")
    effective = dict(campaign_values)
    effective.update(group_values)
    factor = 1.0
    for modifier_type in sorted(effective):
        factor *= effective[modifier_type]["factor"]
    return {
        "by_type": {key: effective[key] for key in sorted(effective)},
        "conditional_factor_if_all_types_apply": round(factor, 10),
        "conditional_percent_if_all_types_apply": round(factor * 100, 8),
        "context_status": "not_evaluated",
        "rule": "group replaces campaign for the same type; distinct types multiply only when each applies in the declared context",
        "notice": "This is a symbolic all-types-match chain, not a universal bid factor.",
    }


def _ad_label(ad: dict[str, Any], index: int) -> str:
    for key in ("name", "id", "external_id"):
        value = ad.get(key)
        if value not in (None, ""):
            return str(value)
    return f"ad-{index + 1}"


def resolve_blueprint(data: Any) -> dict[str, Any]:
    validation = validate_blueprint(data)
    result: dict[str, Any] = {
        "valid": validation["valid"],
        "validation": validation,
        "resolutions": [],
        "safety": "offline-read-only",
        "notice": "No network request or Yandex Direct account mutation was performed.",
    }
    if not validation["valid"] or not isinstance(data, dict):
        return result
    campaign = data["campaign"]
    for group_index, group in enumerate(campaign.get("groups", [])):
        if not isinstance(group, dict):
            continue
        modifiers = resolve_modifiers(campaign, group)
        for ad_index, ad in enumerate(group.get("ads", [])):
            if not isinstance(ad, dict):
                continue
            tracking = resolve_tracking_params(campaign, group, ad)
            effective_url = None
            if tracking["status"] in {"resolved", "none"}:
                effective_url = merge_tracking_params(ad.get("href"), tracking.get("value"))
            settings = {
                field: (tracking if field == "tracking_params" else resolve_logical_setting(field, campaign, group, ad))
                for field in RESOLVED_FIELDS
            }
            result["resolutions"].append(
                {
                    "group_index": group_index,
                    "group_name": group.get("name", f"group-{group_index + 1}"),
                    "ad_index": ad_index,
                    "ad_label": _ad_label(ad, ad_index),
                    "original_href": ad.get("href"),
                    "effective_url": effective_url,
                    "settings": settings,
                    "modifiers": modifiers,
                }
            )
    return result


def _print_human(report: dict[str, Any], source: Path) -> None:
    if not report["valid"]:
        print(f"INVALID: {source}")
        for issue in report["validation"]["errors"]:
            print(f"ERROR {issue['code']} {issue['path']}: {issue['message']}")
        for issue in report["validation"]["warnings"]:
            print(f"WARNING {issue['code']} {issue['path']}: {issue['message']}")
        print(report["notice"])
        return
    print(f"RESOLVED: {source}")
    for item in report["resolutions"]:
        tracking = item["settings"]["tracking_params"]
        print(f"- {item['group_name']} / {item['ad_label']}")
        print(
            "  tracking_params: "
            f"{tracking['status']} from {tracking.get('source')} "
            f"({tracking.get('value')!r})"
        )
        print(f"  effective_url: {item['effective_url'] or '<unknown/not-applicable>'}")
        print(
            "  modifiers: "
            f"conditional {item['modifiers']['conditional_percent_if_all_types_apply']}% if every listed type applies; "
            f"types={','.join(item['modifiers']['by_type']) or '<none>'}"
        )
        for field in ("sitelinks", "callouts", "promo"):
            value = item["settings"][field]
            print(f"  {field}: {value['status']} from {value.get('source')}")
    print(report["notice"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blueprint", type=Path, help="Path to a JSON blueprint")
    parser.add_argument("--json", action="store_true", help="Emit a machine-readable JSON report")
    args = parser.parse_args(argv)
    try:
        data = load_blueprint(args.blueprint)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        report = {
            "valid": False,
            "validation": {
                "errors": [{"code": "INPUT", "path": "$", "message": str(exc)}],
                "warnings": [],
            },
            "resolutions": [],
            "safety": "offline-read-only",
            "notice": "No network request or Yandex Direct account mutation was performed.",
        }
    else:
        report = resolve_blueprint(data)
    if args.json:
        json.dump(report, sys.stdout, ensure_ascii=False, indent=2, sort_keys=True)
        print()
    else:
        _print_human(report, args.blueprint)
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
