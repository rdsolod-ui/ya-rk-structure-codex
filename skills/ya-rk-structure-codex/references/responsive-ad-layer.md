# Ad layer: ResponsiveAd

A combinatorial ad in a Unified group is an API `ResponsiveAd`. It stores pools
of elements from which Direct can choose compatible combinations. Do not model
it as a fixed text ad with a second title.

## Identity and limits

- parent: `Ad.AdGroupId`, pointing to a compatible UnifiedAdGroup;
- type-specific object: `Ad.ResponsiveAd`; read type `RESPONSIVE_AD`;
- type is immutable: changing type means creating a new ad;
- per group, allow no more than 3 non-archived ResponsiveAds and 10 total,
  including archived ads.

Moving an ad to another group is not a targeting edit. Stage a new object and
explicitly account for new moderation and statistical continuity.

## Required creative fields

| Component | API mapping | Contract |
|---|---|---|
| titles | `ResponsiveAd.Titles[]` | 1-7; complete array is required on add and update |
| texts | `ResponsiveAd.Texts[]` | 1-3; complete array is required on add and update |
| destination | `ResponsiveAd.Href` or `BusinessId` | at least one is required; dependent fields can require `Href` |
| ERIR description | `ErirAdDescription` | optional compliance field, not generic ad copy |
| age label | common `Ad.AgeLabel` | compliance classification, not audience age targeting |

Exact length, character, word, and URL rules can change. The offline blueprint
validator checks collection structure and counts, not every current Yandex
text restriction. Verify exact limits against the official add/update page.

Every title must work with every text and visual that Yandex might select. The
documentation confirms automatic selection but does not promise a complete
Cartesian product, stable weights, pinning, or delivery of every element.

## Destination and display

- `Href` must include a protocol and domain and should survive redirect, `yclid`,
  UTM, and landing availability checks;
- `BusinessId` must reference a published accessible organization profile;
- when only `BusinessId` is present, fields that depend on `Href`, such as
  sitelinks or display path, may be unavailable;
- `DisplayUrlPath` and displayed domain have their own validation/derived
  behavior;
- ad-level URL parameters shown by the UI do not have a confirmed standalone
  ResponsiveAd v5 field. If materialized in `Href`, their original source may
  no longer be observable through `Ads.get`.

## Images, video, and UI-only creative controls

Images:

- add shape: flat `AdImageHashes[]`;
- update shape: nullable container such as `{Items: [...]}`;
- nonempty set: 1-5;
- `omitted` preserves, documented `null` removes all, and an empty array must
  not be assumed to mean clear;
- fetch asset content and metadata through `AdImages`.

Video:

- add shape: flat `VideoExtensionIds[]`;
- update shape: nullable container such as `{Items: [...]}`;
- nonempty set: 1-6;
- pipeline: add video, wait for readiness, create a video-extension creative,
  then attach the returned creative ID;
- fetch processing state and creative metadata through `AdVideos` and
  `Creatives`.

Treat smart crop/focal points, AI authoring switches, carousel, CTA button,
logo, and similar builder controls as `UI` unless a current public API contract
confirms a field. A generated asset becomes an ordinary asset; generation does
not waive rights, policy, or visual QA. A carousel requires separate manual/UI
evidence and must not be fabricated as `AdImageHashes` semantics.

## Extensions and commercial elements

- sitelinks: `SitelinkSetId`, with the set read through `Sitelinks`; normally
  requires `Href`;
- callouts: add uses extension IDs while update uses `CalloutSetting` operations
  (`ADD`, `REMOVE`, `SET`) or the documented nullable behavior;
- price: `PriceExtension`; validate micros, currency, qualifier, landing
  consistency, and `OldPrice > Price`;
- organization/contact: use the confirmed `BusinessId` contract. Do not copy
  legacy `TextAd.VCardId` fields into ResponsiveAd;
- promo is inherited from campaign/group and is not an ad field.

## Element-level moderation

Do not reduce status to one ad-level flag. Request and report:

- every title's status and clarification;
- every text's status and clarification;
- every image's status and clarification;
- every video's status, clarification, preview, and creative ID;
- display-path and sitelink moderation;
- overall `Status`, `State`, `StatusClarification`, categories, and age label.

An accepted ad can still contain unavailable or rejected variants, and an
element change can send only relevant material through another review. Verify
actual returned states after the write.

## Add/update/get safety

`Ads.add`:

- use native `ResponsiveAd` for new integrations;
- provide complete titles/texts and a valid destination/profile;
- respect the different add shapes for images, video, and callouts.

`Ads.update`:

- first read native ResponsiveAd fields and all relevant child assets;
- always resend the complete current `Titles` and `Texts`, even when changing
  only `Href` or another field;
- distinguish omitted, `null`, and explicit operations for every nullable
  component;
- because published request tables and schemas have conflicted for fields such
  as `BusinessId` or ERIR description, test disputed removal/update behavior on
  one object and read it back.

Legacy migration boundary:

- do not inspect a migrated responsive ad only through `TextAdFieldNames`;
- never update it using the `TextAd` projection, which can retain only the first
  title/text/image/video and destroy the combinatorial set;
- automatic legacy-to-responsive migration has its own preservation rules and
  an official boundary conflict around combined title length. Treat edge cases
  as manual and verify the resulting native arrays.

`Ads.get`:

- request both common and `ResponsiveAdFieldNames`;
- follow `LimitedBy` pagination;
- read referenced images, video/creatives, sitelinks, extensions, and business
  objects separately for a complete backup.
