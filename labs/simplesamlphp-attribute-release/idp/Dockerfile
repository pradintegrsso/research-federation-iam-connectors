# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
#
# Local-only SimpleSAMLphp IdP for RFIC-LAB-02. Built from a pinned upstream
# release tarball (reproducible). Synthetic users + signing material generated
# at container start only. No federation metadata, no production target.
FROM php:8.3-apache

ARG SSP_VERSION=2.5.6
ARG SSP_SHA256=b99ae702f1af5b0645e13ddecf11e7e9954e24988d30c4e34014327d81e55dc3

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libxml2-dev libonig-dev openssl ca-certificates curl \
    && docker-php-ext-install dom mbstring \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Pinned upstream SimpleSAMLphp full release (vendored dependencies included).
RUN curl -fsSL -o /tmp/ssp.tar.gz \
        "https://github.com/simplesamlphp/simplesamlphp/releases/download/v${SSP_VERSION}/simplesamlphp-${SSP_VERSION}-full.tar.gz" \
    && echo "${SSP_SHA256}  /tmp/ssp.tar.gz" | sha256sum -c - \
    && mkdir -p /var/simplesamlphp \
    && tar -xzf /tmp/ssp.tar.gz -C /var/simplesamlphp --strip-components=1 \
    && rm /tmp/ssp.tar.gz

# Serve SSP public/ on :8080 (mapped to a distinct host port by compose).
RUN set -eux; \
    printf '%s\n' \
        '<VirtualHost *:8080>' \
        '  DocumentRoot /var/simplesamlphp/public' \
        '  <Directory /var/simplesamlphp/public>' \
        '    AllowOverride All' \
        '    Require all granted' \
        '    DirectoryIndex index.php' \
        '  </Directory>' \
        '</VirtualHost>' > /etc/apache2/sites-available/000-default.conf; \
    sed -i 's/^Listen 80$/Listen 8080/' /etc/apache2/ports.conf; \
    a2enmod rewrite

ENV SIMPLESAMLPHP_CONFIG_DIR=/var/simplesamlphp/config

COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh

EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
