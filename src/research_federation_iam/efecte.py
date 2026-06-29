# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""Efecte service-management identity mapping helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Tuple

from .claims import MissingRequiredClaim, entitlement_to_group_name, normalize_claims


REQUESTER_PROFILE = "requester"
AGENT_PROFILE = "agent"
INTEGRATION_USER_PROFILE = "integration_user"


class EfecteTicketContentOutOfScope(ValueError):
    """Raised when request/ticket content is accidentally pulled into scope."""


@dataclass(frozen=True)
class EfectePersonRecord:
    """A conservative person/user-card record derived from federation claims."""

    username: str
    full_name: str
    email: str
    external_id: str
    groups: Tuple[str, ...]

    def as_datacard_fields(self) -> dict[str, object]:
        return {
            "username": self.username,
            "full_name": self.full_name,
            "email": self.email,
            "external_id": self.external_id,
            "groups": list(self.groups),
        }


@dataclass(frozen=True)
class EfecteAccessPlan:
    """A non-mutating service-management access plan."""

    person: EfectePersonRecord
    profile: str
    access_notes: Tuple[str, ...]
    ticket_content_in_scope: bool = False

    def assert_safe(self) -> None:
        if self.ticket_content_in_scope:
            raise EfecteTicketContentOutOfScope(
                "ticket/request content is outside this connector helper's scope"
            )


def build_person_record(
    user_info: Mapping[str, object],
    *,
    group_prefix: str = "efecte-",
) -> EfectePersonRecord:
    """Map federation claims to a service-management person record."""

    claims = normalize_claims(user_info)
    if not claims.email:
        raise MissingRequiredClaim("email")

    return EfectePersonRecord(
        username=claims.username,
        full_name=claims.display_name or claims.username,
        email=claims.email,
        external_id=claims.subject_key,
        groups=tuple(
            sorted(entitlement_to_group_name(entitlement, prefix=group_prefix) for entitlement in claims.entitlements)
        ),
    )


def build_access_plan(
    user_info: Mapping[str, object],
    *,
    profile: str = REQUESTER_PROFILE,
    ticket_content_in_scope: bool = False,
) -> EfecteAccessPlan:
    """Build a conservative Efecte identity/access plan."""

    plan = EfecteAccessPlan(
        person=build_person_record(user_info),
        profile=profile,
        access_notes=_access_notes(profile),
        ticket_content_in_scope=ticket_content_in_scope,
    )
    plan.assert_safe()
    return plan


def assert_no_ticket_content_fields(fields: Iterable[str]) -> None:
    """Reject fields that imply service request/ticket content extraction."""

    forbidden = {"ticket", "request", "description", "comment", "comments", "attachment", "attachments"}
    normalized = {field.strip().lower() for field in fields}
    overlap = sorted(normalized & forbidden)
    if overlap:
        raise EfecteTicketContentOutOfScope(
            "ticket/request content fields are outside this connector helper's scope: "
            + ", ".join(overlap)
        )


def _access_notes(profile: str) -> tuple[str, ...]:
    if profile == REQUESTER_PROFILE:
        return (
            "Requester identity should not imply agent or administrator access.",
            "Use federation-derived groups only as inputs to local service-catalog policy.",
        )
    if profile == AGENT_PROFILE:
        return (
            "Agent access requires reviewed local role assignment.",
            "Folder, template, and queue permissions remain local Efecte policy decisions.",
        )
    if profile == INTEGRATION_USER_PROFILE:
        return (
            "External API access should use a dedicated local technical user.",
            "Do not reuse human federation identities as long-lived integration users.",
        )
    return (
        f"Unknown Efecte profile '{profile}' requires local review before use.",
    )
