# Assembly workflow

Use this workflow to convert a brief or supplied snapshot into a portable,
reviewable three-layer blueprint. The workflow does not connect to Yandex
Direct and does not execute API changes.

## 1. Fix scope and evidence

Record:

- mode: `design`, `audit`, or `stage`;
- campaign objective and product/landing evidence;
- intended placements;
- supplied account/export sources and snapshot time;
- confirmed business values versus assumptions;
- unresolved owner decisions;
- exact entities in scope.

Mark absent business inputs `unknown` or `requires_confirmation`. Never invent
budget, CPA, goals, counter IDs, geo, schedule, claims, or authorization.
In the portable JSON, record high-impact campaign decisions as objects with
`status` (`confirmed`, `assumed`, `requires_confirmation`, or
`not_applicable`) and `value`. Unknown decisions use
`{"status":"requires_confirmation","value":null}`.

## 2. Build the campaign layer

Decide and document:

- UnifiedCampaign identity, dates, timezone, and lifecycle intention;
- placement matrix and compatible Search/Network strategy contours;
- bidding strategy, spend period, goals/values/counters, and attribution;
- schedule, campaign negatives/exclusions, additions, and URL block;
- campaign modifier objects;
- UI-only settings and current evidence.

Use exactly one bidding contour: campaign strategy or package strategy.

## 3. Build each group layer

For every group, document:

- parent campaign reference, name, and regions;
- Search/Network targeting expression;
- autotargeting special child and category/brand configuration;
- keywords, group negatives, audiences, and retargeting conditions;
- group modifier objects;
- group URL/addition/promo logical states;
- UI-only or disputed controls.

If Search or Maps is enabled, block a group whose enabled autotargeting has no
category.

## 4. Build each ResponsiveAd

For every ad, document:

- parent group, lifecycle state, and native type;
- 1-7 titles and 1-3 texts;
- `Href` and/or published `BusinessId`;
- image hashes and video creative IDs within supported counts;
- display path, sitelinks, callouts, price, ERIR, and age label when applicable;
- UI-only components as manual evidence, never guessed wire fields;
- semantic compatibility of potential title/text/visual combinations.

Keep total and non-archived ad counts per group within the documented limits.
The count check covers the objects listed in a design/audit blueprint. In
`stage` mode, add a complete `inventory_snapshot` to every group with
`projected_total_ads`, `projected_non_archived_ads`, and a timestamped
`snapshot_reference`; otherwise the validator cannot certify live limits.

## 5. Resolve effective behavior

For every group/ad, calculate:

- whole-block URL source and final query collision behavior;
- sitelink/callout source confidence;
- promo state (`inherit`, `override`, `disable`, `unknown`);
- modifier chain and total coefficient by relevant context;
- combined negatives and targeting expression;
- placement eligibility and manual gaps.

Never replace `unknown` with a convenient inherited value.

## 6. Add a hypothesis contract when requested

Read `hypothesis-model.md` and `measurement-and-experiments.md`. Keep the
structural campaign blueprint and the experiment record as separate artifacts:

- the structure blueprint describes what owns each setting and its effective
  state;
- Hypothesis Blueprint 1.0 describes why a coherent cell should work, how it
  will be measured, and what conclusion the design can support.

Use `examples/hypothesis-blueprint.example.json`. Do not embed different
segments, offers, angles, or landings in one cell. Label element reports and
within-group comparisons as screening. For a causal campaign A/B plan, hold
personalization and all non-factors constant, declare audience allocation and
proportional budgets, and pre-register statistics and maturation.

When the primary metric is a binary rate, read `experiment-results.md`, freeze
the hypothesis artifact and hash, calculate the planned sample, and keep the
result in a separate `experiment-result/1.0` artifact. Do not analyze CPA,
revenue, profit, ROAS, or repeated-user data with the binary helper. Treat a
sample ratio mismatch as an invalid result and never turn `winner` into
automatic rollout authorization.

## 7. Validate offline

From the skill directory:

```bash
python3 scripts/validate_blueprint.py examples/blueprint.example.json
python3 scripts/validate_blueprint.py --json examples/blueprint.example.json
python3 scripts/resolve_effective_settings.py examples/blueprint.example.json
python3 scripts/validate_hypothesis_blueprint.py examples/hypothesis-blueprint.example.json
python3 scripts/score_hypotheses.py examples/hypothesis-blueprint.example.json
python3 scripts/plan_binary_experiment.py --baseline-rate 0.05 --mde-absolute 0.01 --direction increase --alpha 0.05 --power 0.80 --minimum-exposure-days 28 --maturation-days 7 --daily-observations-per-variant 1000
python3 scripts/analyze_experiment.py examples/experiment-result.example.json
```

The validator exposes two finding buckets:

- `ERROR`: structurally invalid or unsafe; exit code `1`;
- `WARNING`: material uncertainty, including UI/API conditions that need a
  manual gate; normal exit `0`, or exit `2` with `--strict`.

`VALID` means that no `ERROR` was found by this offline contract. It does not
mean that a warning is resolved or that a live request is authorized.

Passing does not prove that the live Yandex API will accept a payload.

## 8. Produce the deliverable

Return:

1. evidence register and unresolved decisions;
2. a campaign → groups → ads tree;
3. field table: configured value, effective value, source, evidence,
   confidence, UI/API status;
4. validation findings;
5. moderation and learning risk matrix;
6. if staging was requested, exact before/after diff, dependencies, rollback,
   postchecks, and a machine-readable `stage_manifest` containing
   `target_reference`, `preflight_snapshot`, `diff_reference`, `rollback_plan`,
   and a nonempty `postchecks` list;
7. explicit statement that no live write occurred;
8. when hypotheses are in scope, causal chain, evidence level, primary and
   guardrail metrics, statistical unknowns, compatibility assertions, and the
   transparent ordinal backlog score;
9. when a binary experiment result is in scope, frozen hypothesis hash,
   allocation/SRM check, readiness and validity gates, effect interval,
   guardrails, decision reasons, limitations, and explicit non-authorization.

## Portable JSON shape

Use `examples/blueprint.example.json` as the normative executable example. The
portable contract intentionally uses semantic names rather than pretending to
be a raw Yandex request. This compact example is also covered by the unit
tests:

```json
{
  "schema_version": "1.0",
  "mode": "design",
  "operation": {"kind": "create"},
  "write_gate": {"execute": false},
  "campaign": {
    "type": "UNIFIED_CAMPAIGN",
    "name": "PUBLIC EXAMPLE | Search and Network",
    "bidding_strategy": {"status": "requires_confirmation", "value": null},
    "budget": {"status": "requires_confirmation", "value": null},
    "goals": {"status": "requires_confirmation", "value": null},
    "attribution_model": {"status": "requires_confirmation", "value": null},
    "placements": ["SEARCH", "NETWORK"],
    "tracking_params": {
      "logical_state": "override",
      "wire_state": "set",
      "value": "utm_source=yandex"
    },
    "modifiers": [],
    "groups": [
      {
        "type": "UNIFIED_AD_GROUP",
        "name": "Moscow | Example service",
        "region_ids": [213],
        "autotargeting": {"enabled": true, "categories": ["TARGET"]},
        "modifiers": [],
        "tracking_params": {
          "logical_state": "inherit",
          "wire_state": "omitted",
          "value": null
        },
        "ads": [
          {
            "type": "RESPONSIVE_AD",
            "state": "ACTIVE",
            "titles": ["Example service in Moscow"],
            "texts": ["A synthetic public example for structural validation."],
            "href": "https://example.invalid/landing",
            "tracking_params": {
              "logical_state": "inherit",
              "wire_state": "omitted",
              "value": null
            }
          }
        ]
      }
    ]
  }
}
```

Raw API payloads belong in a separate staged artifact with a recorded official
contract date. Never pass the portable blueprint directly to an API client.

The companion resolver covers layered tracking parameters, sitelinks,
callouts, campaign/group promo, and a symbolic modifier chain. Targeting
expression, negative-phrase behavior, and placement eligibility still require
the evidence-driven analysis in this workflow; the resolver does not claim to
compute them.
