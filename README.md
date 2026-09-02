# ya-rk-structure-codex

[![Validate](https://github.com/rdsolod-ui/ya-rk-structure-codex/actions/workflows/validate.yml/badge.svg)](https://github.com/rdsolod-ui/ya-rk-structure-codex/actions/workflows/validate.yml)
[![skills.sh](https://skills.sh/b/rdsolod-ui/ya-rk-structure-codex)](https://skills.sh/rdsolod-ui/ya-rk-structure-codex/ya-rk-structure-codex)
[![License: MIT](https://img.shields.io/badge/License-MIT-22c55e.svg)](LICENSE)

An installable Agent Skill for designing, reviewing and validating the
three-layer structure of Yandex Direct Unified Performance Campaigns:

```text
campaign
└── ad group
    └── responsive (combinatorial) ad
```

The skill maps business intent and Yandex Direct UI concepts to API v5
objects, explains inheritance and effective settings, and produces an
approval-gated campaign blueprint before any account mutation.

Version 0.3.0 formalizes the full controlled-experiment loop: one coherent
`ResponsiveAd` cell, a pre-registered measurement contract, explicit
screening-versus-causal inference, a transparent ordinal backlog score, binary
sample planning, SRM and validity checks, effect intervals, and non-authorizing
winner/loser/inconclusive/invalid decisions.

It is intentionally narrower than a general Yandex Direct audit skill. It
does not optimize a live account, call authenticated endpoints or mirror
Yandex documentation. The repository contains no advertiser exports,
credentials or private account data.

## Which skill should I use?

- Use **ya-rk-structure-codex** for field-level EPK architecture,
  campaign/group/ResponsiveAd ownership, inheritance, offline blueprints, and
  structural QA, hypothesis cells, and experiment-ready planning.
- Use [ya-direct-codex](https://github.com/rdsolod-ui/ya-direct-codex) for the
  broader Yandex Direct documentation map, performance audits, reporting,
  measurement, API operations, and separately authorized account work.

This split prevents a structural design request from being mistaken for
authorization to manage a live advertising account.

## Install

### Codex

```bash
npx --yes skills add rdsolod-ui/ya-rk-structure-codex \
  --skill ya-rk-structure-codex \
  --agent codex \
  --global \
  --copy \
  --yes
```

For a reproducible install pinned to this release:

```bash
npx --yes skills@1.5.20 add \
  https://github.com/rdsolod-ui/ya-rk-structure-codex/tree/v0.3.1 \
  --skill ya-rk-structure-codex \
  --agent codex \
  --global \
  --copy \
  --yes
```

Invoke it with:

```text
Use $ya-rk-structure-codex to design a Search and Network campaign blueprint,
show inherited and effective settings for every layer, build coherent
hypothesis cells with measurement gates, and validate them.
Do not make live changes.
```

### Claude Code

```bash
npx --yes skills add rdsolod-ui/ya-rk-structure-codex \
  --skill ya-rk-structure-codex \
  --agent claude-code \
  --global \
  --copy \
  --yes
```

## Кратко на русском

`ya-rk-structure-codex` помогает агенту:

- разложить ЕПК на три владельца настроек: кампанию, группу и объявление;
- сопоставить поля интерфейса с `UnifiedCampaign`, `UnifiedAdGroup` и
  `ResponsiveAd` API v5;
- показать явно заданные, унаследованные и эффективные значения;
- проверить ограничения автотаргетинга, назначения объявления, количества
  вариантов и объявлений в группе;
- отделить документированные API-поля от UI-only настроек и неоднозначностей;
- подготовить точный change set, preflight и rollback без самовольного
  изменения действующей рекламы;
- собрать причинную цепочку гипотезы от сегмента и барьера до оплаченной
  конверсии, не смешивая разные офферы в одной ячейке;
- отделить адаптивный скрининг элементов от причинного A/B-подтверждения и
  заранее зафиксировать primary, guardrails, MDE, выборку и окно дозревания;
- рассчитать ориентир выборки для двух вариантов с бинарной метрикой;
- проверить SRM, полноту дозревания, validity gates, guardrails и получить
  воспроизводимый статус `winner`, `loser`, `inconclusive` или `invalid` без
  автоматического разрешения на публикацию.

Пример:

```text
Используй $ya-rk-structure-codex. Собери проект ЕПК для поиска и РСЯ на основе
моего брифа. Для каждого поля укажи слой-владелец, источник значения и
эффективное значение. Пропуски пометь как требующие подтверждения. Ничего в
кабинете не меняй.
```

## What the blueprint validator checks

The bundled dependency-free validator operates on a local JSON blueprint and
checks structural invariants:

```bash
python3 skills/ya-rk-structure-codex/scripts/validate_blueprint.py \
  skills/ya-rk-structure-codex/examples/blueprint.example.json
```

The companion resolver reports effective inherited-setting ownership and a
conditional bid-modifier chain without connecting to an account:

```bash
python3 skills/ya-rk-structure-codex/scripts/resolve_effective_settings.py \
  skills/ya-rk-structure-codex/examples/blueprint.example.json
```

Hypothesis Blueprint 1.0 has its own validator and ranking helper:

```bash
python3 skills/ya-rk-structure-codex/scripts/validate_hypothesis_blueprint.py \
  skills/ya-rk-structure-codex/examples/hypothesis-blueprint.example.json
python3 skills/ya-rk-structure-codex/scripts/score_hypotheses.py \
  skills/ya-rk-structure-codex/examples/hypothesis-blueprint.example.json
```

The experiment helpers plan a fixed-horizon two-arm binary test and analyze a
verified aggregate result without network or account access:

```bash
python3 skills/ya-rk-structure-codex/scripts/plan_binary_experiment.py \
  --baseline-rate 0.05 \
  --mde-absolute 0.01 \
  --direction increase \
  --alpha 0.05 \
  --power 0.80 \
  --minimum-exposure-days 28 \
  --maturation-days 7 \
  --daily-observations-per-variant 1000
python3 skills/ya-rk-structure-codex/scripts/analyze_experiment.py \
  skills/ya-rk-structure-codex/examples/experiment-result.example.json
```

The validator rejects live-execution intent, incomplete causal chains,
multi-factor claims disguised as single-factor tests, causal claims from
adaptive screening, invalid allocation/statistical fields, incompatible
creative counts, missing compatibility assertions, uncontrolled
personalization, and conversion value mislabeled as revenue. Passing proves
contract consistency only—not market truth, power, tracking, moderation, or
future performance. The score ranks a documented backlog on six 1–5 inputs;
it is not expected lift, win probability, or financial value.

The experiment analyzer supports only one binary primary rate across two
independent arms. It rejects live intent, incomplete source lineage, broken or
unknown validity gates, sample ratio mismatch, insufficient exposure/sample,
immature conversions, and weak large-sample cells. It does not analyze CPA,
revenue, profit, ROAS, repeated users, clusters, multiple arms, adaptive
screening, or repeated peeking. Its `winner` state never authorizes rollout.

It is a planning guardrail, not an official Yandex API schema validator. Live
API capabilities, field limits and enum values can change; re-check the
official documentation before an authorized write.

## Skill architecture

```text
skills/ya-rk-structure-codex/
├── SKILL.md
├── agents/openai.yaml
├── examples/
│   ├── blueprint.example.json
│   ├── hypothesis-blueprint.example.json
│   └── experiment-result.example.json
├── references/
│   ├── object-model.md
│   ├── campaign-layer.md
│   ├── group-layer.md
│   ├── responsive-ad-layer.md
│   ├── inheritance-and-effective-state.md
│   ├── assembly-workflow.md
│   ├── change-control.md
│   ├── hypothesis-model.md
│   ├── measurement-and-experiments.md
│   ├── experiment-results.md
│   └── official-sources.md
└── scripts/
    ├── validate_blueprint.py
    ├── resolve_effective_settings.py
    ├── validate_hypothesis_blueprint.py
    ├── score_hypotheses.py
    ├── plan_binary_experiment.py
    └── analyze_experiment.py
```

The entrypoint stays concise and loads only the reference needed for the
current layer or decision.

## Development and validation

```bash
python3 tools/validate_skill.py skills/ya-rk-structure-codex
python3 -m unittest discover -s tests -v
python3 -m py_compile \
  skills/ya-rk-structure-codex/scripts/validate_blueprint.py \
  skills/ya-rk-structure-codex/scripts/resolve_effective_settings.py \
  skills/ya-rk-structure-codex/scripts/validate_hypothesis_blueprint.py \
  skills/ya-rk-structure-codex/scripts/score_hypotheses.py \
  skills/ya-rk-structure-codex/scripts/plan_binary_experiment.py \
  skills/ya-rk-structure-codex/scripts/analyze_experiment.py \
  tools/validate_skill.py \
  tools/package_release.py \
  tools/verify_release.py
npx --yes skills@1.5.20 add . --list
```

Build a release package from a clean checkout whose `HEAD` is the requested
tag:

```bash
python3 tools/package_release.py v0.3.1
python3 tools/verify_release.py \
  dist/ya-rk-structure-codex-v0.3.1.zip
```

The package command accepts only a clean checkout whose `HEAD` is the requested
tag. It creates three adjacent assets in `dist/`:

- a source ZIP built by `git archive` with the full source commit embedded;
- a checksum file covering both the ZIP and manifest;
- a machine-readable manifest with tag/commit provenance and per-file SHA-256
  inventory.

The verifier rejects a digest or inventory mismatch, an incorrect embedded
commit, missing required skill files, duplicate/unsafe paths, symlinks,
encrypted entries, oversized bundles, and sensitive file classes.

## Research basis

The model is derived from the official Yandex Direct Help, API v5 and Direct
Commander indexes and the relevant campaign, group and ad pages. See the
[dated research basis](docs/research-basis.md). Version-sensitive decisions
must be verified against the live official source.

## Safety and trademark

The skill does not execute live account changes. If its staged artifact is
handed to separate automation, that executor must require explicit
authorization for the exact account, objects and change set before creating or
changing campaigns, budgets, strategies, targets, groups, ads, creatives,
bids, statuses or archives.

This independent project is not affiliated with, endorsed by, or sponsored by
Yandex. Yandex, Яндекс, Direct and Директ names and trademarks belong to their
respective owners.
