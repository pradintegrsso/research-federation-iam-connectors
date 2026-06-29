# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import json

import pytest

from research_federation_iam.limesurvey import (
    ADMIN_FLOW,
    DEFAULT_DEPROVISIONED_GROUP,
    PARTICIPANT_FLOW,
    LimeSurveyAdminClaimConfig,
    SurveyResponseDataOutOfScope,
    assert_no_survey_response_fields,
    build_access_plan,
    build_admin_user,
    derive_local_group,
    match_required_entitlements,
    plan_admin_provisioning,
    plan_group_reflection,
    plan_soft_deprovisioning,
    render_admin_user_import_csv,
    render_admin_user_import_json,
)
from research_federation_iam.claims import MissingRequiredClaim


USER_INFO = {
    "sub": "subject-123@login.helmholtz.de",
    "preferred_username": "alice@login.helmholtz.de",
    "email": "alice@example.org",
    "given_name": "Alice",
    "family_name": "Researcher",
    "eduperson_entitlement": [
        "urn:geant:helmholtz.de:group:hifis:surveys:role=owner#login.helmholtz.de",
        "urn:geant:helmholtz.de:group:hifis:project-x:role=member#login.helmholtz.de",
    ],
}


def test_build_admin_user_maps_federation_claims_to_limesurvey_import_shape() -> None:
    user = build_admin_user(USER_INFO)

    assert user.as_import_record() == {
        "users_name": "alice",
        "full_name": "Alice Researcher",
        "email": "alice@example.org",
        "lang": "auto",
        "password": "",
    }


def test_build_admin_user_can_use_explicit_name_and_language() -> None:
    user = build_admin_user({**USER_INFO, "name": "Dr Alice Example"}, lang="en")

    assert user.full_name == "Dr Alice Example"
    assert user.lang == "en"


def test_access_plan_keeps_permissions_as_notes_not_grants() -> None:
    plan = build_access_plan(USER_INFO, intended_flow=ADMIN_FLOW)

    assert plan.user.users_name == "alice"
    assert len(plan.entitlement_groups) == 2
    assert any("Avoid Superadministrator" in note for note in plan.permission_notes)
    assert plan.response_data_in_scope is False


def test_participant_flow_is_separated_from_admin_mapping() -> None:
    plan = build_access_plan(USER_INFO, intended_flow=PARTICIPANT_FLOW)

    assert any("Participant-facing survey flows are separate" in note for note in plan.permission_notes)
    assert any("Do not infer survey-response access" in note for note in plan.permission_notes)


def test_response_data_scope_is_rejected() -> None:
    with pytest.raises(SurveyResponseDataOutOfScope):
        build_access_plan(USER_INFO, response_data_in_scope=True)


def test_response_fields_are_rejected() -> None:
    with pytest.raises(SurveyResponseDataOutOfScope):
        assert_no_survey_response_fields(["users_name", "completed"])


def test_render_admin_user_import_json() -> None:
    user = build_admin_user(USER_INFO)

    rendered = render_admin_user_import_json([user])

    assert json.loads(rendered) == [user.as_import_record()]


def test_render_admin_user_import_csv() -> None:
    user = build_admin_user(USER_INFO)

    rendered = render_admin_user_import_csv([user])

    assert rendered.splitlines()[0] == "uid;users_name;full_name;email;lang;password"
    assert "alice;Alice Researcher;alice@example.org;auto;" in rendered


def test_match_required_entitlements_strips_authority_like_upstream_plugin() -> None:
    required = [
        "urn:geant:helmholtz.de:group:hifis:surveys:role=owner",
        "urn:geant:helmholtz.de:group:hifis:other:role=member",
    ]

    plan = match_required_entitlements(USER_INFO["eduperson_entitlement"], required)

    assert plan.authorized is True
    assert plan.local_groups == ("hifis:surveys:role=owner",)
    assert plan.matches[0].required_entitlement == required[0]
    assert plan.matches[0].user_entitlement == (
        "urn:geant:helmholtz.de:group:hifis:surveys:role=owner#login.helmholtz.de"
    )


def test_match_required_entitlements_requires_any_intersection() -> None:
    plan = match_required_entitlements(
        USER_INFO["eduperson_entitlement"],
        ["urn:geant:helmholtz.de:group:hifis:missing:role=owner"],
    )

    assert plan.authorized is False
    assert plan.matches == ()
    assert plan.local_groups == ()


def test_derive_local_group_matches_authhelmholtzaai_group_rule() -> None:
    assert (
        derive_local_group("urn:geant:helmholtz.de:group:DKFZ_LimeSurvey_Dev1")
        == "DKFZ_LimeSurvey_Dev1"
    )


# --- LS-F03: configurable admin claim mapping -------------------------------


def test_build_admin_user_with_claim_config_reads_configured_claims() -> None:
    config = LimeSurveyAdminClaimConfig(
        identifier_claim="voperson_id",
        display_name_claim="display_name",
        email_claim="mail",
        email_verified_claim="mail_verified",
    )
    user_info = {
        "voperson_id": "bob@login.helmholtz.de",
        "display_name": "Bob Operator",
        "mail": "bob@example.org",
        "mail_verified": True,
    }

    user = build_admin_user(user_info, claim_config=config)

    assert user.users_name == "bob"
    assert user.full_name == "Bob Operator"
    assert user.email == "bob@example.org"
    assert user.password == ""


def test_build_admin_user_with_claim_config_substitutes_dummy_email_when_unverified() -> None:
    config = LimeSurveyAdminClaimConfig(
        identifier_claim="sub",
        email_verified_claim="email_verified",
        email_dummy="no-reply@dkfz.de",
    )
    user_info = {
        "sub": "carol",
        "display_name": "Carol",
        "email": "carol@example.org",
        "email_verified": False,
    }

    user = build_admin_user(user_info, claim_config=config)

    assert user.email == "no-reply@dkfz.de"
    assert user.password == ""


def test_build_admin_user_with_claim_config_requires_identifier_claim() -> None:
    config = LimeSurveyAdminClaimConfig(identifier_claim="sub")

    with pytest.raises(MissingRequiredClaim):
        build_admin_user({"display_name": "No Subject"}, claim_config=config)


# --- LS-F06: JIT admin provisioning planning (no mutation, no password) -----


def test_plan_admin_provisioning_proposes_create_when_authorized() -> None:
    authorization = match_required_entitlements(
        USER_INFO["eduperson_entitlement"],
        ["urn:geant:helmholtz.de:group:hifis:surveys:role=owner"],
    )

    plan = plan_admin_provisioning(USER_INFO, authorization)

    assert plan.would_create is True
    assert plan.grant_survey_create is False
    assert plan.user.password == ""
    assert any("JIT create would be proposed" in note for note in plan.notes)


def test_plan_admin_provisioning_does_not_propose_create_when_unauthorized() -> None:
    authorization = match_required_entitlements(
        USER_INFO["eduperson_entitlement"],
        ["urn:geant:helmholtz.de:group:hifis:missing:role=owner"],
    )

    plan = plan_admin_provisioning(USER_INFO, authorization)

    assert plan.would_create is False
    assert plan.grant_survey_create is False
    assert any("not authorized" in note for note in plan.notes)


def test_plan_admin_provisioning_survey_create_flag_is_default_off_and_gated() -> None:
    authorized = match_required_entitlements(
        USER_INFO["eduperson_entitlement"],
        ["urn:geant:helmholtz.de:group:hifis:surveys:role=owner"],
    )
    unauthorized = match_required_entitlements(
        USER_INFO["eduperson_entitlement"],
        ["urn:geant:helmholtz.de:group:hifis:missing:role=owner"],
    )

    on_authorized = plan_admin_provisioning(USER_INFO, authorized, grant_survey_create=True)
    on_unauthorized = plan_admin_provisioning(USER_INFO, unauthorized, grant_survey_create=True)

    assert on_authorized.grant_survey_create is True
    # The permission flag never engages when no create would happen.
    assert on_unauthorized.grant_survey_create is False


# --- LS-F07: group reflection planning (plan, not mutation) -----------------


def test_plan_group_reflection_adds_matched_and_removes_unmatched_groups() -> None:
    authorization = match_required_entitlements(
        USER_INFO["eduperson_entitlement"],
        ["urn:geant:helmholtz.de:group:hifis:surveys:role=owner"],
    )

    plan = plan_group_reflection(
        authorization,
        existing_local_groups=["hifis:surveys:role=owner", "stale_group"],
    )

    # Already-held matched group is not re-added.
    assert plan.add_to_groups == ()
    assert plan.remove_from_groups == ("stale_group",)


def test_plan_group_reflection_adds_new_matched_group() -> None:
    authorization = match_required_entitlements(
        USER_INFO["eduperson_entitlement"],
        ["urn:geant:helmholtz.de:group:hifis:surveys:role=owner"],
    )

    plan = plan_group_reflection(authorization, existing_local_groups=[])

    assert plan.add_to_groups == ("hifis:surveys:role=owner",)
    assert plan.remove_from_groups == ()


# --- LS-F08: soft deprovisioning planning (plan, not deletion) --------------


def test_plan_soft_deprovisioning_moves_to_unauthorized_group_by_default() -> None:
    plan = plan_soft_deprovisioning(
        existing_local_groups=["hifis:surveys:role=owner", "other_group"],
    )

    assert plan.move_to_group == DEFAULT_DEPROVISIONED_GROUP
    assert plan.remove_from_groups == ("hifis:surveys:role=owner", "other_group")


def test_plan_soft_deprovisioning_does_not_remove_the_target_group() -> None:
    plan = plan_soft_deprovisioning(
        existing_local_groups=["Unauthorized Users", "stale"],
        deprovisioned_group="Unauthorized Users",
    )

    assert plan.move_to_group == "Unauthorized Users"
    assert plan.remove_from_groups == ("stale",)


# --- Survey-response boundary holds for the new admin/group planners --------


def test_new_planners_never_expose_survey_response_fields() -> None:
    authorization = match_required_entitlements(
        USER_INFO["eduperson_entitlement"],
        ["urn:geant:helmholtz.de:group:hifis:surveys:role=owner"],
    )
    provisioning = plan_admin_provisioning(USER_INFO, authorization)
    reflection = plan_group_reflection(authorization, existing_local_groups=["stale"])
    deprovisioning = plan_soft_deprovisioning(existing_local_groups=["stale"])

    surface = {
        provisioning.user.users_name,
        provisioning.user.full_name,
        provisioning.user.email,
        *provisioning.notes,
        *reflection.add_to_groups,
        *reflection.remove_from_groups,
        deprovisioning.move_to_group,
        deprovisioning.reason,
        *deprovisioning.remove_from_groups,
    }

    forbidden = {"answer", "response", "responses", "token", "completed", "submitdate"}
    for value in surface:
        assert value.lower() not in forbidden
    # None of the planning records carry a survey-response field name.
    assert_no_survey_response_fields(reflection.add_to_groups)
    assert_no_survey_response_fields(reflection.remove_from_groups)
    assert_no_survey_response_fields(deprovisioning.remove_from_groups)


def test_admin_group_planners_reject_survey_response_field_names() -> None:
    # A group plan whose membership names smuggle response-scope fields must be
    # rejected by the boundary guard.
    for forbidden_field in ["response", "submitdate", "token", "completed"]:
        with pytest.raises(SurveyResponseDataOutOfScope):
            assert_no_survey_response_fields(["hifis:surveys:role=owner", forbidden_field])
