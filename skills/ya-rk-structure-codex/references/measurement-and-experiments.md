# Measurement and experiment contract

Read this reference before interpreting element reports, comparing ads,
designing a campaign A/B experiment, or deciding that a creative hypothesis
won.

For fixed-horizon sample calculation, sample ratio mismatch, aggregate binary
counts, confidence intervals, and machine-readable decision states, continue
with `experiment-results.md`.

## Three evidence levels

### 1. Element screening

Use title, text, image, and video report groupings to identify promising
signals. The observed result is conditional on the users and contexts where
Direct selected the element. It is not an estimate of what would happen if the
element replaced every alternative.

### 2. Ads within one group

Use a small number of coherent hypothesis cells for screening. Rotation can
become unequal as Direct favors ads it predicts will receive more clicks. If
the ads differ in many components, the result applies to the whole package,
not to an individual hook, image, or proof point.

### 3. Campaign A/B experiment

Use a campaign experiment for decisions that need causal confirmation. Define
one hypothesis and normally one changed component. Hold strategy, attribution,
placements, geography, schedule, audience rules, landing, and personalization
constant unless one of them is the declared factor.

Prefer an equal audience split and keep budgets proportional to allocation.
Yandex advises allowing roughly 7–14 days for strategy learning and observing
at least 10 conversions per week per variant before analysis. Treat those as
platform-readiness floors, not as a universal power calculation. Required
sample still depends on baseline, minimum detectable effect, alpha, power,
variance, conversion delay, and the selected decision method.

## Pre-registered measurement

Before exposure begins, record:

- one primary metric and its direction;
- secondary metrics used to explain the mechanism;
- guardrails and emergency stop conditions;
- baseline source and observation window;
- MDE as the smallest practically useful effect;
- alpha and power target;
- sample target per variant;
- minimum duration covering full business cycles and learning;
- conversion maturation window and equal data cutoff;
- winner, loser, inconclusive, and invalid rules.

Do not peek and stop because an interim value looks favorable. Early stopping
requires a preselected sequential method or a predeclared safety guardrail.

## Metric semantics

Use the complete causal funnel:

```text
eligible impression -> impression -> click -> loaded landing -> qualified step
-> order -> paid order -> retained order -> net revenue -> contribution profit
```

Useful formulas:

```text
CTR = clicks / impressions
CPC = spend / clicks
paid_CR = paid_orders / clicks
paid_CPA = spend / paid_orders = CPC / paid_CR
net_ROAS = net_attributed_revenue / spend
net_DRR = spend / net_attributed_revenue
contribution_profit = net_revenue - variable_costs - ad_spend
```

Yandex's Income metric uses goals for which revenue is transmitted. Conversion
value can include manually assigned microgoal values. Do not relabel conversion
value, fixed goal value, calls, chats, or leads as actual revenue. A financial
primary metric needs a named ledger or verified revenue source.

Attribution changes which traffic receives credit and can affect paid visits
under conversion-payment strategies. Keep the attribution model constant.
Offline payments, cancellations, and refunds mature after the click; analyze
both variants with the same maturation window and cutoff.

## Personalization and traffic composition

Personalization can generate adapted titles and texts while standard reporting
shows the original elements. Hold it constant between variants. If
personalization is the hypothesis, make it the sole changed component.

On Search, an edit to title, text, or landing can also change autotargeting
eligibility. Inspect queries and exposure mix before attributing the result
only to persuasion. Analyze Search and Networks as separate strata.

## Decision states

- `winner`: statistically and practically useful effect; all guardrails pass.
- `loser`: material deterioration or a predeclared guardrail failure.
- `inconclusive`: insufficient precision or the interval includes both useful
  and non-useful effects.
- `invalid`: broken tracking, moderation asymmetry, budget imbalance,
  contaminated variants, or another predeclared validity failure.

An ordinal backlog score orders work; it is not predicted lift, probability of
success, or financial value. Use `scripts/score_hypotheses.py` only after the
evidence behind each 1–5 score has been documented.

The offline result analyzer is deliberately narrower than this measurement
model: it supports only a binary primary rate in two independent arms. Use a
different preregistered method for continuous, monetary, ratio, clustered,
repeated-user, multi-arm, or sequential designs.
