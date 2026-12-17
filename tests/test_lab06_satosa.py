# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess


ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "labs" / "satosa-federation-proxy"
SATOSA = LAB / "satosa"
DOCKERFILE = SATOSA / "Dockerfile"
ENTRYPOINT = SATOSA / "entrypoint.sh"
PROXY_CONF = SATOSA / "proxy_conf.yaml"
INTERNAL_ATTRS = SATOSA / "internal_attributes.yaml"
SAML2_BACKEND = SATOSA / "plugins" / "backends" / "saml2_backend.yaml"
OIDC_FRONTEND = SATOSA / "plugins" / "frontends" / "openid_connect_frontend.yaml"
CLIENT_DB = SATOSA / "client_db.json"
COMPOSE = LAB / "docker-compose.yml"
IDP_CONFIG = LAB / "idp-overlay" / "config.php"
SP_REMOTE = LAB / "idp-overlay" / "metadata-lab06" / "saml20-sp-remote.php"
SMOKE = LAB / "smoke.py"

PERSONAS = [
    "alice-researcher",
    "bob-admin",
    "carol-no-entitlement",
    "dave-missing-id",
    "erin-resource",
    "frank-unknown",
]


def test_lab06_satosa_image_is_digest_pinned() -> None:
    text = DOCKERFILE.read_text(encoding="utf-8")
    assert re.search(r"^FROM satosa:\d+\.\d+\.\d+@sha256:[0-9a-f]{64}$", text, re.M)


def test_lab06_direction_is_saml_backend_oidc_frontend() -> None:
    # SAT-01: upstream is SAML -> SATOSA needs a SAML2 backend; downstream is
    # OIDC -> SATOSA needs an OpenID Connect frontend. Never inverted.
    proxy_conf = PROXY_CONF.read_text(encoding="utf-8")
    assert "plugins/backends/saml2_backend.yaml" in proxy_conf
    assert "plugins/frontends/openid_connect_frontend.yaml" in proxy_conf
    assert "module: satosa.backends.saml2.SAMLBackend" in SAML2_BACKEND.read_text(encoding="utf-8")
    assert "module: satosa.frontends.openid_connect.OpenIDConnectFrontend" in OIDC_FRONTEND.read_text(
        encoding="utf-8"
    )


def test_lab06_is_straight_through_no_microservices() -> None:
    assert "MICRO_SERVICES: []" in PROXY_CONF.read_text(encoding="utf-8")


def test_lab06_internal_attributes_pin_the_proof_surface() -> None:
    # Keys are pysaml2 friendly names: its bundled saml_uri.py map renames all
    # five attributes (voPersonID since pysaml2 7.2.0) before SATOSA reads them.
    text = INTERNAL_ATTRS.read_text(encoding="utf-8")
    assert 'saml: ["voPersonID"]' in text
    assert "openid: [voperson_id]" in text
    assert 'saml: ["eduPersonEntitlement"]' in text  # pysaml2-translated friendly name
    assert "openid: [eduperson_entitlement]" in text
    assert 'saml: ["eduPersonScopedAffiliation"]' in text  # pysaml2-translated friendly name
    assert "user_id_from_attrs: [voperson_id]" in text


def test_lab06_relies_on_bundled_attribute_maps() -> None:
    assert "attribute_map_dir:" not in SAML2_BACKEND.read_text(encoding="utf-8")
    assert not (SATOSA / "attributemaps").exists()


def test_lab06_guardrail_no_sub_mirror_subject() -> None:
    # Operator guardrail #1 (2026-07-01): 6a never tries to make `sub` mirror
    # voPersonID. The durable-subject proof rides on the voperson_id claim.
    text = OIDC_FRONTEND.read_text(encoding="utf-8")
    assert "sub_mirror_public:" not in text
    assert "signing_key_path: frontend.key" in text


def test_lab06_saml_backend_reuses_single_local_idp_metadata() -> None:
    text = SAML2_BACKEND.read_text(encoding="utf-8")
    assert 'local: ["idp.xml"]' in text
    assert "entityid_endpoint: true" in text
    # No AuthnRequest signing / no assertion encryption: matches the
    # certificate-free static trust entry on the IdP side.
    assert "authn_requests_signed: false" in text


def test_lab06_client_db_registers_exactly_the_synthetic_sp() -> None:
    client_db = json.loads(CLIENT_DB.read_text(encoding="utf-8"))
    assert len(client_db) == 1
    client = client_db["rfic-lab06-synthetic-sp"]
    assert client["client_secret"] == "change-me-local-only"
    assert "https://sp.localtest.me/rfic-lab06-callback" in client["redirect_uris"]
    assert client["response_types"] == ["code"]


def test_lab06_compose_reuses_lab02_idp_build_unchanged() -> None:
    text = COMPOSE.read_text(encoding="utf-8")
    assert "../simplesamlphp-attribute-release/idp" in text
    assert "context: ./satosa" in text
    assert "condition: service_healthy" in text
    assert "eduGAIN" not in text


def test_lab06_idp_overlay_adds_one_static_certificate_free_trust_entry() -> None:
    config = IDP_CONFIG.read_text(encoding="utf-8")
    assert config.count("type' => 'flatfile'") == 2
    assert "/var/simplesamlphp/metadata'" in config  # LAB-02's own source, untouched path
    assert "/var/simplesamlphp/metadata-lab06'" in config  # LAB-06-owned addition

    sp_remote = SP_REMOTE.read_text(encoding="utf-8")
    assert "https://satosa.localtest.me:8443/Saml2/proxy_saml2_backend.xml" in sp_remote
    assert "'validate.authnrequest' => false" in sp_remote
    assert "'assertion.encryption' => false" in sp_remote
    assert "certData" not in sp_remote


def test_lab06_entrypoint_generates_material_and_starts_gunicorn() -> None:
    text = ENTRYPOINT.read_text(encoding="utf-8")
    for key_file in ("https.key", "backend.key", "frontend.key"):
        assert key_file in text
    assert "exec gunicorn -b 0.0.0.0:8000 --certfile https.crt --keyfile https.key" in text
    assert "RFIC_IDP_METADATA_URL" in text


def test_lab06_satosa_labs_use_the_official_image_layout() -> None:
    for lab in (LAB, ROOT / "labs" / "satosa-shibboleth-federation-proxy"):
        dockerfile = (lab / "satosa" / "Dockerfile").read_text(encoding="utf-8")
        entrypoint = (lab / "satosa" / "entrypoint.sh").read_text(encoding="utf-8")
        assert dockerfile.count("COPY --chown=satosa:satosa") == 3
        assert "DATA_DIR=/etc/satosa" in entrypoint
        assert "exec gunicorn -b 0.0.0.0:8000" in entrypoint
        for text in (dockerfile, entrypoint):
            assert "/opt/satosa" not in text
            assert "/start.sh" not in text


def test_lab06_gitignore_excludes_generated_material() -> None:
    ignore = (LAB / ".gitignore").read_text(encoding="utf-8")
    assert "**/*.key" in ignore
    assert "**/*.crt" in ignore
    assert "receipts/*.runtime.json" in ignore


def test_lab06_smoke_self_test_passes() -> None:
    result = subprocess.run(
        ["python3", str(SMOKE), "--self-test", "--json"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    assert payload["schema"] == "RFIC_LAB_06_SMOKE_RESULT_V1"
    assert payload["mode"] == "self_test"
    assert payload["ok"] is True


def test_lab06_smoke_covers_all_six_personas() -> None:
    text = SMOKE.read_text(encoding="utf-8")
    for name in PERSONAS:
        assert f'"{name}"' in text
    assert 'required_subject_claims=REQUIRED_SUBJECT' in text
    assert 'REQUIRED_SUBJECT = ("voperson_id",)' in text


def test_lab06_smoke_disables_tls_verification_only_for_the_lab_self_signed_cert() -> None:
    text = SMOKE.read_text(encoding="utf-8")
    assert "CERT_NONE" in text
    assert "Lab-only" in text


def test_lab06_smoke_handles_satosa_proxy_level_error_as_fail_closed() -> None:
    # Empirically required (2026-07-01): SATOSA's own user_id_from_attrs
    # lookup (satosa/base.py _auth_resp_callback_func) does an unguarded dict
    # access and raises an uncaught KeyError for dave-missing-id, which
    # SATOSA's generic WSGI handler turns into an HTTP 500 with NO OIDC
    # redirect at all -- a stronger, uglier fail-closed than the clean
    # `error=` redirect the other personas would get. smoke.py must catch
    # this as urllib.error.HTTPError, not let it crash the whole script.
    text = SMOKE.read_text(encoding="utf-8")
    assert "except HTTPError as exc:" in text
    assert "satosa_proxy_level_error_status" in text
