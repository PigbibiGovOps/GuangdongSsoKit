"""Injectable human-in-the-loop authentication protocols."""
from __future__ import annotations

from pathlib import Path
from typing import Protocol


class QrHandler(Protocol):
    """Notifies a human owner of a QR image and checks for user cancellation."""

    def send_qr(self, image_path: Path, caption: str) -> None: ...

    def is_cancelled(self) -> bool: ...


class CaptchaHandler(Protocol):
    """Presents a cropped graphic/arithmetic CAPTCHA to a human owner and returns their reply."""

    def request_human_answer(self, image_path: Path, caption: str, timeout_seconds: float = 300.0) -> str: ...


class SmsOtpProvider(Protocol):
    """Acquires an OTP via protected SMS relay lease or human fallback."""

    def acquire_otp(
        self,
        *,
        channel: str,
        preset: str,
        trigger_send_fn,
        timeout_seconds: float = 35.0,
    ) -> str: ...
