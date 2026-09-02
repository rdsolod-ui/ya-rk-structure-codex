# Security policy

## Reporting a vulnerability

Use GitHub private vulnerability reporting for this repository when it is
available. Never open a public issue containing credentials, OAuth tokens,
cookies, advertiser or client logins, account IDs, campaign exports, personal
data, private URLs or production payloads.

If private reporting is unavailable, open a minimal issue that contains no
sensitive details and asks the maintainer for a private reporting channel.

## Scope and operating boundary

The bundled blueprint validator is offline, dependency-free and read-only. It
does not connect to Yandex Direct, inspect browser profiles or require an API
token. This skill does not execute authenticated writes. Separate automation
must require explicit authorization for the exact account, objects and change
set before applying any staged artifact.

Users who connect their own automation are responsible for keeping secrets in
an approved secret manager, applying least privilege, recording request IDs
and maintaining a tested rollback path.

## Release verification

Tagged releases publish a source ZIP, a checksum file, and a JSON manifest.
The checksum covers both the ZIP and manifest. The manifest records the full
Git commit embedded by `git archive` and a SHA-256 inventory of every packaged
file. Verify a downloaded bundle before installation:

```bash
python3 tools/verify_release.py ya-rk-structure-codex-vX.Y.Z.zip
```

This detects accidental or malicious archive replacement and unsafe package
structure. It is integrity and provenance metadata, not a maintainer signature.
