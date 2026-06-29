# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""OpenELIS-Global identity planning helpers.

The helper models only federation-entitlement to OpenELIS Spring-Security role
planning. It does not call OpenELIS, Keycloak, the REST/analyzer bridge, or any
live authentication substrate. It also refuses clinical, patient, sample, and
result fields because those belong to the LIMS content plane, not a public IAM
connector helper.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Optional, Sequence, Tuple

from .claims import normalize_claims


# Functional roles from the verified OpenELIS role vocabulary (non-privileged).
OPENELIS_ROLES = (
    "Audit Trail",
    "EQA Coordinator",
    "Pathologist",
    "Reception",
    "Reports",
    "Results",
    "Validation",
)

# Privileged roles. These grant administrative authority and are not
# auto-assigned by default. "ROLE_ADMIN" is the alias the source adds for
# "Global Administrator".
OPENELIS_PRIVILEGED_ROLES = (
    "Global Administrator",
    "ROLE_ADMIN",
    "User Account Administrator",
)


# OE-F11: the four CRUD flags stored per (role, module) row in the
# system_role_module table (PermissionModule.hasSelect/hasAdd/hasUpdate/
# hasDelete). Loaded at login to build the permitted-pages set; SEPARATE from
# the Spring ROLE_* authorities. Modeling these flags is a PLANNING proposal
# of which module-permissions a matched role WOULD imply -- it is explicitly
# NOT the effective permitted-pages set, which is a runtime DB read.
OPENELIS_PERMISSION_FLAGS = (
    "hasSelect",
    "hasAdd",
    "hasUpdate",
    "hasDelete",
)

# OE-F14: the documented IAuthorizationActionConstants action vocabulary. These
# string constants govern which action a user may perform on a module; at
# runtime they are combined with the PermissionModule CRUD flags. Modeling them
# here is vocabulary + mapping only -- no runtime authorization is inferred.
OPENELIS_ACTION_CONSTANTS = (
    "read",
    "update",
    "edit",
    "create",
    "copy",
    "delete",
    "updateTestComponentTestResult",
)

# OE-F14 -> OE-F11 vocabulary mapping. Each documented action constant maps onto
# the CRUD flag whose presence the action would require. This is a static
# vocabulary crosswalk derived from the documented source semantics; it is NOT a
# runtime authorization decision. "edit" and "update" both ride hasUpdate;
# "copy" creates a new row so it rides hasAdd; "read" rides hasSelect;
# "updateTestComponentTestResult" is an update-class action (hasUpdate).
OPENELIS_ACTION_TO_FLAG = {
    "read": "hasSelect",
    "update": "hasUpdate",
    "edit": "hasUpdate",
    "create": "hasAdd",
    "copy": "hasAdd",
    "delete": "hasDelete",
    "updateTestComponentTestResult": "hasUpdate",
}


class OpenElisDataOutOfScope(ValueError):
    """Raised when LIMS data-plane fields are passed to the IAM helper."""


class OpenElisUnsupportedRole(ValueError):
    """Raised when a rule attempts to assign an unsupported OpenELIS role."""


class OpenElisUnsupportedPermissionFlag(ValueError):
    """Raised when a permission-module plan uses a non-vocabulary CRUD flag."""


class OpenElisUnsupportedActionConstant(ValueError):
    """Raised when an action constant is not in the documented vocabulary."""


@dataclass(frozen=True)
class OpenElisRoleRule:
    """Map one federation entitlement group to one OpenELIS role proposal."""

    rule_id: str
    required_entitlement_group: str
    role: str
    lab_unit: Optional[str] = None
    allow_privileged: bool = False


@dataclass(frozen=True)
class OpenElisRoleMatch:
    """A matched rule and the entitlement evidence behind it."""

    rule_id: str
    role: str
    entitlement_group: str
    entitlement_raw: str
    lab_unit: Optional[str] = None


@dataclass(frozen=True)
class OpenElisPermissionModulePlan:
    """OE-F11: a per-(role, module) CRUD-flag PROPOSAL.

    This proposes which system_role_module CRUD flags a matched role WOULD
    imply for one module. It is NOT the effective permitted-pages set: the real
    permitted-pages depend on runtime DB state of the system_role_module table,
    which this offline helper never reads.
    """

    role: str
    module: str
    has_select: bool = False
    has_add: bool = False
    has_update: bool = False
    has_delete: bool = False

    def proposed_flags(self) -> Tuple[str, ...]:
        """Return the CRUD-flag names this proposal sets, in canonical order."""

        present = {
            "hasSelect": self.has_select,
            "hasAdd": self.has_add,
            "hasUpdate": self.has_update,
            "hasDelete": self.has_delete,
        }
        return tuple(flag for flag in OPENELIS_PERMISSION_FLAGS if present[flag])

    def proposed_actions(self) -> Tuple[str, ...]:
        """Documented action constants whose required CRUD flag is proposed.

        Vocabulary crosswalk only (OE-F14 -> OE-F11). This does NOT assert the
        user may perform the action at runtime; runtime authorization combines
        these constants with live system_role_module DB state.
        """

        proposed = set(self.proposed_flags())
        return tuple(
            action
            for action in OPENELIS_ACTION_CONSTANTS
            if OPENELIS_ACTION_TO_FLAG[action] in proposed
        )


@dataclass(frozen=True)
class OpenElisAccessPlan:
    """A proof-bounded OpenELIS role/access plan.

    This is a planning artifact. It is not effective-access proof in an
    OpenELIS instance because Spring-Security filter-chain selection, the
    per-role system_role_module permission table, and account-state checks
    (disabled/locked/credentialsExpired) still need instance-side evidence.
    """

    username: str
    subject_key: str
    email: Optional[str]
    matched_roles: Tuple[str, ...]
    lab_units: Tuple[str, ...]
    matches: Tuple[OpenElisRoleMatch, ...]
    review_notes: Tuple[str, ...]
    permission_module_plans: Tuple[OpenElisPermissionModulePlan, ...] = ()


def build_openelis_access_plan(
    user_info: Mapping[str, object],
    rules: Sequence[OpenElisRoleRule],
    *,
    lab_data_in_scope: bool = False,
    permission_module_plans: Optional[Sequence[OpenElisPermissionModulePlan]] = None,
) -> OpenElisAccessPlan:
    """Build a conservative OpenELIS role proposal from federation claims.

    When ``permission_module_plans`` is supplied, each plan is validated and
    attached as an OE-F11 CRUD-flag PROPOSAL for a matched role. Proposals for
    roles that did not match are rejected, because a CRUD-flag proposal only
    makes sense for a role the federation claims actually imply. The attached
    proposals are NOT effective permitted-pages -- see the review notes.
    """

    if lab_data_in_scope:
        raise OpenElisDataOutOfScope(
            "OpenELIS sample, specimen, patient, analysis, result, and report data are outside this helper's scope"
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
        if rule.role in OPENELIS_PRIVILEGED_ROLES and not rule.allow_privileged:
            skipped_privileged.append(rule)
            continue
        raw = entitlements_by_group.get(rule.required_entitlement_group)
        if raw is None:
            continue
        matches.append(
            OpenElisRoleMatch(
                rule_id=rule.rule_id,
                role=rule.role,
                entitlement_group=rule.required_entitlement_group,
                entitlement_raw=raw,
                lab_unit=rule.lab_unit,
            )
        )

    ordered_matches = tuple(sorted(matches, key=lambda item: (item.role, item.rule_id)))
    matched_roles = tuple(sorted({match.role for match in ordered_matches}))
    lab_units = tuple(sorted({match.lab_unit for match in ordered_matches if match.lab_unit}))

    module_plans = _resolve_permission_module_plans(matched_roles, permission_module_plans)

    return OpenElisAccessPlan(
        username=claims.username,
        subject_key=claims.subject_key,
        email=claims.email,
        matched_roles=matched_roles,
        lab_units=lab_units,
        matches=ordered_matches,
        review_notes=_review_notes(ordered_matches, skipped_privileged, module_plans),
        permission_module_plans=module_plans,
    )


def propose_permission_module(
    role: str,
    module: str,
    *,
    has_select: bool = False,
    has_add: bool = False,
    has_update: bool = False,
    has_delete: bool = False,
) -> OpenElisPermissionModulePlan:
    """Build one validated OE-F11 CRUD-flag PROPOSAL for a (role, module).

    Pure constructor with vocabulary validation. The result is a proposal of
    which system_role_module CRUD flags the role WOULD imply for the module --
    never an effective permitted-pages assertion (that is a runtime DB read).
    """

    if not str(module).strip():
        raise OpenElisUnsupportedPermissionFlag("permission-module name must be non-empty")
    return OpenElisPermissionModulePlan(
        role=role,
        module=module,
        has_select=bool(has_select),
        has_add=bool(has_add),
        has_update=bool(has_update),
        has_delete=bool(has_delete),
    )


def resolve_action_constants(flags: Iterable[str]) -> Tuple[str, ...]:
    """Map a set of OE-F11 CRUD-flag names to OE-F14 action constants.

    Vocabulary crosswalk only. Each flag name must be in
    ``OPENELIS_PERMISSION_FLAGS``; otherwise the call is rejected. The returned
    action constants are the documented IAuthorizationActionConstants whose
    required CRUD flag is present. This asserts NO runtime authorization.
    """

    requested = []
    for flag in flags:
        flag_name = str(flag).strip()
        if flag_name not in OPENELIS_PERMISSION_FLAGS:
            raise OpenElisUnsupportedPermissionFlag(
                "unsupported OpenELIS permission flag: {}".format(flag)
            )
        requested.append(flag_name)
    present = set(requested)
    return tuple(
        action
        for action in OPENELIS_ACTION_CONSTANTS
        if OPENELIS_ACTION_TO_FLAG[action] in present
    )


def flag_for_action_constant(action: str) -> str:
    """Return the CRUD flag that the documented action constant requires.

    Vocabulary crosswalk only (OE-F14 -> OE-F11). Rejects any action not in
    ``OPENELIS_ACTION_CONSTANTS``. No runtime authorization is inferred.
    """

    action_name = str(action).strip()
    if action_name not in OPENELIS_ACTION_TO_FLAG:
        raise OpenElisUnsupportedActionConstant(
            "unsupported OpenELIS action constant: {}".format(action)
        )
    return OPENELIS_ACTION_TO_FLAG[action_name]


def assert_no_lab_data_fields(fields: Iterable[str]) -> None:
    """Reject field sets that look like OpenELIS lab data-plane extraction."""

    forbidden = {
        "analysis",
        "patient",
        "report",
        "result",
        "sample",
        "specimen",
    }
    normalized = {_normalize_field(field) for field in fields}
    overlap = sorted(normalized & forbidden)
    if overlap:
        raise OpenElisDataOutOfScope(
            "OpenELIS lab data fields are outside this connector helper's scope: "
            + ", ".join(overlap)
        )


def _validate_rules(rules: Sequence[OpenElisRoleRule]) -> None:
    allowed = set(OPENELIS_ROLES) | set(OPENELIS_PRIVILEGED_ROLES)
    for rule in rules:
        if rule.role not in allowed:
            raise OpenElisUnsupportedRole("unsupported OpenELIS role: {}".format(rule.role))


def _resolve_permission_module_plans(
    matched_roles: Sequence[str],
    permission_module_plans: Optional[Sequence[OpenElisPermissionModulePlan]],
) -> Tuple[OpenElisPermissionModulePlan, ...]:
    if not permission_module_plans:
        return ()

    matched = set(matched_roles)
    resolved = []
    for plan in permission_module_plans:
        if plan.role not in matched:
            raise OpenElisUnsupportedRole(
                "permission-module plan references unmatched role: {}".format(plan.role)
            )
        if not str(plan.module).strip():
            raise OpenElisUnsupportedPermissionFlag(
                "permission-module name must be non-empty"
            )
        resolved.append(plan)

    return tuple(
        sorted(resolved, key=lambda item: (item.role, item.module))
    )


def _review_notes(
    matches: Sequence[OpenElisRoleMatch],
    skipped_privileged: Sequence[OpenElisRoleRule],
    permission_module_plans: Sequence[OpenElisPermissionModulePlan] = (),
) -> Tuple[str, ...]:
    notes = [
        "This is a role proposal only; OpenELIS effective access also depends on Spring-Security filter-chain selection, the per-role system_role_module permission table, and runtime account-state checks.",
        "Do not infer sample, specimen, analysis, result, patient, or report access from federation login.",
        "Account-state flags (disabled, locked, credentialsExpired) are runtime DB reads and are not modeled here.",
    ]
    if matches:
        notes.append("Matched roles require local OpenELIS administrator review before assignment.")
    else:
        notes.append("No OpenELIS role matched; local review may still apply.")
    if any(match.lab_unit for match in matches):
        notes.append("Lab-unit scope is metadata only; this helper does not verify the lab-unit assignment in OpenELIS.")
    if skipped_privileged:
        skipped = ", ".join(sorted({rule.role for rule in skipped_privileged}))
        notes.append("Privileged role rules were skipped unless explicitly allowed: {}.".format(skipped))
    if permission_module_plans:
        notes.append("CRUD-flag proposal is not effective permitted-pages; system_role_module is a runtime DB read and is not queried here.")
        notes.append("Action constants (OE-F14) are mapped to proposed CRUD flags as vocabulary only; this helper makes no runtime authorization decision.")
    return tuple(notes)


def _normalize_field(field: str) -> str:
    return str(field).strip().lower().replace("-", "_").replace(" ", "_")
