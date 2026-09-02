# Research basis

Research snapshot: 2026-09-02 (Europe/Moscow).

The skill's three-layer model was assembled from official Yandex materials.
The top-level discovery pass covered the official machine-readable indexes:

- [Yandex Direct Help index](https://yandex.ru/support/direct/ru/llms.txt)
- [Direct API v5 index](https://yandex.ru/dev/direct/doc/ru/llms.txt)
- [Direct Commander index](https://yandex.ru/support/direct-commander-new/ru/llms.txt)

The dated index snapshot contained 772 entries and 764 unique URLs. Those
counts describe the research snapshot; they are not product invariants.

## Primary structure sources

The Help layer was grounded in the Unified Performance Campaign workflow:

- [Unified Performance Campaign overview](https://yandex.ru/support/direct/ru/unified-performance-campaign/about)
- [Campaign creation](https://yandex.ru/support/direct/ru/unified-performance-campaign/create-campaign)
- [Ad-group creation](https://yandex.ru/support/direct/ru/unified-performance-campaign/create-group)
- [Combinatorial ad creation](https://yandex.ru/support/direct/ru/unified-performance-campaign/create-comb-ad)
- [Upgrade to combinatorial ads](https://yandex.ru/support/direct/ru/unified-performance-campaign/upgrade-to-comb)

The API mapping was grounded in the current API v5 object and service pages:

- [Campaign object](https://yandex.ru/dev/direct/doc/ru/objects/campaign)
- [Add a Unified Campaign](https://yandex.ru/dev/direct/doc/ru/campaigns/add-unified-campaign)
- [Campaign add, get and update](https://yandex.ru/dev/direct/doc/ru/campaigns/add)
- [Ad-group object](https://yandex.ru/dev/direct/doc/ru/objects/adgroup)
- [Ad-group add](https://yandex.ru/dev/direct/doc/ru/adgroups/add)
- [Ad-group get](https://yandex.ru/dev/direct/doc/ru/adgroups/get)
- [Ad-group update](https://yandex.ru/dev/direct/doc/ru/adgroups/update)
- [Ad object](https://yandex.ru/dev/direct/doc/ru/objects/ad)
- [Ad add](https://yandex.ru/dev/direct/doc/ru/ads/add)
- [Ad get](https://yandex.ru/dev/direct/doc/ru/ads/get)
- [Ad update](https://yandex.ru/dev/direct/doc/ru/ads/update)
- [API change log](https://yandex.ru/dev/direct/doc/ru/changelog)

Cross-layer behavior was checked against the relevant official pages:

- [Autotargeting](https://yandex.ru/support/direct/ru/impression-criteria/autotargeting)
- [Bid adjustments](https://yandex.ru/support/direct/ru/impressions/bids-adjustment)
- [URL parameters](https://yandex.ru/support/direct/ru/statistics/url-tags)
- [Campaign URL parameters](https://yandex.ru/support/direct/ru/statistics/url-tags-for-camping)
- [Negative keywords](https://yandex.ru/support/direct/ru/keywords/negative-keywords)
- [Strategies](https://yandex.ru/support/direct/ru/strategies/select-strategy)
- [Attribution models](https://yandex.ru/support/direct/ru/statistics/attribution-model)

## Hypothesis and experiment sources

The v0.2.0 extension was checked against the official behavior of
combinatorial ads, adaptive ad rotation, campaign experiments, targeting,
personalization, and performance reporting:

- [Combinatorial ad creation](https://yandex.ru/support/direct/ru/unified-performance-campaign/create-comb-ad)
- [Campaign A/B experiments](https://yandex.ru/support/direct/ru/campaigns/experiments)
- [Experiments with ads](https://yandex.ru/support/direct/ru/efficiency/ad-groups)
- [Autotargeting](https://yandex.ru/support/direct/ru/impression-criteria/autotargeting)
- [Audience segments](https://yandex.ru/support/direct/ru/impression-criteria/retargeting-lists)
- [Title and text recommendations](https://yandex.ru/support/direct/ru/efficiency/text-and-title)
- [Personalization](https://yandex.ru/support/direct/ru/efficiency/reformulation)
- [Performance campaign statistics](https://yandex.ru/support/direct/ru/statistics/performance-stat-guide)
- [Income and conversion value](https://yandex.ru/support/direct/ru/statistics/profit-and-value)

The platform documents automated combination selection and optimized ad
rotation. Therefore, the skill treats element and within-group comparisons as
screening, not randomized causal estimates. Its `one hypothesis cell` model,
causal chain, pre-registration contract, and ordinal prioritization formula are
project methodology built on those constraints; they are not Yandex product
claims.

## Evidence policy

Each field should retain one of four labels: documented API behavior,
documented UI behavior, inferred mapping, or unresolved conflict. Runtime
responses and the current change log take precedence over this dated
snapshot. A missing API field must not be invented from a similarly named UI
control.

## No documentation mirror

This repository does not reproduce or bundle the Yandex documentation. It
stores a compact operating model and links to the live official sources. This
keeps the package small, respects source ownership and avoids presenting a
stale copy as current truth.

The repository also excludes advertiser exports, account identifiers,
credentials, production payloads and internal campaign data.
