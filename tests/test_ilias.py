# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import pytest

from research_federation_iam.ilias import (
    IliasUnsupportedAutomation,
    build_access_plan,
    build_user_profile,
)


USER_INFO = {
    "sub": "subject-123@login.helmholtz.de",
    "preferred_username": "alice@login.helmholtz.de",
    "email": "alice@example.org",
    "given_name": "Alice",
    "family_name": "Researcher",
    "eduperson_entitlement": [
        "urn:geant:helmholtz.de:group:hifis:teaching:role=tutor#login.helmholtz.de",
        "urn:geant:helmholtz.de:group:hifis:course-42:role=member#login.helmholtz.de",
    ],
}


def test_build_user_profile_maps_limited_profile_fields() -> None:
    profile = build_user_profile(USER_INFO)

    assert profile.as_profile_record() == {
        "login": "alice",
        "firstname": "Alice",
        "lastname": "Researcher",
        "email": "alice@example.org",
        "external_account": "subject-123@login.helmholtz.de",
        "auth_mode": "oidc",
    }


def test_build_user_profile_splits_name_when_given_family_absent() -> None:
    profile = build_user_profile(
        {
            "sub": "subject-123",
            "email": "alice@example.org",
            "name": "Alice Example Researcher",
        }
    )

    assert profile.firstname == "Alice Example"
    assert profile.lastname == "Researcher"


def test_access_plan_maps_entitlements_to_managed_group_names() -> None:
    plan = build_access_plan(USER_INFO)

    assert plan.entitlement_groups == (
        "ilias-hifis-course-42_member",
        "ilias-hifis-teaching_tutor",
    )


def test_oidc_access_plan_does_not_infer_membership_from_login() -> None:
    plan = build_access_plan(USER_INFO)

    assert any("Do not infer course or group membership" in note for note in plan.role_notes)
    assert plan.course_membership_automation is False


def test_ldap_access_plan_uses_different_notes() -> None:
    plan = build_access_plan(USER_INFO, auth_mode="ldap")

    assert any("LDAP may support richer profile" in note for note in plan.role_notes)


def test_course_membership_automation_is_rejected() -> None:
    with pytest.raises(IliasUnsupportedAutomation):
        build_access_plan(USER_INFO, course_membership_automation=True)


def test_unknown_auth_mode_is_review_only() -> None:
    plan = build_access_plan(USER_INFO, auth_mode="saml")

    assert plan.role_notes == ("Authentication mode 'saml' requires local review before role mapping.",)
