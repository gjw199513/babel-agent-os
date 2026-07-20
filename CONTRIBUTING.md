# Contributing to Babel AgentOS

Thank you for considering a contribution. Babel AgentOS is an early, local-first beta product, so a clear reproduction and a small, reviewable change are more valuable than a broad rewrite.

## Before opening an issue

- Use the newest published version or the current `master` branch.
- Read [README.md](README.md), [UPDATING.md](docs/UPDATING.md), and existing issues first.
- For a bug report, include the product version, operating system, launch method, sanitized startup/API/UI logs, exact steps, expected behavior, and actual behavior.
- Never include API keys, OAuth credentials, local database contents, uploaded files, private URLs, or personal data in an issue.

## Pull requests

1. Create a focused branch from the current `master` branch.
2. Keep API, UI, and root-distribution changes understandable as separate functional slices when possible.
3. Add or update focused tests for changed behavior, then run the relevant API tests, UI type check/build, and formatting checks.
4. Update README, CHANGELOG, or a release milestone when user-visible behavior, setup, compatibility, or versioning changes.
5. Explain the problem, the behavior change, validation performed, and known limitations in the pull request.

## Public-source boundary

Only submit code and documents that can be independently published under this repository's [Apache-2.0 license](LICENSE). Do not include private customer data, production configurations, proprietary integrations, credentials, generated runtime data, or material covered by another agreement.

For a security issue, follow [SECURITY.md](SECURITY.md) instead of opening a public issue with exploit details.
