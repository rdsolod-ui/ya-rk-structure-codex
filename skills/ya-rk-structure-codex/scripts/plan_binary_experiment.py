#!/usr/bin/env python3
"""Plan an equal-allocation two-arm experiment for a binary rate.

Uses a large-sample normal approximation for two independent proportions.
This offline helper is not valid for CPA, revenue, order value, profit, or
other continuous/ratio metrics and does not operate a Yandex Direct account.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from statistics import NormalDist
from typing import Any


def required_sample_per_variant(
    baseline: float,
    mde_absolute: float,
    alpha: float = 0.05,
    power: float = 0.8,
    direction: str = "increase",
) -> int:
    """Return equal sample per arm for a two-sided two-proportion z design."""
    if not 0 < baseline < 1:
        raise ValueError("baseline must be between 0 and 1")
    if not 0 < mde_absolute < 1:
        raise ValueError("mde_absolute must be between 0 and 1")
    if not 0 < alpha < 0.5:
        raise ValueError("alpha must be between 0 and 0.5")
    if not 0.5 < power < 1:
        raise ValueError("power must be between 0.5 and 1")
    if direction not in {"increase", "decrease"}:
        raise ValueError("direction must be increase or decrease")

    alternative = baseline + mde_absolute if direction == "increase" else baseline - mde_absolute
    if not 0 < alternative < 1:
        raise ValueError("baseline plus/minus mde_absolute must remain between 0 and 1")

    midpoint = (baseline + alternative) / 2
    z_alpha = NormalDist().inv_cdf(1 - alpha / 2)
    z_power = NormalDist().inv_cdf(power)
    numerator = (
        z_alpha * math.sqrt(2 * midpoint * (1 - midpoint))
        + z_power
        * math.sqrt(
            baseline * (1 - baseline)
            + alternative * (1 - alternative)
        )
    ) ** 2
    return math.ceil(numerator / (alternative - baseline) ** 2)


def build_plan(
    baseline: float,
    mde_absolute: float,
    alpha: float,
    power: float,
    direction: str,
    minimum_exposure_days: int,
    maturation_days: int,
    daily_observations_per_variant: float | None,
) -> dict[str, Any]:
    sample = required_sample_per_variant(
        baseline, mde_absolute, alpha, power, direction
    )
    alternative = baseline + mde_absolute if direction == "increase" else baseline - mde_absolute
    sample_driven_days = None
    exposure_days = minimum_exposure_days
    if daily_observations_per_variant is not None:
        if daily_observations_per_variant <= 0:
            raise ValueError("daily_observations_per_variant must be positive")
        sample_driven_days = math.ceil(sample / daily_observations_per_variant)
        exposure_days = max(exposure_days, sample_driven_days)
    return {
        "method": "large-sample normal approximation for two independent binary proportions",
        "alternative": "two-sided",
        "equal_allocation": True,
        "baseline_rate": baseline,
        "alternative_rate_at_mde": alternative,
        "direction": direction,
        "mde_absolute": mde_absolute,
        "mde_relative": mde_absolute / baseline,
        "alpha": alpha,
        "power": power,
        "required_sample_per_variant": sample,
        "minimum_exposure_days": minimum_exposure_days,
        "sample_driven_days": sample_driven_days,
        "planned_exposure_days": exposure_days,
        "maturation_days_after_last_exposure": maturation_days,
        "earliest_analysis_day_from_start": exposure_days + maturation_days,
        "scope_limit": "binary rates only; not CPA, revenue, AOV, profit, or other continuous/ratio metrics",
        "not_authorization": True,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--baseline-rate",
        "--baseline",
        dest="baseline",
        type=float,
        required=True,
        help="Baseline binary outcome rate; --baseline is a compatibility alias.",
    )
    parser.add_argument("--mde-absolute", type=float, required=True)
    parser.add_argument("--alpha", type=float, default=0.05)
    parser.add_argument("--power", type=float, default=0.8)
    parser.add_argument("--direction", choices=("increase", "decrease"), default="increase")
    parser.add_argument("--minimum-exposure-days", type=int, required=True)
    parser.add_argument("--maturation-days", type=int, required=True)
    parser.add_argument("--daily-observations-per-variant", type=float)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.minimum_exposure_days <= 0 or args.maturation_days < 0:
        print("ERROR: minimum exposure must be positive and maturation days non-negative", file=sys.stderr)
        return 2
    try:
        plan = build_plan(
            args.baseline,
            args.mde_absolute,
            args.alpha,
            args.power,
            args.direction,
            args.minimum_exposure_days,
            args.maturation_days,
            args.daily_observations_per_variant,
        )
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(plan, indent=2, ensure_ascii=False))
    else:
        for key, value in plan.items():
            print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
