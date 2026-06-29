# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import pytest

from research_federation_iam.efecte import (
    AGENT_PROFILE,
    INTEGRATION_USER_PROFILE,
    EfecteTicketContentOutOfScope,
    assert_no_ticket_content_fields,
    build_access_plan,
    build_person_record,
)


USER_INFO = {
    "sub": "subject-123@login.helmholtz.de",
    "preferred_username": "alice@login.helmholtz.de",
    "email": "alice@example.org",
    "name": "Alice Researcher",
    "eduperson_entitlement": [
        "urn:geant:helmholtz.de:group:hifis:servicedesk:role=agent#login.helmholtz.de",
        "urn:geant:helmholtz.de:group:hifis:cloud:role=requester#login.helmholtz.de",
    ],
}


def test_build_person_record_maps_claims_to_datacard_fields() -> None:
    record = build_person_record(USER_INFO)

    assert record.as_datacard_fields() == {
        "username": "alice",
        "full_name": "Alice Researcher",
        "email": "alice@example.org",
        "external_id": "subject-123@login.helmholtz.de",
        "groups": ["efecte-hifis-cloud_requester", "efecte-hifis-servicedesk_agent"],
    }


def test_requester_plan_does_not_imply_agent_access() -> None:
    plan = build_access_plan(USER_INFO)

    assert plan.profile == "requester"
    assert any("should not imply agent" in note for note in plan.access_notes)


def test_agent_plan_keeps_permissions_local() -> None:
    plan = build_access_plan(USER_INFO, profile=AGENT_PROFILE)

    assert any("local role assignment" in note for note in plan.access_notes)
    assert any("Folder, template, and queue" in note for note in plan.access_notes)


def test_integration_user_plan_warns_against_human_reuse() -> None:
    plan = build_access_plan(USER_INFO, profile=INTEGRATION_USER_PROFILE)

    assert any("dedicated local technical user" in note for note in plan.access_notes)
    assert any("Do not reuse human federation identities" in note for note in plan.access_notes)


def test_unknown_profile_is_review_only() -> None:
    plan = build_access_plan(USER_INFO, profile="asset_manager")

    assert plan.access_notes == ("Unknown Efecte profile 'asset_manager' requires local review before use.",)


def test_ticket_content_scope_is_rejected() -> None:
    with pytest.raises(EfecteTicketContentOutOfScope):
        build_access_plan(USER_INFO, ticket_content_in_scope=True)


def test_ticket_content_fields_are_rejected() -> None:
    with pytest.raises(EfecteTicketContentOutOfScope):
        assert_no_ticket_content_fields(["username", "request", "attachment"])
