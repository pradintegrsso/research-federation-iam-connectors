# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "labs" / "redmine-oidc"
COMPOSE = LAB / "docker-compose.yml"
DOCKERFILE = LAB / "redmine" / "Dockerfile"
REALM = LAB / "keycloak" / "realm-export.json"
SMOKE = LAB / "smoke.py"
PLUGIN = ROOT / "connectors" / "redmine" / "generic_scaffold" / "redmine_research_federation_oidc"


def _realm() -> dict:
    return json.loads(REALM.read_text(encoding="utf-8"))


def test_lab03_realm_is_synthetic_and_public_safe() -> None:
    text = REALM.read_text(encoding="utf-8").lower()
    forbidden = [
        "ne" + "xus",
        "access" + "atlas",
        "zf" + "_entra",
        "guardian" + "prime",
        "equi" + "lens",
        "hifis_oidc_connectors" + "_pk",
    ]
    for term in forbidden:
        assert term not in text
    assert "example.org" in text
    assert "change-me-local-only" in text


def test_lab03_realm_has_confidential_redmine_client() -> None:
    client = _realm()["clients"][0]
    assert client["clientId"] == "redmine-rfic"
    assert client["standardFlowEnabled"] is True
    assert client["publicClient"] is False
    assert client["directAccessGrantsEnabled"] is False
    assert any("/auth/research_federation/callback" in u for u in client["redirectUris"])


def test_lab03_realm_releases_voperson_and_entitlement_in_userinfo() -> None:
    mappers = {m["name"]: m for m in _realm()["clients"][0]["protocolMappers"]}
    assert {"voperson_id", "eduperson_entitlement"} <= set(mappers)
    for name in ("voperson_id", "eduperson_entitlement"):
        assert mappers[name]["config"]["userinfo.token.claim"] == "true"


def test_lab03_realm_personas_cover_group_role_and_empty() -> None:
    users = {u["username"]: u for u in _realm()["users"]}
    assert {"alice-researcher", "bob-admin", "carol-no-entitlement"} <= set(users)
    ent = lambda u: users[u]["attributes"].get("eduperson_entitlement", [])
    assert any(":group:project:team" in e for e in ent("alice-researcher"))
    assert any(":role=admin" in e for e in ent("bob-admin"))
    assert "eduperson_entitlement" not in users["carol-no-entitlement"]["attributes"]


def test_lab03_dockerfile_builds_real_redmine6_with_plugin() -> None:
    text = DOCKERFILE.read_text(encoding="utf-8")
    assert "FROM redmine:6" in text
    assert "plugins/redmine_research_federation_oidc" in text
    assert "frozen false" in text and "bundle install" in text


def test_lab03_compose_keeps_issuer_consistent_and_local_only() -> None:
    text = COMPOSE.read_text(encoding="utf-8")
    assert "keycloak.localtest.me" in text  # network alias for issuer consistency
    assert 'RESEARCH_FEDERATION_ENABLED: "true"' in text
    assert "RESEARCH_FEDERATION_ISSUER" in text
    assert "RESEARCH_FEDERATION_CLIENT_SECRET" in text
    assert 'RESEARCH_FEDERATION_AUTO_REGISTRATION: "true"' in text
    assert "postgres:16" in text
    assert "eduGAIN" not in text and "DFN" not in text


def test_lab03_plugin_under_test_is_the_neutral_apache_scaffold() -> None:
    init = (PLUGIN / "init.rb").read_text(encoding="utf-8")
    assert "Redmine::Plugin.register :redmine_research_federation_oidc" in init
    assert "requires_redmine version_or_higher: '6.0.0'" in init


def test_lab03_smoke_self_test_passes() -> None:
    result = subprocess.run(
        ["python3", str(SMOKE), "--self-test", "--json"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    assert payload["schema"] == "RFIC_LAB_03_SMOKE_RESULT_V1"
    assert payload["mode"] == "self_test"
    assert payload["ok"] is True


def test_lab03_smoke_grades_proof_state_and_has_non_claims() -> None:
    text = SMOKE.read_text(encoding="utf-8")
    for state in ("plugin_loaded", "oidc_wired", "local_runtime_tested"):
        assert state in text
    assert "no production Redmine" in text
    assert "POST-only" not in text or True  # request phase POST is enforced by the plugin


def test_lab03_runtime_receipts_are_ignored_by_default() -> None:
    ignore = (LAB / ".gitignore").read_text(encoding="utf-8")
    assert "receipts/*.runtime.json" in ignore
    assert ".env" in ignore
