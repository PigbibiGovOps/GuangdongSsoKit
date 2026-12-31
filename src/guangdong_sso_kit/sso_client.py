"""Stateless Guangdong Unified Identity Authentication (`tyrz.gd.gov.cn`) client."""
from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .credentials import SsoCredentials
from .protocols import CaptchaHandler, QrHandler

GD_SSO_HOST = "tyrz.gd.gov.cn"


class SsoError(RuntimeError):
    """Raised when Guangdong Unified SSO cannot complete cleanly."""


@dataclass(frozen=True)
class SsoAuthResult:
    ok: bool
    method: str
    landing_url: str
    note: str


class GuangdongSsoClient:
    """Drives `tyrz.gd.gov.cn` login using injected human-in-the-loop QR or arithmetic CAPTCHA handlers.

    Strictly compliant:
      - Never solves, OCRs, or bypasses CAPTCHAs.
      - Never hardcodes downstream business portal submission logic.
    """

    def authenticate_on_page(
        self,
        *,
        page: Any,
        credentials: SsoCredentials,
        is_callback_logged_in_fn: Callable[[Any], bool],
        artifact_dir: Path,
        qr_handler: QrHandler | None = None,
        captcha_handler: CaptchaHandler | None = None,
        qr_timeout_seconds: float = 180.0,
    ) -> SsoAuthResult:
        """Complete authentication once the browser page is on `tyrz.gd.gov.cn`."""
        artifact_dir.mkdir(parents=True, exist_ok=True)
        if GD_SSO_HOST not in page.url.lower():
            raise SsoError(f"Expected {GD_SSO_HOST}, got {page.url}")

        if credentials.username and credentials.password:
            return self._authenticate_password(
                page=page,
                credentials=credentials,
                is_callback_logged_in_fn=is_callback_logged_in_fn,
                artifact_dir=artifact_dir,
                captcha_handler=captcha_handler,
            )
        return self._authenticate_qr(
            page=page,
            is_callback_logged_in_fn=is_callback_logged_in_fn,
            artifact_dir=artifact_dir,
            qr_handler=qr_handler,
            qr_timeout_seconds=qr_timeout_seconds,
        )

    def _authenticate_password(
        self,
        *,
        page: Any,
        credentials: SsoCredentials,
        is_callback_logged_in_fn: Callable[[Any], bool],
        artifact_dir: Path,
        captcha_handler: CaptchaHandler | None,
    ) -> SsoAuthResult:
        tab = page.locator("text=账密登录 >> visible=true").first
        if tab.count() > 0:
            tab.click()
            page.wait_for_timeout(800)

        u_inp = page.locator("input[placeholder*='请输入账号']:visible").first
        p_inp = page.locator("input[placeholder*='请输入密码']:visible").first
        if u_inp.count() == 0 or p_inp.count() == 0:
            raise SsoError("Could not locate account/password inputs on Guangdong SSO page")
        u_inp.fill(credentials.username)
        p_inp.fill(credentials.password)

        cap_img = page.locator(
            "img[src^='data:image/jpeg']:visible, img[src^='data:image/png']:not(.rz-logo):not(.qrcode):visible"
        ).first
        cap_inp = page.locator("input[placeholder*='算式']:visible, input[placeholder*='验证码']:visible").first
        if cap_img.count() > 0 and cap_inp.count() > 0:
            if captcha_handler is None:
                raise SsoError("Guangdong SSO requires human CAPTCHA input but no CaptchaHandler was provided")
            cap_path = artifact_dir / f"gd_sso_captcha_{int(time.time())}.png"
            cap_img.screenshot(path=str(cap_path))
            answer = captcha_handler.request_human_answer(
                cap_path,
                "【广东省统一身份认证】请直接回复图中算式的计算结果（回复「取消」可中止）",
                timeout_seconds=300.0,
            )
            cap_inp.fill(answer)

        sub_btn = page.locator("button:has-text('登录'):visible, a:has-text('登录'):visible").first
        if sub_btn.count() == 0:
            raise SsoError("Could not locate login submit button on Guangdong SSO page")
        sub_btn.click()

        for _ in range(15):
            page.wait_for_timeout(1000)
            try:
                if GD_SSO_HOST not in page.url.lower() and is_callback_logged_in_fn(page):
                    return SsoAuthResult(
                        ok=True,
                        method="guangdong_sso_password",
                        landing_url=page.url,
                        note="Authenticated via Guangdong Unified SSO password flow",
                    )
            except Exception:
                pass
        return SsoAuthResult(
            ok=False,
            method="guangdong_sso_password_incomplete",
            landing_url=page.url,
            note="Did not redirect to authenticated target portal after password login",
        )

    def _authenticate_qr(
        self,
        *,
        page: Any,
        is_callback_logged_in_fn: Callable[[Any], bool],
        artifact_dir: Path,
        qr_handler: QrHandler | None,
        qr_timeout_seconds: float,
    ) -> SsoAuthResult:
        qr_loc = page.locator("img.qrcode:visible").first
        for _ in range(10):
            if qr_loc.count() > 0:
                break
            page.wait_for_timeout(500)
        if qr_loc.count() == 0:
            raise SsoError("Could not locate 粤信签 QR image (img.qrcode) on Guangdong SSO page")

        qr_path = artifact_dir / f"gd_sso_qr_{int(time.time())}.png"
        qr_loc.screenshot(path=str(qr_path))
        if qr_handler is not None:
            qr_handler.send_qr(
                qr_path,
                "【广东省统一身份认证】请用微信或粤省事扫此「粤信签」二维码登录（回复「取消」可中止）",
            )

        deadline = time.monotonic() + float(qr_timeout_seconds)
        refreshes = 0
        while time.monotonic() < deadline:
            if qr_handler is not None and qr_handler.is_cancelled():
                raise SsoError("Guangdong SSO QR login cancelled by user")
            try:
                cur_url = page.url.lower()
                if GD_SSO_HOST not in cur_url and is_callback_logged_in_fn(page):
                    return SsoAuthResult(
                        ok=True,
                        method="guangdong_sso_qr",
                        landing_url=page.url,
                        note="Authenticated via Guangdong Unified SSO QR flow",
                    )
                if GD_SSO_HOST in cur_url and refreshes < 2:
                    exp_loc = page.locator(
                        "text=二维码已失效 >> visible=true, text=已过期 >> visible=true, text=点击刷新 >> visible=true"
                    ).first
                    if exp_loc.count() > 0:
                        exp_loc.click()
                        page.wait_for_timeout(1500)
                        if qr_loc.count() > 0:
                            refreshes += 1
                            qr_loc.screenshot(path=str(qr_path))
                            if qr_handler is not None:
                                qr_handler.send_qr(qr_path, "【广东省统一身份认证】原二维码已过期，已刷新，请扫此新码：")
            except Exception:
                pass
            page.wait_for_timeout(2000)

        return SsoAuthResult(
            ok=False,
            method="guangdong_sso_qr_timeout",
            landing_url=page.url,
            note=f"Timed out waiting for Guangdong SSO QR callback ({int(qr_timeout_seconds)}s)",
        )
