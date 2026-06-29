# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import pytest

from research_federation_iam.posit_proxy import (
    UnsafeHeaderValue,
    build_proxy_headers,
    render_shiny_server_auth_proxy,
    render_workbench_rserver_conf,
    shiny_server_proxy_config,
    workbench_proxy_config,
)


USER_INFO = {
    "sub": "subject-123@login.helmholtz.de",
    "preferred_username": "alice@login.helmholtz.de",
    "email": "alice@example.org",
    "eduperson_entitlement": [
        "urn:geant:helmholtz.de:group:hifis:cloud:role=admin#login.helmholtz.de",
        "urn:geant:helmholtz.de:group:hifis:cloud:role=member#login.helmholtz.de",
    ],
}


def test_workbench_proxy_headers_include_username_and_optional_groups() -> None:
    config = workbench_proxy_config(groups_header="X-RStudio-Groups", group_prefix="rf-")

    headers = build_proxy_headers(USER_INFO, config)

    assert headers == {
        "X-RStudio-Username": "alice",
        "X-RStudio-Groups": "rf-hifis-cloud_admin,rf-hifis-cloud_member",
    }


def test_shiny_proxy_headers_default_to_username_only() -> None:
    config = shiny_server_proxy_config()

    headers = build_proxy_headers(USER_INFO, config)

    assert headers == {"X-Auth-Username": "alice"}


def test_shiny_proxy_headers_can_emit_configured_groups() -> None:
    config = shiny_server_proxy_config(groups_header="X-Auth-Groups")

    headers = build_proxy_headers(USER_INFO, config)

    assert headers["X-Auth-Groups"] == "hifis-cloud_admin,hifis-cloud_member"


def test_workbench_config_snippet_renders_selected_headers() -> None:
    config = workbench_proxy_config(groups_header="X-RStudio-Groups")

    snippet = render_workbench_rserver_conf(
        config,
        sign_in_url="https://proxy.example.org/sign-in",
        sign_out_url="https://proxy.example.org/sign-out",
    )

    assert "auth-proxy=1" in snippet
    assert "auth-proxy-user-header=X-RStudio-Username" in snippet
    assert "auth-proxy-groups-header=X-RStudio-Groups" in snippet
    assert "auth-proxy-sign-in-url=https://proxy.example.org/sign-in" in snippet
    assert "auth-proxy-sign-out-url=https://proxy.example.org/sign-out" in snippet


def test_shiny_auth_proxy_snippet_renders_groupless_default() -> None:
    config = shiny_server_proxy_config()

    assert render_shiny_server_auth_proxy(config) == "auth_proxy X-Auth-Username;"


def test_shiny_auth_proxy_snippet_renders_group_header_when_configured() -> None:
    config = shiny_server_proxy_config(groups_header="X-Auth-Groups")

    assert render_shiny_server_auth_proxy(config) == "auth_proxy X-Auth-Username X-Auth-Groups;"


def test_header_generation_rejects_newline_in_username() -> None:
    config = workbench_proxy_config()

    with pytest.raises(UnsafeHeaderValue):
        build_proxy_headers({"sub": "alice\nadmin"}, config)
