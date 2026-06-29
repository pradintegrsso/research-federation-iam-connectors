# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""Helpers for Posit Workbench and Shiny Server proxied-auth patterns."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, Mapping, Optional

from .claims import FederationClaims, entitlement_to_group_name, normalize_claims


WORKBENCH_DEFAULT_USER_HEADER = "X-RStudio-Username"
SHINY_SERVER_DEFAULT_USER_HEADER = "X-Auth-Username"


class UnsafeHeaderValue(ValueError):
    """Raised when a generated proxy header would be unsafe to emit."""


@dataclass(frozen=True)
class ProxyHeaderConfig:
    """Configuration for generating upstream-authenticated proxy headers.

    `groups_header=None` intentionally means no group header is emitted. This
    matches Shiny Server's documented default and keeps group release explicit.
    """

    username_header: str
    groups_header: Optional[str] = None
    group_prefix: str = ""
    group_separator: str = ","
    strip_subject_domain: bool = True


def workbench_proxy_config(
    *,
    username_header: str = WORKBENCH_DEFAULT_USER_HEADER,
    groups_header: Optional[str] = None,
    group_prefix: str = "",
) -> ProxyHeaderConfig:
    """Return a conservative Posit Workbench proxied-auth header config."""

    return ProxyHeaderConfig(
        username_header=username_header,
        groups_header=groups_header,
        group_prefix=group_prefix,
    )


def shiny_server_proxy_config(
    *,
    username_header: str = SHINY_SERVER_DEFAULT_USER_HEADER,
    groups_header: Optional[str] = None,
    group_prefix: str = "",
) -> ProxyHeaderConfig:
    """Return a conservative Shiny Server `auth_proxy` header config."""

    return ProxyHeaderConfig(
        username_header=username_header,
        groups_header=groups_header,
        group_prefix=group_prefix,
    )


def build_proxy_headers(
    user_info: Mapping[str, object],
    config: ProxyHeaderConfig,
) -> Dict[str, str]:
    """Build proxy headers from federation claims.

    The authenticating proxy should only emit these headers after it has
    authenticated the user. This function does not perform authentication; it
    only maps already-trusted upstream claims into application-facing headers.
    """

    claims = normalize_claims(
        user_info,
        strip_subject_domain=config.strip_subject_domain,
    )
    username = _safe_header_value(claims.username)

    headers = {config.username_header: username}
    if config.groups_header:
        groups = _groups_from_claims(claims, config.group_prefix)
        if groups:
            headers[config.groups_header] = _safe_header_value(
                config.group_separator.join(groups)
            )

    return headers


def render_workbench_rserver_conf(
    config: ProxyHeaderConfig,
    *,
    sign_in_url: Optional[str] = None,
    sign_out_url: Optional[str] = None,
) -> str:
    """Render the relevant `rserver.conf` proxied-auth lines."""

    lines = [
        "auth-proxy=1",
        f"auth-proxy-user-header={config.username_header}",
    ]
    if config.groups_header:
        lines.append(f"auth-proxy-groups-header={config.groups_header}")
    if sign_in_url:
        lines.append(f"auth-proxy-sign-in-url={sign_in_url}")
    if sign_out_url:
        lines.append(f"auth-proxy-sign-out-url={sign_out_url}")
    return "\n".join(lines) + "\n"


def render_shiny_server_auth_proxy(config: ProxyHeaderConfig) -> str:
    """Render the Shiny Server `auth_proxy` directive."""

    if config.groups_header:
        return f"auth_proxy {config.username_header} {config.groups_header};"
    return f"auth_proxy {config.username_header};"


def _groups_from_claims(claims: FederationClaims, prefix: str) -> Iterable[str]:
    groups = {
        entitlement_to_group_name(entitlement, prefix=prefix)
        for entitlement in claims.entitlements
    }
    return sorted(groups)


def _safe_header_value(value: str) -> str:
    if "\r" in value or "\n" in value:
        raise UnsafeHeaderValue("proxy header values must not contain CR/LF")
    return value
