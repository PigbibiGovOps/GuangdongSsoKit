# Security Policy

This is a public open-source repository under `PigbibiGovOps`.

## Credential & Data Handling

- Never commit real phone numbers, ID numbers, passwords, cookies, OTP codes, session snapshots, private hostnames, or personal addresses.
- Credentials enter exclusively via protected runtime environment variables (`GD_SSO_USER`, `GD_SSO_PWD`, `PUSHPLUS_RELAY_INBOX_URL`, `PUSHPLUS_RELAY_INBOX_TOKEN`).
- Session state files MUST be written atomically with `chmod 600` inside `chmod 700` directories.
- SMS interception leases MUST be released in `finally` blocks regardless of login outcome.
- Graphic and arithmetic CAPTCHAs MUST be handled by human-in-the-loop callbacks; automated CAPTCHA bypass is prohibited.
