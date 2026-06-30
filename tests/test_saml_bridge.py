# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""Deterministic proof for the SAML attribute -> RFIC claim bridge (RFIC-LAB-02).

These tests are Docker-free and run inside the core ``validate.sh`` suite. They
exercise the six synthetic personas from the RFIC-LAB-02 source canon against
``saml_attributes_to_claims`` + ``normalize_claims``, proving the attribute
release -> claim parsing behaviour without standing up SimpleSAMLphp. The lab
runtime smoke proves the same path end-to-end against a live IdP; this is the
reproducible-by-anyone evidence that does not depend on a container runtime.

Attribute names use the SAML 2 URI NameFormat OID values recommended by the
SimpleSAMLphp IdP guide (SSP-05). One persona is expressed with friendly names
to prove the bridge accepts both forms. All identifiers are synthetic
``example.org`` values.
"""
from __future__ import annotations

import pytest

from research_federation_iam import (
    MissingRequiredClaim,
    entitlement_to_group_name,
    normalize_claims,
    saml_attributes_to_claims,
)

# OID NameFormat attribute names (public eduPerson/voPerson registry values).
VOPERSON_ID = "urn:oid:1.3.6.1.4.1.25178.4.1.6"
MAIL = "urn:oid:0.9.2342.19200300.100.1.3"
DISPLAY_NAME = "urn:oid:2.16.840.1.113730.3.1.241"
SCOPED_AFFILIATION = "urn:oid:1.3.6.1.4.1.5923.1.1.1.9"
ENTITLEMENT = "urn:oid:1.3.6.1.4.1.5923.1.1.1.7"
ASSURANCE = "urn:oid:1.3.6.1.4.1.5923.1.1.1.11"

# Synthetic SAML attribute releases (SimpleSAMLphp returns Dict[str, List[str]]).
ALICE = {
    VOPERSON_ID: ["alice-researcher@example.org"],
    MAIL: ["alice-researcher@example.org"],
    DISPLAY_NAME: ["Alice Researcher"],
    SCOPED_AFFILIATION: ["member@example.org"],
    ENTITLEMENT: ["urn:geant:helmholtz.de:group:project:team#login.helmholtz.de"],
    ASSURANCE: ["https://refeds.org/assurance/IAP/low"],
}
BOB = {
    VOPERSON_ID: ["bob-admin@example.org"],
    DISPLAY_NAME: ["Bob Admin"],
    ENTITLEMENT: ["urn:geant:helmholtz.de:group:project:role=admin#login.helmholtz.de"],
}
CAROL = {
    VOPERSON_ID: ["carol-no-entitlement@example.org"],
    MAIL: ["carol-no-entitlement@example.org"],
    DISPLAY_NAME: ["Carol NoEntitlement"],
    SCOPED_AFFILIATION: ["affiliate@example.org"],
}
DAVE = {
    # No voPersonID released -> durable subject must be absent.
    MAIL: ["dave-missing-id@example.org"],
    DISPLAY_NAME: ["Dave MissingId"],
    ENTITLEMENT: ["urn:geant:helmholtz.de:group:project:team#login.helmholtz.de"],
}
ERIN = {
    VOPERSON_ID: ["erin-resource@example.org"],
    # A :res: capability, not a :group: entitlement.
    ENTITLEMENT: ["urn:geant:helmholtz.de:res:sensitive-instrument#login.helmholtz.de"],
}
FRANK = {
    VOPERSON_ID: ["frank-unknown@example.org"],
    # Entitlement from an unconfigured namespace (example.org, not helmholtz.de).
    ENTITLEMENT: ["urn:geant:example.org:group:rogue:team#authority.example.org"],
}

# Friendly-name expression of Alice (full mirror), to prove dual-form acceptance.
ALICE_FRIENDLY = {
    "voPersonID": ["alice-researcher@example.org"],
    "mail": ["alice-researcher@example.org"],
    "displayName": ["Alice Researcher"],
    "eduPersonScopedAffiliation": ["member@example.org"],
    "eduPersonEntitlement": ["urn:geant:helmholtz.de:group:project:team#login.helmholtz.de"],
    "eduPersonAssurance": ["https://refeds.org/assurance/IAP/low"],
}

STRICT_SUBJECT = ("voperson_id",)


def _groups(attributes: dict) -> list:
    claims = normalize_claims(
        saml_attributes_to_claims(attributes),
        required_subject_claims=STRICT_SUBJECT,
    )
    return sorted(
        {entitlement_to_group_name(e, separator="/") for e in claims.entitlements}
    )


def test_alice_attribute_set_parses_and_group_entitlement_accepted() -> None:
    claims = normalize_claims(
        saml_attributes_to_claims(ALICE), required_subject_claims=STRICT_SUBJECT
    )
    assert claims.subject_key == "alice-researcher@example.org"
    assert claims.email == "alice-researcher@example.org"
    assert claims.display_name == "Alice Researcher"
    assert claims.affiliations == ["member@example.org"]
    assert _groups(ALICE) == ["project/team"]


def test_bob_role_entitlement_preserves_role_not_collapsed_to_group() -> None:
    claims = normalize_claims(
        saml_attributes_to_claims(BOB), required_subject_claims=STRICT_SUBJECT
    )
    assert len(claims.entitlements) == 1
    entitlement = claims.entitlements[0]
    assert entitlement.role == "admin"
    # Role survives into the derived group name and is not silently dropped.
    assert _groups(BOB) == ["project_admin"]
    assert _groups(BOB) != ["project"]


def test_carol_identity_parses_with_valid_empty_authorization() -> None:
    claims = normalize_claims(
        saml_attributes_to_claims(CAROL), required_subject_claims=STRICT_SUBJECT
    )
    assert claims.subject_key == "carol-no-entitlement@example.org"
    assert claims.entitlements == []
    assert _groups(CAROL) == []


def test_dave_missing_durable_subject_fails_closed() -> None:
    bridged = saml_attributes_to_claims(DAVE)
    assert "voperson_id" not in bridged
    with pytest.raises(MissingRequiredClaim):
        normalize_claims(bridged, required_subject_claims=STRICT_SUBJECT)


def test_erin_resource_entitlement_is_not_misread_as_group() -> None:
    claims = normalize_claims(
        saml_attributes_to_claims(ERIN), required_subject_claims=STRICT_SUBJECT
    )
    # A :res: capability does not match the :group: parser, so it yields no group.
    assert claims.entitlements == []
    assert _groups(ERIN) == []


def test_frank_unknown_namespace_creates_no_trusted_local_group() -> None:
    claims = normalize_claims(
        saml_attributes_to_claims(FRANK), required_subject_claims=STRICT_SUBJECT
    )
    assert claims.entitlements == []
    assert _groups(FRANK) == []


def test_bridge_accepts_friendly_and_oid_names_identically() -> None:
    assert saml_attributes_to_claims(ALICE_FRIENDLY) == saml_attributes_to_claims(ALICE)


def test_bridge_keeps_multivalued_entitlements_array_aware() -> None:
    multi = {
        VOPERSON_ID: ["multi@example.org"],
        ENTITLEMENT: [
            "urn:geant:helmholtz.de:group:project:team#login.helmholtz.de",
            "urn:geant:helmholtz.de:group:project:role=admin#login.helmholtz.de",
        ],
    }
    bridged = saml_attributes_to_claims(multi)
    assert bridged["eduperson_entitlement"] == multi[ENTITLEMENT]
    assert _groups(multi) == ["project/team", "project_admin"]


def test_bridge_is_pure_and_single_valued_attrs_supplied_as_arrays() -> None:
    # Every SAML attribute arrives as an array, including single-valued ones.
    bridged = saml_attributes_to_claims(ALICE)
    assert bridged["voperson_id"] == "alice-researcher@example.org"  # scalar at claim layer
    assert bridged["eduperson_scoped_affiliation"] == ["member@example.org"]  # array preserved
    assert bridged["eduperson_assurance"] == ["https://refeds.org/assurance/IAP/low"]


def test_persistent_name_id_is_a_subject_fallback() -> None:
    # When no voPersonID attribute is released but a persistent SAML NameID is
    # available, it can stand in as the durable subject candidate.
    bridged = saml_attributes_to_claims(
        {MAIL: ["x@example.org"]}, persistent_name_id="persistent-opaque-id"
    )
    claims = normalize_claims(bridged, required_subject_claims=STRICT_SUBJECT)
    assert claims.subject_key == "persistent-opaque-id"
