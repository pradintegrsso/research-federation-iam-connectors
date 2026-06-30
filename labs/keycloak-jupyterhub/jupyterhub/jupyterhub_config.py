# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""Local JupyterHub config for RFIC-LAB-01.

This config is intentionally local-only. It validates the repository's
JupyterHub/OAuthenticator helper shape against a synthetic Keycloak realm.
"""

from __future__ import annotations

import os

from research_federation_iam.claims import (
    MissingRequiredClaim,
    entitlement_to_group_name,
    normalize_claims,
)
from research_federation_iam.jupyterhub import extract_oauth_user


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def lab_groups_from_auth_state(auth_state):
    """Map groups only when the federation durable subject is present."""

    user_info = extract_oauth_user(auth_state)
    try:
        claims = normalize_claims(user_info, required_subject_claims=("voperson_id",))
    except MissingRequiredClaim:
        return []
    return sorted(
        {
            entitlement_to_group_name(entitlement, separator="/")
            for entitlement in claims.entitlements
        }
    )


keycloak_internal_url = _env("KEYCLOAK_INTERNAL_URL", "http://keycloak:8080")
keycloak_external_url = _env("KEYCLOAK_EXTERNAL_URL", "http://localhost:8080")
realm = "rfic-lab"

c.JupyterHub.bind_url = "http://0.0.0.0:8000"  # noqa: F821
c.JupyterHub.authenticator_class = (  # noqa: F821
    "research_federation_iam.jupyterhub.ResearchFederationOAuthenticator"
)

c.Authenticator.enable_auth_state = True  # noqa: F821

c.ResearchFederationOAuthenticator.login_service = "RFIC Keycloak Lab"  # noqa: F821
c.ResearchFederationOAuthenticator.client_id = _env("OAUTH2_CLIENT_ID", "jupyterhub-rfic")  # noqa: F821
c.ResearchFederationOAuthenticator.client_secret = _env("OAUTH2_CLIENT_SECRET")  # noqa: F821
c.ResearchFederationOAuthenticator.oauth_callback_url = _env(  # noqa: F821
    "OAUTH2_CALLBACK_URL",
    "http://localhost:8000/hub/oauth_callback",
)
c.ResearchFederationOAuthenticator.authorize_url = (  # noqa: F821
    f"{keycloak_external_url}/realms/{realm}/protocol/openid-connect/auth"
)
c.ResearchFederationOAuthenticator.token_url = (  # noqa: F821
    f"{keycloak_internal_url}/realms/{realm}/protocol/openid-connect/token"
)
c.ResearchFederationOAuthenticator.userdata_url = (  # noqa: F821
    f"{keycloak_internal_url}/realms/{realm}/protocol/openid-connect/userinfo"
)
c.ResearchFederationOAuthenticator.scope = [  # noqa: F821
    "openid",
    "profile",
    "email",
]

# OAuthenticator v17+ requires explicit group management when group-based
# authorization is configured.
c.ResearchFederationOAuthenticator.manage_groups = True  # noqa: F821
c.ResearchFederationOAuthenticator.auth_state_groups_key = lab_groups_from_auth_state  # noqa: F821
c.ResearchFederationOAuthenticator.allowed_groups = {"project/team", "project_admin"}  # noqa: F821
c.ResearchFederationOAuthenticator.allow_all = False  # noqa: F821

c.JupyterHub.cookie_secret_file = "/srv/jupyterhub/jupyterhub_cookie_secret"  # noqa: F821
c.JupyterHub.db_url = "sqlite:////srv/jupyterhub/jupyterhub.sqlite"  # noqa: F821
