# Contributing

Contributions are welcome through GitHub issues and pull requests.

Keep the skill focused on the three-layer Yandex Direct campaign model,
evidence-backed and read-only by default. Link to official Yandex sources
instead of copying their documentation. Use synthetic examples and never
commit advertiser exports, credentials, cookies, personal data, private URLs
or real account and object identifiers.

Document whether a field is an API field, a UI-only control, an inferred
mapping or an unresolved conflict. Do not turn a dated observation into a
timeless product rule.

For hypothesis changes, keep one coherent cell per segment/context, motive or
barrier, offer, angle, and landing. Preserve the distinction between adaptive
screening and causal confirmation. Synthetic scores and examples must never be
presented as expected lift or advertiser evidence.

For experiment-result changes, preserve the strict two-arm binary scope,
preregistration identity, confirmed aggregate lineage, SRM check, validity and
readiness precedence, and `decision_authorizes_rollout=false`. Do not extend a
large-sample binary formula to financial, ratio, clustered, repeated-user,
multi-arm, adaptive, or sequential data by analogy.

Before opening a pull request, run:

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

For a tag, also build the three release assets and run `verify_release.py` on
the ZIP before publication. Never hand-edit a generated manifest or checksum.
