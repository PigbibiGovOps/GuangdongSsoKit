"""Offline unit tests for GuangdongSsoKit."""
from __future__ import annotations

import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from typing import Any

from guangdong_sso_kit import (
    SmsLeaseClient,
    SmsLeaseError,
    SsoCredentials,
    atomic_write_json,
    resolve_credentials,
    restore_browser_state,
    save_browser_state,
)


class _FakeResponse:
    def __init__(self, body: str = "{}", status: int = 200) -> None:
        self._body = body.encode("utf-8")
        self.status = status

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, *args: Any) -> bool:
        return False


class _FakeContext:
    def __init__(self, cookies: list[dict[str, Any]] | None = None) -> None:
        self._cookies = list(cookies or [])

    def cookies(self) -> list[dict[str, Any]]:
        return list(self._cookies)

    def add_cookies(self, cookies: list[dict[str, Any]]) -> None:
        self._cookies.extend(cookies)


class TestGuangdongSsoKit(unittest.TestCase):
    def test_credentials_prefer_gd_sso_and_redact_repr(self) -> None:
        creds = resolve_credentials(
            env={
                "GD_SSO_USER": "example-user",
                "GD_SSO_PWD": "example-secret-value",
                "PETITION_USER": "legacy-user",
            }
        )
        self.assertEqual(creds.username, "example-user")
        self.assertEqual(creds.password, "example-secret-value")
        self.assertNotIn("example-secret-value", repr(creds))
        self.assertNotIn("example-user", repr(creds))

    def test_credentials_fallback_to_legacy_env(self) -> None:
        creds = resolve_credentials(env={"ACCOUNT_USER": "legacy-acct", "ACCOUNT_PWD": "legacy-pass"})
        self.assertEqual(creds, SsoCredentials(username="legacy-acct", password="legacy-pass"))

    def test_atomic_session_store_preserves_session_cookies(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            state_path = Path(td) / "states" / "gd.state.json"
            ctx1 = _FakeContext([{"name": "WSXFSESSION", "value": "tok", "domain": "ts.gdwsxf.gd.gov.cn", "expires": -1}])
            save_browser_state(state_path, ctx1, "https://ts.gdwsxf.gd.gov.cn/web/index")
            mode = stat.S_IMODE(os.stat(state_path).st_mode)
            self.assertEqual(mode, 0o600)

            ctx2 = _FakeContext()
            landing = restore_browser_state(state_path, ctx2)
            self.assertEqual(landing, "https://ts.gdwsxf.gd.gov.cn/web/index")
            self.assertEqual(len(ctx2.cookies()), 1)
            self.assertEqual(ctx2.cookies()[0]["name"], "WSXFSESSION")

    def test_sms_lease_acquires_polls_and_always_releases(self) -> None:
        calls: list[tuple[str, str]] = []

        def fake_open(req: Any, timeout: float = 15) -> _FakeResponse:
            calls.append((req.get_method(), req.full_url))
            if req.get_method() == "GET":
                payload = json.dumps(
                    [
                        {
                            "receivedAtMs": 5000,
                            "content": "【政务短信平台】您的验证码是：482910，5分钟内有效。",
                        }
                    ]
                )
                return _FakeResponse(payload)
            return _FakeResponse('{"ok": true}')

        client = SmsLeaseClient(
            inbox_url="https://relay.example.test/messages",
            token="example-bearer-token",
            opener=fake_open,
        )
        with client.lease(preset="guangdong-sso-auth"):
            code = client.poll_otp(since_ms=3000, timeout_seconds=3, poll_interval=0.1)
        self.assertEqual(code, "482910")
        self.assertEqual([c[0] for c in calls], ["PUT", "GET", "DELETE"])
        self.assertIn("/intercepts/leases/guangdong-sso-auth/", calls[0][1])

    def test_sms_lease_releases_on_exception(self) -> None:
        methods: list[str] = []

        def fake_open(req: Any, timeout: float = 15) -> _FakeResponse:
            methods.append(req.get_method())
            return _FakeResponse("{}")

        client = SmsLeaseClient(
            inbox_url="https://relay.example.test/messages",
            token="example-bearer-token",
            opener=fake_open,
        )
        with self.assertRaises(RuntimeError):
            with client.lease(preset="guangdong-sso-auth"):
                raise RuntimeError("boom")
        self.assertEqual(methods, ["PUT", "DELETE"])

    def test_sms_lease_rejects_non_https_url(self) -> None:
        client = SmsLeaseClient(inbox_url="http://insecure.example.test/messages", token="tok")
        with self.assertRaises(SmsLeaseError):
            with client.lease(preset="guangdong-sso-auth"):
                pass

    def test_atomic_write_json_creates_valid_file(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "nested" / "state.json"
            atomic_write_json(p, {"ok": True})
            self.assertEqual(json.loads(p.read_text(encoding="utf-8")), {"ok": True})


if __name__ == "__main__":
    unittest.main()
