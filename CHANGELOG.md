# Changelog

All notable changes to this project are documented here.

## [0.3.1] - 2026-09-02

- Added a machine-readable release manifest with tag, full commit SHA, archive
  digest, size, prefix, required files, and a SHA-256 inventory for every file.
- Added a dependency-free release verifier for checksum integrity, embedded Git
  provenance, manifest consistency, required contents, archive limits, path
  traversal, symlinks, encryption, and sensitive file classes.
- Extended tag CI to build and verify the exact release bundle.
- Added adversarial release-package tests covering tampering, unsafe paths,
  symlinks, and missing required files.

## [0.3.0] - 2026-09-02

- Added a dependency-free sample planner for fixed-horizon, equal-arm binary
  experiments with explicit alpha, power, absolute MDE, exposure, maturation,
  and volume assumptions.
- Added the `experiment-result/1.0` aggregate result contract and synthetic
  normative example.
- Added a strict two-proportion analyzer with effect sizes, Newcombe-Wilson
  interval, two-sided p-value, readiness gates, data-lineage gates, guardrails,
  and deterministic winner/loser/inconclusive/invalid precedence.
- Added a sample ratio mismatch check based on the actual randomization unit.
- Declared unsupported statistical cases and made every result explicitly
  non-authorizing for rollout or live Yandex Direct changes.
- Added synthetic unit and adversarial coverage for planning and result logic.

## [0.2.0] - 2026-09-02

- Added a public-safe causal model for combinatorial campaign hypotheses.
- Added a separate measurement and experiment contract distinguishing element
  screening, within-group screening, and campaign audience-split A/B tests.
- Added the normative Hypothesis Blueprint 1.0 JSON example.
- Added a dependency-free hypothesis validator with safety, isolation,
  statistics, metric-semantics, placement-strata, personalization, and
  combinatorial-cell checks.
- Added a transparent six-factor ordinal backlog scorer that explicitly avoids
  forecasting lift, probability, or financial value.
- Added synthetic unit and adversarial coverage for the new contract.

## [0.1.0] - 2026-09-02

- Added the initial public Agent Skill for three-layer Yandex Direct campaign
  structure design.
- Added campaign, ad-group and responsive-ad field ownership maps.
- Added inheritance, effective-state and UI-to-API guidance.
- Added an approval-gated assembly and change-control workflow.
- Added a dependency-free JSON blueprint validator and synthetic example.
- Added package validation, tests, CI and reproducible tagged release
  packaging with SHA-256 output.
