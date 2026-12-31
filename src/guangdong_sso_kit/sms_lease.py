"""Short-TTL protected PushPlus SMS relay interception lease client."""
from __future__ import annotations

import contextlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator
from typing import Any, Mapping

USER_AGENT = "guangdong-sso-kit/0.1"

DEFAULT_OTP_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?:验证码|动态码|动态密码|校验码|短信码|随机码)[^\dA-Za-z]{0,12}(\d{4,8})"),
    re.compile(r"(?:code|otp|pin)[^\d]{0,8}(\d{4,8})", re.IGNORECASE),
    re.compile(r"\b(\d{6})\b"),
)


class SmsLeaseError(RuntimeError):
    """Raised when SMS relay configuration, lease management, or OTP polling fails."""


class SmsLeaseClient:
    """Manages short-TTL PushPlus SMS interception leases with guaranteed release."""

    def __init__(
        self,
        *,
        inbox_url: str = "",
        token: str = "",
        env: Mapping[str, str] | None = None,
        opener=urllib.request.urlopen,
    ) -> None:
        source = env if env is not None else os.environ
        self.inbox_url = (inbox_url or str(source.get("PUSHPLUS_RELAY_INBOX_URL", ""))).strip()
        self.token = (token or str(source.get("PUSHPLUS_RELAY_INBOX_TOKEN", ""))).strip()
        self.opener = opener

    def is_configured(self) -> bool:
        return bool(self.inbox_url and self.token)

    def _validate_https(self) -> urllib.parse.SplitResult:
        parsed = urllib.parse.urlsplit(self.inbox_url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise SmsLeaseError("PUSHPLUS_RELAY_INBOX_URL must be an HTTPS URL without embedded credentials")
        return parsed

    def _lease_url(self, preset: str, lease_id: str) -> str:
        parsed = self._validate_https()
        base_path = parsed.path.rstrip("/")
        if base_path.endswith("/messages"):
            base_path = base_path[: -len("/messages")]
        elif base_path.endswith("/inbox"):
            base_path = base_path[: -len("/inbox")]
        safe_preset = urllib.parse.quote(preset, safe="")
        safe_lease = urllib.parse.quote(lease_id, safe="")
        return urllib.parse.urlunsplit(
            parsed._replace(path=f"{base_path}/intercepts/leases/{safe_preset}/{safe_lease}", query="", fragment="")
        )

    def _headers(self, *, json_body: bool = False) -> dict[str, str]:
        hdrs = {
            "Accept": "application/json",
            "Authorization": f"Bearer {self.token}",
            "User-Agent": USER_AGENT,
        }
        if json_body:
            hdrs["Content-Type"] = "application/json"
        return hdrs

    @contextlib.contextmanager
    def lease(self, *, preset: str, ttl_seconds: int = 180, lease_prefix: str = "gdsso") -> Iterator[str]:
        """Acquire a short-TTL SMS interception lease and ALWAYS release it in finally."""
        if not self.is_configured():
            raise SmsLeaseError("SMS relay is not configured")
        lease_id = f"{lease_prefix}-{os.getpid()}-{int(time.time())}"
        url = self._lease_url(preset, lease_id)
        body = json.dumps({"ttlSeconds": max(60, min(600, int(ttl_seconds)))}).encode("utf-8")
        req = urllib.request.Request(url, data=body, headers=self._headers(json_body=True), method="PUT")
        try:
            with self.opener(req, timeout=15) as resp:
                if not (200 <= getattr(resp, "status", 200) < 300):
                    raise SmsLeaseError(f"Failed to acquire SMS lease: HTTP {resp.status}")
        except urllib.error.URLError as exc:
            raise SmsLeaseError(f"Failed to acquire SMS lease: {exc}") from exc

        try:
            yield lease_id
        finally:
            del_req = urllib.request.Request(url, headers=self._headers(), method="DELETE")
            try:
                with self.opener(del_req, timeout=10):
                    pass
            except Exception:
                pass

    @staticmethod
    def extract_otp(text: str, keywords: tuple[str, ...] = ()) -> str | None:
        if keywords and not any(k in text for k in keywords):
            return None
        for pat in DEFAULT_OTP_PATTERNS:
            m = pat.search(text)
            if m:
                return m.group(1)
        return None

    def poll_otp(
        self,
        *,
        since_ms: int,
        keywords: tuple[str, ...] = ("政务短信平台", "广东政务", "粤省事", "统一身份认证", "广东信访"),
        timeout_seconds: float = 35.0,
        poll_interval: float = 2.0,
        override_code_fn: Callable[[], str | None] | None = None,
    ) -> str:
        """Poll protected SMS inbox for a matching OTP while racing an optional human override."""
        parsed = self._validate_https()
        deadline = time.monotonic() + float(timeout_seconds)
        while time.monotonic() < deadline:
            if override_code_fn is not None:
                override = override_code_fn()
                if override:
                    return str(override).strip()
            pairs = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True) + [
                ("since", str(max(0, int(since_ms)))),
                ("limit", "30"),
            ]
            url = urllib.parse.urlunsplit(parsed._replace(query=urllib.parse.urlencode(pairs)))
            req = urllib.request.Request(url, headers=self._headers(), method="GET")
            try:
                with self.opener(req, timeout=15) as resp:
                    raw = resp.read().decode("utf-8", errors="ignore")
                data = json.loads(raw) if raw.strip() else []
                msgs = data if isinstance(data, list) else (data.get("messages") or data.get("items") or [])
                for msg in msgs:
                    if not isinstance(msg, dict):
                        continue
                    ts = msg.get("receivedAtMs") or msg.get("timestampMs") or 0
                    if isinstance(ts, (int, float)) and ts and int(ts) < int(since_ms):
                        continue
                    txt = " ".join(str(msg.get(k) or "") for k in ("title", "content", "text", "body"))
                    code = self.extract_otp(txt, keywords)
                    if code:
                        return code
            except Exception:
                pass
            time.sleep(poll_interval)
        raise SmsLeaseError(f"Timed out waiting for SMS OTP ({int(timeout_seconds)}s)")
