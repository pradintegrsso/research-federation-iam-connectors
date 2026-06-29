# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""iSkyLIMS identity planning helpers.

The helper models only federation-entitlement to iSkyLIMS Django group/role
planning. It does not call iSkyLIMS, Django, the REST API, or any live
authentication substrate. It also refuses wet-lab, dry-lab, clinic, sample,
library-prep, sequencing-run, project, resolution, result, and patient data
fields because those belong to the LIMS content plane, not a public IAM
connector helper.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Optional, Sequence, Tuple

from .claims import normalize_claims


ISKYLIMS_ROLES = (
    "ServiceManager",
    "WetlabManager",
)

ISKYLIMS_PRIVILEGED_ROLES = (
    "ServiceManager",
    "WetlabManager",
)


class IskyLimsDataOutOfScope(ValueError):
    """Raised when LIMS data-plane fields are passed to the IAM helper."""


class IskyLimsUnsupportedRole(ValueError):
    """Raised when a rule attempts to assign an unsupported iSkyLIMS role."""


@dataclass(frozen=True)
class IskyLimsRoleRule:
    """Map one federation entitlement group to one iSkyLIMS role proposal."""

    rule_id: str
    required_entitlement_group: str
    role: str
    center: Optional[str] = None
    allow_privileged: bool = False


@dataclass(frozen=True)
class IskyLimsRoleMatch:
    """A matched rule and the entitlement evidence behind it."""

    rule_id: str
    role: str
    entitlement_group: str
    entitlement_raw: str
    center: Optional[str] = None


@dataclass(frozen=True)
class IskyLimsAccessPlan:
    """A proof-bounded iSkyLIMS group/role access plan.

    This is a planning artifact. It is not effective-access proof in an
    iSkyLIMS instance because Django group membership, the per-user sharing
    groups, center scoping, and view-layer gates still need instance-side
    evidence.
    """

    username: str
    subject_key: str
    email: Optional[str]
    matched_roles: Tuple[str, ...]
    centers: Tuple[str, ...]
    matches: Tuple[IskyLimsRoleMatch, ...]
    review_notes: Tuple[str, ...]


def build_iskylims_access_plan(
    user_info: Mapping[str, object],
    rules: Sequence[IskyLimsRoleRule],
    *,
    lab_data_in_scope: bool = False,
) -> IskyLimsAccessPlan:
    """Build a conservative iSkyLIMS group/role proposal from federation claims."""

    if lab_data_in_scope:
        raise IskyLimsDataOutOfScope(
            "iSkyLIMS sample, library-prep, sequencing-run, project, resolution, result, and patient data are outside this helper's scope"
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
        if rule.role in ISKYLIMS_PRIVILEGED_ROLES and not rule.allow_privileged:
            skipped_privileged.append(rule)
            continue
        raw = entitlements_by_group.get(rule.required_entitlement_group)
        if raw is None:
            continue
        matches.append(
            IskyLimsRoleMatch(
                rule_id=rule.rule_id,
                role=rule.role,
                entitlement_group=rule.required_entitlement_group,
                entitlement_raw=raw,
                center=rule.center,
            )
        )

    ordered_matches = tuple(sorted(matches, key=lambda item: (item.role, item.rule_id)))
    matched_roles = tuple(sorted({match.role for match in ordered_matches}))
    centers = tuple(sorted({match.center for match in ordered_matches if match.center}))

    return IskyLimsAccessPlan(
        username=claims.username,
        subject_key=claims.subject_key,
        email=claims.email,
        matched_roles=matched_roles,
        centers=centers,
        matches=ordered_matches,
        review_notes=_review_notes(ordered_matches, skipped_privileged),
    )


def assert_no_lab_data_fields(fields: Iterable[str]) -> None:
    """Reject field sets that look like iSkyLIMS lab data-plane extraction."""

    forbidden = {
        "lib_prep_code_id",
        "molecule_code_id",
        "patient_code",
        "patient_name",
        "patient_surname",
        "pf_clusters",
        "project_name",
        "quality_q30",
        "resolution_number",
        "run_name",
        "sample",
        "sample_name",
        "sample_project",
        "sample_state",
        "sample_type",
        "service_request_number",
        "yield_mb",
    }
    normalized = {_normalize_field(field) for field in fields}
    overlap = sorted(normalized & forbidden)
    if overlap:
        raise IskyLimsDataOutOfScope(
            "iSkyLIMS lab data fields are outside this connector helper's scope: "
            + ", ".join(overlap)
        )


def _validate_rules(rules: Sequence[IskyLimsRoleRule]) -> None:
    allowed = set(ISKYLIMS_ROLES) | set(ISKYLIMS_PRIVILEGED_ROLES)
    for rule in rules:
        if rule.role not in allowed:
            raise IskyLimsUnsupportedRole("unsupported iSkyLIMS role: {}".format(rule.role))


def _review_notes(
    matches: Sequence[IskyLimsRoleMatch],
    skipped_privileged: Sequence[IskyLimsRoleRule],
) -> Tuple[str, ...]:
    notes = [
        "This is a role proposal only; iSkyLIMS effective access also depends on Django group membership, per-user sharing groups, center scoping, and view-layer group gates.",
        "Do not infer sample, library-prep, sequencing-run, project, resolution, result, or patient access from federation login.",
    ]
    if matches:
        notes.append("Matched roles require local iSkyLIMS administrator review before assignment.")
    else:
        notes.append("No iSkyLIMS role matched; local review may still apply.")
    if any(match.center for match in matches):
        notes.append("Center scope is metadata only; this helper does not verify the center/profile link in iSkyLIMS.")
    if skipped_privileged:
        skipped = ", ".join(sorted({rule.role for rule in skipped_privileged}))
        notes.append("Privileged role rules were skipped unless explicitly allowed: {}.".format(skipped))
    return tuple(notes)


def _normalize_field(field: str) -> str:
    return str(field).strip().lower().replace("-", "_").replace(" ", "_")
