# Change control boundary

This skill produces designs, audits supplied evidence, and stages structural
changes. It has no Yandex API client and performs no live account mutation.
Publication or installation of the skill does not authorize any campaign edit.

If another authorized executor will apply a staged change, require the controls
below before handing it off.

## Exact write gate

The executor must have all of these:

1. explicit user authorization for the exact account, campaign/group/ad IDs,
   fields, values, and scope;
2. a fresh timestamped before-snapshot with a content hash;
3. a reviewed before/after diff with no hidden dependent change;
4. current official method contracts for every field being written;
5. a rollback or forward-repair action for every mutated object, including
   UI-only state that an API payload cannot restore;
6. known moderation, learning, lifecycle, attribution, and budget effects;
7. a canary plan for every disputed or high-risk contract;
8. post-write readback and functional checks.

Credentials, account access, a request to inspect, and broad language such as
“optimize everything” are not a write gate.

## Complete preflight snapshot

Capture only the exact authorized scope, but include every dependency needed to
reconstruct effective behavior:

- `Campaigns.get`: common fields, UnifiedCampaign strategy subfields,
  placements, timing, negatives, goals, counters, and settings;
- `AdGroups.get`: common and UnifiedAdGroup fields;
- `Keywords.get`: ordinary keywords and `---autotargeting`;
- `AudienceTargets.get` and `RetargetingLists.get` where relevant;
- `BidModifiers.get` at campaign and group levels;
- `Ads.get`: common and complete ResponsiveAd fields plus element statuses;
- referenced `AdImages`, `AdVideos`, `Creatives`, `Sitelinks`, `AdExtensions`,
  and `Businesses` objects;
- authorized UI evidence for non-exported state such as point geo, new-audience
  scenario, adult-content controls, weather/category-spend modifiers,
  carousel/button, promo, and inheritance provenance;
- account/campaign lifecycle, funds, and constraints relevant to serving.

Use immutable IDs, not names. Preserve timestamps and hashes. Never place
tokens, cookies, passwords, private keys, or real advertiser exports in this
public repository.

## Stage the mutation

For each proposed operation record:

- object/service/method;
- exact IDs and preconditions;
- old configured and effective value;
- new configured and expected effective value;
- method-specific wire operation: omitted, `null`, explicit value, or collection
  operation;
- downstream objects and UI state at risk;
- moderation and learning consequences;
- rollback or forward repair;
- readback and functional acceptance criteria.

Mandatory structural checks:

- `ResponsiveAd.update` resends complete native `Titles` and `Texts`;
- no migrated ResponsiveAd is read or updated through legacy `TextAd`;
- URL resolution chooses one whole block and then handles `Href` collisions;
- Search/Maps groups retain valid enabled autotargeting;
- same-type modifiers resolve by group override and different types multiply;
- inherited sitelinks/callouts/promo are not accidentally materialized,
  detached, or disabled;
- a UI-only setting is not serialized into a guessed API field.

## Canary and bounded rollout

For a disputed, destructive, or bulk operation:

1. validate the staged request without mutation when the service supports it;
2. apply to one explicitly approved low-risk object;
3. read back through native and related services;
4. inspect relevant UI-only state;
5. check final URLs, moderation, lifecycle, and traffic/learning signals;
6. continue only if the acceptance criteria pass.

A successful mutation response does not prove the intended effective state.

## Postflight

Create a fresh after-snapshot and compare it to the before-snapshot and
approved diff. Verify:

- parent and child `State`, `Status`, and element moderation;
- exact effective placements, targeting, URL source, and modifier chain;
- redirect and query behavior, including `yclid` and analytics tags;
- no unintended loss of arrays, assets, inherited additions, or UI-only state;
- expected learning/mode state and no accidental budget or goal change;
- rollback readiness until acceptance is complete.

Report exact actions performed, rejected, and not performed. If evidence or
authorization is incomplete, stop at the staged artifact.
