# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""ILIAS identity mapping helpers.

The helper focuses on profile-field and role-planning evidence. It does not
automate ILIAS role assignment, course membership, or learning-object access.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Tuple

from .claims import MissingRequiredClaim, entitlement_to_group_name, normalize_claims


DEFAULT_AUTH_MODE = "oidc"


class IliasUnsupportedAutomation(ValueError):
    """Raised when a helper is asked to claim unsupported ILIAS automation."""


@dataclass(frozen=True)
class IliasUserProfile:
    """A conservative ILIAS user-profile mapping."""

    login: str
    firstname: str
    lastname: str
    email: str
    external_account: str
    auth_mode: str = DEFAULT_AUTH_MODE

    def as_profile_record(self) -> dict[str, str]:
        return {
            "login": self.login,
            "firstname": self.firstname,
            "lastname": self.lastname,
            "email": self.email,
            "external_account": self.external_account,
            "auth_mode": self.auth_mode,
        }


@dataclass(frozen=True)
class IliasAccessPlan:
    """A non-mutating access plan derived from federation entitlements."""

    profile: IliasUserProfile
    entitlement_groups: Tuple[str, ...]
    role_notes: Tuple[str, ...]
    course_membership_automation: bool = False

    def assert_safe(self) -> None:
        if self.course_membership_automation:
            raise IliasUnsupportedAutomation(
                "course membership automation is not implemented in this helper"
            )


def build_user_profile(user_info: Mapping[str, object], *, auth_mode: str = DEFAULT_AUTH_MODE) -> IliasUserProfile:
    """Map federation claims to the limited ILIAS profile-field surface."""

    claims = normalize_claims(user_info)
    if not claims.email:
        raise MissingRequiredClaim("email")

    firstname, lastname = _name_parts(user_info, claims.username)
    return IliasUserProfile(
        login=claims.username,
        firstname=firstname,
        lastname=lastname,
        email=claims.email,
        external_account=claims.subject_key,
        auth_mode=auth_mode,
    )


def build_access_plan(
    user_info: Mapping[str, object],
    *,
    auth_mode: str = DEFAULT_AUTH_MODE,
    group_prefix: str = "ilias-",
    course_membership_automation: bool = False,
) -> IliasAccessPlan:
    """Build a proof-bounded ILIAS access plan from federation claims."""

    claims = normalize_claims(user_info)
    plan = IliasAccessPlan(
        profile=build_user_profile(user_info, auth_mode=auth_mode),
        entitlement_groups=tuple(
            sorted(entitlement_to_group_name(entitlement, prefix=group_prefix) for entitlement in claims.entitlements)
        ),
        role_notes=_role_notes(auth_mode),
        course_membership_automation=course_membership_automation,
    )
    plan.assert_safe()
    return plan


def _name_parts(user_info: Mapping[str, object], fallback: str) -> tuple[str, str]:
    given = _string_or_empty(user_info.get("given_name"))
    family = _string_or_empty(user_info.get("family_name"))
    if given or family:
        return given or fallback, family or "-"

    name = _string_or_empty(user_info.get("name")).strip()
    if name:
        parts = name.split()
        if len(parts) == 1:
            return parts[0], "-"
        return " ".join(parts[:-1]), parts[-1]

    return fallback, "-"


def _role_notes(auth_mode: str) -> tuple[str, ...]:
    if auth_mode == "oidc":
        return (
            "Treat OIDC as identity/profile intake unless a local ILIAS role-mapping mechanism is explicitly implemented.",
            "Do not infer course or group membership directly from login success.",
            "Map entitlements to local ILIAS roles only through a reviewed local policy.",
        )
    if auth_mode == "ldap":
        return (
            "LDAP may support richer profile and role assignment patterns, but local ILIAS configuration remains authoritative.",
            "Keep managed federation-derived roles separate from manually assigned local roles.",
        )
    return (
        f"Authentication mode '{auth_mode}' requires local review before role mapping.",
    )


def _string_or_empty(value: object) -> str:
    return value if isinstance(value, str) else ""
