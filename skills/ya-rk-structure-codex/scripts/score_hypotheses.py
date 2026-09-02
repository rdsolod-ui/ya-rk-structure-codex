#!/usr/bin/env python3
"""Rank a valid Hypothesis Blueprint with a transparent ordinal score.

The score is a scheduling aid, not predicted lift, probability, revenue, or a
substitute for advertiser evidence.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from validate_hypothesis_blueprint import validate_document


WEIGHTS = {
    "impact": 1.0,
    "confidence": 1.0,
    "reach_data": 1.0,
    "ease": 1.0,
    "isolation": 1.0,
    "risk_inverse": 1.0,
}


def score_priority(priority: dict[str, Any]) -> float:
    """Return a 1..5 score; risk is inverted as 6-risk."""
    values = {
        "impact": priority["impact"],
        "confidence": priority["confidence"],
        "reach_data": priority["reach_data"],
        "ease": priority["ease"],
        "isolation": priority["isolation"],
        "risk_inverse": 6 - priority["risk"],
    }
    numerator = sum(values[key] * weight for key, weight in WEIGHTS.items())
    denominator = sum(WEIGHTS.values())
    return round(numerator / denominator, 2)


def rank_hypotheses(data: dict[str, Any]) -> list[dict[str, Any]]:
    ranked: list[dict[str, Any]] = []
    for hypothesis in data["hypotheses"]:
        priority = hypothesis["prioritization"]
        ranked.append(
            {
                "rank": 0,
                "id": hypothesis["id"],
                "status": hypothesis["status"],
                "score": score_priority(priority),
                "impact": priority["impact"],
                "confidence": priority["confidence"],
                "reach_data": priority["reach_data"],
                "ease": priority["ease"],
                "isolation": priority["isolation"],
                "risk": priority["risk"],
                "evidence": priority["evidence"],
            }
        )
    ranked.sort(key=lambda item: (-item["score"], item["id"]))
    for index, item in enumerate(ranked, start=1):
        item["rank"] = index
    return ranked


def render_table(ranked: list[dict[str, Any]]) -> str:
    header = "rank\tid\tscore\timpact\tconfidence\treach\tease\tisolation\trisk"
    rows = [header]
    for item in ranked:
        rows.append(
            "\t".join(
                str(item[key])
                for key in (
                    "rank",
                    "id",
                    "score",
                    "impact",
                    "confidence",
                    "reach_data",
                    "ease",
                    "isolation",
                    "risk",
                )
            )
        )
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="Validated Hypothesis Blueprint JSON")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of a TSV table")
    args = parser.parse_args(argv)
    try:
        data = json.loads(args.path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    errors, warnings = validate_document(data)
    if errors:
        print(
            f"ERROR: blueprint validation failed with {len(errors)} error(s); run validate_hypothesis_blueprint.py for details.",
            file=sys.stderr,
        )
        return 1
    ranked = rank_hypotheses(data)
    if args.json:
        print(
            json.dumps(
                {
                    "method": "equal-weight ordinal mean: impact + confidence + reach_data + ease + isolation + (6-risk)",
                    "not_a_forecast": True,
                    "warnings": warnings,
                    "hypotheses": ranked,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
    else:
        print(render_table(ranked))
        print("NOTE: ordinal scheduling aid only; not predicted lift, probability, or financial value.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
