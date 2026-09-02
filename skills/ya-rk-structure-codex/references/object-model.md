# Three-layer object model

## Canonical tree

```text
Campaigns.UnifiedCampaign
├── campaign bid modifiers (BidModifiers service)
├── campaign negatives and shared additions
└── AdGroups.UnifiedAdGroup
    ├── Keywords, including the special ---autotargeting child
    ├── AudienceTargets and RetargetingLists
    ├── group bid modifiers (BidModifiers service)
    └── Ads.ResponsiveAd
        ├── AdImages
        ├── AdVideos -> Creatives
        ├── Sitelinks
        ├── AdExtensions / callouts
        └── Businesses
```

The UI may display these objects on one page, but a complete read or rollback
requires every relevant service. `Campaigns.get + AdGroups.get + Ads.get` alone
is not a complete snapshot.

## Ownership matrix

| Concern | Owning layer | Notes |
|---|---|---|
| campaign type, dates, timezone | campaign | `UnifiedCampaign` selects the compatible group/ad model |
| placements | campaign | Search and Network structures can be coupled |
| bidding strategy and spend limit | campaign or package strategy | never create a group budget |
| goals, goal values, attribution, counters | campaign | group modifiers may adjust target KPI, not replace goal semantics |
| schedule and campaign-wide exclusions | campaign | schedule uses the campaign timezone |
| geographic eligibility | group | campaign regional modifier changes bid economics, not group region selection |
| keywords, autotargeting, audiences, group negatives | group and child services | conditions combine differently on Search and Networks |
| creative titles, texts, media, destination | responsive ad | ad does not choose its audience |
| moderation details | ad and individual elements | aggregate ad status is insufficient |

## State dimensions

Keep four state dimensions separate:

- `configured`: the value explicitly stored at a layer;
- `effective`: the value after inheritance, override, disable, and combination;
- `derived`: a value calculated by Yandex or returned only after processing;
- `ui_only`: observable or editable in the web interface without a confirmed
  public API field.

Also keep logical and wire state separate:

| Logical state | Meaning | Possible wire representation |
|---|---|---|
| `inherit` | deliberately use the parent value | often omitted, but only when the contract confirms omission means inherit |
| `override` | deliberately replace the parent value | explicit value or collection |
| `disable` | deliberately turn off inherited behavior | API-specific `null`, flag, or operation; never guess |
| `unknown` | evidence is insufficient | do not serialize; request evidence or place a manual gate |

At the wire level, `omitted`, `null`, an empty collection, and a populated
value can be four different operations. Determine the exact meaning from the
method-specific current API page before staging a payload.

## Mapping labels

Use these labels in field inventories:

- `1:1`: a direct public API field is confirmed;
- `service`: the state belongs to another API service;
- `UI`: the UI exposes it but no public field is confirmed;
- `derived`: returned/read-only or computed by Yandex;
- `conditional`: visible or valid only when another choice enables it;
- `conflict`: official sources disagree or add/update/get shapes differ;
- `manual-gate`: a live canary and readback are required before wider use.

For every important value, report `value`, `source`, `evidence`, and
`confidence` (`confirmed`, `inferred`, `unknown`).

## Display eligibility

A potential impression exists only when all required conditions hold:

```text
campaign can serve
AND selected placement is enabled
AND group can serve
AND group region and targeting expression match
AND at least one ResponsiveAd can serve on that placement
AND required creative elements have acceptable moderation state
AND account/budget/strategy constraints permit the auction
```

This is an eligibility model, not a guarantee of an impression. Auction,
prediction, policy, budget pacing, and inventory still determine delivery.
