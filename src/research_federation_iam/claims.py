# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""Claim and entitlement helpers shared by connector lanes.

The helpers are deliberately small and dependency-free. Application connectors
can call this layer from Redmine extraction tests, JupyterHub group callbacks,
or later service-specific mappers without duplicating parsing rules.
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Iterable, List, Mapping, Optional, Sequence

AARC_G069_PREFIX = "urn:geant:helmholtz.de:group:"
DEFAULT_ENTITLEMENT_NAMESPACE = "helmholtz.de"
DEFAULT_AFFILIATION = "affiliate@login.helmholtz.de"

_ENTITLEMENT_TEMPLATE = r"\Aurn:geant:{namespace}:group:(?P<body>[^#]+)#(?P<authority>[^#]+)\Z"


class MissingRequiredClaim(ValueError):
    """Raised when a connector cannot establish a durable subject key."""


@dataclass(frozen=True)
class Entitlement:
    """Parsed AARC-G069-style group entitlement."""

    raw: str
    group_path: str
    authority: str
    role: Optional[str] = None

    @property
    def segments(self) -> List[str]:
        return [part for part in self.group_path.split(":") if part and not part.startswith("role=")]


@dataclass(frozen=True)
class FederationClaims:
    """Normalized identity facts consumed by service connectors."""

    subject_key: str
    username: str
    email: Optional[str]
    display_name: Optional[str]
    affiliations: List[str]
    entitlements: List[Entitlement]
    raw_claims: Mapping[str, Any]


def _as_list(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, Iterable):
        out = []
        for item in value:
            if item is None:
                continue
            out.append(str(item))
        return out
    return [str(value)]


def _first_non_empty(*values: Any) -> Optional[str]:
    for value in values:
        if value is None:
            continue
        text = str(value).strip()
        if text:
            return text
    return None


def parse_entitlement(
    value: str,
    *,
    entitlement_namespace: str = DEFAULT_ENTITLEMENT_NAMESPACE,
) -> Optional[Entitlement]:
    """Parse an AARC-G069 group entitlement.

    Returns ``None`` for non-matching entitlements. That is important because
    research identity assertions often contain unrelated entitlement URNs.
    """

    match = _entitlement_re(entitlement_namespace).match(value)
    if not match:
        return None

    body = match.group("body")
    role = None
    parts = body.split(":")
    clean_parts = []
    for part in parts:
        if part.startswith("role="):
            role = part.split("=", 1)[1] or None
        else:
            clean_parts.append(part)

    return Entitlement(
        raw=value,
        group_path=":".join(clean_parts),
        authority=match.group("authority"),
        role=role,
    )


def entitlement_to_group_name(
    entitlement: Entitlement,
    *,
    separator: str = "-",
    role_separator: str = "_",
    prefix: str = "",
) -> str:
    """Convert a parsed entitlement into a target-service group name."""

    base = separator.join(entitlement.segments)
    if entitlement.role:
        base = "{base}{sep}{role}".format(base=base, sep=role_separator, role=entitlement.role)
    return "{prefix}{base}".format(prefix=prefix, base=base)


def normalize_claims(
    claims: Mapping[str, Any],
    *,
    entitlement_namespace: str = DEFAULT_ENTITLEMENT_NAMESPACE,
    default_affiliation: str = DEFAULT_AFFILIATION,
    required_subject_claims: Sequence[str] = ("voperson_id", "sub"),
    username_claims: Sequence[str] = ("preferred_username", "voperson_id", "email", "sub"),
    strip_subject_domain: bool = True,
) -> FederationClaims:
    """Normalize common federation claims into a connector-safe shape."""

    subject_key = None
    for claim in required_subject_claims:
        subject_key = _first_non_empty(claims.get(claim))
        if subject_key:
            break
    if not subject_key:
        raise MissingRequiredClaim(
            "missing durable subject claim: {claims}".format(
                claims=", ".join(required_subject_claims)
            )
        )

    username_source = None
    for claim in username_claims:
        username_source = _first_non_empty(claims.get(claim))
        if username_source:
            break
    username = username_source or subject_key
    if strip_subject_domain and "@" in username:
        username = username.split("@", 1)[0]

    entitlement_values = (
        _as_list(claims.get("entitlements"))
        + _as_list(claims.get("eduperson_entitlement"))
    )
    parsed_entitlements = [
        parsed for parsed in (
            parse_entitlement(value, entitlement_namespace=entitlement_namespace)
            for value in entitlement_values
        )
        if parsed is not None
    ]

    affiliations = _as_list(claims.get("eduperson_scoped_affiliation"))
    if not affiliations and default_affiliation:
        affiliations = [default_affiliation]

    display_name = _first_non_empty(
        claims.get("display_name"),
        claims.get("name"),
        " ".join(
            part for part in [
                _first_non_empty(claims.get("given_name")),
                _first_non_empty(claims.get("family_name")),
            ]
            if part
        ),
    )

    return FederationClaims(
        subject_key=subject_key,
        username=username,
        email=_first_non_empty(claims.get("email")),
        display_name=display_name,
        affiliations=affiliations,
        entitlements=parsed_entitlements,
        raw_claims=claims,
    )


def _entitlement_re(entitlement_namespace: str) -> re.Pattern[str]:
    namespace = str(entitlement_namespace).strip()
    if not namespace:
        namespace = DEFAULT_ENTITLEMENT_NAMESPACE
    return re.compile(_ENTITLEMENT_TEMPLATE.format(namespace=re.escape(namespace)))
