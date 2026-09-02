# Binary experiment planning and result decisions

Use this reference after a campaign audience-split experiment has been selected
as the causal confirmation method. It defines a narrow, auditable offline path
for planning and analyzing one binary primary metric in two independent arms.
It does not replace Yandex's experiment report or authorize a rollout.

## Supported contract

The bundled tools support only:

- two arms named `control` and `variant`;
- equal planned allocation;
- one binary primary rate such as paid orders per eligible assigned user;
- one fixed two-sided alpha and a fixed predeclared analysis cutoff;
- an absolute minimum detectable effect (MDE);
- independent randomization units with one observation per unit;
- large-sample normal approximations.

Do not use the tools for CPA, CPC, order value, revenue, profit, ROAS, ratio
metrics, clustered or repeated-user data, more than two arms, covariate-adjusted
estimation, sequential monitoring, or platform-adaptive screening. Those cases
need an explicitly selected statistical design and qualified review.

## Freeze the hypothesis before exposure

Store the exact Hypothesis Blueprint artifact, calculate its SHA-256 hash, and
record a durable preregistration reference before traffic enters the test. The
frozen record must identify:

- the sole factor being changed;
- the randomization unit and eligible population;
- primary metric numerator, denominator, deduplication, direction, and source;
- baseline window, absolute MDE, alpha, power, and planned sample per arm;
- minimum exposure, business-cycle coverage, learning allowance, and
  conversion-maturation window;
- guardrails, hard thresholds, emergency stop rules, and decision precedence;
- analysis cutoff and policy for late-arriving conversions.

Changing these items after seeing outcomes invalidates the fixed design unless
the change follows a predeclared method.

## Plan the sample

Run:

```bash
python3 scripts/plan_binary_experiment.py \
  --baseline-rate 0.05 \
  --mde-absolute 0.01 \
  --direction increase \
  --alpha 0.05 \
  --power 0.80 \
  --minimum-exposure-days 28 \
  --maturation-days 7 \
  --daily-observations-per-variant 1000
```

The planner uses a standard large-sample two-independent-proportions
approximation and rounds up the equal-arm sample. Its result is a planning
estimate, not achieved power. Real variance, ineligible observations,
cross-device identity, attrition, interference, and traffic mix can increase
the necessary sample.

Yandex's operational recommendations—roughly 7–14 days for learning, at least
10 conversions per week per variant, proportional budgets, and at least two
full budget intervals—are separate platform-readiness floors. Use the larger
requirement from the power plan, learning, maturation, and full business-cycle
coverage.

## Validate result integrity

Before calculating an effect, verify all required gates in
`experiment-result/1.0`:

1. randomized audience split;
2. proportional budgets;
3. confirmed raw data source and metric definition;
4. verified tracking;
5. moderation symmetry;
6. isolation of the declared factor;
7. constant attribution;
8. controlled personalization;
9. no mid-test changes;
10. separate placement strata;
11. platform learning and data floors;
12. reviewed traffic composition.

Also check sample ratio mismatch (SRM) from counts of the actual randomization
unit. Do not substitute clicks, sessions, conversions, or another downstream
denominator for assigned users or audiences. An SRM signal marks the result
invalid because delivery, logging, eligibility, or assignment may be broken.

## Analyze the frozen cutoff

Copy the synthetic example and replace only with verified, aggregate counts:

```bash
python3 scripts/analyze_experiment.py examples/experiment-result.example.json
python3 scripts/analyze_experiment.py --json examples/experiment-result.example.json
```

The analyzer reports rates, absolute and relative lift, a pooled two-proportion
z-test, a two-sided p-value, and a Newcombe-Wilson confidence interval for the
absolute rate difference. It requires at least 10 outcomes and 10 non-outcomes
in each arm for this approximation. Prefer the official Yandex experiment
report for platform-defined metrics; use the offline analyzer only when the
raw binary counts and their lineage are verified.

Guardrail thresholds are deterministic safety rules. The current analyzer does
not perform significance tests for guardrails, so it must not describe a
guardrail difference as statistically significant.

## Decision precedence

Apply states in this order:

1. `invalid` when a validity gate, confirmed-source requirement, or SRM check
   fails or is unknown;
2. `loser` when a predeclared hard guardrail threshold is crossed;
3. `inconclusive` when sample, exposure, cycles, maturation, or large-sample
   conditions are incomplete;
4. `loser` for a statistically significant effect in the wrong direction;
5. `winner` only when the primary effect is statistically significant in the
   intended direction and its observed absolute magnitude reaches the MDE;
6. otherwise `inconclusive`.

A significant effect smaller than the practical MDE remains inconclusive. An
inconclusive result is not evidence of equivalence or no effect. A `winner`
does not authorize publication, budget movement, campaign edits, or rollout;
those require a separate business decision, exact change set, authorization,
canary, rollback plan, and postchecks.

## Multiplicity and peeking

One primary metric gets one declared confirmatory decision. Secondary metrics,
segments, hooks, creatives, and post-hoc cuts are diagnostic unless a multiple
testing procedure was preregistered. Do not select a favorable slice after the
test and present it as the original causal result. Do not repeatedly rerun the
fixed-horizon analyzer and stop on the first favorable p-value.
