"""Unified Guangdong SSO credential resolution with backward-compatible env fallbacks."""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class SsoCredentials:
    """Resolved credentials kept strictly in memory (never repr-exposed)."""

    username: str
    password: str

    def __repr__(self) -> str:
        return f"SsoCredentials(has_username={bool(self.username)}, has_password={bool(self.password)})"


def resolve_credentials(
    *,
    username: str = "",
    password: str = "",
    env: Mapping[str, str] | None = None,
    fallback_user_keys: tuple[str, ...] = ("PETITION_USER", "ACCOUNT_USER"),
    fallback_pwd_keys: tuple[str, ...] = ("PETITION_PWD", "ACCOUNT_PWD"),
) -> SsoCredentials:
    """Resolve GD_SSO_USER / GD_SSO_PWD first, falling back cleanly to legacy consumer env names."""
    source = env if env is not None else os.environ
    user = username.strip() or str(source.get("GD_SSO_USER", "")).strip()
    if not user:
        for key in fallback_user_keys:
            val = str(source.get(key, "")).strip()
            if val:
                user = val
                break

    pwd = password.strip() or str(source.get("GD_SSO_PWD", "")).strip()
    if not pwd:
        for key in fallback_pwd_keys:
            val = str(source.get(key, "")).strip()
            if val:
                pwd = val
                break

    return SsoCredentials(username=user, password=pwd)
