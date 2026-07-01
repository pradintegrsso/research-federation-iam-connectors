#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
#
# Generates lab-only TLS and signing material (never committed, never printed),
# fetches the upstream SSP IdP's local SAML metadata over the internal compose
# network (the IdP's certificate is regenerated every run, so this cannot be
# hardcoded), then execs the image's own /start.sh -- which auto-generates
# SATOSA's own SAML metadata and starts gunicorn. No production target is
# contacted.
set -eu

DATA_DIR="${DATA_DIR:-/opt/satosa/etc}"
IDP_METADATA_URL="${RFIC_IDP_METADATA_URL:?RFIC_IDP_METADATA_URL is required}"

mkdir -p "$DATA_DIR/plugins/backends" "$DATA_DIR/plugins/frontends"
cd "$DATA_DIR"

# TLS for gunicorn. BASE in proxy_conf.yaml is https://; start.sh only enables
# TLS if https.key/https.crt exist at DATA_DIR (SAT-02).
if [ ! -f https.key ] || [ ! -f https.crt ]; then
    openssl req -newkey rsa:2048 -new -x509 -days 365 -nodes \
        -subj "/CN=satosa-shib.localtest.me" \
        -keyout https.key -out https.crt >/dev/null 2>&1
fi

# SAML2 backend SP signing/encryption keypair (SAT-04 sp_config.key_file/cert_file).
if [ ! -f backend.key ] || [ ! -f backend.crt ]; then
    openssl req -newkey rsa:2048 -new -x509 -days 365 -nodes \
        -subj "/CN=satosa-shib-saml2-backend.localtest.me" \
        -keyout backend.key -out backend.crt >/dev/null 2>&1
fi

# OIDC frontend ID-token signing key (SAT-05 signing_key_path). RSA key only,
# no certificate -- pyop signs JWTs with it, it is never presented as a cert.
if [ ! -f frontend.key ]; then
    openssl genrsa -out frontend.key 2048 >/dev/null 2>&1
fi

# satosa-saml-metadata (invoked by /start.sh below) signs the SAML metadata
# documents it generates with this pair; it does not generate the pair itself.
if [ ! -f metadata.key ] || [ ! -f metadata.crt ]; then
    openssl req -newkey rsa:2048 -new -x509 -days 365 -nodes \
        -subj "/CN=satosa-shib-metadata-signer.localtest.me" \
        -keyout metadata.key -out metadata.crt >/dev/null 2>&1
fi

# Merge the pinned image's bundled pysaml2 attribute maps (adfs_v1x/adfs_v20/
# basic/saml_uri/shibboleth_uri) with the custom RFIC-LAB-06b voPersonID map,
# in the SAME directory so `attribute_map_dir: attributemaps`
# (saml2_backend.yaml) loads both -- copy the bundled set first (idempotent,
# matches what /start.sh would otherwise do on first run) so /start.sh's own
# copy-if-missing check no-ops and never overwrites this merge.
if [ ! -d "$DATA_DIR/attributemaps" ]; then
    cp -pr /opt/satosa/attributemaps "$DATA_DIR/attributemaps"
fi
cp /opt/satosa/rfic-custom-attributemaps/zz_rfic_lab06b_vopersonid.py "$DATA_DIR/attributemaps/"

# Fetch the upstream Shibboleth IdP's local SAML metadata over the internal
# compose network (plain HTTP -- the Shibboleth IdP in this lab serves HTTP
# only, matching RFIC-LAB-02's own SimpleSAMLphp IdP posture; only SATOSA's
# downstream OIDC/browser leg needs TLS, per the 6a canon). That document
# already carries the host-facing idp-shib.localtest.me:8445 URLs the
# browser-mediated smoke flow uses -- only the fetch itself is internal.
# Retried because the IdP's own metadata is regenerated fresh every container
# start (signing cert is ephemeral, never committed) and Jetty boot is slow.
attempt=0
until python3 -c "
import urllib.request
urllib.request.urlretrieve('${IDP_METADATA_URL}', 'idp.xml')
" >/dev/null 2>&1; do
    attempt=$((attempt + 1))
    if [ "$attempt" -ge 60 ]; then
        echo "rfic-entrypoint: gave up waiting for IdP metadata at ${IDP_METADATA_URL}" >&2
        exit 1
    fi
    sleep 2
done

exec /start.sh
