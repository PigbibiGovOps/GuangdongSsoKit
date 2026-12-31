# GuangdongSsoKit AGENTS.md

## What this repository is

Public, stateless Python toolkit for Guangdong Unified Identity Authentication (`tyrz.gd.gov.cn`), short-TTL SMS relay leases, and atomic `chmod 600` session persistence.

## Stack

- Python 3.11+ standard library core (Playwright is an optional runtime dependency injected by callers)
- `unittest` offline regression test suite
- GitHub Actions CI (`ubuntu-latest`) pinned to commit SHAs

## Layout

- `src/guangdong_sso_kit/` — Reusable protocols, credential resolver, SMS lease client, atomic session store, and Guangdong SSO state machine
- `tests/` — Offline unit tests with zero live network or real credentials
- `.github/workflows/` — Unit test CI and Gitleaks/commitlint governance checks

## Local checks

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Do not

- Do not add CAPTCHA solving, OCR, or anti-bot bypass logic.
- Do not couple business portal form filling, deduplication databases, or bot state into this package.
- Do not print, log, or commit credentials, OTPs, cookies, phone numbers, or personal data.
- Do not pin third-party GitHub Actions to mutable tags; always use full commit SHAs.

<!-- content-boundary:begin -->
- Public open-source repository under `PigbibiGovOps`: NEVER commit real phone numbers, credentials, OTP codes, cookies, personal addresses, internal hostnames, or cloud resource IDs.
- All credentials and SMS relay tokens enter exclusively via runtime environment variables.
<!-- content-boundary:end -->

## Commits and pull requests

- Use English Conventional Commits (`feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `ci`) with headers at most 72 characters.
- Keep filenames ASCII with no date prefixes and never commit internal plans or audit reports.
