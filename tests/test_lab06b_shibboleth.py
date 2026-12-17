# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
from __future__ import annotations

import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "labs" / "satosa-shibboleth-federation-proxy"
IDP = LAB / "idp"
SATOSA = LAB / "satosa"

DOCKERFILE = IDP / "Dockerfile"
ENTRYPOINT = IDP / "entrypoint.sh"
JAAS_SOURCE = IDP / "jaas" / "RficPersonaLoginModule.java"
JAAS_CONFIG = IDP / "conf-overlay" / "authn" / "jaas.config"
AUTHN_PROPS = IDP / "conf-overlay" / "authn" / "rfic-lab06b.properties"
PASSWORD_AUTHN = IDP / "conf-overlay" / "authn" / "password-authn-config.xml"
ATTRIBUTE_RESOLVER = IDP / "conf-overlay" / "attribute-resolver.xml"
ATTRIBUTE_FILTER = IDP / "conf-overlay" / "attribute-filter.xml"
METADATA_PROVIDERS = IDP / "conf-overlay" / "metadata-providers.xml"
RELYING_PARTY = IDP / "conf-overlay" / "relying-party.xml"
CUSTOM_REGISTRY = IDP / "conf-overlay" / "attributes" / "custom" / "rfic-lab06b-vopersonid.properties"
HTTP_INI = IDP / "jetty-base-overlay" / "http.ini"
SSL_INI = IDP / "jetty-base-overlay" / "ssl.ini"
SSL_CONTEXT_INI = IDP / "jetty-base-overlay" / "ssl-context.ini"
IDP_CONTEXT = IDP / "jetty-base-overlay" / "idp-context.xml"

SATOSA_DOCKERFILE = SATOSA / "Dockerfile"
SATOSA_PROXY_CONF = SATOSA / "proxy_conf.yaml"
SATOSA_INTERNAL_ATTRS = SATOSA / "internal_attributes.yaml"
SATOSA_CLIENT_DB = SATOSA / "client_db.json"
SATOSA_ENTRYPOINT = SATOSA / "entrypoint.sh"

COMPOSE = LAB / "docker-compose.yml"
SMOKE = LAB / "smoke.py"
README = LAB / "README.md"

PERSONAS = [
    "alice-researcher",
    "bob-admin",
    "carol-no-entitlement",
    "dave-missing-id",
    "erin-resource",
    "frank-unknown",
]


def test_lab06b_idp_distribution_and_jetty_are_pinned() -> None:
    text = DOCKERFILE.read_text(encoding="utf-8")
    assert "ARG IDP_VERSION=5.3.0" in text
    assert "identity-provider/archive/${IDP_VERSION}/" in text
    assert "ARG IDP_SHA256=" in text
    assert "shibboleth.net/downloads/identity-provider" in text
    assert "ARG JETTY_VERSION=" in text
    assert "ARG JETTY_SHA256=" in text
    assert "repo1.maven.org/maven2/org/eclipse/jetty/jetty-home" in text


def test_lab06b_nashorn_and_asm_jars_are_pinned() -> None:
    # Empirically required (2026-07-01): JDK 15+ removed the built-in Nashorn
    # engine; ScriptedDataConnector fails to load without a JSR-223
    # javascript engine on the classpath. Fetched directly from Maven
    # Central rather than via bin/plugin.sh's own nashorn plugin, whose
    # installer requires interactive PGP-key-trust confirmation even under
    # --noPrompt.
    text = DOCKERFILE.read_text(encoding="utf-8")
    assert "ARG NASHORN_VERSION=" in text
    assert "ARG NASHORN_SHA256=" in text
    assert "repo1.maven.org/maven2/org/openjdk/nashorn/nashorn-core" in text
    for artifact in ("asm", "asm-commons", "asm-tree", "asm-util"):
        assert f"repo1.maven.org/maven2/org/ow2/asm/{artifact}/" in text


def test_lab06b_jetty_uses_ee11_environment_with_http_and_https() -> None:
    text = DOCKERFILE.read_text(encoding="utf-8")
    assert "ee11-webapp" in text
    assert "ee11-deploy" in text
    assert "ee11-jsp" in text
    assert "ee11-jstl" in text
    # Both http (internal-only, SATOSA's metadata fetch) and ssl/https
    # (browser-facing SSO) are required: install.sh's metadata generator
    # hardcodes a bare, portless https:// Location for every SAML2 endpoint
    # regardless of idp.entityID's literal scheme/port (see README).
    add_modules_line = [line for line in text.splitlines() if "--add-modules=" in line][0]
    modules = add_modules_line.split("=")[-1].split(",")
    for required in ("http", "ssl", "https"):
        assert required in modules


def test_lab06b_idp_context_uses_ee11_webapp_context_class() -> None:
    text = IDP_CONTEXT.read_text(encoding="utf-8")
    assert "org.eclipse.jetty.ee11.webapp.WebAppContext" in text
    assert 'default="/opt/shibboleth-idp"' in text


def test_lab06b_http_ini_binds_all_interfaces_plain_http() -> None:
    text = HTTP_INI.read_text(encoding="utf-8")
    assert "jetty.http.host=0.0.0.0" in text
    assert "jetty.http.port=8080" in text


def test_lab06b_ssl_ini_binds_all_interfaces_on_8443() -> None:
    text = SSL_INI.read_text(encoding="utf-8")
    assert "jetty.ssl.host=0.0.0.0" in text
    assert "jetty.ssl.port=8443" in text


def test_lab06b_ssl_context_ini_sets_keystore_password() -> None:
    text = SSL_CONTEXT_INI.read_text(encoding="utf-8")
    assert "jetty.sslContext.keyStorePassword=" in text


def test_lab06b_jaas_module_has_zero_external_dependencies() -> None:
    text = JAAS_SOURCE.read_text(encoding="utf-8")
    import_lines = [line.strip() for line in text.splitlines() if line.strip().startswith("import ")]
    assert import_lines, "expected at least one import"
    for line in import_lines:
        assert line.startswith("import java.") or line.startswith("import javax.security.auth"), line


def test_lab06b_jaas_module_hardcodes_all_six_personas() -> None:
    text = JAAS_SOURCE.read_text(encoding="utf-8")
    for name in PERSONAS:
        assert f'"{name}"' in text
    assert "LoginModule" in text
    assert "FailedLoginException" in text


def test_lab06b_jaas_config_references_persona_login_module() -> None:
    text = JAAS_CONFIG.read_text(encoding="utf-8")
    assert "ShibUserPassAuth" in text
    assert "net.rficlab.lab06b.RficPersonaLoginModule required" in text


def test_lab06b_authn_properties_enable_password_and_jaas() -> None:
    text = AUTHN_PROPS.read_text(encoding="utf-8")
    assert "idp.authn.flows = Password" in text
    assert "idp.authn.JAAS.loginConfigNames = ShibUserPassAuth" in text
    assert "idp.authn.JAAS.loginConfig = %{idp.home}/conf/authn/jaas.config" in text


def test_lab06b_password_authn_uses_only_jaas_validator() -> None:
    text = PASSWORD_AUTHN.read_text(encoding="utf-8")
    assert '<ref bean="shibboleth.JAASValidator" />' in text
    assert '<ref bean="shibboleth.LDAPValidator"' not in text


def test_lab06b_resolver_uses_script_data_connector_keyed_on_principal() -> None:
    text = ATTRIBUTE_RESOLVER.read_text(encoding="utf-8")
    # Empirically corrected (2026-07-01): the real, currently-live bare type
    # name is "ScriptedDataConnector" (declared directly in the base
    # shibboleth-attribute-resolver.xsd, default namespace) -- "Script" is a
    # different, unimported complexType in the standalone -dc.xsd file and
    # is rejected by schema validation regardless of namespace qualification.
    assert 'xsi:type="ScriptedDataConnector"' in text
    assert "xmlns:ad=" not in text
    assert "xmlns:dc=" not in text
    assert "connectorResults" in text
    assert "resolutionContext.getPrincipal()" in text


def test_lab06b_resolver_defines_all_five_attributes_matching_registry_ids() -> None:
    text = ATTRIBUTE_RESOLVER.read_text(encoding="utf-8")
    for attr_id in ("voPersonID", "eduPersonEntitlement", "eduPersonScopedAffiliation", "mail", "displayName"):
        assert f'id="{attr_id}"' in text


def test_lab06b_resolver_dave_missing_id_has_no_persona_entry() -> None:
    # Design implication #8 (fail-closed), reused from 6a/RFIC-LAB-02: the
    # persona lacking a durable subject gets no entry in the JS persona table
    # at all -- not an entry with an empty voPersonID.
    text = ATTRIBUTE_RESOLVER.read_text(encoding="utf-8")
    assert '"dave-missing-id": {' not in text


def test_lab06b_custom_registry_pins_vopersonid_oid_no_namingformat_override() -> None:
    text = CUSTOM_REGISTRY.read_text(encoding="utf-8")
    assert "id=voPersonID" in text
    assert "transcoder=SAML2StringTranscoder" in text
    assert "saml2.name=urn:oid:1.3.6.1.4.1.25178.4.1.6" in text
    assert not any(line.strip().startswith("saml2.namingFormat") for line in text.splitlines())


def test_lab06b_attribute_filter_releases_all_five_to_any_requester() -> None:
    text = ATTRIBUTE_FILTER.read_text(encoding="utf-8")
    assert '<PolicyRequirementRule xsi:type="ANY" />' in text
    for attr_id in ("voPersonID", "eduPersonEntitlement", "eduPersonScopedAffiliation", "mail", "displayName"):
        assert f'<AttributeRule attributeID="{attr_id}" permitAny="true" />' in text


def test_lab06b_metadata_provider_is_fail_soft_filesystem() -> None:
    text = METADATA_PROVIDERS.read_text(encoding="utf-8")
    assert 'xsi:type="FilesystemMetadataProvider"' in text
    assert 'failFastInitialization="false"' in text
    assert "minRefreshDelay=" in text
    assert "maxRefreshDelay=" in text
    assert "rfic-lab06b-satosa-sp.xml" in text


def test_lab06b_relying_party_disables_assertion_encryption() -> None:
    # Empirically required (2026-07-01): SATOSA's SP metadata declares no
    # encryption KeyDescriptor, so PopulateEncryptionParameters fails to
    # resolve a key and every SSO response comes back as a SAML Responder
    # error, for every persona, unless assertion encryption is disabled.
    text = RELYING_PARTY.read_text(encoding="utf-8")
    assert '<bean parent="SAML2.SSO" p:encryptAssertions="false" />' in text


def test_lab06b_entrypoint_installs_fresh_stages_jar_rebuilds_war() -> None:
    text = ENTRYPOINT.read_text(encoding="utf-8")
    assert "install.sh" in text
    assert "--noPrompt" in text
    assert "edit-webapp/WEB-INF/lib" in text
    assert "rfic-lab06b-jaas.jar" in text
    assert "rfic-lab06b-webapp-libs" in text
    assert "bin/build.sh" in text
    assert "relying-party.xml" in text
    assert "RFIC_SATOSA_METADATA_URL" in text
    assert "keystore.p12" in text
    assert "openssl pkcs12 -export" in text
    # Background fetch loop must not block Jetty startup.
    assert text.rstrip().endswith('exec java -jar "${JETTY_HOME}/start.jar"')


def test_lab06b_satosa_reuses_6a_pinned_image_digest() -> None:
    text = SATOSA_DOCKERFILE.read_text(encoding="utf-8")
    lab06 = ROOT / "labs" / "satosa-federation-proxy" / "satosa" / "Dockerfile"
    from_line = [ln for ln in lab06.read_text(encoding="utf-8").splitlines() if ln.startswith("FROM ")]
    assert from_line[0].startswith("FROM satosa:")
    assert from_line[0] in text.splitlines()


def test_lab06b_satosa_base_is_distinct_from_6a() -> None:
    text = SATOSA_PROXY_CONF.read_text(encoding="utf-8")
    assert 'BASE: "https://satosa-shib.localtest.me:8446"' in text
    assert "MICRO_SERVICES: []" in text


def test_lab06b_satosa_mediation_table_unchanged_from_6a() -> None:
    text = SATOSA_INTERNAL_ATTRS.read_text(encoding="utf-8")
    assert 'saml: ["voPersonID"]' in text
    assert "openid: [voperson_id]" in text
    assert 'saml: ["eduPersonEntitlement"]' in text
    assert "user_id_from_attrs: [voperson_id]" in text


def test_lab06b_satosa_relies_on_bundled_attribute_maps() -> None:
    backend = LAB / "satosa" / "plugins" / "backends" / "saml2_backend.yaml"
    assert "attribute_map_dir:" not in backend.read_text(encoding="utf-8")
    assert not (LAB / "satosa" / "attributemaps").exists()


def test_lab06b_satosa_client_db_registers_exactly_the_synthetic_sp() -> None:
    client_db = json.loads(SATOSA_CLIENT_DB.read_text(encoding="utf-8"))
    assert len(client_db) == 1
    client = client_db["rfic-lab06b-synthetic-sp"]
    assert client["client_secret"] == "change-me-local-only"
    assert "https://sp.localtest.me/rfic-lab06b-callback" in client["redirect_uris"]


def test_lab06b_satosa_entrypoint_fetches_shibboleth_metadata() -> None:
    text = SATOSA_ENTRYPOINT.read_text(encoding="utf-8")
    assert "RFIC_IDP_METADATA_URL" in text


def test_lab06b_compose_wires_health_ordering_and_no_federation_registration() -> None:
    text = COMPOSE.read_text(encoding="utf-8")
    assert "idp-shib:" in text
    assert "satosa:" in text
    assert "condition: service_healthy" in text
    assert "eduGAIN" not in text


def test_lab06b_gitignore_excludes_generated_material() -> None:
    ignore = (LAB / ".gitignore").read_text(encoding="utf-8")
    for pattern in ("**/*.key", "**/*.crt", "**/*.p12", "**/*.jks", "receipts/*.runtime.json"):
        assert pattern in ignore


def test_lab06b_readme_states_non_claims() -> None:
    text = README.read_text(encoding="utf-8")
    assert "No production Shibboleth readiness" in text or "no production Shibboleth readiness" in text.lower() \
        or "No production, institutional, or federation IdP/SP/proxy" in text


def test_lab06b_smoke_self_test_passes() -> None:
    result = subprocess.run(
        ["python3", str(SMOKE), "--self-test", "--json"],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    assert payload["schema"] == "RFIC_LAB_06B_SMOKE_RESULT_V1"
    assert payload["mode"] == "self_test"
    assert payload["ok"] is True, payload["checks"]


def test_lab06b_smoke_covers_all_six_personas() -> None:
    text = SMOKE.read_text(encoding="utf-8")
    for name in PERSONAS:
        assert f'"{name}"' in text
    assert 'REQUIRED_SUBJECT = ("voperson_id",)' in text
    assert "required_subject_claims=REQUIRED_SUBJECT" in text


def test_lab06b_smoke_uses_shibboleth_login_field_names() -> None:
    text = SMOKE.read_text(encoding="utf-8")
    assert "j_username" in text
    assert "j_password" in text
    assert "_eventId_proceed" in text


def test_lab06b_smoke_disables_tls_verification_only_for_the_lab_self_signed_cert() -> None:
    text = SMOKE.read_text(encoding="utf-8")
    assert "CERT_NONE" in text
    assert "Lab-only" in text


def test_lab06b_smoke_handles_satosa_proxy_level_error_as_fail_closed() -> None:
    text = SMOKE.read_text(encoding="utf-8")
    assert "except HTTPError as exc:" in text
    assert "satosa_proxy_level_error_status" in text


def test_lab06b_readme_names_the_pinned_versions() -> None:
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")
    readme = (LAB / "README.md").read_text(encoding="utf-8")
    for arg, name in (("IDP_VERSION", "shibboleth-identity-provider"), ("JETTY_VERSION", "jetty-home")):
        version = dockerfile.split(f"ARG {arg}=", 1)[1].split()[0]
        assert f"{name}-{version}" in readme


def test_lab06b_scoped_affiliation_is_released_as_a_scoped_value() -> None:
    assert "new ScopedStringAttributeValue(parts[0], parts[1])" in ATTRIBUTE_RESOLVER.read_text(encoding="utf-8")


def test_satosa_smokes_fail_when_a_claim_is_missing() -> None:
    import importlib.util

    for lab in ("satosa-federation-proxy", "satosa-shibboleth-federation-proxy"):
        path = ROOT / "labs" / lab / "smoke.py"
        spec = importlib.util.spec_from_file_location("smoke_" + lab.replace("-", "_"), path)
        smoke = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(smoke)
        keys = list(smoke.REQUESTED_USERINFO_CLAIMS)
        outcome = dict(subject_present=True, groups=["project/team"], fail_closed=False)
        assert smoke._finish({"userinfo_claim_keys": keys + ["sub"]}, "alice-researcher", **outcome)["match"]
        keys.remove("eduperson_scoped_affiliation")
        assert not smoke._finish({"userinfo_claim_keys": keys}, "alice-researcher", **outcome)["match"]
