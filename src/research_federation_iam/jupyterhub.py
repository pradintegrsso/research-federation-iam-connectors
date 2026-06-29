# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""JupyterHub helper layer for research federation claims.

This module is intentionally usable without JupyterHub installed. The pure
functions are the testable contract. When ``oauthenticator`` is available, the
optional ``ResearchFederationOAuthenticator`` subclass can be used as a thin
configuration wrapper around GenericOAuthenticator.

This connector models administrator/operator identity and admission surfaces
only. It does not validate against a live JupyterHub, handle secrets, or touch
a notebook server's data plane. The pure functions are the proof-bounded
contract; the optional subclass is an integration convenience.
"""

from __future__ import annotations

from typing import Any, Iterable, List, Mapping, Optional, Sequence, Set

from .claims import (
    MissingRequiredClaim,
    entitlement_to_group_name,
    normalize_claims,
)

try:  # pragma: no cover - exercised only in a real JupyterHub environment.
    from oauthenticator.generic import GenericOAuthenticator
except Exception:  # noqa: BLE001 - optional runtime dependency.
    GenericOAuthenticator = object  # type: ignore[assignment,misc]


DEFAULT_SCOPE = [
    "openid",
    "profile",
    "email",
    "voperson_id",
    "entitlements",
    "eduperson_scoped_affiliation",
]

DEFAULT_AUTHENTICATOR_CLASS = (
    "research_federation_iam.jupyterhub.ResearchFederationOAuthenticator"
)


def extract_oauth_user(auth_state: Mapping[str, Any]) -> Mapping[str, Any]:
    """Return the OAuth user-info payload from common auth_state shapes."""

    user = auth_state.get("oauth_user") or auth_state.get("user")
    if isinstance(user, Mapping):
        return user
    return auth_state


def groups_from_auth_state(
    auth_state: Mapping[str, Any],
    *,
    prefix: str = "",
    separator: str = "/",
    role_separator: str = "_",
) -> List[str]:
    """Extract JupyterHub group names from auth_state entitlements.

    This function is designed to be assigned to
    ``c.GenericOAuthenticator.auth_state_groups_key`` or the subclass-specific
    equivalent. It returns an empty list when the user has no recognized group
    entitlements.
    """

    user_info = extract_oauth_user(auth_state)
    try:
        claims = normalize_claims(user_info)
    except MissingRequiredClaim:
        return []
    return sorted(
        {
            entitlement_to_group_name(
                entitlement,
                prefix=prefix,
                separator=separator,
                role_separator=role_separator,
            )
            for entitlement in claims.entitlements
        }
    )


def username_from_user_info(
    user_info: Mapping[str, Any],
    *,
    strip_subject_domain: bool = True,
) -> str:
    """Return the JupyterHub username from normalized federation claims."""

    claims = normalize_claims(user_info, strip_subject_domain=strip_subject_domain)
    return claims.username


def is_allowed_by_entitlement(
    user_info: Mapping[str, Any],
    required_entitlements: Iterable[str],
) -> bool:
    """True when any required entitlement is present in the user claims."""

    required: Set[str] = {str(value) for value in required_entitlements if str(value)}
    if not required:
        return True
    claims = normalize_claims(user_info)
    present = {entitlement.raw for entitlement in claims.entitlements}
    return bool(required.intersection(present))


def build_config_snippet(
    *,
    authenticator_class: str = DEFAULT_AUTHENTICATOR_CLASS,
    login_service: str = "Research Federation",
    allow_all: bool = False,
    allowed_groups: Optional[Sequence[str]] = None,
) -> str:
    """Render a conservative JupyterHub config snippet."""

    lines = [
        "# jupyterhub_config.py",
        'c.JupyterHub.authenticator_class = "{klass}"'.format(klass=authenticator_class),
        'c.ResearchFederationOAuthenticator.login_service = "{svc}"'.format(svc=login_service),
        "c.ResearchFederationOAuthenticator.scope = {scope!r}".format(scope=DEFAULT_SCOPE),
        "c.ResearchFederationOAuthenticator.manage_groups = True",
        "c.ResearchFederationOAuthenticator.auth_state_groups_key = groups_from_auth_state",
    ]
    if allowed_groups:
        lines.append(
            "c.ResearchFederationOAuthenticator.allowed_groups = {groups!r}".format(
                groups=set(allowed_groups)
            )
        )
    else:
        lines.append("c.ResearchFederationOAuthenticator.allow_all = {v}".format(v=allow_all))
    return "\n".join(lines) + "\n"


class ResearchFederationOAuthenticator(GenericOAuthenticator):  # type: ignore[misc,valid-type]
    """Optional GenericOAuthenticator wrapper for research federation claims."""

    login_service = "Research Federation"
    scope = DEFAULT_SCOPE
    manage_groups = True
    auth_state_groups_key = staticmethod(groups_from_auth_state)

    def user_info_to_username(self, user_info: Mapping[str, Any]) -> str:
        return username_from_user_info(user_info)
