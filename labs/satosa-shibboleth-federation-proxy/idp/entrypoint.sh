#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
#
# RFIC-LAB-06b Shibboleth IdP entrypoint. Installs a fresh IdP instance every
# container start (signing/encryption/sealer keys generated fresh, never
# committed -- matches the "generated at container start only" posture
# already established by RFIC-LAB-02 and RFIC-LAB-06's SATOSA), overlays this
# lab's conf/ + custom JAAS jar, rebuilds idp.war, generates a fresh
# self-signed TLS keystore for Jetty (see idp/Dockerfile header for why plain
# HTTP was not viable here), then starts Jetty in the foreground. A background
# loop fetches SATOSA's SP metadata once SATOSA is reachable (SATOSA itself
# depends on this IdP being healthy first, so it always starts after -- this
# loop cannot deadlock the boot: see conf-overlay/metadata-providers.xml for
# why failFastInitialization=false means Jetty does not wait for it).
set -euo pipefail

IDP_HOME="${IDP_HOME:-/opt/shibboleth-idp}"
JETTY_HOME="${JETTY_HOME:-/opt/jetty-home}"
JETTY_BASE="${JETTY_BASE:-/opt/jetty-base}"
SATOSA_METADATA_URL="${RFIC_SATOSA_METADATA_URL:?RFIC_SATOSA_METADATA_URL is required}"

# Synthetic, non-secret. Lab is disposable; this is not a credential. Must
# match jetty-base-overlay/ssl-context.ini's baked-in password exactly.
JETTY_KEYSTORE_PASSWORD="rfic-lab-local-only-not-a-secret-jetty-ks-0000"

INSTALL_PROPS="$(mktemp)"
cat > "${INSTALL_PROPS}" <<EOF
idp.target.dir=${IDP_HOME}
idp.host.name=idp-shib.localtest.me
idp.entityID=https://idp-shib.localtest.me/idp/shibboleth
idp.scope=localtest.me
# Synthetic, non-secret. Lab is disposable; these are not credentials.
idp.keystore.password=rfic-lab-local-only-not-a-secret-ks-0000
idp.sealer.password=rfic-lab-local-only-not-a-secret-sealer-0000
idp.sealer.alias=secret
EOF

bash "/opt/idp-src/bin/install.sh" --propertyFile "${INSTALL_PROPS}" --noPrompt
rm -f "${INSTALL_PROPS}"

# Fresh self-signed TLS keystore for Jetty's ssl-context module (etc/
# keystore.p12 relative to $JETTY_BASE is ssl-context.mod's own default path).
# Generated at container start only, never committed -- same posture as every
# other signing/TLS material in this repo.
mkdir -p "${JETTY_BASE}/etc"
openssl req -newkey rsa:2048 -new -x509 -days 365 -nodes \
    -subj "/CN=idp-shib.localtest.me" \
    -keyout "${JETTY_BASE}/etc/idp-shib-jetty.key" \
    -out "${JETTY_BASE}/etc/idp-shib-jetty.crt" >/dev/null 2>&1
openssl pkcs12 -export \
    -in "${JETTY_BASE}/etc/idp-shib-jetty.crt" \
    -inkey "${JETTY_BASE}/etc/idp-shib-jetty.key" \
    -out "${JETTY_BASE}/etc/keystore.p12" \
    -name "idp-shib" \
    -passout "pass:${JETTY_KEYSTORE_PASSWORD}"

# Officially-documented extension point (install.sh's own build step:
# "Overlay from edit-webapp to webpapp.tmp") -- stage the custom JAAS module
# plus the Nashorn/ASM jars (see Dockerfile) so they end up in idp.war's own
# WEB-INF/lib. Without Nashorn, the ScriptedDataConnector fails at load time
# with "No scripting engine associated with scripting language javascript"
# (empirically confirmed, 2026-07-01) -- JDK 15+ dropped the built-in engine.
mkdir -p "${IDP_HOME}/edit-webapp/WEB-INF/lib"
cp /opt/rfic-lab06b-jaas.jar "${IDP_HOME}/edit-webapp/WEB-INF/lib/rfic-lab06b-jaas.jar"
cp /opt/rfic-lab06b-webapp-libs/*.jar "${IDP_HOME}/edit-webapp/WEB-INF/lib/"

# Overlay this lab's conf/ (attribute-resolver.xml, attribute-filter.xml,
# metadata-providers.xml, the custom voPersonID registry entry,
# password-authn-config.xml, authn overrides, jaas.config). conf/ is read at
# runtime from idp.home, NOT baked into the WAR -- these take effect without
# a rebuild, but bin/build.sh (below) is re-run anyway to pick up the JAAS jar.
cp -f /opt/rfic-conf-overlay/attribute-resolver.xml "${IDP_HOME}/conf/attribute-resolver.xml"
cp -f /opt/rfic-conf-overlay/attribute-filter.xml "${IDP_HOME}/conf/attribute-filter.xml"
cp -f /opt/rfic-conf-overlay/metadata-providers.xml "${IDP_HOME}/conf/metadata-providers.xml"
cp -f /opt/rfic-conf-overlay/relying-party.xml "${IDP_HOME}/conf/relying-party.xml"
mkdir -p "${IDP_HOME}/conf/attributes/custom"
cp -f /opt/rfic-conf-overlay/attributes/custom/rfic-lab06b-vopersonid.properties \
    "${IDP_HOME}/conf/attributes/custom/rfic-lab06b-vopersonid.properties"
cp -f /opt/rfic-conf-overlay/authn/password-authn-config.xml "${IDP_HOME}/conf/authn/password-authn-config.xml"
cp -f /opt/rfic-conf-overlay/authn/rfic-lab06b.properties "${IDP_HOME}/conf/authn/rfic-lab06b.properties"
cp -f /opt/rfic-conf-overlay/authn/jaas.config "${IDP_HOME}/conf/authn/jaas.config"

bash "${IDP_HOME}/bin/build.sh"

mkdir -p "${IDP_HOME}/metadata"

# Background: fetch SATOSA's SP metadata once it is reachable. SATOSA serves
# self-signed HTTPS only (see satosa/entrypoint.sh) -- -k is lab-only, never
# used against any non-localtest.me target. Retried because SATOSA depends on
# THIS IdP being healthy first, so it is never up before this loop starts.
(
    attempt=0
    tmp_file="${IDP_HOME}/metadata/rfic-lab06b-satosa-sp.xml.tmp"
    dest_file="${IDP_HOME}/metadata/rfic-lab06b-satosa-sp.xml"
    until curl -k -fsS "${SATOSA_METADATA_URL}" -o "${tmp_file}" 2>/dev/null; do
        attempt=$((attempt + 1))
        if [ "${attempt}" -ge 90 ]; then
            echo "rfic-entrypoint: gave up waiting for SATOSA metadata at ${SATOSA_METADATA_URL}" >&2
            exit 0
        fi
        sleep 2
    done
    mv "${tmp_file}" "${dest_file}"
    echo "rfic-entrypoint: fetched SATOSA SP metadata from ${SATOSA_METADATA_URL}"
) &

cd "${JETTY_BASE}"
exec java -jar "${JETTY_HOME}/start.jar"
