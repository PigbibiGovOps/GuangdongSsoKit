# GuangdongSsoKit

Shared, stateless Python toolkit for Guangdong Unified Identity Authentication (`tyrz.gd.gov.cn`), short-TTL SMS relay leases, and atomic `chmod 600` browser session persistence. Security policy: [SECURITY.md](SECURITY.md).

## What it provides

- **Unified credential resolution (`credentials.py`)**: Reads `GD_SSO_USER` / `GD_SSO_PWD` with optional backward-compatible legacy env var fallbacks; never logs or persists plaintext secrets.
- **Injectable human-in-the-loop protocols (`protocols.py`)**: Clean interfaces (`QrHandler`, `CaptchaHandler`, `SmsOtpProvider`) so each consumer injects its own UI or messaging prompt without coupling business logic to authentication.
- **Short-TTL SMS relay lease (`sms_lease.py`)**: Acquires a bounded HTTPS interception lease during OTP login, races silent inbox polling against an optional human-override callback, and always releases the lease in `finally`.
- **Atomic session persistence (`session_store.py`)**: `chmod 600` atomic write/restore of browser cookies (preserving session-only `expires: -1` cookies such as `WSXFSESSION`) and landing URLs.
- **Guangdong SSO state machine (`sso_client.py`)**: Initiates authentication from the provincial OAuth hub (`tyrz.gd.gov.cn`), supports zero-password `粤信签` QR scan (with auto-refresh) and optional password + human-solved arithmetic CAPTCHA login, and hands off the authenticated session to target city/district portals.

## Optional SMS Relay HTTP Contract (`sms_lease.py`)

`SmsLeaseClient` is optional and only active when both `PUSHPLUS_RELAY_INBOX_URL` (HTTPS, no embedded credentials) and `PUSHPLUS_RELAY_INBOX_TOKEN` are set. Any HTTPS relay implementing these three bearer-authenticated JSON endpoints works:

- `PUT <base>/intercepts/leases/<preset>/<lease_id>` with JSON body `{"ttlSeconds": 60..600}` — acquires a bounded lease (clamped to `[60, 600]` seconds).
- `DELETE <base>/intercepts/leases/<preset>/<lease_id>` — releases the lease unconditionally inside `finally:`.
- `GET <inbox_url>?since=<unix_ms>&limit=30` — returns either a JSON array or `{"messages": [...]}` / `{"items": [...]}` of objects containing `receivedAtMs` (or `timestampMs`) and `title` / `content` / `text` / `body`.

## Non-Goals

- No automated CAPTCHA solving, OCR, or anti-bot bypass.
- No business form submission, deduplication database, or proxy pool management.

## Quick start

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)
