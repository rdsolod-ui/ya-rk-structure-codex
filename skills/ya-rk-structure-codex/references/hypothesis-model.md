# Hypothesis model for combinatorial campaigns

Use this reference when the task includes audience segments, offers, hooks,
creative hypotheses, a test backlog, or a request to explain how a proposed
message should affect campaign metrics.

This is a planning model, not evidence that a particular idea will work. Never
invent an advertiser baseline, effect size, claim, price, audience fact, or
economic threshold. Record missing business inputs as `requires_confirmation`.

## Causal chain

Build every hypothesis as one traceable chain:

```text
observation
-> segment and context
-> motive or barrier
-> factual offer
-> communication angle and hook
-> proof and CTA
-> semantically compatible ResponsiveAd elements
-> message-matched landing
-> behavior
-> paid conversion
-> net economics
```

The hypothesis must state why one exact change should move one primary metric
for one defined audience. CTR, CPC, element share, and microconversions are
usually diagnostic. Prefer paid CPA, net revenue, net DRR, or contribution
profit for a final business decision when verified financial data exists.

## One hypothesis cell

One `ResponsiveAd` should represent one coherent hypothesis cell:

```text
one segment/context
+ one main motive or barrier
+ one factual offer
+ one communication angle
+ one landing destination
= one cell
```

Titles, texts, images, and videos may express that same cell in different ways
or aspect ratios. Do not use the arrays as storage for unrelated audiences,
offers, funnel stages, or contradictory claims.

Before accepting the cell, assert all of the following:

1. every element tells the same underlying story;
2. every claim is factual and supported on the landing;
3. prices, dates, eligibility, and other conditions do not conflict;
4. the CTA matches the audience's stage and requested commitment;
5. each element remains understandable without relying on a particular
   neighboring element.

Direct predicts and selects combinations for each impression. Do not assume a
full Cartesian product, equal rotation, fixed ordering, or exposure of every
variant. Design as though any semantically compatible title, text, and visual
may be paired.

## Hypothesis families and ownership

| Family | Typical owner | Primary decision metric | Diagnostics | Guardrails |
| --- | --- | --- | --- | --- |
| Segment or intent | group | paid CPA or profit per segment | reach, queries, CTR, CPC, CR | overlap, irrelevant traffic, volume |
| Offer | ad plus landing; promo may be campaign/group | profit per impression or net DRR | CTR, CR, AOV | margin, cancellations, refunds |
| Angle | `ResponsiveAd` cell | paid CPA | CTR, click-to-paid CR | order quality |
| Hook | title or visual | paid conversions per impression | CTR, CPC, element share | bounce, paid CR |
| Proof | text, visual, landing | paid CR | engagement, funnel steps | complaints, moderation |
| Prequalification | title, text, landing | qualified or paid CPA | CTR may fall while CR rises | paid volume, net revenue |
| CTA or friction | ad plus landing | completion CR | CTA clicks, step CR | lead quality |
| Format or placement | campaign plus ad | incremental paid conversions | reach, CPM, CTR | CPA, frequency, margin |
| Strategy or goal | campaign | profit, paid CPA, or net DRR | spend, conversion volume | learning, cash limit, mix |

If a test crosses several owner rows, either isolate one change or explicitly
label it a coherent bundle. A bundle can establish only whether the package
worked; it cannot identify the causal contribution of each component.

## Search, Networks, and retargeting

On Search, start from query intent. Autotargeting uses the title, text, and
landing as relevance signals, so a creative edit can change both response and
traffic composition. Unless queries and exposure are otherwise controlled,
describe the intervention as `message + traffic mix`.

In Networks, context, interest, visual pattern, format, and demand stage matter
more. Audience conditions may broaden eligibility. Never pool Search and
Network results without placement strata because their inventory, intent,
baseline CTR, and conversion behavior differ.

For retargeting, derive the hypothesis from the unfinished step: explain value
after a shallow visit, resolve a known objection after comparison, remove
checkout friction after an abandoned start, or define a separate upsell after
purchase. Repeating the same message is not a new mechanism.

## Required record

Use `examples/hypothesis-blueprint.example.json` as the normative portable
contract and validate it with `scripts/validate_hypothesis_blueprint.py`. The
record must include:

- observation and evidence status;
- segment, context, motive/barrier, offer, angle, hook, proof, CTA, and landing;
- mechanism and exact intervention;
- test method, owner layer, control, variant, held constants, and inference
  limit;
- primary, secondary, and guardrail metrics;
- baseline, MDE, sample, duration, maturation window, and decision rules;
- a coherent combinatorial cell and compatibility assertions;
- transparent ordinal prioritization inputs.

The validator proves contract completeness and internal consistency only. It
does not validate market truth, statistical power, tracking, moderation, or
future performance.
