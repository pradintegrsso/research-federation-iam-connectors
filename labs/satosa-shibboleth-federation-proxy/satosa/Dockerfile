# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
#
# RFIC-LAB-06b SATOSA federation proxy (SAML backend + OIDC frontend), reused
# from RFIC-LAB-06 (6a) with only BASE hostname/port and the upstream metadata
# target changed -- this file is otherwise byte-for-byte identical to 6a's
# satosa/Dockerfile. That "no redesign needed" reuse is itself the 6b finding
# the source canon's "Phase 6b seed" section predicted. Pinned upstream image
# (SAT-01), digest-locked for reproducibility. Config is baked into the image;
# TLS + signing material are generated at container start only and are never
# committed (see entrypoint.sh).
FROM satosa/satosa@sha256:afd456c4fbf62176cb6f9c28a9452aa8e80d2832a7a9cdf5dcf9c0564fa57ea0

COPY proxy_conf.yaml internal_attributes.yaml client_db.json /opt/satosa/etc/
COPY plugins/backends/saml2_backend.yaml /opt/satosa/etc/plugins/backends/saml2_backend.yaml
COPY plugins/frontends/openid_connect_frontend.yaml /opt/satosa/etc/plugins/frontends/openid_connect_frontend.yaml
# Staged OUTSIDE the DATA_DIR volume path (/opt/satosa/etc) -- entrypoint.sh
# merges it into DATA_DIR/attributemaps at container start, after the bundled
# maps are copied there, so neither set is lost (see entrypoint.sh + the map
# file's own header for why order matters).
COPY attributemaps/zz_rfic_lab06b_vopersonid.py /opt/satosa/rfic-custom-attributemaps/zz_rfic_lab06b_vopersonid.py
COPY entrypoint.sh /usr/local/bin/rfic-entrypoint.sh
RUN chmod +x /usr/local/bin/rfic-entrypoint.sh

ENTRYPOINT ["/usr/local/bin/rfic-entrypoint.sh"]
