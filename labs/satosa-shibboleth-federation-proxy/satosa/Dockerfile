# syntax=docker/dockerfile:1
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
#
# RFIC-LAB-06b SATOSA federation proxy (SAML backend + OIDC frontend). Docker
# Official Image (SAT-01), pinned by version and index digest. Config is baked
# into the image; TLS + signing material are generated at container start only
# and are never committed (see entrypoint.sh).
#
# Reused from RFIC-LAB-06 with only BASE, names and the upstream metadata
# target changed.
FROM satosa:8.6.0@sha256:a85c446b77fea0ea0437c4d80dac6b3a9ffaaccdbbd4311cb37f3fc5553ff174

COPY --chown=satosa:satosa proxy_conf.yaml internal_attributes.yaml client_db.json /etc/satosa/
COPY --chown=satosa:satosa plugins/backends/saml2_backend.yaml /etc/satosa/plugins/backends/saml2_backend.yaml
COPY --chown=satosa:satosa plugins/frontends/openid_connect_frontend.yaml /etc/satosa/plugins/frontends/openid_connect_frontend.yaml
EXPOSE 8000
COPY --chmod=0755 entrypoint.sh /usr/local/bin/rfic-entrypoint.sh

ENTRYPOINT ["/usr/local/bin/rfic-entrypoint.sh"]
