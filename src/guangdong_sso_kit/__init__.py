"""Stateless Guangdong Unified Identity Authentication (`tyrz.gd.gov.cn`) toolkit."""
from __future__ import annotations

from .credentials import SsoCredentials, resolve_credentials
from .protocols import CaptchaHandler, QrHandler, SmsOtpProvider
from .session_store import atomic_write_json, restore_browser_state, save_browser_state
from .sms_lease import DEFAULT_OTP_PATTERNS, SmsLeaseClient, SmsLeaseError
from .sso_client import GD_SSO_HOST, GuangdongSsoClient, SsoAuthResult, SsoError

__all__ = [
    "DEFAULT_OTP_PATTERNS",
    "GD_SSO_HOST",
    "CaptchaHandler",
    "GuangdongSsoClient",
    "QrHandler",
    "SmsLeaseClient",
    "SmsLeaseError",
    "SmsOtpProvider",
    "SsoAuthResult",
    "SsoCredentials",
    "SsoError",
    "atomic_write_json",
    "resolve_credentials",
    "restore_browser_state",
    "save_browser_state",
]
