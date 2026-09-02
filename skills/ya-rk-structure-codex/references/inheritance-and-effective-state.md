# Inheritance and effective-state resolution

Raw fields do not by themselves describe delivery. Resolve each setting with
its source, evidence, and confidence, while preserving unknowns.

## URL parameters select one whole block

Choose the highest-priority nonempty block:

In the portable schema the blocks are layered `tracking_params` objects.
Resolve their nonempty `value` fields in this order:

```text
selected_block = ad.tracking_params.value
                 else group.tracking_params.value
                 else campaign.tracking_params.value
                 else empty
```

Do not fill missing keys from lower levels. After selecting the one block,
combine it with query parameters already present in `Href`; for a duplicate
name, the selected block's value wins.

Example:

```text
campaign block: utm_source=yandex&utm_campaign=parent
group block:    utm_campaign=group
ad block:       empty
Href:           https://example.invalid/page?utm_source=old&ref=creative

effective URL:
https://example.invalid/page?utm_source=old&ref=creative&utm_campaign=group
```

The campaign `utm_source` is not added because the nonempty group block was
selected whole. The `Href` value for `utm_source` remains only because that key
does not occur in the selected group block.

If an ad-level UI block cannot be observed through the public API, mark the
effective source `unknown` until UI evidence is available. Do not fall through
to the group merely because the API lacks a field.

Changing a URL-parameter block can trigger ad remoderation. Validate actual
landing URLs, redirects, macros, UTM, and `yclid` after any external change.

## Sitelinks and callouts

The UI priority is generally:

```text
ad > group > campaign
```

But API v5 exposes the final attachment principally on the ad. Commander/XLS or
another editor can materialize inherited values at the ad level and thereby
change future inheritance behavior. Record both:

- the effective attached set;
- whether the source is explicitly ad-level, inherited, materialized, or
  unknown.

Do not reconstruct parent inheritance from an ad attachment alone.

## Promo

Promo is a campaign/group inheritance relationship, not a ResponsiveAd field.
A group can normally:

- inherit campaign promo;
- override with its own promo;
- explicitly disable promo.

These are three distinct logical states. An absent public wire field does not
prove `inherit`; preserve `unknown` unless evidence distinguishes the states.

## Bid modifiers

For context `x` and modifier type `t`:

```text
effective_t(x) = group_t(x) if a group modifier of type t applies
                 campaign_t(x) otherwise if it applies
                 1.0 otherwise

total(x) = product(effective_t(x) for every applicable distinct type t)
```

Same-type group and campaign modifiers do not multiply; the group version
replaces the campaign version. Different types multiply rather than add.

Example:

```text
campaign mobile = 1.20
campaign audience = 0.80
group mobile = 0.90

effective for matching mobile audience = 0.90 * 0.80 = 0.72
```

Keep Yandex's allowed ranges, neutral API value, placement exceptions, and
rounding separate from this mathematical model. A modifier that is inapplicable
on Maps or another placement must be removed from that context's product.

## Negative phrases

Campaign negatives, group negatives, and keyword-local negatives are generally
combined. Preserve the documented exception where a negative phrase wholly
contained in the keyword may not exclude that keyword. Report the effective
rule per placement; network behavior must not be inferred from Search alone.

## Audience and query conditions

Use an explicit expression tree instead of flattening labels:

```text
Search:   (keyword OR autotargeting) AND (segment_1 OR segment_2 ...)
Networks: keyword/autotargeting/audience conditions follow network OR behavior
```

Autotargeting categories and brand-mention options have their own internal
combination rule; selected category and selected brand sets combine through
`AND`.

## Effective eligibility

For campaign `c`, group `g`, ad `a`, context `x`:

```text
eligible(c,g,a,x) =
  campaign_state_allows(c)
  AND placement_enabled(c,x)
  AND strategy_contour_enabled(c,x)
  AND group_state_allows(g)
  AND region_matches(g,x)
  AND targeting_expression_matches(g,x)
  AND ad_state_allows(a)
  AND format_compatible(a,x)
  AND required_elements_accepted(a,x)
```

This expression does not predict delivery volume. Budget pacing, auction,
quality prediction, policy, inventory, and learning remain external factors.

## Learning versus moderation

Keep these risk channels separate:

| Change | Primary risk |
|---|---|
| strategy, goal, attribution, budget, important targeting | learning or traffic discontinuity |
| title, text, image, video, `Href`, display path, additions | moderation and creative availability |
| URL block | moderation plus analytics discontinuity |
| pause/archive/type migration | lifecycle and statistical continuity |

A change can affect both channels. State what is confirmed by documentation
and what requires post-change observation.
