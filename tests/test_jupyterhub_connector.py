# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

from pathlib import Path

from research_federation_iam.jupyterhub import (
    DEFAULT_AUTHENTICATOR_CLASS,
    DEFAULT_SCOPE,
    ResearchFederationOAuthenticator,
    build_config_snippet,
    extract_oauth_user,
    groups_from_auth_state,
    is_allowed_by_entitlement,
    username_from_user_info,
)


def _claims():
    return {
        "voperson_id": "abc123@login.helmholtz.de",
        "email": "person@example.org",
        "entitlements": [
            "urn:geant:helmholtz.de:group:project:team#login.helmholtz.de",
            "urn:geant:helmholtz.de:group:project:role=admin#login.helmholtz.de",
            "urn:mace:dir:entitlement:common-lib-terms",
        ],
    }


def test_username_from_user_info_uses_voperson_id_prefix():
    assert username_from_user_info(_claims()) == "abc123"


def test_groups_from_auth_state_reads_oauth_user_shape():
    groups = groups_from_auth_state({"oauth_user": _claims()})
    assert groups == ["project/team", "project_admin"]


def test_groups_from_auth_state_returns_empty_for_missing_subject():
    assert groups_from_auth_state({"oauth_user": {"email": "person@example.org"}}) == []


def test_groups_from_auth_state_can_prefix_managed_groups():
    groups = groups_from_auth_state({"oauth_user": _claims()}, prefix="fed-")
    assert groups == ["fed-project/team", "fed-project_admin"]


def test_allowed_by_entitlement_accepts_exact_required_entitlement():
    required = ["urn:geant:helmholtz.de:group:project:team#login.helmholtz.de"]
    assert is_allowed_by_entitlement(_claims(), required) is True


def test_allowed_by_entitlement_rejects_missing_required_entitlement():
    required = ["urn:geant:helmholtz.de:group:other-project#login.helmholtz.de"]
    assert is_allowed_by_entitlement(_claims(), required) is False


def test_allowed_by_entitlement_empty_requirement_allows():
    assert is_allowed_by_entitlement(_claims(), []) is True


def test_config_snippet_mentions_explicit_access_posture():
    snippet = build_config_snippet(allowed_groups=["project/team"])
    assert "manage_groups = True" in snippet
    assert "auth_state_groups_key = groups_from_auth_state" in snippet
    assert "allowed_groups" in snippet
    assert "allow_all = True" not in snippet


def test_extract_oauth_user_prefers_oauth_user_then_user_then_self():
    payload = {"voperson_id": "x"}
    assert extract_oauth_user({"oauth_user": payload}) is payload
    assert extract_oauth_user({"user": payload}) is payload
    # No nested mapping key -> the auth_state itself is the user-info payload.
    assert extract_oauth_user(payload) is payload


def test_default_scope_contains_federation_claim_scopes():
    # The OIDC scope must explicitly request the federation subject and
    # entitlement claims the helpers depend on.
    for required_scope in ("openid", "voperson_id", "entitlements"):
        assert required_scope in DEFAULT_SCOPE


def test_config_snippet_references_package_authenticator_path():
    snippet = build_config_snippet()
    assert DEFAULT_AUTHENTICATOR_CLASS in snippet
    assert "research_federation_iam.jupyterhub.ResearchFederationOAuthenticator" in snippet
    # Default posture is fail-closed: no implicit access.
    assert "allow_all = False" in snippet


def test_base_module_import_does_not_require_oauthenticator_runtime():
    # In the base dev/test environment oauthenticator is intentionally optional.
    assert ResearchFederationOAuthenticator is not None
    assert groups_from_auth_state({"oauth_user": _claims()}) == ["project/team", "project_admin"]


def test_pyproject_declares_jupyterhub_optional_extra():
    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8")
    assert "jupyterhub = [" in text
    assert '"jupyterhub>=5,<6"' in text
    assert '"oauthenticator>=17,<18"' in text
