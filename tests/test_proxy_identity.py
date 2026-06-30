# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""Deterministic proof for the generic reverse-proxy identity-header helper.

These tests encode the six RFIC-LAB-05 proof requirements at the helper layer
(the runtime smoke proves the same behaviours end-to-end through a real proxy +
echo upstream). All identifiers are synthetic example.org values.
"""
from __future__ import annotations

import pytest

from research_federation_iam import (
    MissingRequiredClaim,
    ProxyIdentityConfig,
    build_identity_headers,
    managed_header_names,
    strip_spoofed_identity_headers,
)
from research_federation_iam.proxy_identity import UnsafeHeaderValue

CONFIG = ProxyIdentityConfig()

ALICE = {
    "voperson_id": "alice@login.example.org",
    "preferred_username": "alice-mutable",
    "email": "alice@example.org",
    "name": "Alice Researcher",
    "eduperson_entitlement": [
        "urn:geant:helmholtz.de:group:project:team#login.helmholtz.de"
    ],
}
BOB = {
    "voperson_id": "bob@login.example.org",
    "eduperson_entitlement": [
        "urn:geant:helmholtz.de:group:project:role=admin#login.helmholtz.de"
    ],
}
NO_SUBJECT = {
    "email": "ghost@example.org",
    "name": "No Subject",
    "eduperson_entitlement": [
        "urn:geant:helmholtz.de:group:project:team#login.helmholtz.de"
    ],
}


# 1. durable subject -> stable user header
def test_durable_subject_maps_to_stable_user_header() -> None:
    headers = build_identity_headers(ALICE, CONFIG)
    # The user header carries the durable subject, not the mutable username.
    assert headers["X-Rfic-User"] == "alice@login.example.org"
    assert headers["X-Rfic-Subject"] == "alice@login.example.org"
    assert "alice-mutable" not in headers.values()


# 2. email / display name / groups / entitlements map deterministically
def test_attributes_map_deterministically() -> None:
    first = build_identity_headers(ALICE, CONFIG)
    second = build_identity_headers(dict(ALICE), CONFIG)
    assert first == second
    assert first["X-Rfic-Email"] == "alice@example.org"
    assert first["X-Rfic-Display-Name"] == "Alice Researcher"
    assert first["X-Rfic-Groups"] == "project-team"
    assert first["X-Rfic-Entitlements"] == "urn:geant:helmholtz.de:group:project:team#login.helmholtz.de"


# 3. spoofed inbound identity headers are stripped
def test_spoofed_inbound_identity_headers_are_stripped() -> None:
    inbound = {
        "X-Rfic-User": "attacker@evil.example",   # spoof attempt (any case)
        "x-rfic-groups": "fed-admins",            # spoof attempt, lower-case
        "X-Forwarded-For": "10.0.0.1",            # legitimate, must survive
        "Accept": "application/json",
    }
    cleaned = strip_spoofed_identity_headers(inbound, CONFIG)
    assert "X-Rfic-User" not in cleaned
    assert "x-rfic-groups" not in cleaned
    assert cleaned["X-Forwarded-For"] == "10.0.0.1"
    assert cleaned["Accept"] == "application/json"
    # Every managed header name is covered by the stripper.
    assert set(managed_header_names(CONFIG)) == {
        "X-Rfic-Subject", "X-Rfic-User", "X-Rfic-Email",
        "X-Rfic-Display-Name", "X-Rfic-Groups", "X-Rfic-Entitlements",
    }


# 4. missing durable subject fails closed
def test_missing_durable_subject_fails_closed() -> None:
    with pytest.raises(MissingRequiredClaim):
        build_identity_headers(NO_SUBJECT, CONFIG)


# 5. AARC-G069 group entitlement becomes an application group header
def test_aarc_g069_entitlement_becomes_group_header() -> None:
    alice = build_identity_headers(ALICE, CONFIG)
    assert alice["X-Rfic-Groups"] == "project-team"
    bob = build_identity_headers(BOB, CONFIG)
    # role=admin entitlement preserves the role in the derived group name.
    assert bob["X-Rfic-Groups"] == "project_admin"
    # A configurable application prefix is honoured.
    prefixed = build_identity_headers(ALICE, ProxyIdentityConfig(group_prefix="app-"))
    assert prefixed["X-Rfic-Groups"] == "app-project-team"


# 6. no passwords / tokens / session cookies are emitted by RFIC
def test_no_secret_material_in_headers() -> None:
    headers = build_identity_headers(ALICE, CONFIG)
    keys = " ".join(headers.keys()).lower()
    blob = " ".join(headers.values()).lower()
    for forbidden in ("password", "token", "secret", "cookie", "authorization", "set-cookie"):
        assert forbidden not in keys
        assert forbidden not in blob
    # The emitted set is exactly the identity headers, nothing else.
    assert set(headers) <= set(managed_header_names(CONFIG))


def test_header_injection_is_rejected() -> None:
    evil = {"voperson_id": "x@example.org", "name": "evil\r\nX-Admin: true"}
    with pytest.raises(UnsafeHeaderValue):
        build_identity_headers(evil, CONFIG)


def test_username_can_use_human_readable_when_configured() -> None:
    cfg = ProxyIdentityConfig(username_from_durable_subject=False, strip_subject_domain=True)
    headers = build_identity_headers(ALICE, cfg)
    assert headers["X-Rfic-User"] == "alice-mutable"
    assert headers["X-Rfic-Subject"] == "alice@login.example.org"
