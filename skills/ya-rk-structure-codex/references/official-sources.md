# Official source map

Contract review date for this release: **2026-09-02**.

Use only current official Yandex Help and API v5 documentation as technical
authority. This repository is a decision-oriented map, not a documentation
mirror. Before staging an exact raw request—or whenever current behavior may
have changed—refresh the relevant official pages and the API changelog.

## Discovery indexes

- [Yandex Direct Help llms.txt](https://yandex.ru/support/direct/ru/llms.txt)
- [Yandex Direct API llms.txt](https://yandex.ru/dev/direct/llms.txt)
- [Yandex Direct API llms-full.txt](https://yandex.ru/dev/direct/llms-full.txt)
- [Yandex Direct API documentation llms.txt](https://yandex.ru/dev/direct/doc/ru/llms.txt)
- [Direct Commander llms.txt](https://yandex.ru/support/direct-commander-new/ru/llms.txt)

## Product model and UI behavior

- [Unified Performance Campaign overview](https://yandex.ru/support/direct/ru/unified-performance-campaign/about)
- [Create a campaign](https://yandex.ru/support/direct/ru/unified-performance-campaign/create-campaign)
- [Create a group](https://yandex.ru/support/direct/ru/unified-performance-campaign/create-group)
- [Create a combinatorial ad](https://yandex.ru/support/direct/ru/unified-performance-campaign/create-comb-ad)
- [Upgrade to combinatorial ads](https://yandex.ru/support/direct/ru/unified-performance-campaign/upgrade-to-comb)
- [Autotargeting](https://yandex.ru/support/direct/ru/impression-criteria/autotargeting)
- [Group scenario](https://yandex.ru/support/direct/ru/impression-criteria/group-script)
- [Negative keywords and phrases](https://yandex.ru/support/direct/ru/keywords/negative-keywords)
- [Bid adjustments](https://yandex.ru/support/direct/ru/impressions/bids-adjustment)
- [Choose a strategy](https://yandex.ru/support/direct/ru/strategies/select-strategy)
- [Pay for conversions / average CPA](https://yandex.ru/support/direct/ru/strategies/average-cpa-conversions)
- [Package strategy](https://yandex.ru/support/direct/ru/strategies/portfolio-strategy)
- [Priority goals](https://yandex.ru/support/direct/ru/strategies/priority-goals)
- [Attribution model](https://yandex.ru/support/direct/ru/statistics/attribution-model)
- [URL parameter priority](https://yandex.ru/support/direct/ru/statistics/url-tags-for-camping)
- [URL parameters and dynamic variables](https://yandex.ru/support/direct/ru/statistics/url-tags)
- [Sitelinks](https://yandex.ru/support/direct/ru/efficiency/quick-links)
- [Callouts](https://yandex.ru/support/direct/ru/efficiency/callout)
- [Promotion](https://yandex.ru/support/direct/ru/efficiency/promotion)
- [Carousel](https://yandex.ru/support/direct/ru/efficiency/carousel)
- [Action button](https://yandex.ru/support/direct/ru/efficiency/button)
- [Geotargeting](https://yandex.ru/support/direct/ru/efficiency/geotargeting)
- [Time targeting](https://yandex.ru/support/direct/ru/efficiency/timetargeting)

## Hypotheses, experiments, and measurement

- [Campaign A/B experiments](https://yandex.ru/support/direct/ru/campaigns/experiments)
- [Experiments with ads and optimized rotation](https://yandex.ru/support/direct/ru/efficiency/ad-groups)
- [Audience segments](https://yandex.ru/support/direct/ru/impression-criteria/retargeting-lists)
- [Title and text recommendations](https://yandex.ru/support/direct/ru/efficiency/text-and-title)
- [Personalization](https://yandex.ru/support/direct/ru/efficiency/reformulation)
- [Performance campaign statistics](https://yandex.ru/support/direct/ru/statistics/performance-stat-guide)
- [Income and conversion value](https://yandex.ru/support/direct/ru/statistics/profit-and-value)

Yandex's experiment page is the authority for platform setup and its report.
The repository's power approximation, SRM check, confidence interval, and
decision precedence are project methodology with a deliberately narrower
binary-data scope; they are not Yandex product behavior.

## API v5 objects and methods

- [Campaign object](https://yandex.ru/dev/direct/doc/ru/objects/campaign)
- [Campaigns.add](https://yandex.ru/dev/direct/doc/ru/campaigns/add)
- [Campaigns.add UnifiedCampaign](https://yandex.ru/dev/direct/doc/ru/campaigns/add-unified-campaign)
- [Campaigns.update](https://yandex.ru/dev/direct/doc/ru/campaigns/update)
- [Campaigns.get](https://yandex.ru/dev/direct/doc/ru/campaigns/get)
- [AdGroup object](https://yandex.ru/dev/direct/doc/ru/objects/adgroup)
- [AdGroups.add](https://yandex.ru/dev/direct/doc/ru/adgroups/add)
- [AdGroups.update](https://yandex.ru/dev/direct/doc/ru/adgroups/update)
- [AdGroups.get](https://yandex.ru/dev/direct/doc/ru/adgroups/get)
- [Keywords.add](https://yandex.ru/dev/direct/doc/ru/keywords/add)
- [Keywords.get](https://yandex.ru/dev/direct/doc/ru/keywords/get)
- [AudienceTarget object](https://yandex.ru/dev/direct/doc/ru/objects/audience-target)
- [RetargetingLists service](https://yandex.ru/dev/direct/doc/ru/retargetinglists/retargetinglists)
- [BidModifier object](https://yandex.ru/dev/direct/doc/ru/objects/bidmodifier)
- [BidModifiers methods](https://yandex.ru/dev/direct/doc/ru/bidmodifiers/bidmodifiers)
- [Ad object](https://yandex.ru/dev/direct/doc/ru/objects/ad)
- [Ads.add](https://yandex.ru/dev/direct/doc/ru/ads/add)
- [Ads.update](https://yandex.ru/dev/direct/doc/ru/ads/update)
- [Ads.get](https://yandex.ru/dev/direct/doc/ru/ads/get)
- [Text-ad migration](https://yandex.ru/dev/direct/doc/ru/update-tga)
- [AdVideos.add](https://yandex.ru/dev/direct/doc/ru/advideos/add)
- [Creatives.add](https://yandex.ru/dev/direct/doc/ru/creatives/add)
- [Sitelinks service](https://yandex.ru/dev/direct/doc/ru/sitelinks/sitelinks)
- [AdExtensions service](https://yandex.ru/dev/direct/doc/ru/adextensions/adextensions)
- [Businesses.get](https://yandex.ru/dev/direct/doc/ru/businesses/get)
- [API v5 changelog](https://yandex.ru/dev/direct/doc/ru/changelog)

## Known conflicts and incomplete mappings

Treat these areas as `conflict` or `manual-gate` until the live contract is
unambiguous:

1. group `TrackingParams` versus Unified-group applicability;
2. three-level UI inheritance for sitelinks/callouts versus per-ad API binding;
3. carousel, smart centers, and action button without confirmed ResponsiveAd
   fields;
4. point/radius geo and presence modes versus `RegionIds`;
5. new-audience scenario and adult-content group switches;
6. weather and category-spend modifiers without confirmed BidModifiers fields;
7. Search audience-segment UI logic versus network-only wording on some API
   objects;
8. multi-goal and MaxProfit structures missing from neighboring enum tables;
9. pay-for-conversion minimum budget stated as 10× CPA in Help and 20× Cpa in
   the API schema;
10. ResponsiveAd multi-image/video limits versus legacy asset-page wording;
11. migrated `Title + Title2` boundary stated as `<=56` in Help and `<56` on an
    API migration page;
12. nullable/default behavior for ResponsiveAd age, business, ERIR, and price
    fields plus defects in generated examples;
13. MaxProfit UI payment/margin/horizon switches without an unambiguous wire
    representation;
14. incomplete compatibility tables for Smart TV, video, and SERP-layout
    modifiers;
15. general autotargeting documentation omitting UnifiedAdGroup while the
    current EPK/Keywords contract uses `---autotargeting`.

Do not fill these gaps by analogy. Record `unsupported`, `read-via-UI`, or
`manual-gate`, then use a current official page and an explicitly authorized
single-object canary/readback if implementation is necessary.
