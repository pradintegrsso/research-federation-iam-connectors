# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import pytest

from research_federation_iam.claims import normalize_claims
from research_federation_iam.endnote import (
    EndNoteEligibilityRule,
    EndNoteProvisioningOutOfScope,
    center_entitlement_groups,
    evaluate_eligibility,
)


USER_INFO = {
    "sub": "subject-123@login.helmholtz.de",
    "preferred_username": "alice@login.helmholtz.de",
    "email": "alice@example.org",
    "eduperson_scoped_affiliation": ["employee@login.helmholtz.de"],
    "eduperson_entitlement": [
        "urn:geant:helmholtz.de:group:DKFZ#login.helmholtz.de",
        "urn:geant:helmholtz.de:group:hifis:endnote:role=eligible#login.helmholtz.de",
    ],
}


def test_evaluate_eligibility_matches_affiliation_rule() -> None:
    decision = evaluate_eligibility(
        USER_INFO,
        [
            EndNoteEligibilityRule(
                rule_id="employee-affiliation",
                required_affiliations=("employee@login.helmholtz.de",),
            )
        ],
    )

    assert decision.eligible is True
    assert decision.matched_rules == ("employee-affiliation",)
    assert decision.matched_affiliations == ("employee@login.helmholtz.de",)
    assert any("license allocation remains a separate process" in note for note in decision.notes)


def test_evaluate_eligibility_matches_entitlement_group_rule() -> None:
    decision = evaluate_eligibility(
        USER_INFO,
        [
            EndNoteEligibilityRule(
                rule_id="center-group",
                required_entitlement_groups=("DKFZ",),
            )
        ],
    )

    assert decision.eligible is True
    assert decision.matched_entitlement_groups == ("DKFZ",)


def test_evaluate_eligibility_can_require_affiliation_and_group() -> None:
    decision = evaluate_eligibility(
        USER_INFO,
        [
            EndNoteEligibilityRule(
                rule_id="employee-and-center",
                required_affiliations=("employee@login.helmholtz.de",),
                required_entitlement_groups=("DKFZ",),
                allow_if_any=False,
            )
        ],
    )

    assert decision.eligible is True
    assert decision.matched_rules == ("employee-and-center",)


def test_evaluate_eligibility_returns_review_note_when_unmatched() -> None:
    decision = evaluate_eligibility(
        USER_INFO,
        [
            EndNoteEligibilityRule(
                rule_id="missing",
                required_affiliations=("student@login.helmholtz.de",),
            )
        ],
    )

    assert decision.eligible is False
    assert decision.matched_rules == ()
    assert any("local review may still apply" in note for note in decision.notes)


def test_center_entitlement_groups_extracts_center_only_groups() -> None:
    claims = normalize_claims(USER_INFO)

    assert center_entitlement_groups(claims.entitlements) == ("DKFZ",)


def test_provisioning_scope_is_rejected() -> None:
    with pytest.raises(EndNoteProvisioningOutOfScope):
        evaluate_eligibility(
            USER_INFO,
            [
                EndNoteEligibilityRule(
                    rule_id="employee-affiliation",
                    required_affiliations=("employee@login.helmholtz.de",),
                )
            ],
            provisioning_in_scope=True,
        )
