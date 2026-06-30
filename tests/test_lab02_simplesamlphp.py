# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "labs" / "simplesamlphp-attribute-release"
AUTHSOURCES = LAB / "idp" / "config" / "authsources.php"
CONFIG = LAB / "idp" / "config" / "config.php"
HOSTED = LAB / "idp" / "metadata" / "saml20-idp-hosted.php"
SP_REMOTE = LAB / "idp" / "metadata" / "saml20-sp-remote.php"
COMPOSE = LAB / "docker-compose.yml"
DOCKERFILE = LAB / "idp" / "Dockerfile"
SMOKE = LAB / "smoke.py"

PERSONAS = [
    "alice-researcher",
    "bob-admin",
    "carol-no-entitlement",
    "dave-missing-id",
    "erin-resource",
    "frank-unknown",
]


def test_lab02_authsources_are_synthetic_and_public_safe() -> None:
    text = AUTHSOURCES.read_text(encoding="utf-8").lower()
    # Sovereign infra terms must never appear in a published lab asset. The
    # author name in the SPDX header is intentional authorship, not a leak, and
    # is deliberately not in this list (mirrors tools/check_no_sovereign.sh).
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


def test_lab02_contains_required_personas() -> None:
    text = AUTHSOURCES.read_text(encoding="utf-8")
    for name in PERSONAS:
        assert f"{name}:change-me-local-only" in text


def test_lab02_dave_has_no_durable_subject() -> None:
    # voPersonID OID is released for five of six personas; dave-missing-id omits it.
    text = AUTHSOURCES.read_text(encoding="utf-8")
    assert text.count("urn:oid:1.3.6.1.4.1.25178.4.1.6") == 5


def test_lab02_uses_uri_nameformat_oid_attributes() -> None:
    text = AUTHSOURCES.read_text(encoding="utf-8")
    assert "urn:oid:1.3.6.1.4.1.5923.1.1.1.7" in text  # eduPersonEntitlement
    assert "urn:geant:helmholtz.de:group:project:team#login.helmholtz.de" in text
    assert "urn:geant:helmholtz.de:group:project:role=admin#login.helmholtz.de" in text
    assert "urn:geant:helmholtz.de:res:" in text  # erin resource capability
    assert "urn:geant:example.org:group:" in text  # frank unknown namespace
    assert "attrname-format:uri" in HOSTED.read_text(encoding="utf-8")


def test_lab02_config_enables_saml_idp_and_exampleauth() -> None:
    text = CONFIG.read_text(encoding="utf-8")
    assert "'baseurlpath' => 'http://idp.localtest.me:8081/'" in text
    assert "idp.localtest.me:8081/simplesaml/" not in text
    assert "'enable.saml20-idp' => true" in text
    assert "'exampleauth' => true" in text


def test_lab02_sp_remote_trusts_only_synthetic_client() -> None:
    text = SP_REMOTE.read_text(encoding="utf-8")
    assert text.count("$metadata[") == 1
    assert "https://sp.localtest.me/synthetic-rfic-sp" in text
    assert "'AssertionConsumerService' => [" in text
    assert "'Location' => 'http://sp.localtest.me:8082/acs'" in text
    assert "'Binding' => 'urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST'" in text
    assert "'validate.authnrequest' => false" in text
    assert "'assertion.encryption' => false" in text


def test_lab02_compose_is_local_only_no_external_federation() -> None:
    text = COMPOSE.read_text(encoding="utf-8")
    assert "idp.localtest.me" in text
    assert "/module.php/saml/idp/metadata" in text
    assert "/simplesaml/module.php" not in text
    assert "eduGAIN" not in text
    assert "DFN" not in text
    assert "ports:" in text


def test_lab02_dockerfile_pins_simplesamlphp_version() -> None:
    text = DOCKERFILE.read_text(encoding="utf-8")
    assert "SSP_VERSION=2.5.2" in text
    assert "simplesamlphp/simplesamlphp/releases/download" in text


def test_lab02_smoke_self_test_passes() -> None:
    result = subprocess.run(
        ["python3", str(SMOKE), "--self-test", "--json"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    assert payload["schema"] == "RFIC_LAB_02_SMOKE_RESULT_V1"
    assert payload["mode"] == "self_test"
    assert payload["ok"] is True


def test_lab02_smoke_guards_against_xxe_and_redacts() -> None:
    text = SMOKE.read_text(encoding="utf-8")
    assert "refusing to parse" in text  # DTD/entity rejection
    assert '"raw_values_redacted": True' in text
    assert 'required_subject_claims=REQUIRED_SUBJECT' in text


def test_lab02_runtime_receipts_are_ignored_by_default() -> None:
    ignore = (LAB / ".gitignore").read_text(encoding="utf-8")
    assert "receipts/*.runtime.json" in ignore
    assert ".env" in ignore
    assert "*.key" in ignore
