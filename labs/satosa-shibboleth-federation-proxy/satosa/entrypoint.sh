#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
#
# Generates lab-only TLS and signing material (never committed, never printed),
# fetches the upstream Shibboleth IdP's local SAML metadata over the internal compose
# network (the IdP's certificate is regenerated every run, so this cannot be
# hardcoded), then starts gunicorn with TLS. It replaces the official image's own
# entrypoint, which would add example frontends this lab does not use. SATOSA
# serves its SP metadata itself (`entityid_endpoint: true`). No production
# target is contacted.
set -eu

DATA_DIR=/etc/satosa
IDP_METADATA_URL="${RFIC_IDP_METADATA_URL:?RFIC_IDP_METADATA_URL is required}"

cd "$DATA_DIR"

# TLS for gunicorn. BASE in proxy_conf.yaml is https:// (SAT-02).
if [ ! -f https.key ] || [ ! -f https.crt ]; then
    openssl req -newkey rsa:2048 -new -x509 -days 365 -nodes \
        -subj "/CN=satosa-shib.localtest.me" \
        -keyout https.key -out https.crt
fi

# SAML2 backend SP signing/encryption keypair (SAT-04 sp_config.key_file/cert_file).
if [ ! -f backend.key ] || [ ! -f backend.crt ]; then
    openssl req -newkey rsa:2048 -new -x509 -days 365 -nodes \
        -subj "/CN=satosa-shib-saml2-backend.localtest.me" \
        -keyout backend.key -out backend.crt
fi

# OIDC frontend ID-token signing key (SAT-05 signing_key_path). RSA key only,
# no certificate -- pyop signs JWTs with it, it is never presented as a cert.
if [ ! -f frontend.key ]; then
    openssl genrsa -out frontend.key 2048
fi

# Fetch the upstream Shibboleth IdP's local SAML metadata over the internal
# compose network over plain HTTP. That document already carries the
# host-facing https://idp-shib.localtest.me URLs the browser-mediated smoke
# flow uses -- only the fetch itself is internal.
# Retried because the IdP's own metadata is regenerated fresh every container
# start (signing cert is ephemeral, never committed) and Jetty boot is slow.
attempt=0
until python3 -c '
import os, urllib.request
urllib.request.urlretrieve(os.environ["RFIC_IDP_METADATA_URL"], "idp.xml")
' >/dev/null 2>&1; do
    attempt=$((attempt + 1))
    if [ "$attempt" -ge 60 ]; then
        echo "rfic-entrypoint: gave up waiting for IdP metadata at ${IDP_METADATA_URL}" >&2
        exit 1
    fi
    sleep 2
done

exec gunicorn -b 0.0.0.0:8000 --certfile https.crt --keyfile https.key satosa.wsgi:app
