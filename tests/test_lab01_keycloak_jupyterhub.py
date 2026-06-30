# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "labs" / "keycloak-jupyterhub"
REALM = LAB / "keycloak" / "realm-export.json"
CONFIG = LAB / "jupyterhub" / "jupyterhub_config.py"
COMPOSE = LAB / "docker-compose.yml"
SMOKE = LAB / "smoke.py"


def _realm() -> dict:
    return json.loads(REALM.read_text(encoding="utf-8"))


def test_lab01_realm_is_synthetic_and_public_safe() -> None:
    realm = _realm()
    assert realm["realm"] == "rfic-lab"
    text = REALM.read_text(encoding="utf-8").lower()
    forbidden = [
        "pradeep",
        "access" + "atlas",
        "ne" + "xus",
        "zf" + "_entra",
        "guardian" + "prime",
        "hifis_oidc_connectors" + "_pk",
    ]
    for term in forbidden:
        assert term not in text
    assert "example.org" in text
    assert "change-me-local-only" in text


def test_lab01_realm_contains_required_personas() -> None:
    users = {user["username"]: user for user in _realm()["users"]}
    assert set(users) == {
        "alice-researcher",
        "bob-admin",
        "carol-expired",
        "dave-no-entitlement",
        "eve-missing-subject",
    }
    assert "voperson_id" in users["alice-researcher"]["attributes"]
    assert "voperson_id" not in users["eve-missing-subject"]["attributes"]


def test_lab01_realm_emits_required_claim_mappers() -> None:
    client = next(client for client in _realm()["clients"] if client["clientId"] == "jupyterhub-rfic")
    mapper_names = {mapper["name"] for mapper in client["protocolMappers"]}
    assert {"voperson_id", "eduperson_scoped_affiliation", "eduperson_entitlement", "groups"} <= mapper_names
    assert client["directAccessGrantsEnabled"] is True
    assert client["standardFlowEnabled"] is True
    assert client["serviceAccountsEnabled"] is False


def test_lab01_realm_contains_aarc_g069_entitlements() -> None:
    values = []
    for user in _realm()["users"]:
        values.extend(user.get("attributes", {}).get("eduperson_entitlement", []))
    assert "urn:geant:helmholtz.de:group:project:team#login.helmholtz.de" in values
    assert "urn:geant:helmholtz.de:group:project:role=admin#login.helmholtz.de" in values


def test_lab01_jupyterhub_config_has_oauthenticator_v17_group_invariants() -> None:
    text = CONFIG.read_text(encoding="utf-8")
    assert "ResearchFederationOAuthenticator" in text
    assert "manage_groups = True" in text
    assert "auth_state_groups_key = lab_groups_from_auth_state" in text
    assert 'required_subject_claims=("voperson_id",)' in text
    assert 'entitlement_to_group_name(entitlement, separator="/")' in text
    assert "allowed_groups" in text
    assert "allow_all = True" not in text
    assert "client_secret = _env(\"OAUTH2_CLIENT_SECRET\")" in text


def test_lab01_compose_uses_local_services_and_no_external_federation() -> None:
    text = COMPOSE.read_text(encoding="utf-8")
    assert "quay.io/keycloak/keycloak" in text
    assert "image: jupyterhub/jupyterhub" not in text
    assert "http://keycloak:8080" in text
    assert "eduGAIN" not in text
    assert "DFN" not in text


def test_lab01_dockerfile_installs_repo_jupyterhub_extra() -> None:
    dockerfile = (LAB / "jupyterhub" / "Dockerfile").read_text(encoding="utf-8")
    assert "jupyterhub/jupyterhub:5.3.0" in dockerfile
    assert '"/srv/rfic[jupyterhub]"' in dockerfile


def test_lab01_smoke_self_test_passes() -> None:
    result = subprocess.run(
        ["python3", str(SMOKE), "--self-test", "--json"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    assert payload["schema"] == "RFIC_LAB_01_SMOKE_RESULT_V1"
    assert payload["mode"] == "self_test"
    assert payload["ok"] is True
    assert payload["checks"]["jupyterhub_no_allow_all_shortcut"] is True


def test_lab01_smoke_mentions_voperson_required_subject() -> None:
    text = SMOKE.read_text(encoding="utf-8")
    assert 'required_subject_claims=("voperson_id",)' in text
    assert '"required_subject_claim": "voperson_id"' in text


def test_lab01_runtime_receipts_are_ignored_by_default() -> None:
    ignore = (LAB / ".gitignore").read_text(encoding="utf-8")
    assert "receipts/*.runtime.json" in ignore
    assert ".env" in ignore
