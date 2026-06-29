# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import pytest

from research_federation_iam.openelis import (
    OPENELIS_ACTION_CONSTANTS,
    OPENELIS_ACTION_TO_FLAG,
    OPENELIS_PERMISSION_FLAGS,
    OPENELIS_PRIVILEGED_ROLES,
    OPENELIS_ROLES,
    OpenElisDataOutOfScope,
    OpenElisPermissionModulePlan,
    OpenElisRoleRule,
    OpenElisUnsupportedActionConstant,
    OpenElisUnsupportedPermissionFlag,
    OpenElisUnsupportedRole,
    assert_no_lab_data_fields,
    build_openelis_access_plan,
    flag_for_action_constant,
    propose_permission_module,
    resolve_action_constants,
)


USER_INFO = {
    "sub": "subject-123@login.helmholtz.de",
    "preferred_username": "alice@login.helmholtz.de",
    "email": "alice@example.org",
    "eduperson_entitlement": [
        "urn:geant:helmholtz.de:group:hifis:lims:openelis:results#login.helmholtz.de",
        "urn:geant:helmholtz.de:group:hifis:lims:openelis:validation:unit-7#login.helmholtz.de",
        "urn:geant:helmholtz.de:group:hifis:lims:openelis:global-administrator#login.helmholtz.de",
    ],
}


def test_openelis_role_constants_separate_functional_and_privileged_roles() -> None:
    assert "Results" in OPENELIS_ROLES
    assert "Validation" in OPENELIS_ROLES
    assert "Global Administrator" in OPENELIS_PRIVILEGED_ROLES
    assert "ROLE_ADMIN" in OPENELIS_PRIVILEGED_ROLES
    assert "User Account Administrator" in OPENELIS_PRIVILEGED_ROLES
    assert not (set(OPENELIS_ROLES) & set(OPENELIS_PRIVILEGED_ROLES))


def test_build_openelis_access_plan_matches_roles_and_lab_unit_scope() -> None:
    plan = build_openelis_access_plan(
        USER_INFO,
        [
            OpenElisRoleRule(
                rule_id="results",
                required_entitlement_group="hifis:lims:openelis:results",
                role="Results",
            ),
            OpenElisRoleRule(
                rule_id="validation-scope",
                required_entitlement_group="hifis:lims:openelis:validation:unit-7",
                role="Validation",
                lab_unit="unit-7",
            ),
        ],
    )

    assert plan.username == "alice"
    assert plan.subject_key == "subject-123@login.helmholtz.de"
    assert plan.matched_roles == ("Results", "Validation")
    assert plan.lab_units == ("unit-7",)
    assert {match.rule_id for match in plan.matches} == {"results", "validation-scope"}
    assert any("system_role_module" in note for note in plan.review_notes)
    assert any("Lab-unit scope" in note for note in plan.review_notes)


def test_build_openelis_access_plan_skips_privileged_roles_by_default() -> None:
    plan = build_openelis_access_plan(
        USER_INFO,
        [
            OpenElisRoleRule(
                rule_id="ga",
                required_entitlement_group="hifis:lims:openelis:global-administrator",
                role="Global Administrator",
            )
        ],
    )

    assert plan.matched_roles == ()
    assert any("Privileged role rules were skipped" in note for note in plan.review_notes)


def test_build_openelis_access_plan_allows_privileged_only_when_explicit() -> None:
    plan = build_openelis_access_plan(
        USER_INFO,
        [
            OpenElisRoleRule(
                rule_id="ga",
                required_entitlement_group="hifis:lims:openelis:global-administrator",
                role="Global Administrator",
                allow_privileged=True,
            )
        ],
    )

    assert plan.matched_roles == ("Global Administrator",)


def test_build_openelis_access_plan_rejects_unsupported_roles() -> None:
    with pytest.raises(OpenElisUnsupportedRole):
        build_openelis_access_plan(
            USER_INFO,
            [
                OpenElisRoleRule(
                    rule_id="bad",
                    required_entitlement_group="hifis:lims:openelis:any",
                    role="SuperUser",
                )
            ],
        )


def test_lab_data_scope_is_rejected_by_flag_and_field_guard() -> None:
    with pytest.raises(OpenElisDataOutOfScope):
        build_openelis_access_plan(USER_INFO, [], lab_data_in_scope=True)

    with pytest.raises(OpenElisDataOutOfScope):
        assert_no_lab_data_fields(["username", "sample", "result"])


def test_non_lab_identity_fields_are_allowed() -> None:
    assert_no_lab_data_fields(["username", "email", "role", "lab_unit"])


# --- OE-F11 / OE-F14 CRUD-flag + action-constant planning layer ---


def test_permission_flag_and_action_vocabulary_constants() -> None:
    assert OPENELIS_PERMISSION_FLAGS == ("hasSelect", "hasAdd", "hasUpdate", "hasDelete")
    assert OPENELIS_ACTION_CONSTANTS == (
        "read",
        "update",
        "edit",
        "create",
        "copy",
        "delete",
        "updateTestComponentTestResult",
    )
    # Every documented action constant maps onto exactly one documented CRUD flag.
    assert set(OPENELIS_ACTION_TO_FLAG) == set(OPENELIS_ACTION_CONSTANTS)
    assert set(OPENELIS_ACTION_TO_FLAG.values()) <= set(OPENELIS_PERMISSION_FLAGS)


def test_propose_permission_module_reports_flags_and_actions() -> None:
    plan = propose_permission_module(
        "Results",
        "ResultEntry",
        has_select=True,
        has_update=True,
    )

    assert plan.role == "Results"
    assert plan.module == "ResultEntry"
    assert plan.proposed_flags() == ("hasSelect", "hasUpdate")
    # read -> hasSelect; update/edit/updateTestComponentTestResult -> hasUpdate.
    assert plan.proposed_actions() == (
        "read",
        "update",
        "edit",
        "updateTestComponentTestResult",
    )


def test_propose_permission_module_with_no_flags_proposes_nothing() -> None:
    plan = propose_permission_module("Reception", "PatientManagement")
    assert plan.proposed_flags() == ()
    assert plan.proposed_actions() == ()


def test_propose_permission_module_rejects_empty_module() -> None:
    with pytest.raises(OpenElisUnsupportedPermissionFlag):
        propose_permission_module("Results", "   ", has_select=True)


def test_resolve_action_constants_maps_flags_to_actions() -> None:
    assert resolve_action_constants(["hasAdd"]) == ("create", "copy")
    assert resolve_action_constants(["hasDelete"]) == ("delete",)
    assert resolve_action_constants(["hasSelect", "hasUpdate"]) == (
        "read",
        "update",
        "edit",
        "updateTestComponentTestResult",
    )
    assert resolve_action_constants([]) == ()


def test_resolve_action_constants_rejects_unknown_flag() -> None:
    with pytest.raises(OpenElisUnsupportedPermissionFlag):
        resolve_action_constants(["hasSelect", "hasExecute"])


def test_flag_for_action_constant_crosswalk_and_rejection() -> None:
    assert flag_for_action_constant("read") == "hasSelect"
    assert flag_for_action_constant("copy") == "hasAdd"
    assert flag_for_action_constant("delete") == "hasDelete"
    assert flag_for_action_constant("updateTestComponentTestResult") == "hasUpdate"
    with pytest.raises(OpenElisUnsupportedActionConstant):
        flag_for_action_constant("approve")


def test_access_plan_attaches_permission_module_proposals_for_matched_role() -> None:
    plan = build_openelis_access_plan(
        USER_INFO,
        [
            OpenElisRoleRule(
                rule_id="results",
                required_entitlement_group="hifis:lims:openelis:results",
                role="Results",
            )
        ],
        permission_module_plans=[
            propose_permission_module(
                "Results",
                "ResultEntry",
                has_select=True,
                has_update=True,
            )
        ],
    )

    assert plan.matched_roles == ("Results",)
    assert len(plan.permission_module_plans) == 1
    attached = plan.permission_module_plans[0]
    assert attached.role == "Results"
    assert attached.proposed_flags() == ("hasSelect", "hasUpdate")
    # The two new boundary notes fire when a CRUD-flag layer is present.
    assert any("not effective permitted-pages" in note for note in plan.review_notes)
    assert any("runtime authorization decision" in note for note in plan.review_notes)


def test_access_plan_rejects_permission_module_plan_for_unmatched_role() -> None:
    # "Validation" role is never matched here, so a CRUD-flag proposal for it
    # is a planning error: a proposal only applies to a role the claims imply.
    with pytest.raises(OpenElisUnsupportedRole):
        build_openelis_access_plan(
            USER_INFO,
            [
                OpenElisRoleRule(
                    rule_id="results",
                    required_entitlement_group="hifis:lims:openelis:results",
                    role="Results",
                )
            ],
            permission_module_plans=[
                propose_permission_module("Validation", "ResultValidation", has_update=True)
            ],
        )


def test_access_plan_skips_crud_proposal_for_skipped_privileged_role() -> None:
    # A privileged role is skipped by default, so it is not a matched role and a
    # CRUD-flag proposal against it must be rejected -- privileged stays gated.
    with pytest.raises(OpenElisUnsupportedRole):
        build_openelis_access_plan(
            USER_INFO,
            [
                OpenElisRoleRule(
                    rule_id="ga",
                    required_entitlement_group="hifis:lims:openelis:global-administrator",
                    role="Global Administrator",
                )
            ],
            permission_module_plans=[
                propose_permission_module(
                    "Global Administrator",
                    "Administration",
                    has_select=True,
                    has_add=True,
                    has_update=True,
                    has_delete=True,
                )
            ],
        )


def test_access_plan_without_crud_layer_omits_crud_notes() -> None:
    plan = build_openelis_access_plan(
        USER_INFO,
        [
            OpenElisRoleRule(
                rule_id="results",
                required_entitlement_group="hifis:lims:openelis:results",
                role="Results",
            )
        ],
    )

    assert plan.permission_module_plans == ()
    assert not any("not effective permitted-pages" in note for note in plan.review_notes)


def test_crud_layer_still_rejects_lab_data_scope() -> None:
    with pytest.raises(OpenElisDataOutOfScope):
        build_openelis_access_plan(
            USER_INFO,
            [],
            lab_data_in_scope=True,
            permission_module_plans=[
                propose_permission_module("Results", "ResultEntry", has_select=True)
            ],
        )


def test_permission_module_plan_is_frozen() -> None:
    plan = OpenElisPermissionModulePlan(role="Results", module="ResultEntry", has_select=True)
    with pytest.raises(Exception):
        plan.has_select = False  # type: ignore[misc]
