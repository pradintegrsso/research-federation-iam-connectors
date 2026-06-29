# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import pytest

from research_federation_iam.senaite import (
    SENAITE_HIDDEN_OR_BASE_ROLES,
    SENAITE_LAB_ROLES,
    SENAITE_PRIVILEGED_ROLES,
    SenaiteLabDataOutOfScope,
    SenaiteRoleRule,
    SenaiteUnsupportedRole,
    assert_no_lab_data_fields,
    build_senaite_access_plan,
)


USER_INFO = {
    "sub": "subject-123@login.helmholtz.de",
    "preferred_username": "alice@login.helmholtz.de",
    "email": "alice@example.org",
    "eduperson_entitlement": [
        "urn:geant:helmholtz.de:group:hifis:lims:senaite:analyst#login.helmholtz.de",
        "urn:geant:helmholtz.de:group:hifis:lims:senaite:client:client-42#login.helmholtz.de",
        "urn:geant:helmholtz.de:group:hifis:lims:senaite:manager#login.helmholtz.de",
    ],
}


def test_senaite_role_constants_separate_lab_and_privileged_roles() -> None:
    assert "Analyst" in SENAITE_LAB_ROLES
    assert "Verifier" in SENAITE_LAB_ROLES
    assert "Manager" in SENAITE_PRIVILEGED_ROLES
    assert "Site Administrator" in SENAITE_HIDDEN_OR_BASE_ROLES


def test_build_senaite_access_plan_matches_lab_roles_and_client_scope() -> None:
    plan = build_senaite_access_plan(
        USER_INFO,
        [
            SenaiteRoleRule(
                rule_id="analyst",
                required_entitlement_group="hifis:lims:senaite:analyst",
                role="Analyst",
            ),
            SenaiteRoleRule(
                rule_id="client-scope",
                required_entitlement_group="hifis:lims:senaite:client:client-42",
                role="Verifier",
                client_uid="client-42",
            ),
        ],
    )

    assert plan.username == "alice"
    assert plan.subject_key == "subject-123@login.helmholtz.de"
    assert plan.matched_roles == ("Analyst", "Verifier")
    assert plan.client_uids == ("client-42",)
    assert {match.rule_id for match in plan.matches} == {"analyst", "client-scope"}
    assert any("local roles" in note for note in plan.review_notes)
    assert any("client/contact link" in note for note in plan.review_notes)


def test_build_senaite_access_plan_skips_privileged_roles_by_default() -> None:
    plan = build_senaite_access_plan(
        USER_INFO,
        [
            SenaiteRoleRule(
                rule_id="manager",
                required_entitlement_group="hifis:lims:senaite:manager",
                role="Manager",
            )
        ],
    )

    assert plan.matched_roles == ()
    assert any("Privileged role rules were skipped" in note for note in plan.review_notes)


def test_build_senaite_access_plan_allows_privileged_only_when_explicit() -> None:
    plan = build_senaite_access_plan(
        USER_INFO,
        [
            SenaiteRoleRule(
                rule_id="manager",
                required_entitlement_group="hifis:lims:senaite:manager",
                role="Manager",
                allow_privileged=True,
            )
        ],
    )

    assert plan.matched_roles == ("Manager",)


def test_build_senaite_access_plan_rejects_unsupported_roles() -> None:
    with pytest.raises(SenaiteUnsupportedRole):
        build_senaite_access_plan(
            USER_INFO,
            [
                SenaiteRoleRule(
                    rule_id="bad",
                    required_entitlement_group="hifis:lims:senaite:any",
                    role="SuperUser",
                )
            ],
        )


def test_lab_data_scope_is_rejected_by_flag_and_field_guard() -> None:
    with pytest.raises(SenaiteLabDataOutOfScope):
        build_senaite_access_plan(USER_INFO, [], lab_data_in_scope=True)

    with pytest.raises(SenaiteLabDataOutOfScope):
        assert_no_lab_data_fields(["username", "sample-id", "result"])


def test_non_lab_identity_fields_are_allowed() -> None:
    assert_no_lab_data_fields(["username", "email", "role", "client_uid"])
