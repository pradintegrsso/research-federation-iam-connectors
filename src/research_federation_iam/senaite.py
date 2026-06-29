# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""SENAITE LIMS identity planning helpers.

The helper models only federation-entitlement to SENAITE lab-role planning. It
does not call SENAITE, Plone, JSON API, or any live authentication substrate.
It also refuses lab data and result-oriented fields because those belong to the
LIMS content plane, not a public IAM connector helper.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Optional, Sequence

from .claims import normalize_claims


SENAITE_LAB_ROLES = (
    "Analyst",
    "LabClerk",
    "LabManager",
    "Preserver",
    "Publisher",
    "Sampler",
    "Verifier",
)

SENAITE_PRIVILEGED_ROLES = (
    "Manager",
    "Owner",
    "Site Administrator",
)

SENAITE_HIDDEN_OR_BASE_ROLES = (
    "Client",
    "ClientGuest",
    "Contributor",
    "Editor",
    "Member",
    "Owner",
    "Reader",
    "Reviewer",
    "Site Administrator",
)


class SenaiteLabDataOutOfScope(ValueError):
    """Raised when LIMS data-plane fields are passed to the IAM helper."""


class SenaiteUnsupportedRole(ValueError):
    """Raised when a rule attempts to assign an unsupported SENAITE role."""


@dataclass(frozen=True)
class SenaiteRoleRule:
    """Map one federation entitlement group to one SENAITE role proposal."""

    rule_id: str
    required_entitlement_group: str
    role: str
    client_uid: Optional[str] = None
    allow_privileged: bool = False


@dataclass(frozen=True)
class SenaiteRoleMatch:
    """A matched rule and the entitlement evidence behind it."""

    rule_id: str
    role: str
    entitlement_group: str
    entitlement_raw: str
    client_uid: Optional[str] = None


@dataclass(frozen=True)
class SenaiteAccessPlan:
    """A proof-bounded SENAITE role/access plan.

    This is a planning artifact. It is not effective-access proof in a SENAITE
    instance because dynamic local roles, client/contact linkage, and workflow
    permissions still need instance-side evidence.
    """

    username: str
    subject_key: str
    email: Optional[str]
    matched_roles: tuple[str, ...]
    client_uids: tuple[str, ...]
    matches: tuple[SenaiteRoleMatch, ...]
    review_notes: tuple[str, ...]


def build_senaite_access_plan(
    user_info: Mapping[str, object],
    rules: Sequence[SenaiteRoleRule],
    *,
    lab_data_in_scope: bool = False,
) -> SenaiteAccessPlan:
    """Build a conservative SENAITE role proposal from federation claims."""

    if lab_data_in_scope:
        raise SenaiteLabDataOutOfScope(
            "SENAITE sample, instrument, patient, biospecimen, result, and report data are outside this helper's scope"
        )

    _validate_rules(rules)
    claims = normalize_claims(user_info)
    entitlements_by_group = {
        entitlement.group_path: entitlement.raw
        for entitlement in claims.entitlements
    }

    matches = []
    skipped_privileged = []
    for rule in rules:
        if rule.role in SENAITE_PRIVILEGED_ROLES and not rule.allow_privileged:
            skipped_privileged.append(rule)
            continue
        raw = entitlements_by_group.get(rule.required_entitlement_group)
        if raw is None:
            continue
        matches.append(
            SenaiteRoleMatch(
                rule_id=rule.rule_id,
                role=rule.role,
                entitlement_group=rule.required_entitlement_group,
                entitlement_raw=raw,
                client_uid=rule.client_uid,
            )
        )

    ordered_matches = tuple(sorted(matches, key=lambda item: (item.role, item.rule_id)))
    matched_roles = tuple(sorted({match.role for match in ordered_matches}))
    client_uids = tuple(sorted({match.client_uid for match in ordered_matches if match.client_uid}))

    return SenaiteAccessPlan(
        username=claims.username,
        subject_key=claims.subject_key,
        email=claims.email,
        matched_roles=matched_roles,
        client_uids=client_uids,
        matches=ordered_matches,
        review_notes=_review_notes(ordered_matches, skipped_privileged),
    )


def assert_no_lab_data_fields(fields: Iterable[str]) -> None:
    """Reject field sets that look like SENAITE lab data-plane extraction."""

    forbidden = {
        "analysis",
        "analyses",
        "analysisrequest",
        "biospecimen",
        "client_sample_id",
        "instrument",
        "patient",
        "result",
        "results",
        "sample",
        "sample_id",
        "specimen",
        "worksheet",
    }
    normalized = {_normalize_field(field) for field in fields}
    overlap = sorted(normalized & forbidden)
    if overlap:
        raise SenaiteLabDataOutOfScope(
            "SENAITE lab data fields are outside this connector helper's scope: "
            + ", ".join(overlap)
        )


def _validate_rules(rules: Sequence[SenaiteRoleRule]) -> None:
    allowed = set(SENAITE_LAB_ROLES) | set(SENAITE_PRIVILEGED_ROLES)
    for rule in rules:
        if rule.role not in allowed:
            raise SenaiteUnsupportedRole("unsupported SENAITE role: {}".format(rule.role))


def _review_notes(
    matches: Sequence[SenaiteRoleMatch],
    skipped_privileged: Sequence[SenaiteRoleRule],
) -> tuple[str, ...]:
    notes = [
        "This is a role proposal only; SENAITE effective access also depends on local roles, dynamic local roles, client/contact linkage, and workflow permissions.",
        "Do not infer sample, analysis, result, instrument, biospecimen, patient, or report access from federation login.",
    ]
    if matches:
        notes.append("Matched roles require local SENAITE administrator review before assignment.")
    else:
        notes.append("No SENAITE lab role matched; local review may still apply.")
    if any(match.client_uid for match in matches):
        notes.append("Client scope is metadata only; this helper does not verify the client/contact link in SENAITE.")
    if skipped_privileged:
        skipped = ", ".join(sorted({rule.role for rule in skipped_privileged}))
        notes.append("Privileged role rules were skipped unless explicitly allowed: {}.".format(skipped))
    return tuple(notes)


def _normalize_field(field: str) -> str:
    return str(field).strip().lower().replace("-", "_").replace(" ", "_")
