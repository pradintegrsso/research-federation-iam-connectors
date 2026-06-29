# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
"""Backwards-compatibility shim for the JupyterHub helper.

The JupyterHub helper now lives inside the package at
``research_federation_iam.jupyterhub``. This module re-exports the public
surface so the historical import path
``connectors.jupyterhub.research_federation_jupyterhub`` keeps working.
"""

from __future__ import annotations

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

__all__ = [
    "DEFAULT_AUTHENTICATOR_CLASS",
    "DEFAULT_SCOPE",
    "ResearchFederationOAuthenticator",
    "build_config_snippet",
    "extract_oauth_user",
    "groups_from_auth_state",
    "is_allowed_by_entitlement",
    "username_from_user_info",
]
