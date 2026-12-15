---
name: ya-rk-structure-codex
description: Design, review, validate, and safely stage three-layer Yandex Direct Unified Performance Campaign structures across UnifiedCampaign, UnifiedAdGroup, and ResponsiveAd. Use for campaign architecture, field ownership, inheritance and effective-state resolution, UI-to-API mapping, combinatorial hypothesis cells, binary A/B sample planning and result decisions, supplied-export review, or add/update change planning. Not for performance audits, keyword research, ongoing campaign management, API execution, or live account changes.
---

# Yandex Direct campaign structure

Treat this skill as a structural compiler and validator for Unified Performance
Campaigns (EPK), not as a general campaign manager. The canonical hierarchy is:

```text
UnifiedCampaign
└── UnifiedAdGroup
    ├── targeting child objects and bid modifiers
    └── ResponsiveAd
        └── creative assets and extensions
```

Call the third layer a `ResponsiveAd` or combinatorial ad. Do not call the
campaign itself "combinatorial".

## Choose an operating mode

- `design`: turn a brief into a three-layer blueprint without account access.
- `audit`: inspect a supplied export or current-state snapshot read-only and
  calculate effective settings.
- `stage`: prepare a diff, change manifest, rollback plan, or API payload without
  applying it.
- This skill does not execute live changes. If implementation is separately
  authorized, hand the staged artifact to an appropriate executor only after
  every gate in `references/change-control.md` is satisfied.

If the request is ambiguous, stay in `design` or `audit`. Access,
credentials, "optimize the account", a prepared payload, or publication of this
skill never authorizes a Yandex Direct write.

## Apply the structural rules

1. Put strategy, budget, placements, goals, attribution, schedule, and
   campaign-wide restrictions on the campaign.
2. Put geography, query/audience conditions, group negatives, and group-level
   modifiers on the group. Remember that some objects live in separate API
   services even though the UI presents one form.
3. Put creative element sets, destination/profile, and ad-level attachments on
   `ResponsiveAd`. Direct chooses compatible combinations; never promise a full
   Cartesian product, fixed element order, or exposure of every variant.
4. Distinguish `configured`, `effective`, `derived`, and `UI-only` state.
5. Keep logical state (`inherit`, `override`, `disable`, `unknown`) separate from
   wire state (`omitted`, `null`, `set`). Never reinterpret `unknown` as
   `inherit`.
6. Resolve URL parameters as one complete block: ad, otherwise group, otherwise
   campaign. Do not merge missing keys across levels.
7. Let a group modifier replace a campaign modifier of the same type. Apply
   different modifier types successively by multiplying coefficients.
8. For Search or Maps, preserve enabled autotargeting with at least one allowed
   category in every group.
9. Before `ResponsiveAd.update`, read and resend complete `Titles` and `Texts`.
   Never update a migrated responsive ad through the legacy `TextAd` projection.
10. Never invent advertiser goals, budgets, values, targeting, claims, IDs,
    UI-only wire fields, or authorization.
11. Model one `ResponsiveAd` hypothesis cell as one segment/context, one main
    motive or barrier, one factual offer, one angle, and one landing. Variants
    express the same thesis; they do not mix unrelated offers.
12. Treat element and within-group reports as adaptive screening. Reserve a
    campaign audience-split experiment for causal confirmation and normally
    change one declared component.
13. Pre-register one primary metric, diagnostic metrics, guardrails, baseline,
    MDE, sample, duration, maturation window, and decision rules. Keep unknown
    numeric inputs as `requires_confirmation`, never plausible-looking guesses.
14. Do not call conversion value or fixed microgoal value revenue. Financial
    decisions need a named paid-order or ledger source and refund handling.
15. For a causal binary campaign A/B test, freeze the hypothesis hash, metric,
    MDE, alpha, power, sample, cutoff, maturation, guardrails, and decision rules
    before exposure. A result with a failed validity gate or sample ratio
    mismatch is `invalid`, not a winner or loser.
16. Use the bundled statistical tools only for two independent arms and a
    binary primary rate. Do not apply their p-values to CPA, revenue, profit,
    ROAS, ratio metrics, repeated users, clusters, peeking, or adaptive
    screening. A `winner` never authorizes rollout or a live write.

## Read only the supporting detail needed

- Read `references/object-model.md` for entity ownership, related services, and
  confidence labels.
- Read `references/campaign-layer.md` for campaign fields, placements,
  strategies, budgets, goals, schedules, and campaign modifiers.
- Read `references/group-layer.md` for geography, autotargeting, keywords,
  audiences, negatives, and group modifiers.
- Read `references/responsive-ad-layer.md` for creative arrays, destinations,
  assets, extensions, combinations, moderation, and update semantics.
- Read `references/inheritance-and-effective-state.md` whenever values inherit,
  override, disable, combine, or cannot be observed.
- Read `references/assembly-workflow.md` to turn a brief or snapshot into a
  validated blueprint and evidence-backed deliverable.
- Read `references/change-control.md` before any bulk edit, migration, lifecycle
  action, or external mutation.
- Read `references/hypothesis-model.md` for segments, barriers/motives, offers,
  angles, hooks, coherent `ResponsiveAd` cells, and metric ownership.
- Read `references/measurement-and-experiments.md` before comparing elements or
  ads, creating an A/B plan, scoring a backlog, or declaring a winner.
- Read `references/experiment-results.md` before calculating a binary sample,
  checking SRM, analyzing aggregate result counts, or assigning a decision
  state.
- Read `references/official-sources.md` when a contract may have changed or an
  exact API payload is needed. Refresh official pages before a live write.

## Use the offline tools

Validate a synthetic or staged blueprint without network or account writes:

```bash
python3 scripts/validate_blueprint.py path/to/blueprint.json
python3 scripts/validate_blueprint.py --json path/to/blueprint.json
```

Resolve URL precedence and bid-modifier effects from a supplied blueprint:

```bash
python3 scripts/resolve_effective_settings.py path/to/blueprint.json
```

Validate and rank a separate hypothesis backlog:

```bash
python3 scripts/validate_hypothesis_blueprint.py path/to/hypotheses.json
python3 scripts/score_hypotheses.py path/to/hypotheses.json
```

Plan and analyze a fixed-horizon, two-arm binary experiment:

```bash
python3 scripts/plan_binary_experiment.py \
  --baseline-rate 0.05 --mde-absolute 0.01 --direction increase \
  --alpha 0.05 --power 0.80 --minimum-exposure-days 28 \
  --maturation-days 7 --daily-observations-per-variant 1000
python3 scripts/analyze_experiment.py path/to/experiment-result.json
```

Use `examples/hypothesis-blueprint.example.json` as the normative Hypothesis
Blueprint 1.0 example. Its score is an ordinal scheduling aid, never a forecast
of lift, win probability, or revenue.

These tools validate the skill's portable blueprint contract. They are not a
replacement for Yandex API request validation, current account readback,
moderation, or UI inspection.

## Output contract

Return:

1. operating mode and exact scope;
2. confirmed inputs, assumptions, and missing decisions;
3. `campaign → groups → ResponsiveAds` blueprint;
4. effective-setting table with source, evidence, and confidence;
5. UI/API gaps and manual gates;
6. validation findings and moderation/learning consequences;
7. staged diff, rollback, and postchecks when changes are contemplated;
8. exact actions performed and explicitly not performed;
9. when hypotheses are in scope, the causal chain, inference level, measurement
   contract, compatibility assertions, and ranked backlog with score evidence;
10. for a completed binary A/B test, frozen hypothesis identity, readiness,
    validity and SRM gates, effect with interval, decision reasons, guardrails,
    limitations, and an explicit `decision_authorizes_rollout=false`.

## Карта идентификаторов рекламных гипотез

1. До сборки присвой стабильные ключи проекту, направлению, аудитории, гипотезе и варианту. Храни их отдельно от изменяемых названий и ID рекламной системы. Для черновика ID может оставаться пустым.

2. Пример пары — workshop-search-price-a и workshop-search-price-b. Зафиксируй одинаковую посадочную, аудиторию, цель и единственное различие. При разделении поиска и сетей используй отдельные пары.

3. Выгрузи campaign_key, group_key, variant_key, platform_id, URL, utm_campaign, utm_content, goal. Проверь отсутствие коллизий, потерянных родителей и подмены вариантов при переименовании. Сверь количество сущностей по уровням до и после записи.
