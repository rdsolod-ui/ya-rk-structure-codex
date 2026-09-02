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

Before opening a pull request, run:

```bash
python3 tools/validate_skill.py skills/ya-rk-structure-codex
python3 -m unittest discover -s tests -v
python3 -m py_compile \
  skills/ya-rk-structure-codex/scripts/validate_blueprint.py \
  skills/ya-rk-structure-codex/scripts/resolve_effective_settings.py \
  tools/validate_skill.py \
  tools/package_release.py
npx --yes skills@1.5.20 add . --list
```
