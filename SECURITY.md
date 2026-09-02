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
