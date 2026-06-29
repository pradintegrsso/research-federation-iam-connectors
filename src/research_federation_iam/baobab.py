# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""Baobab LIMS identity planning helpers.

The helper models only federation-entitlement to Baobab/Bika lab-role planning.
It does not call Baobab, Plone, the Bika JSON API, or any live authentication
substrate. It also refuses lab data and biospecimen/clinical fields because
those belong to the LIMS content plane, not a public IAM connector helper.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Optional, Sequence, Tuple

from .claims import normalize_claims


BAOBAB_ROLES = (
    "Analyst",
    "Client",
    "EMS",
    "LabClerk",
    "Preserver",
    "SampleCoordinator",
    "Sampler",
    "SamplingCoordinator",
)

BAOBAB_PRIVILEGED_ROLES = (
    "LabManager",
    "Manager",
)

BAOBAB_HIDDEN_OR_BASE_ROLES = (
    "Member",
    "Owner",
    "Publisher",
    "Reviewer",
    "Verifier",
)


class BaobabDataOutOfScope(ValueError):
    """Raised when LIMS data-plane fields are passed to the IAM helper."""


class BaobabUnsupportedRole(ValueError):
    """Raised when a rule attempts to assign an unsupported Baobab role."""


@dataclass(frozen=True)
class BaobabRoleRule:
    """Map one federation entitlement group to one Baobab role proposal."""

    rule_id: str
    required_entitlement_group: str
    role: str
    client_uid: Optional[str] = None
    allow_privileged: bool = False


@dataclass(frozen=True)
class BaobabRoleMatch:
    """A matched rule and the entitlement evidence behind it."""

    rule_id: str
    role: str
    entitlement_group: str
    entitlement_raw: str
    client_uid: Optional[str] = None


@dataclass(frozen=True)
class BaobabAccessPlan:
    """A proof-bounded Baobab role/access plan.

    This is a planning artifact. It is not effective-access proof in a Baobab
    instance because workflow-state permissions, acquire=False scope, EMS
    ISharableSample content filtering, and path-scoped Client isolation still
    need instance-side evidence.
    """

    username: str
    subject_key: str
    email: Optional[str]
    matched_roles: Tuple[str, ...]
    client_uids: Tuple[str, ...]
    matches: Tuple[BaobabRoleMatch, ...]
    review_notes: Tuple[str, ...]


def build_baobab_access_plan(
    user_info: Mapping[str, object],
    rules: Sequence[BaobabRoleRule],
    *,
    lab_data_in_scope: bool = False,
) -> BaobabAccessPlan:
    """Build a conservative Baobab role proposal from federation claims."""

    if lab_data_in_scope:
        raise BaobabDataOutOfScope(
            "Baobab biospecimen, sample, subject, storage, kit, inventory, and audit data are outside this helper's scope"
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
        if rule.role in BAOBAB_PRIVILEGED_ROLES and not rule.allow_privileged:
            skipped_privileged.append(rule)
            continue
        raw = entitlements_by_group.get(rule.required_entitlement_group)
        if raw is None:
            continue
        matches.append(
            BaobabRoleMatch(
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

    return BaobabAccessPlan(
        username=claims.username,
        subject_key=claims.subject_key,
        email=claims.email,
        matched_roles=matched_roles,
        client_uids=client_uids,
        matches=ordered_matches,
        review_notes=_review_notes(ordered_matches, skipped_privileged),
    )


def assert_no_baobab_data_fields(fields: Iterable[str]) -> None:
    """Reject field sets that look like Baobab lab data-plane extraction."""

    forbidden = {
        "auditdate",
        "audituser",
        "barcode",
        "biospecimen",
        "inventoryorder",
        "isharablesample",
        "itemtype",
        "kit",
        "managedstorage",
        "project",
        "sample",
        "sampletype",
        "storageposition",
        "storageunit",
        "subjectid",
        "unit",
        "unmanagedstorage",
        "volume",
    }
    normalized = {_normalize_field(field) for field in fields}
    overlap = sorted(normalized & forbidden)
    if overlap:
        raise BaobabDataOutOfScope(
            "Baobab lab data fields are outside this connector helper's scope: "
            + ", ".join(overlap)
        )


def _validate_rules(rules: Sequence[BaobabRoleRule]) -> None:
    allowed = set(BAOBAB_ROLES) | set(BAOBAB_PRIVILEGED_ROLES)
    for rule in rules:
        if rule.role not in allowed:
            raise BaobabUnsupportedRole("unsupported Baobab role: {}".format(rule.role))


def _review_notes(
    matches: Sequence[BaobabRoleMatch],
    skipped_privileged: Sequence[BaobabRoleRule],
) -> Tuple[str, ...]:
    notes = [
        "This is a role proposal only; Baobab effective access also depends on per-workflow-state permission maps, acquire=False scope enforcement, and local role assignment on the content object.",
        "Do not infer biospecimen, sample, subject, storage, kit, inventory order, shipment, or audit-log access from federation login.",
        "EMS visibility is runtime-scoped to ISharableSample-marked objects; Client project visibility is path-scoped at the view layer. Neither can be proven offline.",
    ]
    if matches:
        notes.append("Matched roles require local Baobab administrator review before assignment.")
    else:
        notes.append("No Baobab lab role matched; local review may still apply.")
    if any(match.client_uid for match in matches):
        notes.append("Client scope is metadata only; this helper does not verify the client container linkage in Baobab.")
    if any(match.role == "Client" for match in matches):
        notes.append("Client role can guard shipment dispatch via 'BAOBAB: Manage Shipments'; flag this mutation surface for instance-side review.")
    if skipped_privileged:
        skipped = ", ".join(sorted({rule.role for rule in skipped_privileged}))
        notes.append("Privileged role rules were skipped unless explicitly allowed: {}.".format(skipped))
    return tuple(notes)


def _normalize_field(field: str) -> str:
    return str(field).strip().lower().replace("-", "_").replace(" ", "_").replace("_", "")
