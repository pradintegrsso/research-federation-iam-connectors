#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Pradeep Thiyagarajan
#
# Generate lab-only signing material (never committed, never printed) and ensure
# SimpleSAMLphp runtime directories are writable, then run Apache in foreground.
set -eu

CERTDIR=/var/simplesamlphp/cert
mkdir -p "$CERTDIR" /var/simplesamlphp/log /var/simplesamlphp/data /var/simplesamlphp/cache

if [ ! -f "$CERTDIR/server.crt" ]; then
    openssl req -newkey rsa:2048 -new -x509 -days 365 -nodes \
        -subj "/CN=idp.localtest.me" \
        -keyout "$CERTDIR/server.key" \
        -out "$CERTDIR/server.crt" >/dev/null 2>&1
fi

chown -R www-data:www-data \
    "$CERTDIR" \
    /var/simplesamlphp/log \
    /var/simplesamlphp/data \
    /var/simplesamlphp/cache

exec apache2-foreground
