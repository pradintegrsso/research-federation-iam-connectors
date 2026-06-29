# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import pytest

from research_federation_iam.iskylims import (
    ISKYLIMS_PRIVILEGED_ROLES,
    ISKYLIMS_ROLES,
    IskyLimsDataOutOfScope,
    IskyLimsRoleRule,
    IskyLimsUnsupportedRole,
    assert_no_lab_data_fields,
    build_iskylims_access_plan,
)


USER_INFO = {
    "sub": "subject-123@login.helmholtz.de",
    "preferred_username": "alice@login.helmholtz.de",
    "email": "alice@example.org",
    "eduperson_entitlement": [
        "urn:geant:helmholtz.de:group:hifis:lims:iskylims:wetlabmanager#login.helmholtz.de",
        "urn:geant:helmholtz.de:group:hifis:lims:iskylims:servicemanager#login.helmholtz.de",
    ],
}


def test_iskylims_role_constants_separate_known_and_privileged_roles() -> None:
    assert "WetlabManager" in ISKYLIMS_ROLES
    assert "ServiceManager" in ISKYLIMS_ROLES
    assert "WetlabManager" in ISKYLIMS_PRIVILEGED_ROLES
    assert "ServiceManager" in ISKYLIMS_PRIVILEGED_ROLES


def test_build_iskylims_access_plan_allows_privileged_when_explicit() -> None:
    plan = build_iskylims_access_plan(
        USER_INFO,
        [
            IskyLimsRoleRule(
                rule_id="wetlab",
                required_entitlement_group="hifis:lims:iskylims:wetlabmanager",
                role="WetlabManager",
                center="ISCIII",
                allow_privileged=True,
            ),
            IskyLimsRoleRule(
                rule_id="service",
                required_entitlement_group="hifis:lims:iskylims:servicemanager",
                role="ServiceManager",
                allow_privileged=True,
            ),
        ],
    )

    assert plan.username == "alice"
    assert plan.subject_key == "subject-123@login.helmholtz.de"
    assert plan.matched_roles == ("ServiceManager", "WetlabManager")
    assert plan.centers == ("ISCIII",)
    assert {match.rule_id for match in plan.matches} == {"wetlab", "service"}
    assert any("group membership" in note for note in plan.review_notes)
    assert any("Center scope" in note for note in plan.review_notes)


def test_build_iskylims_access_plan_skips_privileged_roles_by_default() -> None:
    plan = build_iskylims_access_plan(
        USER_INFO,
        [
            IskyLimsRoleRule(
                rule_id="wetlab",
                required_entitlement_group="hifis:lims:iskylims:wetlabmanager",
                role="WetlabManager",
            )
        ],
    )

    assert plan.matched_roles == ()
    assert any("Privileged role rules were skipped" in note for note in plan.review_notes)


def test_build_iskylims_access_plan_rejects_unsupported_roles() -> None:
    with pytest.raises(IskyLimsUnsupportedRole):
        build_iskylims_access_plan(
            USER_INFO,
            [
                IskyLimsRoleRule(
                    rule_id="bad",
                    required_entitlement_group="hifis:lims:iskylims:any",
                    role="SuperUser",
                )
            ],
        )


def test_lab_data_scope_is_rejected_by_flag_and_field_guard() -> None:
    with pytest.raises(IskyLimsDataOutOfScope):
        build_iskylims_access_plan(USER_INFO, [], lab_data_in_scope=True)

    with pytest.raises(IskyLimsDataOutOfScope):
        assert_no_lab_data_fields(["username", "sample_name", "patient_code"])


def test_non_lab_identity_fields_are_allowed() -> None:
    assert_no_lab_data_fields(["username", "email", "role", "center"])
