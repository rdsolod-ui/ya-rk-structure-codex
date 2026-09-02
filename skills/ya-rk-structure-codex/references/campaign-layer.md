# Campaign layer: UnifiedCampaign

Use this layer for decisions that apply to all child groups. Field paths below
are logical paths; the exact request envelope differs between `add`, `update`,
and `get`.

## Identity, dates, and infrastructure

| UI concept | API mapping | Decision logic |
|---|---|---|
| Unified Performance Campaign | `Campaign.UnifiedCampaign` | selects compatible `UnifiedAdGroup` and `ResponsiveAd` objects; changing an existing type is a migration, not a normal edit |
| page/site entered in the creation wizard | `UI` seed | may discover counters, goals, or an organization; it is not automatically the final ad `Href` |
| name | `Campaign.Name` | required on add; do not use a mutable name as a durable integration key |
| timezone | `Campaign.TimeZone` | controls schedule interpretation; verify the API's treatment of campaign dates separately |
| start/end | `Campaign.StartDate`, `EndDate` | period-budget dates may take precedence; scheduled start does not prove actual first delivery |
| notifications | `Campaign.Notification.EmailSettings` | operational only; support is partial for UnifiedCampaign and delivery must not be assumed |
| favorites/servicing | campaign `Settings` | administrative state; account defaults and restrictions may apply |

## Placements

Model placements as an explicit matrix, not one broad Search/Network flag:

- Search results: `BiddingStrategy.Search.PlacementTypes.SearchResults`;
- product gallery: `...ProductGallery`;
- dynamic places: `...DynamicPlaces`;
- organization/service lists: `...SearchOrganizationList`;
- Maps: paired Search and Network placement structures;
- ad networks: `BiddingStrategy.Network.PlacementTypes.Network`;
- messenger placement: treat as `UI` until a confirmed public wire field exists.

Important dependencies:

- a disabled bidding contour cannot serve even if its placement flag is `YES`;
- Search or Maps requires enabled autotargeting with at least one category in
  every group;
- Maps also requires a compatible published organization profile;
- Search/Network Maps flags and dynamic-place flags may be coupled by the API;
  do not assume independent UI switches map 1:1;
- package-strategy platform selection does not replace type-specific placement
  inspection.

## Strategy, budget, goals, and attribution

Choose exactly one bidding contour:

1. `BiddingStrategy`, or
2. `PackageBiddingStrategy`.

When a package strategy is used, do not also send campaign-level strategy,
goals, counters, or attribution fields that the contract makes mutually
exclusive. Detaching from a package strategy is an explicit transition with a
replacement campaign strategy; it is not a blind `null` patch.

Representative UnifiedCampaign strategy families include:

- maximum clicks with weekly or custom-period spend limit;
- average CPC;
- manual Search bidding (`HIGHEST_POSITION`); Network manual bidding is not a
  supported equivalent;
- maximum conversions with a budget-only or average-CPA objective;
- multiple-goal CPA using `PriorityGoals`;
- pay for conversion, including multi-goal variants;
- conversion revenue ratio strategies;
- maximum profit with margin-valued priority goals.

Do not infer one field's business meaning from another strategy. In particular,
`PriorityGoals.Value` can represent target CPA or margin depending on the
strategy. `GoalId=13`, source-of-value switches, and MaxProfit UI controls have
contract-specific meanings that must be verified before use.

Budget rules:

- spend limits belong to the campaign strategy or package strategy, never to a
  group;
- money values in API v5 commonly use micros; confirm each request schema;
- weekly and custom-period budget blocks are alternatives;
- custom-period budget requires its complete date/limit/continuation contract;
- `BidCeiling` is an auction constraint, not a budget;
- `ExplorationBudget` is an algorithm-experiment control with its own custom
  flag, not a reserve that can be inferred from weekly spend;
- published sources conflict on the minimum budget multiplier for some
  pay-for-conversion variants (Help versus API). Use the stricter current API
  constraint for staging and require a canary request/readback in any separately
  authorized implementation.

Goals and measurement:

- counters: `UnifiedCampaign.CounterIds.Items[]`;
- goals/values: strategy-specific `GoalId` plus `PriorityGoals`;
- attribution: `AttributionModel`;
- never invent a counter, goal, CPA, value, revenue source, or attribution
  model from a landing URL or campaign name;
- strategy changes can restart or destabilize learning even when no ad is sent
  to moderation.

## Schedule, URL settings, additions, and restrictions

Campaign-wide areas include:

- `TimeTargeting` and timezone-aware weekly/holiday rules;
- campaign URL-parameter block as the lowest-priority complete block;
- campaign promo, sitelinks, and callouts as parent defaults where the UI
  supports them;
- backup, call tracking, recommendations, and similar switches whose mapping
  may be partial or UI-only;
- campaign negative phrases and placement/site/app exclusions;
- prohibited IPs and other campaign-wide safeguards;
- settings with documented defaults.

Never merge campaign URL keys into a nonempty group or ad block. See
`inheritance-and-effective-state.md`.

## Campaign bid modifiers

Bid modifiers are child objects in the `BidModifiers` service. Common types
cover device, demographics, audience/retargeting, region, and other supported
contexts. Do not invent a field from an identically named UI switch.

Keep the UI delta and API value distinct. For UI adjustment `delta_percent`:

```text
coefficient = 1 + delta_percent / 100
```

For an API `BidModifier` value whose neutral value is `100`:

```text
coefficient = api_bid_modifier / 100
```

A group modifier of the same type replaces the campaign modifier for that
type. Different applicable types multiply. Regional modifiers may not apply to
Maps or organization-list placements. Never apply all types as one universal
factor without a declared device, audience, placement, and other context.

## Add, update, and get

- `add`: satisfy all required identity, type, date, and strategy fields; never
  assume an omitted optional field has the same default as the current UI.
- `update`: read the existing object first, distinguish omitted from `null`, and
  stage only fields supported by the update schema.
- `get`: request type-specific fields, settings, and status; follow pagination
  and read related services.
- lifecycle operations (suspend, resume, archive) are methods, not ordinary
  field updates.

After a write, read the campaign and every affected child service and compare
effective behavior, not merely the mutation response.
