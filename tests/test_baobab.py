# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import pytest

from research_federation_iam.baobab import (
    BAOBAB_HIDDEN_OR_BASE_ROLES,
    BAOBAB_PRIVILEGED_ROLES,
    BAOBAB_ROLES,
    BaobabDataOutOfScope,
    BaobabRoleRule,
    BaobabUnsupportedRole,
    assert_no_baobab_data_fields,
    build_baobab_access_plan,
)


USER_INFO = {
    "sub": "subject-123@login.helmholtz.de",
    "preferred_username": "alice@login.helmholtz.de",
    "email": "alice@example.org",
    "eduperson_entitlement": [
        "urn:geant:helmholtz.de:group:hifis:lims:baobab:analyst#login.helmholtz.de",
        "urn:geant:helmholtz.de:group:hifis:lims:baobab:client:client-42#login.helmholtz.de",
        "urn:geant:helmholtz.de:group:hifis:lims:baobab:labmanager#login.helmholtz.de",
    ],
}


def test_baobab_role_constants_separate_lab_and_privileged_roles() -> None:
    assert "Analyst" in BAOBAB_ROLES
    assert "EMS" in BAOBAB_ROLES
    assert "LabManager" in BAOBAB_PRIVILEGED_ROLES
    assert "Manager" in BAOBAB_PRIVILEGED_ROLES
    assert "Owner" in BAOBAB_HIDDEN_OR_BASE_ROLES
    assert not (set(BAOBAB_ROLES) & set(BAOBAB_PRIVILEGED_ROLES))


def test_build_baobab_access_plan_matches_lab_roles_and_client_scope() -> None:
    plan = build_baobab_access_plan(
        USER_INFO,
        [
            BaobabRoleRule(
                rule_id="analyst",
                required_entitlement_group="hifis:lims:baobab:analyst",
                role="Analyst",
            ),
            BaobabRoleRule(
                rule_id="client-scope",
                required_entitlement_group="hifis:lims:baobab:client:client-42",
                role="Client",
                client_uid="client-42",
            ),
        ],
    )

    assert plan.username == "alice"
    assert plan.subject_key == "subject-123@login.helmholtz.de"
    assert plan.matched_roles == ("Analyst", "Client")
    assert plan.client_uids == ("client-42",)
    assert {match.rule_id for match in plan.matches} == {"analyst", "client-scope"}
    assert any("per-workflow-state permission" in note for note in plan.review_notes)
    assert any("client container linkage" in note for note in plan.review_notes)
    assert any("Manage Shipments" in note for note in plan.review_notes)


def test_build_baobab_access_plan_skips_privileged_roles_by_default() -> None:
    plan = build_baobab_access_plan(
        USER_INFO,
        [
            BaobabRoleRule(
                rule_id="labmanager",
                required_entitlement_group="hifis:lims:baobab:labmanager",
                role="LabManager",
            )
        ],
    )

    assert plan.matched_roles == ()
    assert any("Privileged role rules were skipped" in note for note in plan.review_notes)


def test_build_baobab_access_plan_allows_privileged_only_when_explicit() -> None:
    plan = build_baobab_access_plan(
        USER_INFO,
        [
            BaobabRoleRule(
                rule_id="labmanager",
                required_entitlement_group="hifis:lims:baobab:labmanager",
                role="LabManager",
                allow_privileged=True,
            )
        ],
    )

    assert plan.matched_roles == ("LabManager",)


def test_build_baobab_access_plan_rejects_unsupported_roles() -> None:
    with pytest.raises(BaobabUnsupportedRole):
        build_baobab_access_plan(
            USER_INFO,
            [
                BaobabRoleRule(
                    rule_id="bad",
                    required_entitlement_group="hifis:lims:baobab:any",
                    role="SuperUser",
                )
            ],
        )


def test_lab_data_scope_is_rejected_by_flag_and_field_guard() -> None:
    with pytest.raises(BaobabDataOutOfScope):
        build_baobab_access_plan(USER_INFO, [], lab_data_in_scope=True)

    with pytest.raises(BaobabDataOutOfScope):
        assert_no_baobab_data_fields(["username", "SubjectID", "Barcode"])


def test_non_lab_identity_fields_are_allowed() -> None:
    assert_no_baobab_data_fields(["username", "email", "role", "client_uid"])
