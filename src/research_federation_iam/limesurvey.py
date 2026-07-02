# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""LimeSurvey identity mapping helpers.

This module deliberately models administrator/operator identity surfaces only.
It does not inspect, transform, or export survey response content.
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass
from typing import Dict, Iterable, Mapping, Optional, Sequence, Tuple

from .claims import FederationClaims, MissingRequiredClaim, normalize_claims


DEFAULT_LANGUAGE = "auto"
PARTICIPANT_FLOW = "participant"
ADMIN_FLOW = "admin"

DEFAULT_DEPROVISIONED_GROUP = "Unauthorized Users"

# LimeSurvey 6 native admin-user import/export column layout.
#
# Discovered from LimeSurvey 6's own ``exportUser`` and proven at runtime in
# RFIC-LAB-04: the record imported cleanly via ``userManagement/importUsers`` and
# landed in the live ``lime_users`` table. This is the fuller layout LimeSurvey 6
# actually expects for native user import, versus the documented five-field subset
# that ``render_admin_user_import_csv`` emits.
#
# Scope note: this layout is observed against ``martialblog/limesurvey:6-apache``
# and is LimeSurvey 6.x-specific; older major versions may differ. Two columns
# present in some ``lime_users`` schemas (``participant_panel``, ``created_by``)
# are absent from the runtime-proven layout and are not independently
# source-verified here -- the proven import succeeded without them.
LIMESURVEY_NATIVE_IMPORT_COLUMNS: Tuple[str, ...] = (
    "uid",
    "users_name",
    "password",
    "full_name",
    "parent_id",
    "email",
    "htmleditormode",
    "templateeditormode",
    "questionselectormode",
    "one_time_pw",
    "dateformat",
    "last_login",
    "created",
    "modified",
    "validation_key",
    "validation_key_expiration",
    "last_forgot_email_password",
    "expires",
    "user_status",
    "lang",
)

# Structural (non-identity, non-secret) columns and the proven literal values that
# made the RFIC-LAB-04 import land in the live ``lime_users`` table. This is the
# single source of truth for those defaults.
LIMESURVEY_NATIVE_STRUCTURAL_DEFAULTS: Dict[str, str] = {
    "parent_id": "1",
    "htmleditormode": "default",
    "templateeditormode": "default",
    "questionselectormode": "default",
    "dateformat": "1",
    "user_status": "1",
}

# Columns ALWAYS emitted empty, regardless of any value carried on the dataclass.
# This mechanically holds the connector boundary: no password/hash, no one-time
# password, no validation/reset token material, and no stale lifecycle timestamp.
# ``uid`` is emitted empty as the new-user sentinel.
_LIMESURVEY_NATIVE_FORCED_EMPTY = frozenset(
    {
        "uid",
        "password",
        "one_time_pw",
        "validation_key",
        "validation_key_expiration",
        "last_forgot_email_password",
        "last_login",
        "created",
        "modified",
        "expires",
    }
)


class SurveyResponseDataOutOfScope(ValueError):
    """Raised when a LimeSurvey helper is asked to handle response data."""


@dataclass(frozen=True)
class LimeSurveyAdminClaimConfig:
    """LS-F03 admin claim-attribute mapping (configurable, like the upstream plugin).

    Mirrors the upstream ``authuser_*`` plugin settings: which user-info claim
    carries the local identifier, display name, and email, plus the email
    verification indicator and the dummy email substituted when verification is
    false. This is configuration only -- it never carries a password or token.
    """

    identifier_claim: str = "sub"
    display_name_claim: str = "display_name"
    email_claim: str = "email"
    email_verified_claim: str = "email_verified"
    email_dummy: str = ""


@dataclass(frozen=True)
class LimeSurveyAdminUser:
    """A LimeSurvey admin-user import record.

    Field names intentionally match the LimeSurvey user import/export shape.
    Password remains empty because this repo should not generate, store, or
    transport real administrator passwords.
    """

    users_name: str
    full_name: str
    email: str
    lang: str = DEFAULT_LANGUAGE
    password: str = ""
    uid: Optional[int] = None

    def as_import_record(self) -> Dict[str, object]:
        record: Dict[str, object] = {
            "users_name": self.users_name,
            "full_name": self.full_name,
            "email": self.email,
            "lang": self.lang,
            "password": self.password,
        }
        if self.uid is not None:
            record["uid"] = self.uid
        return record

    def as_native_import_record(self) -> Dict[str, str]:
        """Map this record onto LimeSurvey 6's fuller native import layout.

        Returns a dict keyed by every column in
        :data:`LIMESURVEY_NATIVE_IMPORT_COLUMNS`, all values ``str`` -- unlike
        :meth:`as_import_record`, which returns ``Dict[str, object]`` and omits
        ``uid`` when unset. Identity values come from this record; structural
        columns come from :data:`LIMESURVEY_NATIVE_STRUCTURAL_DEFAULTS`; and every
        column in the forced-empty set is emitted empty regardless of any value on
        this dataclass -- so no password, one-time password, validation/reset
        token, or lifecycle timestamp is ever transported, even if a future caller
        populates those fields.
        """

        identity = {
            "users_name": self.users_name,
            "full_name": self.full_name,
            "email": self.email,
            "lang": self.lang,
        }
        record: Dict[str, str] = {}
        for column in LIMESURVEY_NATIVE_IMPORT_COLUMNS:
            if column in _LIMESURVEY_NATIVE_FORCED_EMPTY:
                record[column] = ""
            elif column in identity:
                record[column] = identity[column]
            else:
                record[column] = LIMESURVEY_NATIVE_STRUCTURAL_DEFAULTS[column]
        return record


@dataclass(frozen=True)
class LimeSurveyAccessPlan:
    """A proof-bounded access plan for a federated LimeSurvey user."""

    user: LimeSurveyAdminUser
    entitlement_groups: Tuple[str, ...]
    intended_flow: str
    permission_notes: Tuple[str, ...]
    response_data_in_scope: bool = False

    def assert_safe(self) -> None:
        if self.response_data_in_scope:
            raise SurveyResponseDataOutOfScope(
                "survey response data is outside this connector helper's scope"
            )


@dataclass(frozen=True)
class LimeSurveyAdminProvisioningPlan:
    """LS-F06 JIT admin-provisioning PLANNING artifact (no mutation, no password).

    Describes whether a just-in-time admin create *would* be proposed for an
    authorized federation identity, and whether the documented global
    survey-create permission would be attached. ``grant_survey_create`` is an
    explicit, default-off planning flag -- it never grants anything; it only
    records intent for an operator to review. No password is generated here;
    ``password`` on the planned record stays empty.
    """

    user: LimeSurveyAdminUser
    would_create: bool
    grant_survey_create: bool
    notes: Tuple[str, ...]


@dataclass(frozen=True)
class LimeSurveyGroupReflectionPlan:
    """LS-F07 group-reflection PLANNING artifact (a plan, not a mutation).

    Derived purely from matched entitlements: which local groups the admin
    user would be added to and which existing local groups they would be
    removed from. Building this object contacts nothing and changes nothing.
    """

    add_to_groups: Tuple[str, ...]
    remove_from_groups: Tuple[str, ...]


@dataclass(frozen=True)
class LimeSurveyDeprovisioningPlan:
    """LS-F08 soft-deprovisioning PLANNING artifact (a plan, not a deletion).

    When current authorization is absent, the upstream plugin does not delete
    the existing local user; it moves them into a configured "Unauthorized
    Users" group. This object records that proposed move for review. It never
    deletes a user and never mutates LimeSurvey.
    """

    move_to_group: str
    remove_from_groups: Tuple[str, ...]
    reason: str


@dataclass(frozen=True)
class LimeSurveyEntitlementMatch:
    """Source-backed LS-F04/LS-F05 entitlement authorization result."""

    required_entitlement: str
    user_entitlement: str
    local_group: str


@dataclass(frozen=True)
class LimeSurveyAuthorizationPlan:
    """Pure entitlement match plan; no LimeSurvey mutation or token handling."""

    matches: Tuple[LimeSurveyEntitlementMatch, ...]
    authorized: bool
    local_groups: Tuple[str, ...]


def build_admin_user(
    user_info: Mapping[str, object],
    *,
    lang: str = DEFAULT_LANGUAGE,
    claim_config: Optional[LimeSurveyAdminClaimConfig] = None,
) -> LimeSurveyAdminUser:
    """Build a LimeSurvey admin-user import record from federation claims.

    When ``claim_config`` is supplied, the admin record honours the LS-F03
    configurable claim set: the identifier, display name, and email are read
    from the configured user-info claims, and the email is substituted with
    ``email_dummy`` when the configured verification claim is falsy (mirroring
    the upstream ``authuser_email_dummy`` behaviour). The password always stays
    empty -- this helper never generates, stores, or transports a password.
    """

    if claim_config is None:
        claims = normalize_claims(user_info)
        if not claims.email:
            raise MissingRequiredClaim("email")
        return LimeSurveyAdminUser(
            users_name=claims.username,
            full_name=_full_name(user_info, claims),
            email=claims.email,
            lang=lang,
        )

    return _build_admin_user_from_config(user_info, claim_config, lang=lang)


def _build_admin_user_from_config(
    user_info: Mapping[str, object],
    claim_config: LimeSurveyAdminClaimConfig,
    *,
    lang: str,
) -> LimeSurveyAdminUser:
    identifier = _string_or_empty(user_info.get(claim_config.identifier_claim)).strip()
    if not identifier:
        raise MissingRequiredClaim(claim_config.identifier_claim)
    users_name = identifier.split("@", 1)[0] if "@" in identifier else identifier

    email = _resolve_config_email(user_info, claim_config)
    if not email:
        raise MissingRequiredClaim(claim_config.email_claim)

    display_name = _string_or_empty(user_info.get(claim_config.display_name_claim)).strip()

    return LimeSurveyAdminUser(
        users_name=users_name,
        full_name=display_name or users_name,
        email=email,
        lang=lang,
    )


def _resolve_config_email(
    user_info: Mapping[str, object],
    claim_config: LimeSurveyAdminClaimConfig,
) -> str:
    verified = bool(user_info.get(claim_config.email_verified_claim))
    if not verified:
        return claim_config.email_dummy.strip()
    return _string_or_empty(user_info.get(claim_config.email_claim)).strip()


def build_access_plan(
    user_info: Mapping[str, object],
    *,
    intended_flow: str = ADMIN_FLOW,
    lang: str = DEFAULT_LANGUAGE,
    response_data_in_scope: bool = False,
) -> LimeSurveyAccessPlan:
    """Build a conservative LimeSurvey identity/access plan."""

    plan = LimeSurveyAccessPlan(
        user=build_admin_user(user_info, lang=lang),
        entitlement_groups=tuple(
            sorted(entitlement.raw for entitlement in normalize_claims(user_info).entitlements)
        ),
        intended_flow=intended_flow,
        permission_notes=_permission_notes(intended_flow),
        response_data_in_scope=response_data_in_scope,
    )
    plan.assert_safe()
    return plan


def match_required_entitlements(
    user_entitlements: Iterable[str],
    required_entitlements: Iterable[str],
) -> LimeSurveyAuthorizationPlan:
    """Match entitlements using the upstream AuthHelmholtzAAI rule.

    The upstream plugin strips the ``#authority`` suffix from user entitlements,
    intersects that set with configured ``required_entitlements``, and derives
    local LimeSurvey group names from the matched required entitlement after the
    ``:group:`` marker.
    """

    user_by_without_authority = {
        _strip_authority(entitlement): entitlement
        for entitlement in user_entitlements
    }
    matches = []
    for required in required_entitlements:
        if required in user_by_without_authority:
            matches.append(
                LimeSurveyEntitlementMatch(
                    required_entitlement=required,
                    user_entitlement=user_by_without_authority[required],
                    local_group=derive_local_group(required),
                )
            )

    local_groups = tuple(sorted({match.local_group for match in matches}))
    ordered_matches = tuple(sorted(matches, key=lambda match: (match.local_group, match.required_entitlement)))
    return LimeSurveyAuthorizationPlan(
        matches=ordered_matches,
        authorized=bool(ordered_matches),
        local_groups=local_groups,
    )


def derive_local_group(required_entitlement: str) -> str:
    """Derive the local LimeSurvey group name from a required entitlement."""

    marker = ":group:"
    if marker not in required_entitlement:
        return required_entitlement
    return required_entitlement.split(marker, 1)[1]


def plan_admin_provisioning(
    user_info: Mapping[str, object],
    authorization: LimeSurveyAuthorizationPlan,
    *,
    lang: str = DEFAULT_LANGUAGE,
    claim_config: Optional[LimeSurveyAdminClaimConfig] = None,
    grant_survey_create: bool = False,
) -> LimeSurveyAdminProvisioningPlan:
    """Plan a LS-F06 JIT admin create -- PLANNING ONLY, no mutation, no password.

    A create is proposed only when ``authorization.authorized`` is true (the
    upstream plugin gates auto-create behind a successful entitlement match).
    ``grant_survey_create`` is an explicit, default-off documented planning flag
    that records whether the global survey-create permission would be attached;
    it grants nothing. No password is generated -- the planned record's password
    stays empty.
    """

    user = build_admin_user(user_info, lang=lang, claim_config=claim_config)
    would_create = authorization.authorized
    notes_list = []
    if would_create:
        notes_list.append(
            "JIT create would be proposed because entitlement authorization matched."
        )
    else:
        notes_list.append(
            "No JIT create proposed: federation identity is not authorized."
        )
    if grant_survey_create:
        notes_list.append(
            "Global survey-create permission would be attached (planning flag is ON)."
        )
    else:
        notes_list.append(
            "Global survey-create permission would NOT be attached (default-off planning flag)."
        )
    notes_list.append("This is a planning artifact only; no LimeSurvey user is created.")

    return LimeSurveyAdminProvisioningPlan(
        user=user,
        would_create=would_create,
        grant_survey_create=bool(grant_survey_create) and would_create,
        notes=tuple(notes_list),
    )


def plan_group_reflection(
    authorization: LimeSurveyAuthorizationPlan,
    existing_local_groups: Iterable[str] = (),
) -> LimeSurveyGroupReflectionPlan:
    """Plan LS-F07 group reflection from matched entitlements -- a plan, not a mutation.

    Mirrors the upstream ``reflectUserInGroups`` shape: the admin user would be
    added to every local group derived from a matched entitlement, and removed
    from any currently-held local group that is not in the matched set. Building
    this object changes nothing.
    """

    matched = authorization.local_groups
    matched_set = set(matched)
    existing = tuple(existing_local_groups)

    add_to = tuple(group for group in matched if group not in existing)
    remove_from = tuple(sorted({group for group in existing if group not in matched_set}))
    return LimeSurveyGroupReflectionPlan(
        add_to_groups=add_to,
        remove_from_groups=remove_from,
    )


def plan_soft_deprovisioning(
    existing_local_groups: Iterable[str] = (),
    *,
    deprovisioned_group: str = DEFAULT_DEPROVISIONED_GROUP,
    reason: str = "authorization absent",
) -> LimeSurveyDeprovisioningPlan:
    """Plan LS-F08 soft deprovisioning -- a plan, not a deletion.

    When authorization is absent, propose moving the existing admin user into a
    configured "Unauthorized Users" group rather than deleting them. The user is
    removed from every other local group except the deprovisioned group itself.
    This never deletes a user and never mutates LimeSurvey.
    """

    target = deprovisioned_group.strip() or DEFAULT_DEPROVISIONED_GROUP
    remove_from = tuple(
        sorted({group for group in existing_local_groups if group != target})
    )
    return LimeSurveyDeprovisioningPlan(
        move_to_group=target,
        remove_from_groups=remove_from,
        reason=reason,
    )


def render_admin_user_import_json(users: Sequence[LimeSurveyAdminUser]) -> str:
    """Render LimeSurvey admin-user import JSON."""

    return json.dumps([user.as_import_record() for user in users], indent=2, sort_keys=True) + "\n"


def render_admin_user_import_csv(users: Sequence[LimeSurveyAdminUser]) -> str:
    """Render LimeSurvey admin-user import CSV with the documented columns."""

    fieldnames = ["uid", "users_name", "full_name", "email", "lang", "password"]
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, delimiter=";")
    writer.writeheader()
    for user in users:
        record = user.as_import_record()
        writer.writerow({field: record.get(field, "") for field in fieldnames})
    return buffer.getvalue()


def render_admin_user_import_csv_native(users: Sequence[LimeSurveyAdminUser]) -> str:
    """Render admin-user import CSV in LimeSurvey 6's fuller native column layout.

    Emits the full :data:`LIMESURVEY_NATIVE_IMPORT_COLUMNS` header and one row per
    user, mapping each record through
    :meth:`LimeSurveyAdminUser.as_native_import_record`. Unlike
    :func:`render_admin_user_import_csv` (the documented five-field subset, kept
    unchanged for backward compatibility), this matches the layout LimeSurvey 6
    actually expects for native user import (proven in RFIC-LAB-04).

    Uses ``csv.writer`` so every field is RFC 4180-quoted/escaped as needed:
    federation-claim-derived values (``full_name`` / ``users_name`` / ``email``)
    that contain the delimiter, a quote, or a newline cannot corrupt the row shape
    or bleed into an adjacent column. No password, token, cookie, survey-response,
    or RemoteControl material is emitted -- the secret and lifecycle columns are
    forced empty by ``as_native_import_record``.
    """

    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(LIMESURVEY_NATIVE_IMPORT_COLUMNS)
    for user in users:
        record = user.as_native_import_record()
        writer.writerow([record[column] for column in LIMESURVEY_NATIVE_IMPORT_COLUMNS])
    return buffer.getvalue()


def assert_no_survey_response_fields(fields: Iterable[str]) -> None:
    """Reject field sets that look like survey-response extraction scope."""

    forbidden = {"answer", "response", "responses", "token", "completed", "submitdate"}
    normalized = {field.strip().lower() for field in fields}
    overlap = sorted(normalized & forbidden)
    if overlap:
        raise SurveyResponseDataOutOfScope(
            "survey response fields are outside this connector helper's scope: "
            + ", ".join(overlap)
        )


def _strip_authority(entitlement: str) -> str:
    return entitlement.split("#", 1)[0]


def _full_name(user_info: Mapping[str, object], claims: FederationClaims) -> str:
    explicit_name = _string_or_empty(user_info.get("name"))
    if explicit_name:
        return explicit_name

    parts = [
        _string_or_empty(user_info.get("given_name")),
        _string_or_empty(user_info.get("family_name")),
    ]
    full_name = " ".join(part for part in parts if part).strip()
    return full_name or claims.username


def _string_or_empty(value: object) -> str:
    return value if isinstance(value, str) else ""


def _permission_notes(intended_flow: str) -> Tuple[str, ...]:
    if intended_flow == PARTICIPANT_FLOW:
        return (
            "Participant-facing survey flows are separate from administrator identity mapping.",
            "Do not infer survey-response access from federation login.",
        )
    if intended_flow == ADMIN_FLOW:
        return (
            "Map federation identity to a LimeSurvey administrator account before assigning permissions.",
            "Assign global or survey-specific permissions inside LimeSurvey according to local policy.",
            "Avoid Superadministrator unless there is a documented operational requirement.",
        )
    return (
        f"Unknown LimeSurvey flow '{intended_flow}' must be reviewed before use.",
    )
