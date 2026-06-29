# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
import pytest

from research_federation_iam import (
    DEFAULT_ENTITLEMENT_NAMESPACE,
    MissingRequiredClaim,
    entitlement_to_group_name,
    normalize_claims,
    parse_entitlement,
)


def test_parse_project_membership_entitlement():
    ent = parse_entitlement("urn:geant:helmholtz.de:group:my-project#login.helmholtz.de")
    assert ent is not None
    assert ent.group_path == "my-project"
    assert ent.authority == "login.helmholtz.de"
    assert ent.role is None
    assert ent.segments == ["my-project"]


def test_default_namespace_is_helmholtz_first_not_generic_claim():
    assert DEFAULT_ENTITLEMENT_NAMESPACE == "helmholtz.de"


def test_parse_entitlement_accepts_configured_non_helmholtz_namespace():
    ent = parse_entitlement(
        "urn:geant:example.org:group:lab:team:role=analyst#idp.example.org",
        entitlement_namespace="example.org",
    )

    assert ent is not None
    assert ent.group_path == "lab:team"
    assert ent.authority == "idp.example.org"
    assert ent.role == "analyst"


def test_parse_nested_entitlement_segments():
    ent = parse_entitlement("urn:geant:helmholtz.de:group:vo:team:subteam#login.helmholtz.de")
    assert ent is not None
    assert ent.segments == ["vo", "team", "subteam"]
    assert entitlement_to_group_name(ent) == "vo-team-subteam"


def test_parse_role_entitlement():
    ent = parse_entitlement("urn:geant:helmholtz.de:group:project-x:role=admin#login.helmholtz.de")
    assert ent is not None
    assert ent.group_path == "project-x"
    assert ent.role == "admin"
    assert entitlement_to_group_name(ent, prefix="hifis-") == "hifis-project-x_admin"


def test_ignore_unrelated_entitlement_urns():
    assert parse_entitlement("urn:mace:dir:entitlement:common-lib-terms") is None


def test_non_default_namespace_does_not_parse_without_configuration():
    assert parse_entitlement("urn:geant:example.org:group:lab#idp.example.org") is None


def test_normalize_claims_uses_voperson_id_as_subject_key():
    normalized = normalize_claims(
        {
            "sub": "opaque",
            "voperson_id": "abc123@login.helmholtz.de",
            "email": "person@example.org",
            "entitlements": ["urn:geant:helmholtz.de:group:project#login.helmholtz.de"],
        }
    )
    assert normalized.subject_key == "abc123@login.helmholtz.de"
    assert normalized.username == "abc123"
    assert normalized.email == "person@example.org"
    assert [e.group_path for e in normalized.entitlements] == ["project"]


def test_normalize_claims_accepts_eduperson_entitlement_alias():
    normalized = normalize_claims(
        {
            "voperson_id": "abc123@login.helmholtz.de",
            "eduperson_entitlement": [
                "urn:geant:helmholtz.de:group:project:role=admin#login.helmholtz.de"
            ],
        }
    )
    assert len(normalized.entitlements) == 1
    assert normalized.entitlements[0].role == "admin"


def test_normalize_claims_accepts_configured_entitlement_namespace():
    normalized = normalize_claims(
        {
            "voperson_id": "abc123@example.org",
            "eduperson_entitlement": [
                "urn:geant:example.org:group:facility:role=operator#idp.example.org"
            ],
        },
        entitlement_namespace="example.org",
        default_affiliation="affiliate@example.org",
    )

    assert normalized.affiliations == ["affiliate@example.org"]
    assert len(normalized.entitlements) == 1
    assert normalized.entitlements[0].group_path == "facility"
    assert normalized.entitlements[0].role == "operator"


def test_empty_entitlements_are_valid_state():
    normalized = normalize_claims({"voperson_id": "abc123@login.helmholtz.de"})
    assert normalized.entitlements == []


def test_affiliation_defaults_when_absent():
    normalized = normalize_claims({"voperson_id": "abc123@login.helmholtz.de"})
    assert normalized.affiliations == ["affiliate@login.helmholtz.de"]


def test_default_affiliation_can_be_disabled_for_non_helmholtz_contexts():
    normalized = normalize_claims(
        {"voperson_id": "abc123@example.org"},
        default_affiliation="",
    )

    assert normalized.affiliations == []


def test_affiliation_string_becomes_list():
    normalized = normalize_claims(
        {
            "voperson_id": "abc123@login.helmholtz.de",
            "eduperson_scoped_affiliation": "member@kit.edu",
        }
    )
    assert normalized.affiliations == ["member@kit.edu"]


def test_missing_subject_claim_fails_closed():
    with pytest.raises(MissingRequiredClaim):
        normalize_claims({"email": "person@example.org"})


def test_username_can_fall_back_to_email():
    normalized = normalize_claims(
        {"sub": "subject-1", "email": "person@example.org"},
        required_subject_claims=("sub",),
    )
    assert normalized.subject_key == "subject-1"
    assert normalized.username == "person"


def test_display_name_constructed_from_parts():
    normalized = normalize_claims(
        {
            "voperson_id": "abc123@login.helmholtz.de",
            "given_name": "Ada",
            "family_name": "Lovelace",
        }
    )
    assert normalized.display_name == "Ada Lovelace"
