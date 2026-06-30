# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""Generic reverse-proxy identity-header mapping.

A common deployment pattern for research services that lack a native federation
client (Posit Workbench, Shiny Server, Jupyter-style apps, internal tools) is an
authenticating reverse proxy that injects trusted identity headers into the
upstream request. This module maps already-authenticated, normalized federation
claims into a safe, product-neutral set of outbound identity headers, and helps a
proxy strip spoofed inbound identity headers.

Boundary discipline:

- This module performs **no authentication**. It maps claims that the proxy has
  *already* established into headers. The proxy owns the trust boundary.
- It emits **only identity headers** -- a durable subject, username, email,
  display name, groups, and entitlements. It never emits, stores, or transports a
  password, access token, refresh token, or session cookie.
- Header values are CR/LF-checked to prevent header-injection / response
  splitting.
- It does not claim production compatibility with any specific product; the
  header names are configurable and default to neutral ``X-Rfic-*`` names.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Mapping, Optional, Sequence

from .claims import (
    FederationClaims,
    MissingRequiredClaim,
    entitlement_to_group_name,
    normalize_claims,
)
from .posit_proxy import UnsafeHeaderValue, _safe_header_value

# Neutral default header names. None of these is product-specific.
DEFAULT_SUBJECT_HEADER = "X-Rfic-Subject"
DEFAULT_USER_HEADER = "X-Rfic-User"
DEFAULT_EMAIL_HEADER = "X-Rfic-Email"
DEFAULT_DISPLAY_NAME_HEADER = "X-Rfic-Display-Name"
DEFAULT_GROUPS_HEADER = "X-Rfic-Groups"
DEFAULT_ENTITLEMENTS_HEADER = "X-Rfic-Entitlements"


@dataclass(frozen=True)
class ProxyIdentityConfig:
    """Configurable header names + mapping policy for a reverse proxy.

    The username header carries the **durable subject** by default so the value
    is stable across logins (a mutable preferred_username can change; the
    federation subject does not). Set ``username_from_durable_subject=False`` to
    use the human-readable username instead.
    """

    subject_header: str = DEFAULT_SUBJECT_HEADER
    username_header: str = DEFAULT_USER_HEADER
    email_header: Optional[str] = DEFAULT_EMAIL_HEADER
    display_name_header: Optional[str] = DEFAULT_DISPLAY_NAME_HEADER
    groups_header: Optional[str] = DEFAULT_GROUPS_HEADER
    entitlements_header: Optional[str] = DEFAULT_ENTITLEMENTS_HEADER

    group_prefix: str = ""
    group_separator: str = ","
    entitlement_separator: str = ","
    username_from_durable_subject: bool = True
    strip_subject_domain: bool = False
    required_subject_claims: Sequence[str] = ("voperson_id", "sub")


def managed_header_names(config: ProxyIdentityConfig) -> List[str]:
    """Return every header name this config may emit (for spoof stripping)."""

    names = [config.subject_header, config.username_header]
    for optional in (
        config.email_header,
        config.display_name_header,
        config.groups_header,
        config.entitlements_header,
    ):
        if optional:
            names.append(optional)
    return names


def strip_spoofed_identity_headers(
    inbound_headers: Mapping[str, str],
    config: ProxyIdentityConfig,
) -> Dict[str, str]:
    """Drop any client-supplied headers that collide with managed identity headers.

    A client must never be able to assert its own identity headers; only the
    authenticating proxy may set them. Comparison is case-insensitive because
    HTTP header names are case-insensitive.
    """

    managed = {name.lower() for name in managed_header_names(config)}
    return {
        name: value
        for name, value in inbound_headers.items()
        if name.lower() not in managed
    }


def _groups(claims: FederationClaims, config: ProxyIdentityConfig) -> List[str]:
    seen: List[str] = []
    for entitlement in claims.entitlements:
        name = entitlement_to_group_name(entitlement, prefix=config.group_prefix)
        if name and name not in seen:
            seen.append(name)
    return seen


def build_identity_headers(
    user_info: Mapping[str, object],
    config: ProxyIdentityConfig,
) -> Dict[str, str]:
    """Map authenticated federation claims into safe outbound identity headers.

    Fails closed: if no durable subject claim is present, ``normalize_claims``
    raises :class:`MissingRequiredClaim` and **no** headers are produced -- the
    proxy must then reject the request rather than forward an unidentified one.

    The returned mapping contains only identity headers. It never contains a
    password, token, or cookie.
    """

    claims = normalize_claims(
        user_info,
        required_subject_claims=config.required_subject_claims,
        strip_subject_domain=config.strip_subject_domain,
    )

    subject = _safe_header_value(claims.subject_key)
    username = subject if config.username_from_durable_subject else _safe_header_value(claims.username)

    headers: Dict[str, str] = {
        config.subject_header: subject,
        config.username_header: username,
    }

    if config.email_header and claims.email:
        headers[config.email_header] = _safe_header_value(claims.email)

    if config.display_name_header and claims.display_name:
        headers[config.display_name_header] = _safe_header_value(claims.display_name)

    if config.groups_header:
        groups = _groups(claims, config)
        if groups:
            headers[config.groups_header] = _safe_header_value(
                config.group_separator.join(groups)
            )

    if config.entitlements_header and claims.entitlements:
        raws = [entitlement.raw for entitlement in claims.entitlements]
        headers[config.entitlements_header] = _safe_header_value(
            config.entitlement_separator.join(raws)
        )

    return headers


__all__ = [
    "DEFAULT_SUBJECT_HEADER",
    "DEFAULT_USER_HEADER",
    "DEFAULT_EMAIL_HEADER",
    "DEFAULT_DISPLAY_NAME_HEADER",
    "DEFAULT_GROUPS_HEADER",
    "DEFAULT_ENTITLEMENTS_HEADER",
    "ProxyIdentityConfig",
    "UnsafeHeaderValue",
    "MissingRequiredClaim",
    "build_identity_headers",
    "managed_header_names",
    "strip_spoofed_identity_headers",
]
